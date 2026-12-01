#!/usr/bin/env python3
"""Inventory an explicitly selected library. Run OMR only on isolated snapshots."""

import argparse
import collections
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from chopin.digitization.engines import digest, save_json
from chopin.digitization.jobs import prepare, execute
from chopin.learning_definition import BUNDLES
from chopin.recognition import preferred_references


def inventory(root, workspace, pixels=2400):
    dbpath = root / "studio.sqlite3"
    if not dbpath.is_file():
        raise ValueError("No catalogue database in the selected source")

    # Include an active WAL. Copy only a stable snapshot and read it privately.
    def stamps():
        return {
            p: (p.stat().st_ino, p.stat().st_size, p.stat().st_mtime_ns)
            for p in (dbpath, root / "studio.sqlite3-wal")
            if p.exists()
        }

    with tempfile.TemporaryDirectory() as tmp:
        paths = stamps()
        for file in paths:
            shutil.copyfile(file, Path(tmp) / file.name)
        if paths != stamps():
            raise ValueError("Catalogue changed during snapshot. Retry the inventory.")
        db = sqlite3.connect(Path(tmp) / dbpath.name)
        db.row_factory = sqlite3.Row
        try:
            return list(rows(db, root, workspace, pixels))
        finally:
            db.close()


def rows(db, root, workspace, pixels=2400):
    practice = (
        "practice_scores"
        if db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='practice_scores'"
        ).fetchone()
        else "symbolic_scores"
    )
    for row in db.execute("""SELECT p.id,p.title,p.opus,p.composer,p.preferred_edition,p.volume_id,
                            p.start_page,p.end_page,v.filename,v.edition,v.source FROM pieces p
                            LEFT JOIN volumes v ON v.id=p.volume_id ORDER BY p.id"""):
        work = dict(row)
        source = root / "scores" / Path(work["filename"] or "").name
        try:
            work["pdf_sha256"] = digest(source) if source.is_file() else None
        except OSError:
            work["pdf_sha256"] = None
        work["scan_available"] = work["pdf_sha256"] is not None
        work["page_map"] = [
            dict(r)
            for r in db.execute(
                "SELECT measure,pdf_page FROM page_maps WHERE piece_id=? ORDER BY measure",
                (row["id"],),
            )
        ]
        refs = []
        for r in db.execute(
            "SELECT id,filename,edition,source,quality,notes FROM symbolic_scores WHERE piece_id=?",
            (row["id"],),
        ):
            path = root / "references" / Path(r["filename"]).name
            notes = json.loads(r["notes"])
            ref = {k: r[k] for k in ("id", "quality", "edition", "source")}
            ref.update(
                sha256=digest(path) if path.is_file() else None,
                note_count=len(notes),
                notes_sha256=hashlib.sha256(r["notes"].encode()).hexdigest(),
            )
            ref["piece_id"] = row["id"]
            refs.append(ref)
            notes_path = workspace / "baselines" / (ref["notes_sha256"] + ".json")
            notes_path.parent.mkdir(exist_ok=True)
            if not notes_path.exists():
                save_json(notes_path, notes)
            if ref["sha256"] and path.suffix == ".musicxml":
                copy = workspace / "baselines" / (ref["sha256"] + ".musicxml")
                copy.parent.mkdir(exist_ok=True)
                if not copy.exists():
                    shutil.copyfile(path, copy)
        work["references"] = refs
        active = {
            r[0]
            for r in db.execute(
                f"SELECT id FROM {practice} WHERE piece_id=?", (row["id"],)
            )
        }
        work["preferred_references"] = [
            r["id"]
            for r in preferred_references([r for r in refs if r["id"] in active])
        ]
        bundle = BUNDLES.get(row["id"])
        work["learning"] = (
            {"bundle": bundle.name, "sha256": digest(bundle)} if bundle else None
        )
        state = db.execute(
            "SELECT state FROM learning_profiles WHERE piece_id=?", (row["id"],)
        ).fetchone()
        profile = json.loads(state[0]) if state else {}
        work["personal_rules"] = len(profile.get("variants", []))
        work["reference_corrections"] = len(profile.get("corrections", []))
        work["learning_disagreements"] = None
        work["blocker"] = (
            None
            if work["scan_available"] and row["start_page"] and row["end_page"]
            else "Missing mapped source PDF"
        )
        if not work["blocker"]:
            try:
                folder = prepare(
                    workspace / "jobs",
                    source,
                    work,
                    row["edition"],
                    row["start_page"],
                    row["end_page"],
                    {"pixels": pixels},
                )
                work["job_id"] = folder.name
            except (OSError, ValueError) as exc:
                work["blocker"] = f"Source staging failed ({type(exc).__name__})"
        yield work


