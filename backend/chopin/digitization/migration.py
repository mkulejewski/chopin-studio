"""Preview and accept Learning reference changes against exact revision evidence."""

import copy
from collections import defaultdict
from fractions import Fraction

from ..learning import desktop_lesson
from ..learning_definition import BUNDLES, HANDS, stages
from ..learning_profiles import load_profile
from ..learning_transfer import chunk_flags, digest, mark


def current(store, piece):
    return store.setting("studio_lesson_" + piece) or (
        desktop_lesson(piece) if piece in BUNDLES else None
    )


def positions(bundle):
    notes = {}
    for m in bundle["measures"]:
        for staff, groups in enumerate(m["staves"], 1):
            for g, (beat, pitches) in enumerate(groups):
                for n, pitch in enumerate(pitches):
                    notes[f"m{m['number']}:s{staff}:g{g}:n{n}"] = (
                        m["number"],
                        staff,
                        str(Fraction(beat)),
                        pitch,
                    )
    return notes


def preview(store, old, new):
    profile = load_profile(store, old)
    a, b = positions(old), positions(new)
    if [m["number"] for m in old["measures"]] != [m["number"] for m in new["measures"]]:
        raise ValueError(
            "Measure numbering or boundaries differ. Reconcile them before migrating the lesson."
        )
    if old["source"]["pdf_sha256"] != new["source"]["pdf_sha256"]:
        raise ValueError("Migration requires the same printed edition")
    lookup = defaultdict(list)
    for ident, slot in b.items():
        lookup[slot].append(ident)
    changes = {}
    for staff in (1, 2):
        old_measures = defaultdict(list)
        new_measures = defaultdict(list)
        for target, source in ((old_measures, a), (new_measures, b)):
            for m, s, beat, p in source.values():
                if s == staff:
                    target[m].append((Fraction(beat), p))
        changes[str(staff)] = [
            m
            for m in sorted(old_measures.keys() | new_measures.keys())
            if sorted(old_measures[m]) != sorted(new_measures[m])
        ]

    def allowances(bundle):
        merged = defaultdict(set)
        for rule in bundle.get("ornaments", []):
            slot = (rule["measure"], rule["staff"], Fraction(rule.get("beat", 3)))
            merged[slot].update(rule.get("pitches", []))
        return merged

    before, after = allowances(old), allowances(new)
    for location in before.keys() | after.keys():
        if before[location] != after[location]:
            measure, staff, _ = location
            changes[str(staff)] = sorted(set(changes[str(staff)]) | {measure})
    rules = {}
    for key in ("variants", "corrections"):
        for r in profile[key]:
            matches = lookup.get(a.get(r["note_id"]), [])
            rules[key + "/" + r["note_id"]] = matches[0] if len(matches) == 1 else ""
    return {
        "token": digest(
            [
                old["revision"],
                new["revision"],
                profile,
                store.setting("learning_manual_changes_v1", []),
            ]
        ),
        "changed_measures": changes,
        "rules": rules,
        "targets": b if rules else {},
        "chunks": profile["chunks"],
    }


def migrate(store, old, new, plan, comparison):
    if (
        comparison["token"] != plan.migration_token
        or comparison["rules"].keys() != plan.rule_decisions.keys()
    ):
        raise ValueError("Review the current migration and decide every personal rule")
    profile = copy.deepcopy(load_profile(store, old))
    store.set_setting(
        "studio_lesson_archive_" + old["piece_id"] + "_" + old["revision"],
        {"bundle": old, "profile": profile},
    )
    for key in (
        "sections",
        "section_order",
        "connection_strategy",
        "backward_sections",
        "bridges",
        "assembly",
    ):
        if key in old:
            new[key] = old[key]
    new["chunks"] = profile["chunks"]
    notes = positions(new)
    occupied = set()
    changed = {
        staff: set(values) for staff, values in comparison["changed_measures"].items()
    }
    flags = {hand: chunk_flags(store, old, {**profile, "hand": hand}) for hand in HANDS}
    for key in ("variants", "corrections"):
        updated = []
        for rule in profile[key]:
            ident = key + "/" + rule["note_id"]
            target = plan.rule_decisions[ident]
            if target == "retire":
                changed[str(rule["staff"])].add(rule["measure"])
                continue
            if target == "retain":
                target = comparison["rules"][ident]
            if target not in notes or target in occupied:
                raise ValueError("Choose a unique mapped occurrence or retire the rule")
            m, staff, _, pitch = notes[target]
            if target != comparison["rules"][ident]:
                changed[str(rule["staff"])].add(rule["measure"])
                changed[str(staff)].add(m)
            updated.append(
                {
                    **rule,
                    "note_id": target,
                    "measure": m,
                    "staff": staff,
                    "original_pitch": pitch,
                }
            )
            occupied.add(target)
        profile[key] = updated
    sequence = stages(profile["chunks"], new)
    for hand, progress in {
        **profile["hand_progress"],
        profile["hand"]: profile,
    }.items():
        affected = (
            changed["1"] | changed["2"]
            if hand == "both"
            else changed["1" if hand == "right" else "2"]
        )
        invalid = {
            s["id"]
            for s in sequence
            if any(s["start"] <= m <= s["end"] for m in affected)
        }
        progress["completed"] = [s for s in progress["completed"] if s not in invalid]
        progress["automatic_completed"] = {
            k: v
            for k, v in progress.get("automatic_completed", {}).items()
            if k not in invalid
        }
        position = next(
            (i for i, s in enumerate(sequence) if s["id"] not in progress["completed"]),
            len(sequence),
        )
        if position != progress["stage_index"] or (
            position < len(sequence) and sequence[position]["id"] in invalid
        ):
            progress.update(streak=0, manual_streak=False)
        progress["stage_index"] = position
    profile["generation"] += 1
    from ..learning_profiles import save_profile

    save_profile(store, new, profile)
    for hand, values in flags.items():
        for i, flag in enumerate(values):
            if flag["learnt"]:
                mark(store, new, {**profile, "hand": hand}, i, True)
