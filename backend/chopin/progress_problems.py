"""Occurrence and exposure evidence derived from saved score comparisons."""

import hashlib
import json
from collections import defaultdict
from datetime import timedelta, timezone
from statistics import median

from .analysis_selection import reference_identity
from .practice_time import EXCLUDED_SOURCES, timestamp

RESOLUTION = {"successes": 3, "days": 2, "recent_attempts": 5}

LABELS = {
    "missing": "Missing reference note",
    "extra": "Extra played note",
    "substitution": "Possible pitch substitution",
    "octave": "Possible octave substitution",
    "chord": "Incomplete chord",
    "grace": "Possible missing grace note",
    "voicing": "Below saved melody margin",
    "hesitation": "Local timing interruption",
    "transition": "Timing interruption at a measure transition",
    "compression": "Local rhythmic compression",
}


def stable_id(parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:32]


def coordinates(group):
    return (group.get("measure"), group.get("beat"))


def exact(group):
    return (
        group.get("time") is not None
        and bool(group["expected"])
        and set(group["expected"]) == set(group["observed"])
    )


def located(groups, index):
    group = groups[index]
    if group.get("time") is None:
        return False
    if set(group["expected"]) & set(group["observed"]):
        return True
    if 0 < index < len(groups) - 1:
        left, right = groups[index - 1], groups[index + 1]
        return (
            exact(left)
            and exact(right)
            and left["time"] < group["time"] < right["time"]
        )
    return False


def note_identity(group, pitch):
    candidates = [
        note for note in group.get("score_notes", ()) if note["pitch"] == pitch
    ]
    if len(candidates) != 1:
        return None
    note = candidates[0]
    return (note.get("part"), note.get("staff"), note.get("voice")), note


def pitch_differences(group):
    expected, observed = set(group["expected"]), set(group["observed"])
    missing, extra = expected - observed, observed - expected
    if len(missing) == len(extra) == 1:
        pitch, wrong = next(iter(missing)), next(iter(extra))
        yield "octave" if pitch % 12 == wrong % 12 else "substitution", pitch, wrong
        return
    for pitch in sorted(missing):
        identity = note_identity(group, pitch)
        kind = (
            "grace"
            if identity and identity[1].get("grace")
            else "chord"
            if len(expected) > 1
            else "missing"
        )
        yield kind, pitch, None
    for pitch in sorted(extra):
        yield "extra", pitch, None


def timing_opportunities(groups):
    """Reuse Analysis timing review, with the same local stability gate for successes."""
    from .musical_comparison import timing_intervals

    for index, ratio in timing_intervals(groups):
        left, right = groups[index - 1 : index + 1]
        if ratio > 4 and right["time"] - left["time"] < 2:
            continue
        category = "transition" if left["measure"] != right["measure"] else "hesitation"
        yield index, category, ratio


def local_score_signature(groups, index):
    center = groups[index]
    signature = []
    for group in groups[max(0, index - 1) : index + 2]:
        if group.get("measure") is None or group.get("beat") is None:
            return None
        notes = [
            [
                note.get(field)
                for field in (
                    "pitch",
                    "part",
                    "staff",
                    "voice",
                    "duration",
                    "grace",
                    "ornaments",
                )
            ]
            for note in group.get("score_notes", ())
        ]
        signature.append(
            [
                group["measure"] - center["measure"],
                round(group["beat"] - center["beat"], 7),
                group["expected"],
                notes,
            ]
        )
    return stable_id(signature) if len(signature) == 3 else None


