"""On-demand projections for the desktop Progress workspace."""

import json
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median

from .analysis_selection import AnalysisReader, reference_identity
from .assessment import piece_assessment
from .practice_time import (
    PracticeTime,
    calendar,
    clip,
    manual_entries,
    seconds,
    timestamp,
)
from .progress import piece_progress
from .progress_problems import problem_history
from .progress_recall import retention_history

FINAL_STATES = {
    "provisionally_resolved",
    "resolved_by_user",
    "reference_issue",
    "edition_difference",
    "intentional",
    "dismissed",
    "obsolete_reference",
}


def catalogue(store):
    return store.query("""SELECT id,composer,title,opus,genre,intent,liking,mastery,forgotten,notes,
                          volume_id,start_page,end_page FROM pieces ORDER BY composer,title,opus,id""")


def repertoire(store, accounting=None):
    accounting = accounting or PracticeTime(store)
    pieces = catalogue(store)
    for piece in pieces:
        piece.update(accounting.summary(piece["id"]))
    return pieces


def report_calendar(store, start, end, zone, piece=None, *, accounting=None):
    accounting = accounting or PracticeTime(store)
    manual = manual_entries(store, piece)
    today = datetime.now(zone).date()
    if start is None:
        earliest = [
            (timestamp(s["started"]) + timedelta(seconds=spans[0][0]))
            .astimezone(zone)
            .date()
            for s, spans, _, _ in accounting.intervals(piece)
        ] + [timestamp(row["started"]).astimezone(zone).date() for row in manual]
        start = min(earliest, default=today)
    return list(calendar(accounting, start, end or today, zone, piece))


def temporal_summary(store, start, end, zone):
    accounting = PracticeTime(store)
    days = report_calendar(store, start, end, zone, accounting=accounting)
    if not days:
        return {
            "days": [],
            "weeks": [],
            "practice_days": 0,
            "pieces": [],
            "delayed_passes": 0,
            "acquired_chunks": 0,
            "open_objectives": 0,
        }
    first, last = days[0]["day"], days[-1]["day"]
    weeks = defaultdict(
        lambda: {"recorded_seconds": 0, "focused_seconds": 0, "manual_seconds": 0}
    )
    for row in days:
        date = datetime.fromisoformat(row["day"]).date()
        week = (date - timedelta(days=date.weekday())).isoformat()
        for field in weeks[week]:
            weeks[week][field] += row[field] or 0
    day_count = sum(
        bool(row["recorded_seconds"] or row["manual_seconds"]) for row in days
    )
    practice_pieces = []
    learned = set()
    delayed = 0
    for piece in catalogue(store):
        activity = [
            r
            for r in calendar(
                accounting,
                datetime.fromisoformat(first).date(),
                datetime.fromisoformat(last).date(),
                zone,
                piece["id"],
                include_empty=False,
            )
            if r["recorded_seconds"] or r["manual_seconds"]
        ]
        if activity:
            practice_pieces.append(
                {
                    "id": piece["id"],
                    "title": piece["title"],
                    "opus": piece["opus"],
                    "composer": piece["composer"],
                    "focused_seconds": sum(
                        row["focused_seconds"] or 0 for row in activity
                    )
                    if any(row["measured_seconds"] for row in activity)
                    else None,
                    "recorded_seconds": sum(
                        row["recorded_seconds"] for row in activity
                    ),
                    "manual_seconds": sum(row["manual_seconds"] for row in activity),
                    "intent": piece["intent"],
                }
            )
        histories = retention_history(store, piece["id"], zone=zone, accounting=accounting)
        for history in histories:
            delayed += sum(
                event["delayed"] and event["passed"] and first <= event["day"] <= last
                for event in history["events"]
            )
        profiles = store.query(
            "SELECT revision,state FROM learning_profiles WHERE piece_id=?",
            (piece["id"],),
        )
        if profiles:
            profile = json.loads(profiles[0]["state"])
            for state in [profile, *profile.get("hand_progress", {}).values()]:
                for stage, record in state.get("automatic_completed", {}).items():
                    if (
                        ":hidden:" in stage
                        and first
                        <= timestamp(record["at"]).astimezone(zone).date().isoformat()
                        <= last
                    ):
                        learned.add((piece["id"], stage))
    return {
        "days": days,
        "weeks": [{"day": k, **v} for k, v in weeks.items()],
        "practice_days": day_count,
        "pieces": practice_pieces,
        "delayed_passes": delayed,
        "acquired_chunks": len(learned),
        "open_objectives": store.query(
            "SELECT count(*) AS total FROM practice_objectives WHERE completed=0"
        )[0]["total"],
    }


