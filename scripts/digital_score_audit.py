#!/usr/bin/env python3
"""Inventory an explicitly selected library. Run OMR only on isolated snapshots."""
import argparse
import collections
import json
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


def inventory(root, workspace):
    dbpath = root / "studio.sqlite3"
    if not dbpath.is_file():
        raise ValueError("No catalogue database in the selected source")
    # Include an active WAL. Copy only a stable snapshot and read it privately.
    def stamps():
        return {p: (p.stat().st_ino, p.stat().st_size, p.stat().st_mtime_ns)
                for p in (dbpath, root / "studio.sqlite3-wal") if p.exists()}
    with tempfile.TemporaryDirectory() as tmp:
        paths = stamps()
        for file in paths:
            shutil.copyfile(file, Path(tmp) / file.name)
        if paths != stamps():
            raise ValueError("Catalogue changed during snapshot. Retry the inventory.")
        db = sqlite3.connect(Path(tmp) / dbpath.name)
        db.row_factory = sqlite3.Row
        try:
            return list(rows(db, root, workspace))
        finally:
            db.close()


def rows(db, root, workspace):
    for row in db.execute("""SELECT p.id,p.title,p.opus,p.composer,p.preferred_edition,p.volume_id,
                            p.start_page,p.end_page,v.filename,v.edition,v.source FROM pieces p
                            LEFT JOIN volumes v ON v.id=p.volume_id ORDER BY p.id"""):
        work = dict(row)
        source = root / "scores" / Path(work["filename"] or "").name
        work["scan_available"] = source.is_file()
        work["pdf_sha256"] = digest(source) if source.is_file() else None
        work["page_map"] = [dict(r) for r in db.execute("SELECT measure,pdf_page FROM page_maps WHERE piece_id=? ORDER BY measure",(row["id"],))]
        refs = []
        for r in db.execute("SELECT id,filename,edition,source,quality,notes FROM symbolic_scores WHERE piece_id=?",(row["id"],)):
            path = root / "references" / Path(r["filename"]).name
            notes = json.loads(r["notes"])
            ref = {k:r[k] for k in ("id","quality","edition","source")}
            import hashlib
            ref.update(sha256=digest(path) if path.is_file() else None, note_count=len(notes),
                       notes_sha256=hashlib.sha256(r["notes"].encode()).hexdigest())
            ref["piece_id"] = row["id"]
            refs.append(ref)
            if ref["sha256"] and path.suffix == ".musicxml":
                copy = workspace / "baselines" / (ref["sha256"] + ".musicxml")
                copy.parent.mkdir(exist_ok=True)
                if not copy.exists():
                    shutil.copyfile(path, copy)
        work["references"] = refs
        work["preferred_references"] = [r["id"] for r in preferred_references(refs)]
        bundle = BUNDLES.get(row["id"])
        work["learning"] = {"bundle":bundle.name,"sha256":digest(bundle)} if bundle else None
        state = db.execute("SELECT state FROM learning_profiles WHERE piece_id=?", (row["id"],)).fetchone()
        profile = json.loads(state[0]) if state else {}
        work["personal_rules"] = len(profile.get("variants", []))
        work["reference_corrections"] = len(profile.get("corrections", []))
        work["learning_disagreements"] = None
        work["blocker"] = None if source.is_file() and row["start_page"] and row["end_page"] else "Missing mapped source PDF"
        if not work["blocker"]:
            folder = prepare(workspace / "jobs", source, work, row["edition"], row["start_page"],row["end_page"], {"pixels":2400})
            work["job_id"] = folder.name
        yield work