def compare_existing(w, folder, workspace):
    from chopin.digitization.evidence import (
        consolidated,
        evidence,
        learning_bars,
        stored_bars,
    )
    from xml.etree.ElementTree import ParseError

    baselines = [
        ref for ref in w["references"] if ref["id"] in w["preferred_references"]
    ]
    details = {}
    job = json.loads((folder / "job.json").read_text())
    for engine, meta in job["engines"].items():
        attempt = folder / meta["attempt"]
        xml = attempt / "normalized.xml"
        if not xml.is_file():
            continue
        try:
            observed = consolidated(xml)
        except (ValueError, OSError, ParseError) as exc:
            details[engine] = {"blocker": str(exc)}
            continue
        results = {}
        for ref in baselines:
            ident = ref["id"]
            baseline = workspace / "baselines" / (str(ref["sha256"]) + ".musicxml")
            stored = workspace / "baselines" / (ref["notes_sha256"] + ".json")
            result = {
                "edition": ref["edition"],
                "baseline_sha256": ref["sha256"],
                "stored_notes_sha256": ref["notes_sha256"],
            }
            try:
                result.update(evidence(consolidated(baseline), observed))
            except (ValueError, OSError, ParseError) as exc:
                result["blocker"] = (
                    str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                )
            try:
                result["stored_notes"] = evidence(
                    stored_bars(json.loads(stored.read_text())),
                    observed,
                    fields=("duration", "voice"),
                )
            except (ValueError, OSError, TypeError, KeyError) as exc:
                result["stored_notes"] = {"blocker": type(exc).__name__}
            results[ident] = result
        if w["learning"]:
            bundle = json.loads(BUNDLES[w["id"]].read_text())
            results["learning"] = evidence(
                learning_bars(bundle), observed, fields=("spelling",)
            )
        details[engine] = results
    save_json(folder / "baseline-comparisons.json", details)
    queues = [
        r["learning"]["inspection_items"] for r in details.values() if "learning" in r
    ]
    if queues:
        w["learning_disagreements"] = sum(queues)
    w["baseline_summary"] = {
        engine: {
            key: {k: v for k, v in item.items() if k != "queue"}
            if isinstance(item, dict)
            else item
            for key, item in comparisons.items()
        }
        for engine, comparisons in details.items()
    }