def measure_index(store, piece_id):
    refs = []
    for row in store.query(
        """SELECT id,quality,edition,notes FROM practice_scores
                           WHERE piece_id=? AND quality IN ('verified','provisional')
                           ORDER BY quality='verified' DESC,created DESC""",
        (piece_id,),
    ):
        measures = sorted(
            {
                note["measure"]
                for note in json.loads(row["notes"])
                if note.get("measure") is not None
            }
        )
        if measures:
            refs.append(
                {
                    "id": row["id"],
                    "quality": row["quality"],
                    "edition": row["edition"],
                    "revision": reference_identity(row).revision,
                    "measures": measures,
                }
            )
    return refs


def learning_status(store, piece_id):
    from .learning import desktop_lesson
    from .learning_definition import BUNDLES, HANDS, stages
    from .learning_profiles import load_profile
    from .learning_transfer import chunk_flags

    if piece_id not in BUNDLES:
        return None
    bundle = store.setting("studio_lesson_" + piece_id) or desktop_lesson(piece_id)
    profile = load_profile(store, bundle)
    sequence = stages(profile["chunks"], bundle)
    by_hand = {**profile["hand_progress"], profile["hand"]: profile}
    active = (
        sequence[profile["stage_index"]]
        if profile["stage_index"] < len(sequence)
        else None
    )
    return {
        "revision": bundle["revision"],
        "hand": profile["hand"],
        "stage": (
            {key: active[key] for key in ("kind", "start", "end")} if active else None
        ),
        "hands": [
            {
                "hand": hand,
                "completed": len(set(by_hand.get(hand, {}).get("completed", ()))),
                "stages": len(sequence),
                "manual_chunks": [
                    {"start": chunk["start"], "end": chunk["end"]}
                    for chunk, flag in zip(
                        profile["chunks"],
                        chunk_flags(store, bundle, {**profile, "hand": hand}),
                    )
                    if flag["learnt"]
                ],
            }
            for hand in HANDS
        ],
    }


def development(store, piece_id, zone):
    account = PracticeTime(store)
    selected = list(AnalysisReader(store).current_rows(piece_id))
    current = [
        (row, result)
        for row, result in selected
        if row["session_id"] in account.sessions
        and not account.evidence(row["session_id"])["simulated"]
    ]
    existing = piece_progress(store, piece_id, current=current)
    existing.pop("recurring_mistakes")
    rows = []
    histories = defaultdict(list)
    for row, _ in current:
        histories[row["session_id"]].append(row)
    cumulative = {}
    focused = 0
    for session, spans, evidence, _ in sorted(
        account.intervals(piece_id), key=lambda x: timestamp(x[0]["started"])
    ):
        for row in histories[session["id"]]:
            if evidence["focused"] is not None:
                elapsed = sum(
                    seconds(clip(evidence["focused"], a, min(b, row["end"])))
                    for a, b in spans
                    if a < row["end"]
                )
                cumulative[row["segment_id"]] = (focused + elapsed) / 3600
        if evidence["focused"] is not None:
            focused += sum(seconds(clip(evidence["focused"], a, b)) for a, b in spans)
    for row, result in current:
        assessment = result.get("assessment", {})
        passage = result.get("passages", {})
        if not passage or result.get("match", {}).get("location_ambiguous"):
            continue
        date = timestamp(row["started"]) + timedelta(seconds=row["start"])
        points = passage["points"]
        metrics = {}
        for key in ("velocity", "duration_ratio", "release_velocity", "pedal"):
            values = [point[key] for point in points if point.get(key) is not None]
            metrics[key] = median(values) if values else None
        metrics.update(
            {
                key: assessment.get(key)
                for key in (
                    "pitch_precision",
                    "pitch_recall",
                    "precision_score",
                    "coverage",
                )
            }
        )
        voicing = [v["melody_gap"] for p in points for v in p.get("voicing", ())]
        metrics.update(
            bpm=(result.get("tempo") or {}).get("bpm"),
            voicing=median(voicing) if voicing else None,
            interruptions=len(
                (result.get("musical_review") or {}).get("timing_flags", [])
            ),
        )
        rows.append(
            {
                "analysis_id": row["id"],
                "segment_id": row["segment_id"],
                "session_id": row["session_id"],
                "date": date.isoformat(),
                "day": date.astimezone(zone).date().isoformat(),
                "condition": "Complete"
                if row["complete"]
                else ("Passage" if row["kind"] == "passage" else "Partial"),
                "reference_id": passage["reference_id"],
                "reference_revision": passage["reference_revision"],
                "trusted": passage["trusted"],
                "metrics": metrics,
                "focused_hours": cumulative.get(row["segment_id"]),
                "first": min(
                    (
                        p["measure"]
                        for p in points
                        if p["measure"] is not None and p["time"] is not None
                    ),
                    default=None,
                ),
                "last": max(
                    (
                        p["measure"]
                        for p in points
                        if p["measure"] is not None and p["time"] is not None
                    ),
                    default=None,
                ),
            }
        )
    personal = store.query(
        "SELECT changed,before,after FROM progress_personal_history WHERE piece_id=? ORDER BY id",
        (piece_id,),
    )
    for row in personal:
        for field in ("before", "after"):
            row[field] = json.loads(row[field])
    return {
        "time": account.summary(piece_id),
        "references": measure_index(store, piece_id),
        "measure_evidence": existing["measures"],
        "objectives": existing["objectives"],
        "attempts": rows,
        "personal": personal,
        "machine": piece_assessment(store, piece_id),
        "retention": retention_history(store, piece_id, zone=zone, accounting=account),
        "learning": learning_status(store, piece_id),
        "manual": manual_entries(store, piece_id),
        "self_recall": store.query(
            "SELECT * FROM progress_self_recall WHERE piece_id=? ORDER BY tested DESC",
            (piece_id,),
        ),
    }


