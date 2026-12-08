"""Calendar-based recall evidence with revision, hand and assistance boundaries."""

import hashlib
import json
from datetime import datetime, timedelta, timezone

from .practice_time import EXCLUDED_SOURCES, PracticeTime, timestamp

INTERVALS = (1, 3, 7, 14, 30, 60)


def retention_history(store, piece_id, *, now=None, zone=timezone.utc, accounting=None):
    now = now or datetime.now(timezone.utc)
    intervals = store.setting("progress_recall_days", INTERVALS)
    from .learning_definition import BUNDLES
    from .learning import desktop_lesson

    bundle = (
        (store.setting("studio_lesson_" + piece_id) or desktop_lesson(piece_id))
        if piece_id in BUNDLES
        else None
    )
    current_revision = bundle["revision"] if bundle else None
    profiles = store.query(
        "SELECT revision,state FROM learning_profiles WHERE piece_id=?", (piece_id,)
    )
    state = (
        json.loads(profiles[0]["state"])
        if profiles and profiles[0]["revision"] == current_revision
        else {}
    )
    current_rules = state.get("corrections", []) + state.get("variants", [])
    recall = {}
    for row in store.query(
        """SELECT a.*, s.source AS capture_source FROM learning_attempts a
           LEFT JOIN sessions s ON s.id=a.session_id
           WHERE a.piece_id=? AND a.status='evaluated' ORDER BY a.created,a.id""",
        (piece_id,),
    ):
        if row["capture_source"] in EXCLUDED_SOURCES:
            continue
        if row["session_id"]:
            if accounting is None:
                accounting = PracticeTime(store)
            sid = row["session_id"]
            if sid in accounting.sessions and accounting.evidence(sid)["simulated"]:
                continue
        target = json.loads(row["target"])
        result = json.loads(row["result"] or "{}")
        if target.get("kind") not in {"hidden", "review", "connection"} or result.get(
            "aborted"
        ):
            continue
        variants = target.get("variants", [])
        rules = hashlib.sha256(
            json.dumps(variants, sort_keys=True).encode()
        ).hexdigest()[:12]
        key = (
            row["revision"],
            target["start"],
            target["end"],
            target.get("hand", "both"),
            rules,
        )
        chunks = state.get("chunks", (bundle or {}).get("chunks", []))
        is_chunk = any(
            (chunk["start"], chunk["end"]) == (key[1], key[2]) for chunk in chunks
        )
        scope = target.get("review_mode") or (
            "chunk"
            if is_chunk and target["kind"] in {"hidden", "review"}
            else target["kind"]
        )
        item = recall.setdefault(
            (*key, scope),
            {
                "revision": key[0],
                "first_measure": key[1],
                "last_measure": key[2],
                "hand": key[3],
                "note_rules": key[4],
                "scope": scope,
                "manual_recollections": 0,
                "assisted": 0,
                "tests": 0,
                "passes": 0,
                "last_pass": None,
                "events": [],
                "level": 0,
                "current": key[0] == current_revision and variants == current_rules,
            },
        )
        date = timestamp(row["created"]).astimezone(zone).date()
        if result.get("assisted"):
            item["assisted"] += 1
            continue
        if (
            result.get("aborted")
            or not result.get("capture_ok")
            or result.get("uncertain")
        ):
            continue
        passed = bool(result.get("passed"))
        manual = bool(result.get("manual_accepted"))
        item["manual_recollections"] += manual
        item["last_manual_accepted"] = manual
        item["last_test"] = row["created"]
        item["last_passed"] = passed
        if manual and not passed:
            continue
        item["tests"] += 1
        item["passes"] += passed
        previous = item.get("independent_day")
        delayed = previous is not None and date.isoformat() > previous
        scheduled = item.get("due") is not None and date.isoformat() >= item["due"]
        if previous is None or delayed:
            if delayed and not passed:
                item["level"] = max(0, item["level"] - 1)
            elif delayed and scheduled:
                item["level"] = min(len(intervals) - 1, item["level"] + 1)
            item["independent_day"] = date.isoformat()
            item["due"] = (
                date + timedelta(days=intervals[item["level"]] if passed else 1)
            ).isoformat()
        if passed:
            if item["last_pass"]:
                gap = (
                    timestamp(row["created"]) - timestamp(item["last_pass"])
                ).total_seconds() / 86400
                item["longest_successful_gap_days"] = max(
                    item.get("longest_successful_gap_days", 0), round(gap, 1)
                )
            item["last_pass"] = row["created"]
        item["events"].append(
            {
                "date": row["created"],
                "day": date.isoformat(),
                "passed": passed,
                "delayed": delayed,
                "session_id": row["session_id"],
            }
        )
    today = now.astimezone(zone).date()
    for item in recall.values():
        last_test = item.get("last_test")
        item.setdefault("last_passed", False)
        item["days_since_test"] = (
            (today - timestamp(last_test).astimezone(zone).date()).days
            if last_test
            else None
        )
        item["days_since_pass"] = (
            (today - timestamp(item["last_pass"]).astimezone(zone).date()).days
            if item["last_pass"]
            else None
        )
        item["review_due"] = bool(
            item["current"] and item.get("due") and today.isoformat() >= item["due"]
        )
        item["interval_days"] = intervals[item["level"]]
    return list(recall.values())
