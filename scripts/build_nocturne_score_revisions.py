"""Export three full MusicXML scores with selected Paderewski corrections.

Requires the exact cached first-edition MusicXML and Paderewski PDF. Writes
standalone unreviewed MusicXML and provenance, without opening a database.
"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from build_nocturne_edition_pilot import element


ROOT = Path(__file__).resolve().parents[1]
VOLUME = "paderewski_nocturnes.pdf"
DIVISIONS = 10080
PIECES = {
    "n9-1": ("Nocturne Op. 9 No. 1", "nocturne_op9_no1", 0, 85),
    "n9-2": ("Nocturne Op. 9 No. 2", "nocturne_op9_no2", 0, 34),
    "n72-1": ("Nocturne Op. 72 No. 1", "nocturne_op72_no1", 1, 57),
}

CORRECTIONS = {
    "n9-1": {
        "0": "Engrave the accompaniment pickup as a half rest and quarter rest.",
        "2–3, 10": "Restore the printed 11- and 22-eighth-note groups with exact timing.",
        "5": "Restore the upper A-flat tie across the three written noteheads and the final G-flat.",
        "73": "Restore three eighth-note triplets and one 20-note flourish across the two halves of the bar.",
    },
    "n9-2": {
        "2": "Restore the flat above and natural below the inverted turn.",
        "14, 22": "Restore B-flat and the D-flat in the second varied return.",
        "16": "Use ten ordinary thirty-seconds followed by a thirty-second triplet.",
        "26": "Remove the extra B-flat from the accompaniment dyad.",
        "32": "Restore the two pitches that vary the thirteenth group in the written cadenza.",
    },
    "n72-1": {
        "3": "Write the upper D-sharp as a single dotted half.",
        "35, 37": "Group the written runs of ten and eleven thirty-seconds.",
        "52–53": "Restore the half rest and single sustained whole D-sharp.",
        "55": "Restore the repeated chord attack by removing the extra ties.",
    },
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def duration(note, ticks, kind, dotted=False):
    note.find("duration").text = str(ticks)
    kind_node = note.find("type")
    kind_node.text = kind
    for dot in note.findall("dot"):
        note.remove(dot)
    if dotted:
        note.insert(list(note).index(kind_node) + 1, ET.Element("dot"))


def notations(note):
    node = note.find("notations")
    return node if node is not None else element(note, "notations")


def set_ties(note, *kinds):
    marks = notations(note)
    for parent, tag in ((note, "tie"), (marks, "tied")):
        for mark in parent.findall(tag):
            parent.remove(mark)
    index = list(note).index(note.find("duration")) + 1
    for offset, kind in enumerate(kinds):
        note.insert(index + offset, ET.Element("tie", type=kind))
        marks.insert(offset, ET.Element("tied", type=kind))


def set_pitch(note, step, alter, octave, accidental):
    pitch = note.find("pitch")
    pitch.clear()
    element(pitch, "step", step)
    element(pitch, "alter", alter)
    element(pitch, "octave", octave)
    old = note.find("accidental")
    if old is None:
        last = note.findall("dot") or [note.find("type")]
        note.insert(list(note).index(last[-1]) + 1, ET.Element("accidental"))
        old = note.find("accidental")
    old.text = accidental


def beam_sequence(notes, levels):
    for index, note in enumerate(notes):
        for beam in note.findall("beam"):
            note.remove(beam)
        marks = notations(note)
        position = list(note).index(marks)
        for level in range(1, levels + 1):
            beam = ET.Element("beam", number=str(level))
            beam.text = "begin" if index == 0 else "end" if index == len(notes) - 1 else "continue"
            note.insert(position + level - 1, beam)


def rhythmic_group(notes, kind, ticks, normal=None):
    for index, note in enumerate(notes):
        duration(note, ticks, kind)
        marks = notations(note)
        for old in marks.findall("tuplet"):
            marks.remove(old)
        for old in note.findall("time-modification"):
            note.remove(old)
        if normal is not None:
            position = next(i for i, node in enumerate(note)
                            if node.tag in {"stem", "staff", "beam", "notations"})
            tuplet = ET.Element("time-modification")
            element(tuplet, "actual-notes", len(notes))
            element(tuplet, "normal-notes", normal)
            element(tuplet, "normal-type", kind)
            note.insert(position, tuplet)
            if index == 0:
                element(marks, "tuplet", type="start", bracket="yes")
            if index == len(notes) - 1:
                element(marks, "tuplet", type="stop")
    beam_sequence(notes, 1 if kind == "eighth" else 3)


def scale_timing(tree, scale):
    for part in tree.findall("part"):
        for divisions in part.findall(".//divisions"):
            divisions.text = str(int(divisions.text) * scale)
        for measure in part.findall("measure"):
            for child in measure:
                for ticks in child.findall("duration"):
                    ticks.text = str(int(ticks.text) * scale)
                if child.tag == "direction" and child.find("offset") is not None:
                    offset = child.find("offset")
                    offset.text = str(int(offset.text) * scale)


def revised_op9_no1(tree, upper, lower):
    # Retain exact timing for the 11-based tuplets alongside the existing grid.
    scale_timing(tree, 11)
    quarter = DIVISIONS * 11
    first, second, _ = lower[0].findall("note")
    duration(first, 2 * quarter, "half")
    lower[0].remove(second)
    for number, skip, count in ((2, 2, 11), (3, 0, 22), (10, 2, 11)):
        notes = upper[number].findall("note")[skip:]
        if len(notes) != count:
            raise ValueError(f"Unexpected tuplet inventory in measure {number}")
        rhythmic_group(notes, "eighth", 3 * quarter // 11, count * 6 // 11)

    notes = upper[5].findall("note")
    duration(notes[0], 3 * quarter, "half", dotted=True)
    duration(notes[1], 2 * quarter, "half")
    set_ties(notes[1], "stop", "start")
    last = notes[2]
    last.remove(last.find("rest"))
    pitch = ET.Element("pitch")
    element(pitch, "step", "A")
    element(pitch, "alter", -1)
    element(pitch, "octave", 5)
    last.insert(0, pitch)
    set_ties(last, "stop")
    # The final G-flat shares the upper voice with the tied eighth note.
    bottom_final = notes[-1]
    upper[5].remove(bottom_final)
    bottom_final.find("voice").text = notes[0].findtext("voice")
    upper[5].insert(list(upper[5]).index(last) + 1, bottom_final)
    beam_sequence([last, bottom_final], 1)

    run = upper[73].findall("note")
    if len(run) != 29:
        raise ValueError("Unexpected inventory in Op. 9 No. 1 measure 73")
    for start in (0, 3, 6):
        rhythmic_group(run[start:start + 3], "eighth", quarter // 3, 2)
    rhythmic_group(run[9:], "eighth", 3 * quarter // 20, 6)


def revised_op9_no2(_tree, upper, lower):
    turn = upper[2].find(".//inverted-turn")
    ornaments = upper[2].find(".//ornaments")
    position = list(ornaments).index(turn) + 1
    for side, value in (("above", "flat"), ("below", "natural")):
        mark = ET.Element("accidental-mark", placement=side)
        mark.text = value
        ornaments.insert(position, mark)
        position += 1
    set_pitch(upper[14].findall("note")[12], "B", -1, 5, "flat")
    notes = upper[22].findall("note")
    set_pitch(notes[9], "D", -1, 6, "flat")
    set_pitch(notes[13], "B", -1, 5, "flat")
    run = upper[16].findall("note")[3:16]
    rhythmic_group(run[:10], "32nd", DIVISIONS // 8)
    rhythmic_group(run[10:], "32nd", DIVISIONS // 12, 2)
    beam_sequence(run, 3)
    # At the start of the third accompaniment group the second attack is a dyad.
    accompaniment = lower[26].findall("note")
    extra = accompaniment[16]
    if extra.find("chord") is None or extra.findtext("pitch/step") != "B":
        raise ValueError("Unexpected extra chord member in Op. 9 No. 2 measure 26")
    lower[26].remove(extra)
    run = upper[32].findall("note")
    set_pitch(run[54], "D", 0, 7, "natural")
    set_pitch(run[55], "C", 0, 7, "natural")


def revised_op72_no1(tree, upper, _lower):
    scale_timing(tree, 11)
    quarter = DIVISIONS * 11
    first, continuation, *_ = upper[3].findall("note")
    duration(first, 3 * quarter, "half", dotted=True)
    set_ties(first)
    upper[3].remove(continuation)
    rhythmic_group(upper[35].findall("note")[-10:], "32nd", quarter // 10, 8)
    rhythmic_group(upper[37].findall("note")[2:13], "32nd", quarter // 11, 8)
    first, second = [note for note in upper[52].findall("note")
                     if note.find("rest") is not None][:2]
    duration(first, 2 * quarter, "half")
    upper[52].remove(second)
    first, continuation, *_ = upper[53].findall("note")
    duration(first, 4 * quarter, "whole")
    set_ties(first)
    upper[53].remove(continuation)
    for note in upper[55].findall("note"):
        set_ties(note)


REVISIONS = {
    "n9-1": revised_op9_no1,
    "n9-2": revised_op9_no2,
    "n72-1": revised_op72_no1,
}


def rebuild(data_dir, output):
    inventory = json.loads((ROOT / "data/reviewed_page_links.json").read_text())
    pdf_sha = inventory["volumes"][VOLUME]
    if sha256((data_dir / "scores" / VOLUME).read_bytes()) != pdf_sha:
        raise ValueError("The cached Paderewski scan differs from the reviewed edition")
    exports = {}
    for work in inventory["works"]:
        piece = work["piece_id"]
        if piece not in PIECES:
            continue
        title, stem, first, last = PIECES[piece]
        source = work["references"][0]
        original = (data_dir / "references" / source["filename"]).read_bytes()
        if sha256(original) != source["sha256"]:
            raise ValueError(f"{title}: the original MusicXML has changed")
        tree = ET.fromstring(original)
        parts = [{int(measure.get("number")): measure for measure in part.findall("measure")}
                 for part in tree.findall("part")]
        if len(parts) != 2 or any(list(part) != list(range(first, last + 1)) for part in parts):
            raise ValueError(f"{title}: unexpected measure or staff inventory")
        REVISIONS[piece](tree, *parts)
        label = f"{title} — selected Paderewski corrections"
        tree.find("work/work-title").text = label
        tree.find("movement-title").text = label
        metadata = tree.find("identification/miscellaneous")
        field = ET.SubElement(metadata, "miscellaneous-field", name="revision-scope")
        field.text = ("Unreviewed digital score with selected corrections against the Paderewski scan. "
                      "Other measures retain NIFC first-edition conversion data.")
        ET.indent(tree, space="  ")
        score = ET.tostring(tree, encoding="utf-8", xml_declaration=True)
        name = stem + "_score_revision.musicxml"
        exports[piece] = {
            "file": name,
            "score_sha256": sha256(score),
            "grade": "Unreviewed digital score",
            "base_reference": source,
            "paderewski_comparison": {"filename": VOLUME, "sha256": pdf_sha,
                                     "pdf_pages": work["reviewed_range"]},
            "measure_entries": last - first + 1,
            "corrections_by_printed_measure": CORRECTIONS[piece],
        }
        output.mkdir(parents=True, exist_ok=True)
        (output / name).write_bytes(score)
    (output / "revision_manifest.json").write_text(json.dumps(exports, indent=2) + "\n")
    return exports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "output/nocturne-score-revisions")
    args = parser.parse_args()
    for revised in rebuild(args.data_dir, args.output).values():
        print(args.output / revised["file"])
