"""Resumable, edition-bound jobs. Raw engine outputs are never reused for writes."""

import fcntl
import hashlib
import json
import shutil
import uuid
from pathlib import Path

from .engines import digest, render, save_json, transcribe


def snapshot_source(root, source, sha):
    sources = root / "sources"
    sources.mkdir(exist_ok=True)
    pdf = sources / (sha + ".pdf")
    if not pdf.exists():
        temp = sources / uuid.uuid4().hex
        try:
            shutil.copyfile(source, temp)
            if digest(temp) != sha:
                raise ValueError("Source changed during acquisition")
            temp.replace(pdf)
        finally:
            temp.unlink(missing_ok=True)


def prepare(root, source, piece, edition, first, last, settings):
    if not edition.strip():
        raise ValueError("Identify the source edition before processing")
    if not source.is_file() or not 1 <= first <= last or last - first >= 64:
        raise ValueError("Select a mapped source PDF and 1–64 pages")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    sha = digest(source)
    identity = dict(
        piece_id=piece["id"],
        composer=piece["composer"],
        volume_id=piece["volume_id"],
        edition=edition,
        pdf_sha256=sha,
        first=first,
        last=last,
        settings=settings,
        pipeline=1,
    )
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    folder = root / key
    folder.mkdir(exist_ok=True)
    snapshot_source(root, source, sha)
    with (folder / "prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (folder / "job.json").exists():
            save_json(
                folder / "job.json",
                {**identity, "id": key, "status": "queued", "engines": {}},
            )
    return folder


def retry_sort(folder, result):
    if not result.get("error") or result.get("legacy_java_sort"):
        return False
    log = folder / result["attempt"] / "engine.log"
    if not log.is_file():
        return False
    with log.open(errors="replace") as stream:
        return any(
            "Comparison method violates its general contract!" in line
            for line in stream
        )


def engine_attempt(engine, pages, folder, cancelled, *, legacy_java_sort=False):
    attempt = folder / (engine + "-" + uuid.uuid4().hex)
    attempt.mkdir()
    options = {"legacy_java_sort": True} if legacy_java_sort else {}
    try:
        result = transcribe(engine, pages, attempt, cancelled, **options)
    except InterruptedError:
        raise
    except Exception as exc:
        metadata = attempt / "engine.json"
        version = json.loads(metadata.read_text()) if metadata.is_file() else {}
        exports = {
            path.relative_to(attempt).as_posix(): digest(path)
            for path in attempt.rglob("*")
            if path.is_file() and path.suffix.casefold() in (".mxl", ".musicxml")
        }
        result = {
            **version,
            "partial_exports": exports,
            "error": (
                str(exc)
                if isinstance(exc, (ValueError, TimeoutError))
                else type(exc).__name__
            ),
        }
    return {"attempt": attempt.name, **result}


def execute(folder):
    folder = Path(folder).resolve()
    with (folder / "worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        job = json.loads((folder / "job.json").read_text())
        if job["status"] == "needs review":
            return job
        job.pop("error", None)
        cancelled = (folder / "cancel").exists

        def status(value):
            job["status"] = value
            save_json(folder / "job.json", job)

        try:
            if (
                shutil.disk_usage(folder).free
                < (512 + 48 * (job["last"] - job["first"] + 1)) << 20
            ):
                raise ValueError("Insufficient free disk space")
            if "geometry" not in job:
                status("rendering")
                source = folder.parent / "sources" / (job["pdf_sha256"] + ".pdf")
                if digest(source) != job["pdf_sha256"]:
                    raise ValueError("Source snapshot fingerprint changed")
                job["geometry"] = render(
                    source,
                    job["first"],
                    job["last"],
                    folder,
                    job["settings"],
                    cancelled,
                )
            pages = [folder / f"page-{p['page']:04d}.png" for p in job["geometry"]]
            for engine in ("audiveris", "homr"):
                previous = job["engines"].get(engine, {})
                if previous.get("raw_sha256"):
                    continue
                status(engine)
                compatibility = engine == "audiveris" and retry_sort(folder, previous)
                result = engine_attempt(
                    engine, pages, folder, cancelled, legacy_java_sort=compatibility
                )
                job["engines"][engine] = result
                save_json(folder / "job.json", job)
                if (
                    engine == "audiveris"
                    and not compatibility
                    and retry_sort(folder, result)
                ):
                    job["engines"][engine] = engine_attempt(
                        engine, pages, folder, cancelled, legacy_java_sort=True
                    )
                    save_json(folder / "job.json", job)
            if all(job["engines"][k].get("xml_sha256") for k in ("audiveris", "homr")):
                from .comparison import compare

                files = [
                    folder / job["engines"][k]["attempt"] / "normalized.xml"
                    for k in ("audiveris", "homr")
                ]
                issues = compare(*files)
                save_json(folder / "issues.json", issues)
                if not (folder / "candidate.musicxml").exists():
                    shutil.copyfile(files[0], folder / "candidate.musicxml")
                job["issue_count"] = len(issues)
                status("needs review")
            else:
                status("failed")
        except (KeyboardInterrupt, InterruptedError):
            status("cancelled")
            if not cancelled():
                raise
        except Exception as exc:
            job["error"] = (
                str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            )
            status("failed")
        return job


if __name__ == "__main__":
    import sys

    execute(Path(sys.argv[1]))