def compare_existing(w,folder,workspace):
    from chopin.digitization.evidence import consolidated, evidence, learning_bars
    baselines = {}
    for ref in w["references"]:
        if ref["id"] in w["preferred_references"] and ref["sha256"]:
            path = workspace/"baselines"/(ref["sha256"]+".musicxml")
            if path.exists():
                baselines[ref["id"]] = (path,ref["edition"])
    details = {}
    job=json.loads((folder/"job.json").read_text())
    for engine, meta in job["engines"].items():
        xml=folder/meta["attempt"]/"normalized.xml"
        if not xml.is_file():
            continue
        try:
            observed=consolidated(xml)
        except ValueError as exc:
            details[engine]={"blocker":str(exc)}
            continue
        results={}
        for ident,(baseline,edition) in baselines.items():
            try:
                results[ident]={**evidence(consolidated(baseline),observed),"edition":edition,"baseline_sha256":digest(baseline)}
            except ValueError as exc:
                results[ident]={"blocker":str(exc)}
        if w["learning"]:
            bundle=json.loads(BUNDLES[w["id"]].read_text())
            results["learning"]=evidence(learning_bars(bundle),observed,learning=True)
        details[engine]=results
    save_json(folder/"baseline-comparisons.json",details)
    queues=[r["learning"]["inspection_items"] for r in details.values() if "learning" in r]
    if queues:
        w["learning_disagreements"]=sum(queues)
    w["baseline_summary"]={engine:{key:{k:v for k,v in item.items() if k!="queue"} if isinstance(item,dict) else item for key,item in comparisons.items()} for engine,comparisons in details.items()}


def report(works, workspace):
    for w in works:
        if w.get("job_id"):
            job = json.loads((workspace/"jobs"/w["job_id"]/"job.json").read_text())
            w.update(status=job["status"], engines=job["engines"], issues=job.get("issue_count"))
            if job["status"] == "needs review" and "baseline_summary" not in w:
                compare_existing(w,workspace/"jobs"/w["job_id"],workspace)
            if job["status"] == "failed":
                w["blocker"] = job.get("error") or ", ".join(f"{e}: {r['error']}" for e,r in job["engines"].items() if "error" in r)
    save_json(workspace/"manifest.json", works)
    lines = ["# Digital score audit", "", "Inventory from an isolated local catalogue snapshot. Counts concern newly generated references. A dash means the comparison has no result. Raw scores and review decisions stay local.", "",
             "| Work | Source pages | Audiveris | homr | Candidate | Compared engines | Practice approval | Learning disagreements | Open issues | Blocker |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for w in works:
        engines = w.get("engines", {})
        state = lambda k: "exported" if engines.get(k,{}).get("raw_sha256") else "failed" if k in engines else "—"
        done = w.get("status") == "needs review"
        lines.append("| " + " | ".join(map(str,[f"{w['title']} {w['opus']} ({w['id']})", f"{w['start_page']}–{w['end_page']}" if w["scan_available"] else "missing",state("audiveris"),state("homr"),"yes" if done else "—","yes" if done else "—","—",w["learning_disagreements"] if w["learning_disagreements"] is not None else "—",w.get("issues") if done else "—",w.get("blocker") or "—"])) + " |")
    (workspace/"audit.md").write_text("\n".join(lines)+"\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--run", action="store_true")
    p.add_argument("--piece", action="append")
    args = p.parse_args()
    root, workspace = args.source.resolve(), args.workspace.resolve()
    if workspace == root or workspace.is_relative_to(root) or root.is_relative_to(workspace):
        p.error("Use a workspace separate from the source library")
    workspace.mkdir(parents=True, exist_ok=True, mode=0o700)
    works = inventory(root, workspace)
    report(works, workspace)
    if args.run:
        for w in sorted(works, key=lambda w: (w['id'] not in ('p28-4','n15-1','e25-1'), (w['end_page'] or 0)-(w['start_page'] or 0))):
            if not w.get("job_id") or (args.piece and w["id"] not in args.piece):
                continue
            print(w["id"], flush=True)
            execute(workspace / "jobs" / w["job_id"])
            report(works, workspace)
    print(dict(collections.Counter(w.get("status","blocked") for w in works)), flush=True)


if __name__ == "__main__":
    main()