def report(works, workspace):
    for w in works:
        if w.get("job_id"):
            folder = workspace / "jobs" / w["job_id"]
            job = json.loads((folder / "job.json").read_text())
            audiveris = job["engines"].get("audiveris", {})
            if audiveris.get("raw_sha256") and not re.fullmatch(
                r"\d+(?:\.\d+)+(?:[-+].*)?", audiveris.get("version", "")
            ):
                previous = w.get("engines", {}).get("audiveris", {})
                if previous.get("attempt") == audiveris["attempt"]:
                    audiveris["version"] = previous.get("version", "unknown")
                else:
                    log = folder / audiveris["attempt"] / "engine.log"
                    if log.is_file():
                        with log.open(errors="replace") as stream:
                            audiveris["version"] = next(
                                (
                                    line.split(":", 1)[1].strip()
                                    for line in stream
                                    if line.startswith("- Version:")
                                ),
                                "unknown",
                            )
            w.update(
                status=job["status"],
                engines=job["engines"],
                issues=job.get("issue_count"),
            )
            if (
                job["engines"]
                and job["status"] in ("needs review", "failed")
                and "baseline_summary" not in w
            ):
                try:
                    compare_existing(w, folder, workspace)
                except (
                    KeyError,
                    ValueError,
                    OSError,
                    ArithmeticError,
                    IndexError,
                    TypeError,
                ) as exc:
                    w["baseline_summary"] = {
                        "blocker": f"Comparison failed ({type(exc).__name__})"
                    }
            if job["status"] == "needs review":
                w["blocker"] = None
            elif job["status"] == "failed":
                w["blocker"] = job.get("error") or ", ".join(
                    f"{e}: {r['error']}"
                    for e, r in job["engines"].items()
                    if "error" in r
                )
    save_json(workspace / "manifest.json", works)
    candidates = [w for w in works if w.get("status") == "needs review"]
    accessible = sum(w["scan_available"] for w in works)
    dual = sum(
        all(
            w.get("engines", {}).get(e, {}).get("raw_sha256")
            for e in ("audiveris", "homr")
        )
        for w in works
    )
    disagreed = sum(bool(w.get("issues")) for w in candidates)
    lines = [
        "# Digital score audit",
        "",
        "Inventory from an isolated local catalogue snapshot. Counts concern newly generated references. A dash means the comparison has no result. Raw scores and review decisions stay local.",
        "",
        f"- {len(works)} works inventoried. {accessible} have an accessible PDF.",
        f"- {dual} have two engine exports. {len(candidates)} candidates await visual review. "
        f"Engine comparisons found discrepancies in {disagreed} candidates.",
        "- Practice approvals issued by this audit: 0.",
        "",
        "| Work | Source pages | Audiveris | homr | Candidate | Compared engines | Practice approval | Learning disagreements | Open issues | Blocker |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for w in works:
        engines = w.get("engines", {})
        state = lambda k: (
            "exported"
            if engines.get(k, {}).get("raw_sha256")
            else "failed"
            if k in engines
            else "—"
        )
        done = w.get("status") == "needs review"
        lines.append(
            "| "
            + " | ".join(
                map(
                    str,
                    [
                        f"{w['title']} {w['opus']} ({w['id']})",
                        f"{w['start_page']}–{w['end_page']}"
                        if w["scan_available"]
                        else "missing",
                        state("audiveris"),
                        state("homr"),
                        "yes" if done else "—",
                        "yes" if done else "—",
                        "Awaiting visual review" if done else "—",
                        w["learning_disagreements"]
                        if w["learning_disagreements"] is not None
                        else "—",
                        w.get("issues") if done else "—",
                        w.get("blocker") or ("—" if done else w.get("status", "—")),
                    ],
                )
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Learning comparison",
            "",
            "Counts are inspection items per engine. An item can cover an entire uncertain span.",
            "",
            "| Piece | Engine | Paired printed measures | Exact pitch occurrences in paired attack positions | Inspection items or blocker |",
            "|---|---|---|---|---|",
        ]
    )
    for w in works:
        if not w["learning"]:
            continue
        for engine in ("audiveris", "homr"):
            comparison = w.get("baseline_summary", {}).get(engine, {})
            lesson = comparison.get("learning")
            if lesson:
                paired = f"{lesson['paired_measures']}/{lesson['reference_measures']}"
                pitch = f"{lesson.get('exact_pitch_occurrences', 0)}/{lesson.get('aligned_reference_notes', 0)}"
                result = lesson["inspection_items"]
            else:
                paired = pitch = "—"
                result = comparison.get(
                    "blocker", w.get("blocker") or w.get("status", "—")
                )
            lines.append(f"| {w['id']} | {engine} | {paired} | {pitch} | {result} |")
    lines.extend(
        [
            "",
            "The private manifest records source and reference fingerprints. Per-job baseline comparisons contain coverage, exact pitch and attack counts, note-level notation disagreements and alignment gaps. They compare the written MusicXML against the available reference material and record stored Practice notes separately where present.",
        ]
    )
    (workspace / "audit.md").write_text("\n".join(lines) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--run", action="store_true")
    p.add_argument("--piece", action="append")
    p.add_argument("--retry-failed", action="store_true")
    p.add_argument(
        "--pixels",
        type=int,
        default=2400,
        choices=range(1000, 3601),
        metavar="1000–3600",
    )
    args = p.parse_args()
    root, workspace = args.source.resolve(), args.workspace.resolve()
    if (
        workspace == root
        or workspace.is_relative_to(root)
        or root.is_relative_to(workspace)
    ):
        p.error("Use a workspace separate from the source library")
    workspace.mkdir(parents=True, exist_ok=True, mode=0o700)
    works = inventory(root, workspace, args.pixels)
    report(works, workspace)
    if args.run:
        priority = ("p28-4", "n15-1", "e25-1", "p53", "p28-15", "w-b46")
        for w in sorted(
            works,
            key=lambda w: (
                priority.index(w["id"]) if w["id"] in priority else len(priority),
                (w["end_page"] or 0) - (w["start_page"] or 0),
            ),
        ):
            if not w.get("job_id") or (args.piece and w["id"] not in args.piece):
                continue
            if w.get("status") == "needs review" or (
                w.get("status") == "failed" and not args.retry_failed and not args.piece
            ):
                continue
            print(w["id"], flush=True)
            try:
                execute(workspace / "jobs" / w["job_id"])
            except BlockingIOError:
                print("  Another worker is processing this job", flush=True)
            report(works, workspace)
    print(
        dict(collections.Counter(w.get("status", "blocked") for w in works)), flush=True
    )


if __name__ == "__main__":
    main()
