"""Immediate phone Practice feedback using shared performance and recognition."""

from statistics import mean
from collections import Counter

from .certification_matching import written_attacks
from .learning_definition import lesson
from .performance import groups, performance_notes
from .recognition import Recognizer


def practice_recognizer(source):
    references = []
    for piece, entry in source.entries.items():
        # Synthetic uniform positions retain attack order and grouping only.
        # They carry no claim about score or performance durations.
        notes = [{'onset': float(index), 'pitch': note['pitch'], 'measure': position[0]}
                 for index, (position, chord) in enumerate(written_attacks(lesson(piece), entry['corrections']))
                 for note in chord]
        references.append({'id': piece, 'piece_id': piece, 'notes': notes,
                           'quality': 'provisional'})
    return Recognizer(references)


def analyse(recognizer, events, *, live=False):
    diagnostics = Counter()
    notes = performance_notes(events, diagnostics)
    # Bound the alignment cost independently of the full captured take.
    excerpt = notes[-240:] if live else notes[:1600]
    match = recognizer.match(excerpt, edges=False)
    summary = {'piece': match.get('piece_id'), 'label': match['label'], 'similarity': match['confidence'],
               'notes': len(notes), 'velocity': round(mean(n['velocity'] for n in notes), 1) if notes else None,
               'resolution': dict(diagnostics), 'excerpt': len(excerpt)}
    if live:
        return summary
    differences = []
    if match.get('reference_id') and not match.get('location_ambiguous') and match['confidence'] >= .72:
        ref = next(ref for ref in recognizer.references if ref['id'] == match['reference_id'])
        played = groups(excerpt)
        for left, right in match['pairs']:
            actual, expected = played[left], ref['groups'][right]
            if actual['pitches'] != expected['pitches']:
                differences.append({'measure': expected['measure'],
                                    'missing': sorted(expected['pitches'] - actual['pitches']),
                                    'extra': sorted(actual['pitches'] - expected['pitches'])})
    summary['differences'] = differences[:24]
    summary['recommendation'] = (
        'Check the indicated passages slowly against your printed edition.' if differences else
        'Record a short, uninterrupted passage and choose its Learning chunk for a pitch-order check.' if notes else
        'Play a short passage to collect MIDI evidence.')
    return summary
