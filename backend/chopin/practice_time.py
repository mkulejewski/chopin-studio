"""Shared, read-only accounting over current activities and retained journals."""

import json
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from math import isfinite

from .midi_files import journal_events

PRACTICE_STATUSES = ("saved", "recovered", "incomplete")
EXCLUDED_SOURCES = (
    "imported",
    "import",
    "midi_import",
    "midi",
    "midicsv",
    "score_certification",
    "simulation",
)
DEFAULT_THRESHOLDS = {"playing_gap": 3, "study_gap": 30, "max_key_hold": 10}


def timestamp(value):
    dt = datetime.fromisoformat(value)
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def union(spans, gap=0):
    merged = []
    for start, end in sorted(spans):
        if end <= start:
            continue
        if merged and start <= merged[-1][1] + gap:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def clip(spans, first, last):
    return [(max(a, first), min(b, last)) for a, b in spans if a < last and b > first]


def subtract(spans, exclusions):
    for first, last in exclusions:
        spans = [
            remaining
            for a, b in spans
            for remaining in (
                [(a, b)]
                if b <= first or a >= last
                else clip([(a, b)], a, first) + clip([(a, b)], last, b)
            )
        ]
    return spans


def seconds(spans):
    return sum(b - a for a, b in spans)


def midi_intervals(events, duration, *, playing_gap, study_gap, max_key_hold):
    """Treat pedals as context and bound the contribution from every held key."""
    held = {}
    blocks = []
    spans = []
    has_midi = False
    simulated = False

    def close(key, end):
        start = held.pop(key)
        spans.append(
            (start, min(duration, start + max_key_hold, max(start + 0.001, end)))
        )

    for event in events:
        t = event.get("t")
        if not isinstance(t, (int, float)) or not isfinite(t) or not 0 <= t <= duration:
            continue
        kind = event.get("kind")
        if kind == "start":
            has_midi |= event.get("midi_enabled") is True
            simulated |= event.get("simulated") is True
        elif kind == "simulation_started":
            simulated = True
        if kind in {"capture_loss", "stop"} or (
            kind == "device_status" and event.get("connected") is False
        ):
            for key in list(held):
                close(key, t)
            if spans:
                blocks.append(spans)
                spans = []
        message = event.get("message", {})
        msg_type = message.get("type")
        if event.get("application_command") or msg_type not in {"note_on", "note_off"}:
            continue
        has_midi = True
        key = (message.get("channel", 0), message.get("note"))
        if key in held:
            close(key, t)
        if msg_type == "note_on" and message.get("velocity", 0):
            held[key] = t
    # An unpaired attack proves an onset. Its missing release proves no hold.
    for key, start in list(held.items()):
        close(key, start)
    if spans:
        blocks.append(spans)
    if not has_midi or simulated:
        return {"playing": None, "focused": None, "simulated": simulated}
    return {
        "playing": union(
            part for block in blocks for part in union(block, playing_gap)
        ),
        "focused": union(part for block in blocks for part in union(block, study_gap)),
        "simulated": simulated,
    }