class Attempt:
    def __init__(self, row, result, zone, contexts, voice_target):
        self.row = row
        self.result = result
        self.groups = result["note_comparison"]
        self.reference = (result.get("reference_id"), result.get("reference_revision"))
        match = result.get("match", {})
        self.trusted = (
            all(self.reference)
            and result.get("reference_quality") == "verified"
            and result.get("passages", {}).get("trusted")
            and result.get("assessment", {}).get("capture_ok")
            and not match.get("location_ambiguous")
        )
        self.ambiguous = match.get("location_ambiguous", False)
        self.historical = row.get("historical_reference", False)
        self.date = timestamp(row["started"]) + timedelta(seconds=row["start"])
        self.day = self.date.astimezone(zone).date().isoformat()
        self.by_point = defaultdict(list)
        self.points = result.get("passages", {}).get("points", [])
        for i, group in enumerate(self.groups):
            if group.get("measure") is not None and group.get("beat") is not None:
                self.by_point[coordinates(group)].append(i)
        self.timing = (
            {i: (kind, ratio) for i, kind, ratio in timing_opportunities(self.groups)}
            if self.trusted
            else {}
        )
        self.measures = sorted(
            {
                g["measure"]
                for g in self.groups
                if g.get("measure") is not None and g.get("time") is not None
            }
        )
        self.contexts = contexts
        self.voice_target = voice_target
        self.voicing_current = (
            result.get("passages", {}).get("target", {}) == voice_target
        )

    def precise(self, index):
        group = self.groups[index]
        return (
            self.trusted
            and len(self.by_point.get(coordinates(group), ())) == 1
            and located(self.groups, index)
            and not any(note.get("ornaments") for note in group.get("score_notes", ()))
        )

    def condition(self, first, last, index, problem_id):
        group = self.groups[index]
        point = self.points[index] if index < len(self.points) else {}
        bpm = point.get("bpm")
        if bpm is None:
            nearby = [
                p["bpm"]
                for p in self.points[max(0, index - 3) : index + 4]
                if p.get("bpm") is not None
            ]
            bpm = median(nearby) if len(nearby) >= 3 else None
        context = (
            "complete"
            if self.row["complete"]
            else "contextual"
            if (self.measures and self.measures[0] < first and self.measures[-1] > last)
            else "isolated"
        )
        selection = (
            next(
                (
                    row
                    for row in self.contexts
                    if row["problem_id"] in {"", problem_id}
                    and row["started"]
                    <= group["time"]
                    < (row["ended"] if row["ended"] is not None else self.row["end"])
                    and row["first_measure"] <= group["measure"] <= row["last_measure"]
                ),
                None,
            )
            if group.get("time") is not None
            else None
        )
        return context, selection, bpm

    def voicing(self, index):
        if not (
            self.voicing_current
            and self.precise(index)
            and exact(self.groups[index])
            and index < len(self.points)
        ):
            return {}
        return {
            v["against"]: v
            for v in self.points[index].get("voicing", ())
            if v["status"] in {"below_target", "meets_target"}
        }

    def candidates(self):
        if self.ambiguous:
            return
        for index, group in enumerate(self.groups):
            measure, beat = coordinates(group)
            if measure is None or group.get("time") is None:
                continue
            precise = self.precise(index)
            for kind, pitch, wrong in pitch_differences(group):
                identity = note_identity(group, pitch) if kind != "extra" else None
                if kind == "grace" or (kind != "extra" and identity is None):
                    yield (measure, None, None, kind, pitch, wrong)
                else:
                    yield (
                        measure,
                        beat if precise else None,
                        identity[0] if precise and identity else None,
                        kind,
                        pitch,
                        wrong,
                    )
            if index in self.timing and precise:
                timing_kind, ratio = self.timing[index]
                if ratio > 4:
                    yield (measure, beat, None, timing_kind, None, None)
                elif ratio < 0.25:
                    yield (measure, beat, None, "compression", None, None)
            for against, voice in self.voicing(index).items():
                if voice["status"] == "below_target":
                    yield (measure, beat, None, "voicing", None, against)

    def opportunity(self, key):
        measure, beat, voices, kind, pitch, wrong = key
        indices = self.by_point.get((measure, beat), ())
        if len(indices) != 1 or not self.precise(indices[0]):
            return None
        index = indices[0]
        group = self.groups[index]
        expected, observed = set(group["expected"]), set(group["observed"])
        if kind in {"hesitation", "transition", "compression"}:
            loc = self.timing.get(index)
            if not loc or (loc[0] != kind and kind != "compression"):
                return None
            error = loc[1] < 0.25 if kind == "compression" else loc[1] > 4
            return index, error, 0.25 <= loc[1] <= 4
        if kind == "voicing":
            voice = self.voicing(index).get(wrong)
            if not voice:
                return None
            error = voice["status"] == "below_target"
            return index, error, not error
        if kind == "extra":
            if pitch in expected:
                return None
            return index, pitch in observed - expected, pitch not in observed - expected
        identity = note_identity(group, pitch)
        if not identity or identity[0] != voices:
            return None
        errors = set(pitch_differences(group))
        return (
            index,
            (kind, pitch, wrong) in errors,
            pitch in observed and (wrong is None or wrong not in observed - expected),
        )


