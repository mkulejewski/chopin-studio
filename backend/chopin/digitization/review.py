"""Optimistically versioned visual review. All edits target the candidate XML."""

import hashlib
import json
import uuid
from collections import Counter
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

from defusedxml.ElementTree import fromstring
from fastapi import HTTPException
from lxml import etree

from ..symbolic import import_reference, MAX_XML
from .engines import digest

DIMENSIONS = [
    "pitches and spelling",
    "staves, voices and chords",
    "rhythm, rests and ties",
    "grace notes and ornaments",
    "boundaries, signatures and repeats",
]
LEARNING_DIMENSIONS = [
    "pitches, spelling and attack order",
    "staves and chords",
    "written grace notes and ornaments",
]


def now():
    return datetime.now(UTC).isoformat()


@lru_cache(maxsize=1)
def schema():
    directory = Path(__file__).with_name("schema")

    class Local(etree.Resolver):
        def resolve(self, url, public_id, context):
            name = url.split("/")[-1]
            if name not in {"musicxml.xsd", "xml.xsd", "xlink.xsd"}:
                raise ValueError("Unknown schema resource")
            return self.resolve_filename(str(directory / name), context)

    parser = etree.XMLParser(no_network=True, resolve_entities=False)
    parser.resolvers.add(Local())
    return etree.XMLSchema(etree.parse(str(directory / "musicxml.xsd"), parser))


def xml_errors(root):
    try:
        schema().assertValid(etree.fromstring(ET.tostring(root)))
    except etree.DocumentInvalid as exc:
        for error in exc.error_log:
            yield f"MusicXML validation failed: {error.message}"
    for bar in root.findall("part/measure"):
        cursor = 0
        last = None
        for node in bar:
            duration = float(node.findtext("duration", "0"))
            if node.tag == "note":
                if node.find("chord") is not None:
                    if (
                        last is None
                        or last.tag != "note"
                        or last.find("rest") is not None
                    ):
                        yield "A chord needs a preceding pitched note"
                else:
                    cursor += duration
            elif node.tag == "forward":
                cursor += duration
            elif node.tag == "backup":
                cursor -= duration
                if cursor < -0.000001:
                    yield "Backup crosses a measure boundary"
            last = node


def validate(xml, previous=None):
    if len(xml) > MAX_XML:
        raise ValueError("MusicXML exceeds the review size limit")
    root = fromstring(xml)
    if root.tag != "score-partwise" or not root.findall(".//note/pitch"):
        raise ValueError("A pitched, partwise score is required")
    errors = Counter(xml_errors(root))
    if errors and previous is not None:
        # Permit incremental repairs of installed files that predate Studio validation.
        errors -= Counter(xml_errors(fromstring(previous)))
    if errors:
        raise ValueError(next(iter(errors)))


def revision(store, job, parent, root, reason):
    for note in root.findall("part/measure/note"):
        if not note.get("id"):
            note.set("id", "n" + uuid.uuid4().hex)
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    ident = uuid.uuid4().hex
    store.execute(
        "INSERT INTO studio_revisions VALUES(?,?,?,?,?,?,?)",
        (ident, job, parent, now(), reason, hashlib.sha256(xml).hexdigest(), xml),
    )
    return ident


def initialize(store, folder):
    job = json.loads((folder / "job.json").read_text())
    if job["status"] != "needs review":
        raise ValueError("Finish the two transcriptions before reviewing")
    with store.transaction():
        if not store.query(
            "SELECT 1 FROM studio_reviews WHERE job_id=?", (folder.name,)
        ):
            store.execute(
                "INSERT INTO studio_reviews VALUES(?,?,?,1,?)",
                (
                    folder.name,
                    job["piece_id"],
                    "",
                    json.dumps({"coverage": {}, "decisions": {}, "redo": []}),
                ),
            )
            reason = "Audiveris candidate"
            if job.get("learning_study"):
                reason = "Reviewed Learning pitch and attack study"
            elif "reference_id" in job:
                reason = "Installed MusicXML copy"
            head = revision(
                store,
                folder.name,
                None,
                fromstring((folder / "candidate.musicxml").read_bytes()),
                reason,
            )
            store.execute(
                "UPDATE studio_reviews SET head=? WHERE job_id=?", (head, folder.name)
            )
    return job


