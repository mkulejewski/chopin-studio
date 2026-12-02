"""Open installed MusicXML copies in versioned visual review."""

import fcntl
import hashlib
import json
from xml.etree import ElementTree as ET

from defusedxml.ElementTree import fromstring
from fastapi import HTTPException

from ..symbolic import MAX_XML
from .engines import digest, save_json
from .jobs import snapshot_source


def installed(store, *, reference_id=None, piece_id=None):
    sql = """SELECT s.id,s.piece_id,s.filename,s.source,s.licence,s.edition,s.quality,
             p.start_page AS first,p.end_page AS last,p.volume_id,
             v.edition AS scan_edition,v.filename AS scan_file,v.pages AS scan_pages
             FROM symbolic_scores s JOIN pieces p ON p.id=s.piece_id
             LEFT JOIN volumes v ON v.id=p.volume_id
             WHERE lower(s.filename) LIKE '%.musicxml'"""
    if reference_id is not None:
        return store.query(sql + " AND s.id=?", (reference_id,))
    values = ()
    if piece_id is not None:
        sql += " AND s.piece_id=?"
        values = (piece_id,)
    return store.query(sql + " ORDER BY s.created DESC,s.id", values)


def unavailable(store, copy):
    if not (store.root / "references" / copy["filename"]).is_file():
        return "The installed MusicXML file is missing."
    if (
        not copy["scan_file"]
        or not copy["scan_edition"]
        or not 1
        <= (copy["first"] or 0)
        <= (copy["last"] or 0)
        <= (copy["scan_pages"] or 0)
        or not (store.root / "scores" / copy["scan_file"]).is_file()
    ):
        return "Link an imported Library PDF and page range to this piece first."
    return None


def summary(job):
    return {key: job[key] for key in ("id", "edition", "first", "last", "copy_edition")}


def saved_reviews(root):
    for path in root.glob("*/job.json"):
        yield json.loads(path.read_text())


def current_reviews(store, root):
    completed = {
        row["job_id"]
        for row in store.query(
            """SELECT r.job_id FROM studio_reviews r WHERE EXISTS
            (SELECT 1 FROM studio_approvals a WHERE a.revision=r.head)"""
        )
    }
    return [
        {**summary(job), "piece_id": job["piece_id"]}
        for job in saved_reviews(root)
        if job["id"] not in completed
    ]


def inventory(store, root, *, piece_id=None):
    saved = {}
    for job in saved_reviews(root):
        if piece_id is None or job["piece_id"] == piece_id:
            saved.setdefault(job["reference_id"], []).append(summary(job))
    return [
        {
            **{
                key: copy[key]
                for key in (
                    "id",
                    "piece_id",
                    "edition",
                    "source",
                    "quality",
                    "scan_edition",
                    "first",
                    "last",
                )
            },
            "unavailable": unavailable(store, copy),
            "reviews": sorted(saved.get(copy["id"], []), key=lambda job: job["id"]),
        }
        for copy in installed(store, piece_id=piece_id)
    ]


def partwise(root):
    if root.tag != "score-timewise":
        return root
    score = ET.Element("score-partwise", root.attrib)
    score.extend(child for child in root if child.tag != "measure")
    parts = {
        part.attrib["id"]: ET.SubElement(score, "part", id=part.attrib["id"])
        for part in root.findall("part-list/score-part")
    }
    for bar in root.findall("measure"):
        for part in bar.findall("part"):
            ET.SubElement(parts[part.attrib["id"]], "measure", bar.attrib).extend(part)
    return score


def open_review(store, root, reference_id):
    rows = installed(store, reference_id=reference_id)
    if not rows:
        raise HTTPException(404, "Installed MusicXML copy not found")
    copy = rows[0]
    blocked = unavailable(store, copy)
    if blocked:
        raise ValueError(blocked)
    path = store.root / "references" / copy["filename"]
    with path.open("rb") as stream:
        original = stream.read(MAX_XML + 1)
    if len(original) > MAX_XML:
        raise ValueError("MusicXML exceeds the review size limit")
    score = partwise(fromstring(original))
    if score.tag != "score-partwise" or not score.findall("part/measure/note/pitch"):
        raise ValueError("A pitched MusicXML score is required")
    source = store.root / "scores" / copy["scan_file"]
    identity = dict(
        reference_id=reference_id,
        reference_sha256=hashlib.sha256(original).hexdigest(),
        piece_id=copy["piece_id"],
        volume_id=copy["volume_id"],
        edition=copy["scan_edition"],
        pdf_sha256=digest(source),
        first=copy["first"],
        last=copy["last"],
        copy_edition=copy["edition"],
    )
    ident = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = root / ident
    folder.mkdir(exist_ok=True)
    with (folder / "prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (folder / "job.json").exists():
            snapshot_source(root, source, identity["pdf_sha256"])
            (folder / "candidate.musicxml").write_bytes(
                ET.tostring(score, encoding="utf-8", xml_declaration=True)
            )
            save_json(folder / "issues.json", [])
            save_json(
                folder / "job.json",
                {
                    **identity,
                    "id": ident,
                    "status": "needs review",
                    "engines": {},
                    "copy_source": copy["source"],
                    "copy_licence": copy["licence"],
                },
            )
    return summary({**identity, "id": ident})