def lifecycle(attempts, rules):
    comparable = [a for a in attempts if a["error"] or a["success"]]
    failures = [a for a in comparable if a["error"]]
    if not failures:
        return "insufficient_evidence"
    if len(failures) == 1:
        base = "new"
    else:
        base = "recurring"
    since = []
    resolved = False
    returned = False
    last_error_day = failures[0]["day"]
    for item in comparable:
        if item["error"]:
            returned |= resolved
            resolved = False
            last_error_day = item["day"]
            since.clear()
        else:
            since.append(item)
            if (
                len(since) >= rules["successes"]
                and len({a["day"] for a in since}) >= rules["days"]
                and since[-1]["day"] > last_error_day
            ):
                resolved = True
    if resolved:
        return "provisionally_resolved"
    if returned:
        return "reappeared"
    if base == "recurring" and len(since) >= 2:
        return "improving"
    return base


def summarize(attempts, recent_size):
    errors = [a for a in attempts if a["error"]]
    successes = [a for a in attempts if a["success"]]
    opportunities = sum(a["assessed"] for a in attempts)
    eligible = [a for a in attempts if a["assessed"]]
    recent = eligible[-recent_size:]
    earlier = eligible[:-recent_size]
    return {
        "errors": len(errors),
        "opportunities": opportunities or None,
        "error_days": len({a["day"] for a in errors}),
        "first_error": errors[0]["date"] if errors else None,
        "last_error": errors[-1]["date"] if errors else None,
        "last_success": successes[-1]["date"] if successes else None,
        "successes_after_error": sum(a["date"] > errors[-1]["date"] for a in successes)
        if errors
        else 0,
        "recent": {
            "errors": sum(a["error"] for a in recent),
            "opportunities": len(recent),
        },
        "earlier": {
            "errors": sum(a["error"] for a in earlier),
            "opportunities": len(earlier),
        },
    }


def evidence_item(attempt, index, problem_id, first, last, error, success, assessed):
    row = attempt.row
    group = attempt.groups[index]
    condition, selection, bpm = attempt.condition(first, last, index, problem_id)
    return {
        "session_id": row["session_id"],
        "segment_id": row["segment_id"],
        "analysis_id": row["id"],
        "date": attempt.date.isoformat(),
        "day": attempt.day,
        "condition": condition,
        "targeted": selection is not None,
        "bpm": bpm,
        "target_bpm": selection["tempo"] if selection else None,
        "error": error,
        "success": success,
        "assessed": assessed,
        "expected": group["expected"],
        "observed": group["observed"],
        "beat": group.get("beat"),
        "time": group.get("time"),
        "alignment_confidence": attempt.result.get("match", {}).get("confidence"),
    }