class PracticeTime:
    def __init__(self, store):
        self.store = store
        self.thresholds = {
            **DEFAULT_THRESHOLDS,
            **store.setting("progress_time_thresholds", {}),
        }
        self.sessions = {
            r["id"]: r
            for r in store.query(
                "SELECT id,started,duration,status,source FROM sessions WHERE status IN ('saved','recovered','incomplete')"
            )
            if r["source"] not in EXCLUDED_SOURCES
        }
        self.segments = defaultdict(list)
        self.learning = defaultdict(set)
        self.deleted = defaultdict(list)
        self._evidence = {}
        self.piece_sessions = defaultdict(set)
        for row in store.query(
            "SELECT id,session_id,piece_id,start,end,complete,discarded,kind FROM segments"
        ):
            if row["session_id"] in self.sessions:
                self.segments[row["session_id"]].append(row)
                if row["piece_id"] and not row["discarded"]:
                    self.piece_sessions[row["piece_id"]].add(row["session_id"])
        for row in store.query(
            "SELECT DISTINCT session_id,piece_id FROM learning_attempts WHERE session_id IS NOT NULL"
        ):
            if row["session_id"] in self.sessions:
                self.learning[row["session_id"]].add(row["piece_id"])
                self.piece_sessions[row["piece_id"]].add(row["session_id"])
        for row in store.query(
            "SELECT session_id,start,end FROM recording_deletions WHERE scope='recording'"
        ):
            if (
                row["session_id"] in self.sessions
                and row["start"] is not None
                and row["end"] is not None
            ):
                self.deleted[row["session_id"]].append((row["start"], row["end"]))

    def evidence(self, session_id, *, persist=False):
        if session_id in self._evidence:
            return self._evidence[session_id]
        session = self.sessions[session_id]
        path = self.store.root / "sessions" / session_id / "events.jsonl"
        unknown = {"playing": None, "focused": None, "simulated": False}
        try:
            stat = path.stat()
            signature = json.dumps(
                [
                    1,
                    stat.st_mtime_ns,
                    stat.st_size,
                    session["duration"],
                    self.thresholds,
                ],
                sort_keys=True,
            )
            saved = self.store.query(
                "SELECT evidence FROM progress_time_cache WHERE session_id=? AND signature=?",
                (session_id, signature),
            )
            if saved:
                result = json.loads(saved[0]["evidence"])
            else:
                result = midi_intervals(
                    journal_events(path), session["duration"] or 0, **self.thresholds
                )
                if persist:
                    self.store.execute(
                        "INSERT OR REPLACE INTO progress_time_cache VALUES(?,?,?)",
                        (session_id, signature, json.dumps(result)),
                    )
        except (OSError, ValueError):
            result = unknown
        self._evidence[session_id] = result
        return result

    def intervals(self, piece_id=None, *, include_unidentified=True, window=None):
        """Return elapsed intervals attributed to the requested piece or whole diary."""
        session_ids = (
            self.sessions if piece_id is None else self.piece_sessions.get(piece_id, ())
        )
        for sid in session_ids:
            session = self.sessions[sid]
            duration = session["duration"] or 0
            first, last = 0, duration
            if window:
                epoch = timestamp(session["started"])
                first = max(first, (window[0] - epoch).total_seconds())
                last = min(last, (window[1] - epoch).total_seconds())
                if last <= first:
                    continue
            selected = []
            rejected = list(self.deleted[sid])
            counts = {"attempts": 0, "complete": 0}
            for row in self.segments[sid]:
                span = [(row["start"], row["end"])]
                if row["discarded"]:
                    rejected.extend(span)
                elif piece_id is None or row["piece_id"] == piece_id:
                    selected.extend(span)
                    if seconds(subtract(span, self.deleted[sid])) > 0:
                        counts["attempts"] += 1
                        counts["complete"] += bool(row["complete"])
            learning = self.learning.get(sid, set())
            if (
                piece_id in learning
                or piece_id is None
                and (learning or include_unidentified)
            ):
                selected.append((0, duration))
            if not selected:
                continue
            # Keep overlapping eligible activity even when another candidate was discarded.
            if piece_id is None and include_unidentified:
                kept = union(
                    (r["start"], r["end"])
                    for r in self.segments[sid]
                    if not r["discarded"]
                )
                rejected = subtract(union(rejected), kept) + self.deleted[sid]
            elif piece_id not in learning:
                rejected = self.deleted[sid]
            spans = subtract(clip(union(selected), first, last), union(rejected))
            if not spans:
                continue
            evidence = self.evidence(sid)
            if not evidence["simulated"]:
                yield session, spans, evidence, counts

    def summary(self, piece_id, *, manual=True):
        result = empty_totals()
        result.update(attempts=0, complete=0, first_practised=None, last_practised=None)
        for session, spans, evidence, counts in self.intervals(piece_id):
            update_totals(result, spans, evidence)
            result["attempts"] += counts["attempts"] or int(
                piece_id in self.learning.get(session["id"], ())
            )
            result["complete"] += counts["complete"]
            epoch = timestamp(session["started"])
            first = (epoch + timedelta(seconds=spans[0][0])).isoformat()
            last = (epoch + timedelta(seconds=spans[-1][1])).isoformat()
            result["first_practised"] = min(result["first_practised"] or first, first)
            result["last_practised"] = max(result["last_practised"] or last, last)
        if manual:
            result["manual_seconds"] = sum(
                row["seconds"] for row in manual_entries(self.store, piece_id)
            )
        return final_totals(result)


def empty_totals():
    return dict(
        recorded_seconds=0,
        playing_seconds=0,
        focused_seconds=0,
        idle_seconds=0,
        measured_seconds=0,
        manual_seconds=0,
    )


def update_totals(result, spans, evidence):
    elapsed = seconds(spans)
    result["recorded_seconds"] += elapsed
    if evidence["focused"] is None:
        return
    result["measured_seconds"] += elapsed
    for name in ("playing", "focused"):
        result[f"{name}_seconds"] += sum(
            seconds(clip(evidence[name], a, b)) for a, b in spans
        )
    result["idle_seconds"] = result["measured_seconds"] - result["focused_seconds"]


def final_totals(result):
    if not result["measured_seconds"]:
        result.update(playing_seconds=None, focused_seconds=None, idle_seconds=None)
    return result


def per_day(epoch, spans, zone):
    """Split elapsed monotonic offsets at local calendar boundaries, including DST."""
    for start, end in spans:
        cursor = start
        while cursor < end:
            day = (epoch + timedelta(seconds=cursor)).astimezone(zone).date()
            midnight = datetime.combine(day + timedelta(days=1), time.min, zone)
            limit = min(end, (midnight - epoch).total_seconds())
            yield day, (cursor, limit)
            cursor = limit


def calendar(accounting, first, last, zone, piece_id=None, *, include_empty=True):
    days = defaultdict(
        lambda: {**empty_totals(), "sessions": set(), "learning_seconds": 0}
    )
    window = (
        datetime.combine(first, time.min, zone),
        datetime.combine(last + timedelta(days=1), time.min, zone),
    )
    for session, spans, evidence, _ in accounting.intervals(piece_id, window=window):
        for day, span in per_day(timestamp(session["started"]), spans, zone):
            if first <= day <= last:
                item = days[day]
                update_totals(item, [span], evidence)
                item["sessions"].add(session["id"])
                if (
                    session["id"] in accounting.learning
                    or session["source"] == "learning"
                ):
                    item["learning_seconds"] += seconds([span])
    for row in manual_entries(accounting.store, piece_id):
        for day, span in per_day(
            timestamp(row["started"]), [(0, row["seconds"])], zone
        ):
            if first <= day <= last:
                days[day]["manual_seconds"] += seconds([span])

    def all_days():
        cursor = first
        while cursor <= last:
            yield cursor
            cursor += timedelta(days=1)

    for day in all_days() if include_empty else sorted(days):
        item = days[day]
        yield final_totals(
            {**item, "day": day.isoformat(), "sessions": len(item["sessions"])}
        )


def manual_entries(store, piece_id=None):
    if piece_id is None:
        return store.query(
            "SELECT * FROM progress_manual_practice ORDER BY started DESC"
        )
    return store.query(
        "SELECT * FROM progress_manual_practice WHERE piece_id=? ORDER BY started DESC",
        (piece_id,),
    )
