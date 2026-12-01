"""Develop a Linux lesson from an explicitly approved, edition-bound revision."""

import json
from collections import defaultdict
from fractions import Fraction
from xml.etree import ElementTree as ET

from .comparison import measures
from .review import now


def draft(store, folder):
    job = json.loads((folder / "job.json").read_text())
    rows = store.query(
        """SELECT a.*,r.sha256,r.xml,p.title FROM studio_approvals a
        JOIN studio_reviews s ON s.job_id=a.job_id AND s.head=a.revision
        JOIN studio_revisions r ON r.id=a.revision JOIN pieces p ON p.id=s.piece_id
        WHERE a.job_id=? AND a.active=1""",
        (folder.name,),
    )
    if not rows:
        raise ValueError("Approve this revision for Practice first")
    row = rows[0]
    path = store.root / "references" / (row["reference_id"] + ".musicxml")
    root = ET.fromstring(row["xml"])
    if any(
        root.find(".//" + tag) is not None
        for tag in (
            "octave-shift",
            "transpose",
            "unpitched",
            "repeat",
            "ending",
            "ornaments",
            "grace",
        )
    ):
        raise ValueError(
            "This lesson requires a reviewed special evaluation plan for its notation"
        )
    if not path.is_file():
        raise ValueError("Approved reference file missing")
    from ..symbolic import unpack_xml

    if path.read_bytes() != unpack_xml(row["xml"], ".musicxml"):
        raise ValueError("Approved reference file changed")
    parts = measures(path)
    if len(parts) != 1:
        raise ValueError("A reviewed staff mapping is required for multi-part sources")
    coverage = json.loads(row["evidence"])["coverage"]
    rows = []
    for i, bar in enumerate(parts[0], 1):
        num = int(bar["number"])
        if num < 0 or (rows and num != rows[-1]["number"] + 1):
            raise ValueError("Review the numbering before creating the lesson")
        hands = [defaultdict(list), defaultdict(list)]
        for e in bar["events"]:
            if not e["pitch"] or "stop" in e["ties"]:
                continue
            staff = int(e["staff"])
            if staff not in (1, 2) or Fraction(e["pitch"]).denominator != 1:
                raise ValueError("Review staff assignment and sounding pitch")
            hands[staff - 1][Fraction(e["onset"])].append(e)
        staves, spellings = [], []
        for hand in hands:
            groups, sp = [], []
            for beat, events in sorted(hand.items()):
                pitches = [int(e["pitch"]) for e in events]
                if len(pitches) != len(set(pitches)):
                    raise ValueError("Resolve repeated unison ownership for Learning")
                groups.append([str(beat), pitches])
                sp.append(
                    [
                        dict(
                            step=e["spelling"][0],
                            alter=int(e["spelling"][1]),
                            octave=int(e["spelling"][2]),
                        )
                        for e in events
                    ]
                )
            staves.append(groups)
            spellings.append(sp)
        rows.append(
            dict(
                number=num,
                pdf_page=coverage[str(i)]["boundaries, signatures and repeats"]["page"],
                staves=staves,
                spellings=spellings,
            )
        )
    first, last = rows[0]["number"], rows[-1]["number"]
    return dict(
        piece_id=job["piece_id"],
        title=row["title"],
        revision=row["revision"],
        measures=rows,
        sections=[dict(title="Whole work", start=first, end=last)],
        chunks=[
            dict(
                start=a,
                end=min(last, a + 3),
                section=0,
                label=str(a),
                focus="Study each hand, then recall together.",
            )
            for a in range(first, last + 1, 4)
        ],
        source=dict(
            volume_id=job["volume_id"],
            pdf_sha256=job["pdf_sha256"],
            pdf_pages=[job["first"], job["last"]],
            edition=job["edition"],
            reference_sha256=row["sha256"],
            reference_id=row["reference_id"],
            licence="User-supplied score",
        ),
        scope="Visually reviewed Library reference and explicitly accepted teaching plan",
        reference_status="human-reviewed",
        analysis_status="provisional",
        corrections=[],
        ornaments=[],
    )


def register(store, selection, folder, plan):
    with selection.lock, store.transaction():
        bundle = draft(store, folder)
        piece = bundle["piece_id"]
        from .migration import current, preview, migrate

        old = current(store, piece)
        controller = selection.controllers.get(piece)
        if controller and (controller.active or controller.pending):
            raise ValueError("Finish or pause the active lesson before migration")
        if old and old["revision"] == bundle["revision"]:
            raise ValueError("This lesson already uses this approved revision")
        if plan.revision != bundle["revision"] or not plan.reviewer.strip():
            raise ValueError("Identify the reviewer and current approved revision")
        chunks = [c.model_dump() for c in plan.chunks]
        first, last = bundle["measures"][0]["number"], bundle["measures"][-1]["number"]
        if not old and plan.sections:
            bundle["sections"] = [section.model_dump() for section in plan.sections]
        sections = (old or bundle)["sections"]
        pos = first
        for section in sections:
            if section["start"] != pos or section["end"] < pos:
                raise ValueError("Sections must cover the work in printed order")
            pos = section["end"] + 1
        if pos != last + 1:
            raise ValueError("Sections must cover every measure")
        if plan.section_order and not old:
            if sorted(plan.section_order) != list(range(len(sections))):
                raise ValueError("Order must list every section index once")
            bundle.update(
                section_order=plan.section_order,
                connection_strategy="independent-sections",
            )
        pos = first
        for c in chunks:
            if c["start"] != pos or c["end"] < pos:
                raise ValueError("Chunks must cover the work in printed order")
            if not old:
                if c["section"] >= len(sections):
                    raise ValueError("Choose an existing section for each chunk")
                section = sections[c["section"]]
                if c["start"] < section["start"] or c["end"] > section["end"]:
                    raise ValueError("Chunks must stay within their teaching section")
            c["label"] = f"{pos}–{c['end']}"
            pos = c["end"] + 1
        if pos != last + 1:
            raise ValueError("Chunks must cover every measure")
        bundle.update(
            chunks=chunks,
            reviewer=plan.reviewer,
            analysis_status="human-reviewed",
            review_date=now(),
        )
        if old:
            migrate(store, old, bundle, plan, preview(store, old, bundle))
        store.set_setting("studio_lesson_" + piece, bundle)
        store.set_setting(
            "studio_lesson_ids",
            list(dict.fromkeys([*store.setting("studio_lesson_ids", []), piece])),
        )
        selection.pieces[piece] = None
        if controller:
            controller.studio_bundle = bundle
            controller.review_target = None
    return {"piece_id": piece}