def problem_history(
    store, piece_id, selected, *, zone=timezone.utc, detail=False, accounting=None
):
    from .practice_time import PracticeTime, clip, seconds, union

    accounting = accounting or PracticeTime(store)

    rules = {**RESOLUTION, **store.setting("progress_resolution", {})}
    decisions = defaultdict(list)
    for row in store.query(
        "SELECT * FROM progress_problem_decisions WHERE piece_id=? ORDER BY id",
        (piece_id,),
    ):
        decisions[row["problem_id"]].append(row)
    references = {
        r["id"]: r
        for r in store.query(
            "SELECT id,edition,quality,notes FROM symbolic_scores WHERE piece_id=?",
            (piece_id,),
        )
    }
    revisions = {
        ident: reference_identity(ref).revision for ident, ref in references.items()
    }
    contexts = defaultdict(list)
    for row in store.query(
        "SELECT * FROM progress_practice_context WHERE piece_id=?", (piece_id,)
    ):
        contexts[row["session_id"]].append(row)
    voice_target = store.setting("voicing:" + piece_id, {})
    attempts = defaultdict(list)
    candidates = defaultdict(lambda: defaultdict(list))
    for row, result in selected:
        groups = result.get("note_comparison")
        if (
            not groups
            or row.get("session_source") in EXCLUDED_SOURCES
            or row.get("session_status") == "imported"
        ):
            continue
        if (
            row["session_id"] in accounting.sessions
            and accounting.evidence(row["session_id"])["simulated"]
        ):
            continue
        attempt = Attempt(row, result, zone, contexts[row["session_id"]], voice_target)
        reference_key = (*attempt.reference, attempt.historical)
        attempts[reference_key].append(attempt)
        for key in set(attempt.candidates()):
            candidates[reference_key][key].append(attempt)

    results = []
    related_attacks = defaultdict(list)
    comparable_occurrences = defaultdict(list)
    for reference_key, keys in candidates.items():
        reference_id, revision, historical = reference_key
        ordered = sorted(
            attempts[reference_key], key=lambda a: (a.date, a.row["segment_id"])
        )
        by_point = defaultdict(list)
        for attempt in ordered:
            for point in attempt.by_point:
                by_point[point].append(attempt)
        for key, observations in keys.items():
            measure, beat, voices, kind, pitch, wrong = key
            if beat is None and len(observations) < 2:
                continue
            identity = stable_id(
                (
                    piece_id,
                    reference_id,
                    revision,
                    key,
                    voice_target if kind == "voicing" else None,
                )
            )
            decision_history = decisions.get(identity, [])
            decision = decision_history[-1] if decision_history else {}
            first = measure
            if kind == "transition":
                example = observations[0]
                i = example.by_point[(measure, beat)][0]
                first = example.groups[i - 1]["measure"]
            low, high = min(first, measure), max(first, measure)
            positions = sorted({i for a in observations for i in a.measures})
            previous = max((i for i in positions if i < low), default=low)
            following = min((i for i in positions if i > high), default=high)
            practice_first = (
                decision.get("first_measure")
                if decision.get("first_measure") is not None
                else previous
            )
            practice_last = (
                decision.get("last_measure")
                if decision.get("last_measure") is not None
                else following
            )
            evidence = []
            if beat is None:
                for attempt in sorted(
                    observations, key=lambda a: (a.date, a.row["segment_id"])
                ):
                    index = next(
                        i
                        for i, g in enumerate(attempt.groups)
                        if g["measure"] == measure
                        and g.get("time") is not None
                        and (kind, pitch, wrong) in set(pitch_differences(g))
                    )
                    evidence.append(
                        evidence_item(
                            attempt, index, identity, low, high, True, False, False
                        )
                    )
            for attempt in by_point.get((measure, beat), ()):
                outcome = attempt.opportunity(key)
                if outcome is not None:
                    index, error, success = outcome
                    evidence.append(
                        evidence_item(
                            attempt, index, identity, low, high, error, success, True
                        )
                    )
            # A timeline can contain overlapping segments of the same capture.
            # Count an actual played onset only once for a given problem.
            unique = {(item["session_id"], item["time"]): item for item in evidence}
            evidence = sorted(
                unique.values(), key=lambda item: (item["date"], item["segment_id"])
            )
            if not evidence:
                continue
            by_condition = defaultdict(list)
            for item in evidence:
                by_condition[item["condition"]].append(item)
            conditions = {
                name: {
                    **summarize(items, rules["recent_attempts"]),
                    "state": lifecycle(items, rules),
                }
                for name, items in by_condition.items()
            }
            tempo_groups = defaultdict(list)
            for item in evidence:
                if item["bpm"] is not None:
                    low_bpm = int(item["bpm"] // 20) * 20
                    tempo_groups[
                        f"{item['condition']} · {low_bpm}–{low_bpm + 19} BPM"
                    ].append(item)
            tempo_conditions = {
                name: {
                    **summarize(items, rules["recent_attempts"]),
                    "state": lifecycle(items, rules),
                }
                for name, items in tempo_groups.items()
            }
            # Evaluate the longest failing context; isolated success cannot resolve a contextual failure.
            relevant = next(
                (
                    name
                    for name in ("complete", "contextual", "isolated")
                    if conditions.get(name, {}).get("errors")
                ),
                None,
            )
            state = (
                "insufficient_evidence"
                if beat is None
                else conditions.get(relevant, {}).get("state", "insufficient_evidence")
            )
            if state == "provisionally_resolved" and any(
                data["errors"] and data["state"] != "provisionally_resolved"
                for name, data in tempo_conditions.items()
                if name.startswith(relevant + " ")
            ):
                state = "improving"
            if historical:
                state = "obsolete_reference"
            elif decision.get("state") and decision["state"] != "automatic":
                state = decision["state"]
                if state == "resolved_by_user" and any(
                    a["error"] and timestamp(a["date"]) > timestamp(decision["changed"])
                    for a in evidence
                ):
                    state = "reappeared"
            summary = summarize(evidence, rules["recent_attempts"])
            reference = references.get(reference_id)
            source_result = observations[0].result
            edition = source_result.get("reference_edition")
            if edition is None and reference and revisions[reference_id] == revision:
                edition = reference["edition"]
            if beat is not None and kind in {
                "missing",
                "extra",
                "substitution",
                "octave",
                "chord",
            }:
                related_attacks[(reference_key, measure, beat)].append(identity)
                sample = observations[0]
                signature = local_score_signature(
                    sample.groups, sample.by_point[(measure, beat)][0]
                )
                if signature and edition:
                    comparable_occurrences[
                        (edition, measure, kind, pitch, wrong, signature)
                    ].append((identity, reference_key))
            problem = {
                "id": identity,
                "piece_id": piece_id,
                "measure": measure,
                "beat": beat,
                "reference_id": reference_id,
                "reference_revision": revision,
                "edition": edition,
                "reference_quality": observations[0].result.get("reference_quality"),
                "historical": historical,
                "voices": voices,
                "kind": kind,
                "pitch": pitch,
                "observed_pitch": wrong if isinstance(wrong, int) else None,
                "description": LABELS[kind],
                "category": "Fluency"
                if kind in {"hesitation", "transition"}
                else "Voicing"
                if kind == "voicing"
                else "Rhythm"
                if kind == "compression"
                else "Pitch",
                "first_measure": low,
                "last_measure": high,
                "practice_first": practice_first,
                "practice_last": practice_last,
                "state": state,
                "automatic_state": conditions.get(relevant, {}).get("state"),
                "conditions": conditions,
                "tempo_conditions": tempo_conditions,
                "decision": decision or None,
                **summary,
            }
            if detail:
                focused = 0
                measured = False
                seen = set()
                for attempt in ordered:
                    sid = attempt.row["session_id"]
                    if sid not in accounting.sessions or sid in seen:
                        continue
                    seen.add(sid)
                    time_evidence = accounting.evidence(sid)["focused"]
                    if time_evidence is None:
                        continue
                    attributed = []
                    for ctx in (
                        c for c in contexts[sid] if c["problem_id"] == identity
                    ):
                        for other in (
                            a
                            for a in ordered
                            if a.row["session_id"] == sid and a.trusted
                        ):
                            for left, right in zip(other.groups, other.groups[1:]):
                                if (
                                    left.get("time") is None
                                    or right.get("time") is None
                                    or left.get("measure") is None
                                    or not ctx["first_measure"]
                                    <= left["measure"]
                                    <= ctx["last_measure"]
                                    or not 0 < right["time"] - left["time"] <= 8
                                ):
                                    continue
                                a = max(left["time"], ctx["started"])
                                b = min(
                                    right["time"],
                                    ctx["ended"]
                                    if ctx["ended"] is not None
                                    else other.row["end"],
                                )
                                if a < b:
                                    measured = True
                                    attributed.extend(clip(time_evidence, a, b))
                    focused += seconds(union(attributed))
                problem.update(
                    evidence=evidence,
                    decision_history=decision_history,
                    focused_seconds=round(focused, 1) if measured else None,
                    resolution_rules=rules,
                )
            results.append(problem)
    version_links = defaultdict(list)
    for group in comparable_occurrences.values():
        versions = defaultdict(list)
        for ident, reference_key in group:
            versions[reference_key].append(ident)
        if len(versions) > 1 and all(len(items) == 1 for items in versions.values()):
            for ident, _ in group:
                version_links[ident] = [other for other, _ in group if other != ident]
    for problem in results:
        problem["related_versions"] = version_links[problem["id"]]
        key = (
            (
                problem["reference_id"],
                problem["reference_revision"],
                problem["historical"],
            ),
            problem["measure"],
            problem["beat"],
        )
        problem["related_ids"] = [
            pid for pid in related_attacks[key] if pid != problem["id"]
        ]
    return sorted(
        results,
        key=lambda p: (
            p["state"] == "reappeared",
            p["error_days"],
            p["errors"],
            p["last_error"] or "",
        ),
        reverse=True,
    )
