"""Project reviewed written attacks and explicitly accepted ornament allowances."""

from collections import defaultdict
from fractions import Fraction


def spelling(event):
    step, alter, octave = event["spelling"]
    return {"step": step, "alter": int(alter), "octave": int(octave)}


def pitches(events, measure):
    values = [int(e["pitch"]) for e in events]
    if len(values) != len(set(values)):
        raise ValueError(f"Resolve repeated unison ownership in measure {measure}")
    return values


def project(bar):
    number = int(bar["number"])
    hands = [defaultdict(list), defaultdict(list)]
    small = [defaultdict(list), defaultdict(list)]
    ornaments = []
    for event in bar["events"]:
        if "stop" in event["ties"] and event["ornaments"]:
            raise ValueError(
                f"Review an ornament on a tied continuation in measure {number}"
            )
        if event["pitch"] is None or "stop" in event["ties"]:
            continue
        staff = int(event["staff"])
        pitch = Fraction(event["pitch"])
        if staff not in (1, 2) or pitch.denominator != 1 or not 0 <= pitch <= 127:
            raise ValueError(f"Review staff and sounding pitch in measure {number}")
        beat = Fraction(event["onset"])
        if event["grace"]:
            groups = small[staff - 1][beat]
            if event["chord"] and groups:
                groups[-1].append(event)
            else:
                groups.append([event])
        else:
            hands[staff - 1][beat].append(event)
        for mark in event["ornaments"]:
            if mark[0] == "accidental-mark":
                continue
            if event["grace"]:
                raise ValueError(
                    f"Review the ornament on a grace note in measure {number}"
                )
            ornaments.append(
                dict(
                    id=f"m{number}:s{staff}:o{len(ornaments)}",
                    measure=number,
                    staff=staff,
                    beat=str(beat),
                    mark=mark[0],
                    principal=int(pitch),
                    pitches=[],
                )
            )
    staves, spellings, grace_notes = [], [], []
    for staff, (hand, grace) in enumerate(zip(hands, small), 1):
        if grace.keys() - hand.keys():
            raise ValueError(
                f"Grace notes need a reviewed following attack in measure {number}"
            )
        groups, written = [], []
        previous = None
        for beat, events in sorted(hand.items()):
            leading = grace[beat]
            step = Fraction(1, 64)
            if previous is not None:
                step = min(step, (beat - previous) / (len(leading) + 1))
            for index, notes in enumerate(leading):
                onset = beat - step * (len(leading) - index)
                groups.append([str(onset), pitches(notes, number)])
                notes_written = [spelling(e) for e in notes]
                written.append(notes_written)
                grace_notes.append(
                    dict(
                        staff=staff,
                        before_beat=str(beat),
                        attack_beat=str(onset),
                        spellings=notes_written,
                        policy="required",
                    )
                )
            groups.append([str(beat), pitches(events, number)])
            written.append([spelling(e) for e in events])
            previous = beat
        staves.append(groups)
        spellings.append(written)
    return dict(staves=staves, spellings=spellings, grace_notes=grace_notes), ornaments


def apply_plan(bundle, plan):
    ornaments = bundle["ornaments"]
    has_grace = any(bar["grace_notes"] for bar in bundle["measures"])
    if (ornaments or has_grace) and not plan.reviewed_special_notation:
        raise ValueError("Confirm the written grace attacks and ornament allowances")
    if set(plan.ornament_pitches) != {rule["id"] for rule in ornaments}:
        raise ValueError("Choose an allowance for each printed ornament")
    for rule in ornaments:
        values = plan.ornament_pitches[rule["id"]]
        if len(values) > 8 or any(not 0 <= pitch <= 127 for pitch in values):
            raise ValueError("Each ornament can allow up to eight local MIDI pitches")
        rule.update(
            pitches=sorted(set(values)),
            policy="Required principal attack with explicitly allowed local pitches",
        )


def suggest_prior_allowances(old, new):
    """Propose an existing allowance only at the same written principal."""
    for rule in new["ornaments"]:
        matches = [
            prior
            for prior in old.get("ornaments", [])
            if prior["measure"] == rule["measure"]
            and prior["staff"] == rule["staff"]
            and Fraction(prior.get("beat", 3)) == Fraction(rule["beat"])
            and prior.get(
                "mark",
                {"trill": "trill-mark", "short-trill": "inverted-mordent"}.get(
                    prior.get("kind"), "trill-mark"
                ),
            )
            == rule["mark"]
            and rule["principal"] in prior.get("pitches", [])
        ]
        if len(matches) == 1:
            rule["pitches"] = matches[0]["pitches"]
