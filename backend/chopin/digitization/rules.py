"""Locate personal Learning rules by edition, measure, staff, beat and pitch."""

from collections import defaultdict
from fractions import Fraction
from xml.etree import ElementTree as ET

from ..learning import desktop_lesson
from ..learning_definition import BUNDLES
from ..learning_profiles import load_profile


def related_rules(store, job, xml):
    piece = job["piece_id"]
    bundle = store.setting("studio_lesson_" + piece) or (
        desktop_lesson(piece) if piece in BUNDLES else None
    )
    if not bundle:
        return []
    profile = load_profile(store, bundle)
    rules = [
        {**r, "kind": kind}
        for kind, key in (
            ("Personal rule", "variants"),
            ("Learning reference correction", "corrections"),
        )
        for r in profile[key]
    ]
    if not rules:
        return []
    targets = {}
    for m in bundle["measures"]:
        for staff, groups in enumerate(m["staves"], 1):
            for i, (beat, pitches) in enumerate(groups):
                for n, pitch in enumerate(pitches):
                    targets[f"m{m['number']}:s{staff}:g{i}:n{n}"] = (
                        str(m["number"]),
                        str(staff),
                        Fraction(beat),
                        pitch,
                    )
    locations = defaultdict(list)
    parts = ET.fromstring(xml).findall("part")
    if len(parts) == 1 and bundle["source"]["pdf_sha256"] == job["pdf_sha256"]:
        divisions = 1
        for bar in parts[0].findall("measure"):
            cursor = previous = Fraction(0)
            for node in bar:
                if node.tag == "attributes":
                    divisions = int(node.findtext("divisions", divisions))
                duration = Fraction(node.findtext("duration", "0")) / divisions
                if node.tag == "backup":
                    cursor -= duration
                if node.tag == "forward":
                    cursor += duration
                if node.tag != "note":
                    continue
                chord = node.find("chord") is not None
                onset = previous if chord else cursor
                if not chord:
                    previous = onset
                    if node.find("grace") is None:
                        cursor += duration
                step = node.findtext("pitch/step")
                if step:
                    pitch = (
                        12 * (int(node.findtext("pitch/octave")) + 1)
                        + "C D EF G A B".index(step)
                        + Fraction(node.findtext("pitch/alter", "0"))
                    )
                    locations[
                        (bar.get("number"), node.findtext("staff", "1"), onset)
                    ].append((pitch, node.get("id")))
    for rule in rules:
        target = targets.get(rule["note_id"])
        matches = locations.get(target[:3], []) if target else []
        candidates = [(p, n) for p, n in matches if p == target[3]] if target else []
        if not candidates and len(matches) == 1:
            candidates = matches
        rule["event_id"] = candidates[0][1] if len(candidates) == 1 else None
        rule["relation"] = (
            "Needs occurrence mapping"
            if len(candidates) != 1
            else "Candidate matches replacement"
            if rule["action"] == "replace" and candidates[0][0] == rule.get("pitch")
            else "Original pitch matches"
            if candidates[0][0] == target[3]
            else "Different candidate pitch"
        )
    return rules
