"""Open installed MusicXML copies in versioned visual review."""

import fcntl
import hashlib
import json
from xml.etree import ElementTree as ET

from defusedxml.ElementTree import fromstring
from fastapi import HTTPException

from ..learning_definition import BUNDLES, lesson
from ..learning_score import attack_score_xml
from ..learning_source import reviewed_reference
from ..score_preference import RANKED_MUSICXML
from ..symbolic import MAX_XML
from .engines import digest, save_json
from .jobs import snapshot_source


LEARNING_PREFIX = "learning:"


def installed(store, *, reference_id=None, piece_id=None):
    sql = """SELECT s.id,s.piece_id,s.filename,s.source,s.licence,s.edition,s.quality,
             p.start_page AS first,p.end_page AS last,p.volume_id,
             v.edition AS scan_edition,v.filename AS scan_file,v.pages AS scan_pages
             FROM symbolic_scores s JOIN pieces p ON p.id=s.piece_id
             LEFT JOIN volumes v ON v.id=p.volume_id"""
    if reference_id is not None:
        return store.query(
            sql + " WHERE s.id=? AND lower(s.filename) LIKE '%.musicxml'",
            (reference_id,),
        )
    sql += f" JOIN ({RANKED_MUSICXML}) rank ON rank.id=s.id"
    values = ()
    if piece_id is not None:
        sql += " WHERE s.piece_id=?"
        values = (piece_id,)
    return store.query(sql + " ORDER BY rank.priority,s.piece_id", values)


def learning_copy(bundle, volume):
    source = bundle["source"]
    first, last = source["pdf_pages"]
    edition = source.get("edition", "Paderewski")
    return dict(
        id=LEARNING_PREFIX + bundle["piece_id"],
        piece_id=bundle["piece_id"],
        quality="learning",
        edition=edition,
        source="Reviewed Learning pitch and attack study · " + bundle["revision"],
        licence=source["licence"],
        first=first,
        last=last,
        volume_id=source.get("volume_id", "etudes"),
        scan_edition=volume.get("edition") or edition,
        scan_file=volume.get("filename"),
        scan_pages=volume.get("pages"),
        expected_pdf_sha256=source["pdf_sha256"],
    )


def learning_copies(store, piece_id):
    volumes = {row["id"]: row for row in store.query("SELECT * FROM volumes")}
    for pid in BUNDLES if piece_id is None else (piece_id,):
        if pid in BUNDLES and reviewed_reference(lesson(pid)):
            bundle = lesson(pid)
            yield learning_copy(
                bundle, volumes.get(bundle["source"].get("volume_id", "etudes"), {})
            )


def preferred(store, *, piece_id=None):
    chosen = {}
    missing = {}
    for copy in installed(store, piece_id=piece_id):
        pid = copy["piece_id"]
        if (store.root / "references" / copy["filename"]).is_file():
            chosen.setdefault(pid, copy)
        else:
            missing.setdefault(pid, copy)
    for copy in learning_copies(store, piece_id):
        pid = copy["piece_id"]
        if chosen.get(pid, {}).get("quality") != "verified":
            chosen[pid] = copy
    return missing | chosen


def unavailable(store, copy):
    if (
        "filename" in copy
        and not (store.root / "references" / copy["filename"]).is_file()
    ):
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
        if "expected_pdf_sha256" in copy:
            return "Import the reviewed Paderewski PDF for this Learning study."
        return "Link an imported Library PDF and page range to this piece first."
    return None


def summary(job):
    result = {
        key: job[key] for key in ("id", "edition", "first", "last", "copy_edition")
    }
    if job.get("learning_study"):
        result["learning_study"] = True
    return result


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
            saved.setdefault(job["piece_id"], []).append(summary(job))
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
            "reviews": sorted(
                saved.get(copy["piece_id"], []), key=lambda job: job["id"]
            ),
        }
        for copy in preferred(store, piece_id=piece_id).values()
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


def learning_review_xml(bundle):
    score = fromstring(attack_score_xml(bundle))
    previous_page = bundle["source"]["pdf_pages"][0]
    for measure, bar in zip(
        score.findall("part/measure"), bundle["measures"], strict=True
    ):
        page = bar["pdf_page"]
        if page != previous_page:
            measure.insert(0, ET.Element("print", {"new-page": "yes"}))
        previous_page = page
    return ET.tostring(score, encoding="utf-8", xml_declaration=True)


def open_review(store, root, reference_id):
    is_learning = reference_id.startswith(LEARNING_PREFIX)
    piece_id = reference_id.removeprefix(LEARNING_PREFIX)
    rows = (
        list(learning_copies(store, piece_id))
        if is_learning
        else installed(store, reference_id=reference_id)
    )
    if not rows:
        raise HTTPException(404, "Installed MusicXML copy not found")
    copy = rows[0]
    blocked = unavailable(store, copy)
    if blocked:
        raise ValueError(blocked)
    source = store.root / "scores" / copy["scan_file"]
    pdf_sha = digest(source)
    if is_learning:
        if pdf_sha != copy["expected_pdf_sha256"]:
            raise ValueError(
                "This PDF differs from the scan reviewed for the Learning study."
            )
        original = learning_review_xml(lesson(piece_id))
    else:
        path = store.root / "references" / copy["filename"]
        with path.open("rb") as stream:
            original = stream.read(MAX_XML + 1)
    if len(original) > MAX_XML:
        raise ValueError("MusicXML exceeds the review size limit")
    score = partwise(fromstring(original))
    if score.tag != "score-partwise" or not score.findall("part/measure/note/pitch"):
        raise ValueError("A pitched MusicXML score is required")
    identity = dict(
        reference_id=reference_id,
        reference_sha256=hashlib.sha256(original).hexdigest(),
        piece_id=copy["piece_id"],
        volume_id=copy["volume_id"],
        edition=copy["scan_edition"],
        pdf_sha256=pdf_sha,
        first=copy["first"],
        last=copy["last"],
        copy_edition=copy["edition"],
    )
    if is_learning:
        identity["learning_study"] = True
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