def read(store, folder):
    job = initialize(store, folder)
    with store.lock:
        head = store.query(
            "SELECT * FROM studio_reviews WHERE job_id=?", (folder.name,)
        )[0]
        rev = store.query(
            "SELECT xml,sha256 FROM studio_revisions WHERE id=?", (head["head"],)
        )[0]
        history = store.query(
            "SELECT id,parent,created,reason,sha256 FROM studio_revisions WHERE job_id=? ORDER BY rowid",
            (folder.name,),
        )
    state = json.loads(head.pop("state"))
    return {
        **head,
        **state,
        "xml": rev["xml"].decode(),
        "sha256": rev["sha256"],
        "dimensions": LEARNING_DIMENSIONS if job.get("learning_study") else DIMENSIONS,
        "history": history,
    }


def navigation_evidence(root, coverage):
    """Keep automatic turns tied to uniquely numbered, reviewed measures."""
    numbers = {}
    ordinal = 0
    for part in root.findall("part"):
        previous = -1
        last_page = 0
        for i, measure in enumerate(part.findall("measure"), 1):
            ordinal += 1
            pages = {item["page"] for item in coverage[str(ordinal)].values()}
            if len(pages) != 1:
                return []
            page = pages.pop()
            try:
                number = int(measure.get("number", i))
            except ValueError:
                return []
            if (
                number <= previous
                or page < last_page
                or numbers.get(number, page) != page
            ):
                return []
            numbers[number] = page
            previous, last_page = number, page
    starts = {}
    for measure, page in sorted(numbers.items()):
        starts.setdefault(page, measure)
    return [dict(measure=measure, pdf_page=page) for page, measure in starts.items()]