def problems(store, zone, piece_id=None, *, detail=False, historical=False):
    reader = AnalysisReader(store)
    accounting = PracticeTime(store)
    ids = (
        [piece_id]
        if piece_id
        else [
            r["piece_id"]
            for r in store.query(
                "SELECT DISTINCT s.piece_id FROM segments s JOIN analyses a ON a.segment_id=s.id WHERE s.piece_id IS NOT NULL"
            )
        ]
    )
    return [
        problem
        for pid in ids
        for problem in problem_history(
            store,
            pid,
            reader.current_rows(pid, historical=historical),
            zone=zone,
            detail=detail,
            accounting=accounting,
        )
    ]


def suggestions(store, zone, candidates, pieces):
    preferences = store.setting("progress_suggestions", {})
    output = []
    today = datetime.now(zone).date().isoformat()
    seen = set()

    def add(key, category, piece_id, reason, **context):
        preference = preferences.get(key, {})
        if (
            preference.get("state") == "dismissed"
            or preference.get("until", "") > today
            or preferences.get("category:" + category, {}).get("state") == "dismissed"
        ):
            return
        output.append(
            {
                "id": key,
                "category": category,
                "piece_id": piece_id,
                "reason": reason,
                "pinned": preference.get("state") == "pinned",
                **context,
            }
        )

    for p in sorted(
        candidates,
        key=lambda p: (p["state"] == "reappeared", p["error_days"], p["errors"]),
        reverse=True,
    ):
        if p["state"] in FINAL_STATES and p["state"] != "reference_issue":
            continue
        if p["error_days"] < 2 and p["state"] not in {"confirmed", "reference_issue"}:
            continue
        scope = (p["piece_id"], p["measure"], p["category"])
        if scope in seen:
            continue
        seen.add(scope)
        count = p["recent"]
        evidence = (
            f"{count['errors']} differences in {count['opportunities']} recent assessed attempts"
            if count["opportunities"]
            else f"{p['errors']} observations with uncertain score position"
        )
        action = (
            "Inspect reference"
            if p["state"] == "reference_issue" or p["beat"] is None
            else "Practise passage"
        )
        add(
            "problem:" + p["id"],
            "Problems",
            p["piece_id"],
            f"Measure {p['measure']} · {p['description']} · {evidence}",
            problem_id=p["id"],
            action=action,
        )
    for piece in pieces:
        pid = piece["id"]
        due = next(
            (r for r in retention_history(store, pid, zone=zone) if r["review_due"]),
            None,
        )
        if due:
            add(
                "recall:" + pid,
                "Recall",
                pid,
                f"Delayed recall of measures {due['first_measure']}–{due['last_measure']} ({due['hand']}) was due {due['due']}.",
                action="Open Learning",
            )
        if piece["intent"] == "Learning":
            add(
                "learning:" + pid,
                "Learning",
                pid,
                "Continue your saved Learning routine.",
                action="Open Learning",
            )
        elif piece["forgotten"]:
            add(
                "recovery:" + pid,
                "Repertoire",
                pid,
                "You marked this piece largely forgotten. Try recalling a familiar passage.",
                action="Open piece",
            )
        elif piece["intent"] in {"Maintaining", "Review"} and piece["last_practised"]:
            gap = (
                datetime.now(zone).date()
                - timestamp(piece["last_practised"]).astimezone(zone).date()
            ).days
            if gap >= 14:
                add(
                    "maintenance:" + pid,
                    "Repertoire",
                    pid,
                    f"Your most recent recorded practice was {gap} days ago.",
                    action="Open piece",
                )
    for obj in store.query(
        "SELECT id,piece_id,title FROM practice_objectives WHERE completed=0 ORDER BY created"
    ):
        add(
            "objective:" + obj["id"],
            "Technique",
            obj["piece_id"],
            f"Open objective · {obj['title']}",
            action="Open objectives",
        )
    return sorted(output, key=lambda row: not row["pinned"])[:24]
