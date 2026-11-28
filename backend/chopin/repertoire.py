"""A copyable summary of saved repertoire evidence on Linux."""

import re
from datetime import datetime, timezone
from html import escape

from .assessment import piece_assessment
from .learning import desktop_lesson
from .learning_definition import BUNDLES, HAND_LABELS, HANDS, stages
from .learning_profiles import load_profile
from .learning_transfer import chunk_flags
from .platform.files import staging_path
from .progress import piece_time

REPERTOIRE_INTENTS = {'Maintaining', 'Resting', 'Review'}
FUTURE_INTENTS = {'Next', 'Planned', 'Dream'}


def _text(value):
    return re.sub(r'([\\`*_\[\]~|])', r'\\\1', escape(' '.join(value.split()), quote=False))


def _learning_evidence(store, piece_id):
    if piece_id not in BUNDLES:
        return []
    bundle = desktop_lesson(piece_id)
    profile = load_profile(store, bundle)
    chunks = profile['chunks']
    sequence = stages(chunks, bundle)
    progress_by_hand = {**profile['hand_progress'], profile['hand']: profile}
    lines = []
    for hand in HANDS:
        progress = progress_by_hand.get(hand, {})
        completed = set(progress.get('completed', []))
        flags = chunk_flags(store, bundle, {**profile, 'hand': hand})
        manual = [str(c['start']) if c['start'] == c['end'] else f"{c['start']}–{c['end']}"
                  for c, flag in zip(chunks, flags) if flag['learnt']]
        hidden = sum(stage['kind'] == 'hidden' and stage['id'] in completed for stage in sequence)
        count = sum(stage['id'] in completed for stage in sequence)
        if count or manual:
            details = [f'{count}/{len(sequence)} routine stages, {hidden}/{len(chunks)} hidden chunk stages']
            if manual:
                details.append(f"manually marked learnt (mm. {', '.join(manual)})")
            lines.append(f"  - Learning ({HAND_LABELS[hand]}) · {' · '.join(details)}")
    return lines


def write_summary(store):
    """Replace the previous summary using saved data and current evidence."""
    personal, other = [], []
    pieces = store.query("""SELECT id, composer, title, opus, musical_key, intent,
        practice_status, mastery, forgotten, notes FROM pieces ORDER BY composer, title, opus, id""")
    for piece in pieces:
        piece_id = piece['id']
        intent = piece['intent']
        if intent == 'To explore':
            intent = piece['practice_status'] or intent
        notes = (piece['notes'] or '').strip()
        self_assessed = piece['mastery'] is not None or piece['forgotten'] or intent in REPERTOIRE_INTENTS
        learning = _learning_evidence(store, piece_id)
        analysis = piece_assessment(store, piece_id)
        whole = analysis['automatic_level']
        if not (self_assessed or learning or whole or intent == 'Learning'
                or (notes and intent not in FUTURE_INTENTS)):
            continue

        catalogue = piece['opus']
        if catalogue[:1].isdigit():
            catalogue = f'Op. {catalogue}'
        label = ' · '.join(_text(piece_text) for piece_text in (
            piece['composer'], piece['title'], catalogue, piece['musical_key']) if piece_text)
        details = [_text(intent)]
        if piece['mastery'] is not None:
            details.append(f"self-assessed {piece['mastery']:g}/3")
        if piece['forgotten']:
            details.append('largely forgotten')
        seconds = piece_time(store, piece_id)
        if seconds:
            minutes = seconds / 60
            details.append(f'{minutes:.1f} min recorded' if minutes >= .1 else '<0.1 min recorded')
        entry = [f"- **{label}** · {' · '.join(details)}"]
        if notes:
            entry.append(f'  - Notes · {_text(notes)}')
        latest = analysis['latest_performance']
        if latest:
            assessment = latest['assessment'] or {}
            pitch = assessment.get('precision_score')
            detail = 'no saved pitch score'
            if pitch is not None:
                quality = assessment.get('reference_quality')
                detail = f'{pitch:g}% pitch score'
                if quality:
                    detail += f' ({quality} reference)'
            entry.append(f"  - Latest current analysis ({latest['performed'][:10]}) · {detail}")
        if whole:
            level = whole['assessment']['piece_level']
            entry.append(f"  - Whole-piece technical pitch level ({whole['performed'][:10]}) · {level}")
        (personal if self_assessed else other).extend(entry + learning)

    lines = ['# My repertoire', '', f'Updated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.',
             '', 'Pitch scores describe alignment to a reference. Learning counts follow the saved routine, '
             'including manual advances and both-hands credit inherited by either hand.']
    for heading, entries in (('Personal repertoire', personal), ('Other repertoire evidence', other)):
        if entries:
            lines.extend(['', f'## {heading}', '', *entries])
    if not personal and not other:
        lines.extend(['', 'No repertoire evidence saved yet.'])

    target = store.root / 'exports' / 'my-repertoire.md'
    with staging_path(store.files, target) as staged:
        with staged.open('w', encoding='utf-8') as stream:
            stream.write('\n'.join(lines) + '\n')
            store.files.sync(stream)
        store.files.replace(staged, target)
        store.files.sync_directory(target.parent)
