"""Compare source-bound Practice notes and Learning attack bundles without grading."""

from collections import Counter, defaultdict
from fractions import Fraction

from .comparison import aligned_bars, measures


def attacks(part):
    for bar in part:
        groups = defaultdict(list)
        for e in bar["events"]:
            if e["pitch"] is not None and "stop" not in e.get("ties", ()):
                groups[(Fraction(e["onset"]), str(e["staff"]))].append(e)
        yield {
            k: sorted(v, key=lambda e: Fraction(e["pitch"])) for k, v in groups.items()
        }


def consolidated(path):
    parts = measures(path)
    if len(parts) == 1:
        return parts[0]

    def pitched(bar):
        return any(e["pitch"] is not None for e in bar["events"])

    def clefs(part):
        return [
            v[2]
            for _, s in part[0]["signs"]
            if s[0] == "clef"
            for v in s[3]
            if v[0] == "sign"
        ]

    signature = [clefs(part) for part in parts if part]
    if signature not in ([["G"], ["F"]], [["G"], ["F"], ["G", "F"]]):
        raise ValueError("Staff correspondence requires inspection")
    by_label = [{b["number"]: b for b in part} for part in parts]
    labels = [b["number"] for b in parts[0]]
    if (
        any(len(part) != len(mapping) for part, mapping in zip(parts, by_label))
        or list(by_label[1]) != labels
        or (
            len(parts) == 3
            and list(by_label[2]) != [n for n in labels if n in by_label[2]]
        )
    ):
        raise ValueError("Piano part correspondence requires inspection")
    combined = []
    for label in labels:
        split = [by_label[0][label], by_label[1][label]]
        grand = by_label[2].get(label) if len(parts) == 3 else None
        if grand and pitched(grand):
            if any(pitched(bar) for bar in split):
                raise ValueError("Overlapping piano parts require inspection")
            combined.append(grand)
        else:
            events = [
                {**e, "staff": str(staff)}
                for staff, bar in enumerate(split, 1)
                for e in bar["events"]
            ]
            combined.append({**split[0], "events": events})
    return combined


def learning_bars(bundle):
    result = []
    for measure in bundle["measures"]:
        events = []
        for staff, groups in enumerate(measure["staves"], 1):
            for index, (beat, pitches) in enumerate(groups):
                spellings = measure.get("spellings", [[], []])[staff - 1]
                for n, pitch in enumerate(pitches):
                    sp = spellings[index][n] if spellings else {}
                    events.append(
                        dict(
                            pitch=str(pitch),
                            onset=str(Fraction(beat)),
                            staff=str(staff),
                            spelling=(
                                sp.get("step"),
                                str(sp.get("alter", 0)),
                                str(sp.get("octave")),
                            ),
                        )
                    )
        result.append(dict(number=str(measure["number"]), events=events))
    return result


def stored_bars(notes):
    """Project the actual Practice reference, including its stored corrections."""
    bars = defaultdict(list)
    for note in notes:
        measure = int(note["measure"])
        onset = Fraction(str(note.get("written_onset", note["onset"]))) - Fraction(
            str(note["measure_start"])
        )
        bars[measure].append(
            dict(
                pitch=str(note["pitch"]),
                onset=str(onset.limit_denominator(10000)),
                staff=str(note.get("display_staff") or note.get("staff") or 1),
                duration=str(
                    Fraction(str(note.get("duration", 0))).limit_denominator(10000)
                ),
                voice=str(note.get("voice") or "1"),
            )
        )
    return (
        [dict(number=str(n), events=bars[n]) for n in range(min(bars), max(bars) + 1)]
        if bars
        else []
    )


def evidence(
    expected,
    observed,
    *,
    fields=("spelling", "duration", "voice", "grace", "ties", "ornaments"),
):
    counts = Counter()
    queue = []
    paired = 0
    left_groups, right_groups = list(attacks(expected)), list(attacks(observed))
    for i, j, status in aligned_bars(expected, observed):
        if status != "paired":
            reason = status if isinstance(status, str) else "uncertain alignment"
            counts[reason] += 1
            queue.append(
                dict(
                    reason=reason,
                    reference_position=None if i is None else i + 1,
                    candidate_position=None if j is None else j + 1,
                    reference_end=status[1] if not isinstance(status, str) else None,
                    candidate_end=status[2] if not isinstance(status, str) else None,
                )
            )
            continue
        paired += 1
        left, right = left_groups[i], right_groups[j]
        left_pitches = Counter(e["pitch"] for events in left.values() for e in events)
        right_pitches = Counter(e["pitch"] for events in right.values() for e in events)
        counts["matched_pitch_multiset_occurrences"] += sum(
            (left_pitches & right_pitches).values()
        )
        for key in sorted(left.keys() | right.keys()):
            a, b = left.get(key, []), right.get(key, [])
            ap, bp = [e["pitch"] for e in a], [e["pitch"] for e in b]
            counts["exact_pitch_occurrences"] += sum(
                (Counter(ap) & Counter(bp)).values()
            )
            counts["aligned_reference_notes"] += len(a)
            counts["aligned_candidate_notes"] += len(b)
            counts["exact_staff_attacks"] += int(ap == bp)
            counts["aligned_staff_attack_positions"] += 1
            differences = [
                f for f in fields if [e.get(f) for e in a] != [e.get(f) for e in b]
            ]
            if ap != bp:
                counts["different_pitch_or_chord_positions"] += 1
            for f in differences:
                counts[f + "_differences"] += 1
            if ap == bp:
                counts["exact_matched_pitch_groups"] += 1
                for f in fields:
                    if f not in differences:
                        counts["exact_" + f + "_groups"] += 1
            if ap != bp or differences:
                queue.append(
                    dict(
                        reference_measure=expected[i]["number"],
                        candidate_measure=observed[j]["number"],
                        onset=str(key[0]),
                        staff=key[1],
                        expected=ap,
                        observed=bp,
                        fields=differences,
                    )
                )
    return {
        "reference_measures": len(expected),
        "candidate_measures": len(observed),
        "paired_measures": paired,
        "reference_notes": sum(len(v) for b in left_groups for v in b.values()),
        "candidate_notes": sum(len(v) for b in right_groups for v in b.values()),
        **counts,
        "inspection_items": len(queue),
        "queue": queue,
    }