def change(store, folder, action):
    job = initialize(store, folder)
    issues = json.loads((folder / "issues.json").read_text())
    with store.transaction():
        review = read(store, folder)
        if action.version != review["version"]:
            raise HTTPException(409, "Review changed. Reopen the latest revision.")
        head = review["head"]
        state = {key: review[key] for key in ("coverage", "decisions", "redo")}
        checkpoints = review.get("checkpoints", {})
        state["checkpoints"] = checkpoints
        root = fromstring(review["xml"])
        bars = root.findall("part/measure")
        if action.kind in ("edit", "coverage") and not 1 <= action.measure <= len(bars):
            raise ValueError("Unknown measure")
        if action.kind == "edit":
            replacement = fromstring(action.fragment)
            replacements = [replacement]
            consumed = 1
            if replacement.tag == "measures":
                replacements = list(replacement)
                consumed = int(replacement.get("replace", "1"))
            if (
                not 1 <= consumed <= 16
                or not 1 <= len(replacements) <= 16
                or any(element.tag != "measure" for element in replacements)
            ):
                raise ValueError(
                    "Replace 1–16 adjacent measures with MusicXML measures"
                )
            measure = bars[action.measure - 1]
            parent = next(
                part for part in root.findall("part") if measure in list(part)
            )
            idx = list(parent).index(measure)
            if idx + consumed > len(parent):
                raise ValueError("Measure replacement cannot cross the end of a part")
            for element in list(parent)[idx : idx + consumed]:
                parent.remove(element)
            for offset, element in enumerate(replacements):
                parent.insert(idx + offset, element)
            validate(
                ET.tostring(root),
                previous=review["xml"] if "reference_id" in job else None,
            )
            head = revision(store, folder.name, head, root, action.reason)
            checkpoints[review["head"]] = {
                k: state[k] for k in ("coverage", "decisions")
            }
            structural = consumed != 1 or len(replacements) != 1
            attributes_changed = structural or [
                ET.tostring(x) for x in measure.findall("attributes")
            ] != [ET.tostring(x) for x in replacements[0].findall("attributes")]
            affected = (
                set(range(action.measure, len(bars) + 1))
                if attributes_changed
                else {action.measure}
            )
            state["coverage"] = {
                k: v for k, v in state["coverage"].items() if int(k) not in affected
            }
            # Issue coordinates use part plus ordinal, while the editor flattens the parts.
            offsets = []
            count = 0
            for part in root.findall("part"):
                offsets.append(count)
                count += len(part.findall("measure"))
            state["decisions"] = {
                str(i["id"]): state["decisions"][str(i["id"])]
                for i in issues
                if str(i["id"]) in state["decisions"]
                and i["part"] <= len(offsets)
                and offsets[i["part"] - 1] + i["measure"] not in affected
                and i["severity"] != "uncertain"
            }
            if structural:
                # The queue is relative to the engine exports, whose ordinals
                # remain historical after a split or merge.
                state["decisions"] = {}
            state["redo"] = []
        elif action.kind in ("undo", "redo"):
            if action.kind == "undo":
                prev = next(r["parent"] for r in review["history"] if r["id"] == head)
                if not prev:
                    raise ValueError("At the original candidate")
                state["redo"].append(head)
                head = prev
            elif state["redo"]:
                head = state["redo"].pop()
            else:
                raise ValueError("No correction to redo")
            checkpoints[review["head"]] = {
                k: state[k] for k in ("coverage", "decisions")
            }
            state.update(checkpoints.get(head, {"coverage": {}, "decisions": {}}))
        elif action.kind == "coverage":
            if (
                not job["first"] <= action.page <= job["last"]
                or action.dimension not in review["dimensions"]
            ):
                raise ValueError("Select a source page and review dimension")
            state["coverage"].setdefault(str(action.measure), {})[action.dimension] = (
                dict(page=action.page, at=now())
            )
        elif action.kind == "resolve":
            if (
                not any(i["id"] == action.issue for i in issues)
                or not action.reason.strip()
            ):
                raise ValueError("Choose a discrepancy and record the printed reading")
            state["decisions"][str(action.issue)] = {
                "reason": action.reason,
                "at": now(),
            }
        elif action.kind == "approve":
            if job.get("learning_study"):
                raise ValueError(
                    "Approve a measured MusicXML score for Practice. This is a Learning pitch and attack study."
                )
            if (
                not action.reason.strip()
                or len(state["decisions"]) != len(issues)
                or any(
                    set(state["coverage"].get(str(i), {})) != set(DIMENSIONS)
                    for i in range(1, len(bars) + 1)
                )
            ):
                raise ValueError(
                    "Review every measure and discrepancy and identify the reviewer"
                )
            mapped = {d["page"] for m in state["coverage"].values() for d in m.values()}
            if mapped != set(range(job["first"], job["last"] + 1)):
                raise ValueError("Account for every selected PDF page")
            piece = store.query(
                """SELECT p.volume_id,p.start_page,p.end_page,v.filename,v.edition
                FROM pieces p JOIN volumes v ON v.id=p.volume_id WHERE p.id=?""",
                (job["piece_id"],),
            )
            if not piece or (
                piece[0]["volume_id"],
                piece[0]["start_page"],
                piece[0]["end_page"],
                piece[0]["edition"],
            ) != (job["volume_id"], job["first"], job["last"], job["edition"]):
                raise ValueError("Piece edition or page range changed")
            source = store.root / "scores" / piece[0]["filename"]
            if not source.is_file() or digest(source) != job["pdf_sha256"]:
                raise ValueError("Selected source fingerprint changed")
            xml = review["xml"].encode()
            validate(xml)
            existing = store.query(
                "SELECT reference_id FROM studio_approvals WHERE revision=? AND active=1",
                (head,),
            )
            if not existing:
                provenance = "Digital Score Studio · " + job["pdf_sha256"]
                if "reference_id" in job:
                    provenance += (
                        f" · Derived from {job['copy_source']} ({job['copy_edition']})"
                        f" · Reference {job['reference_id']}"
                        f" · MusicXML SHA-256 {job['reference_sha256']}"
                    )
                ref = import_reference(
                    store,
                    job["piece_id"],
                    xml,
                    ".musicxml",
                    provenance,
                    job.get("copy_licence", "User-supplied source edition"),
                    job["edition"],
                )
                store.execute(
                    "UPDATE symbolic_scores SET quality='verified' WHERE id=?", (ref,)
                )
                store.execute(
                    """UPDATE studio_approvals SET active=0 WHERE volume_id=? AND reference_id IN
                    (SELECT id FROM symbolic_scores WHERE piece_id=? AND edition=?)""",
                    (job["volume_id"], job["piece_id"], job["edition"]),
                )
                store.execute(
                    "INSERT INTO studio_approvals VALUES(?,?,?,?,?,?,?,?,?,?,?,1)",
                    (
                        ref,
                        folder.name,
                        head,
                        job["volume_id"],
                        job["pdf_sha256"],
                        piece[0]["filename"],
                        job["first"],
                        job["last"],
                        now(),
                        action.reason,
                        json.dumps(
                            {
                                **state,
                                "reviewed_page_map": navigation_evidence(
                                    root, state["coverage"]
                                ),
                                "legacy_page_map": store.query(
                                    "SELECT measure,pdf_page FROM page_maps WHERE piece_id=? ORDER BY measure",
                                    (job["piece_id"],),
                                ),
                            }
                        ),
                    ),
                )
        store.execute(
            "UPDATE studio_reviews SET head=?,version=version+1,state=? WHERE job_id=?",
            (head, json.dumps(state), folder.name),
        )
    return read(store, folder)
