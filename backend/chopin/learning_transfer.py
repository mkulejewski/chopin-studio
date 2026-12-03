"""Portable manual Learning evidence with explicit, causally ordered decisions."""

from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import uuid

from .learning_definition import BUNDLES, HANDS, lesson
from .learning_profiles import load_profile

SCHEMA = 'chopin-learning-progress-v1'
MAX_BYTES = 4 * 1024 * 1024
MAX_CHANGES = 16000
KEY = 'learning_manual_changes_v1'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def correction_snapshot(rules):
    fields = ('note_id', 'action', 'pitch', 'spelling', 'staff', 'measure', 'original_pitch')
    return sorted(({k: rule.get(k) for k in fields} for rule in rules), key=lambda rule: rule['note_id'])


def _reference_content(bundle):
    fields = ('piece_id', 'revision', 'source', 'measures', 'ornaments', 'key_fifths')
    return digest({k: bundle.get(k) for k in fields})


@lru_cache(maxsize=16)
def _packaged_reference(piece):
    return _reference_content(lesson(piece))


def reference_fingerprint(bundle, corrections):
    piece = bundle['piece_id']
    content = _packaged_reference(piece) if piece in BUNDLES and bundle is lesson(piece) else _reference_content(bundle)
    return digest([content, correction_snapshot(corrections)])


def identity(bundle, profile, chunk, hand, fingerprint=None):
    section = bundle['sections'][chunk['section']]
    scope = {k: section[k] for k in ('start', 'end')}
    bounds = {k: chunk[k] for k in ('start', 'end')}
    return {'piece': bundle['piece_id'], 'revision': bundle['revision'],
            'reference': fingerprint or reference_fingerprint(bundle, profile['corrections']),
            'chunk': digest([bundle['piece_id'], scope, bounds]), **bounds,
            'section': scope, 'hand': hand}


def heads(changes):
    parents = {parent for change in changes for parent in change['parents']}
    return [change for change in changes if change['id'] not in parents]


def group_by_flag(changes):
    groups = defaultdict(list)
    for change in changes:
        groups[digest(change['target'])].append(change)
    return groups


def device_id(store):
    with store.transaction():
        ident = store.setting('learning_device_id')
        if ident is None:
            ident = uuid.uuid4().hex
            store.set_setting('learning_device_id', ident)
        return ident


def new_change(store, target, learnt, previous):
    return {'id': uuid.uuid4().hex, 'device': device_id(store), 'at': utc_now(),
            'target': target, 'learnt': learnt, 'parents': sorted(c['id'] for c in previous)}


def chunk_flags(store, bundle, profile, *, recalled=(), include_relearning=False):
    changes = [c for c in store.setting(KEY, []) if c['target']['piece'] == bundle['piece_id']
               and c['target']['hand'] == profile['hand']]
    grouped = group_by_flag(changes)
    fingerprint = reference_fingerprint(bundle, profile['corrections'])
    stale = [c['target'] for group in grouped.values() for c in heads(group) if c['learnt']]
    flags = []
    for index, chunk in enumerate(profile['chunks']):
        target = identity(bundle, profile, chunk, profile['hand'], fingerprint)
        current = heads(grouped.get(digest(target), []))
        learnt = all(c['learnt'] for c in current) if current else index in recalled
        flags.append({'learnt': learnt,
                      'review': not current and not learnt and any(c != target and c['start'] <= chunk['end']
                                                    and c['end'] >= chunk['start'] for c in stale)})
        if include_relearning and index in recalled and current and not learnt:
            flags[-1]['relearning'] = digest(sorted(change['id'] for change in current))
    return flags


def mark(store, bundle, profile, index, learnt):
    if type(index) is not int or not 0 <= index < len(profile['chunks']) or type(learnt) is not bool:
        raise ValueError('Choose a chunk and a learnt status.')
    target = identity(bundle, profile, profile['chunks'][index], profile['hand'])
    with store.transaction():
        changes = store.setting(KEY, [])
        current = heads([change for change in changes if change['target'] == target])
        if current and all(change['learnt'] == learnt for change in current):
            return
        if len(changes) >= MAX_CHANGES:
            raise ValueError('The Learning progress change limit has been reached.')
        changes.append(new_change(store, target, learnt, current))
        _save_changes(store, changes)


def _save_changes(store, changes):
    if len(changes) > MAX_CHANGES or len(json.dumps(changes).encode()) > MAX_BYTES - 1024:
        raise ValueError('The Learning progress file limit has been reached.')
    store.set_setting(KEY, changes)


def export_progress(store, platform):
    with store.transaction():
        return {'schema': SCHEMA, 'exported_at': utc_now(), 'application': platform,
                'device': device_id(store), 'changes': store.setting(KEY, [])}


def validate(doc):
    if (not isinstance(doc, dict) or set(doc) != {'schema', 'exported_at', 'application', 'device', 'changes'}
            or doc['schema'] != SCHEMA or not isinstance(doc['changes'], list) or len(doc['changes']) > MAX_CHANGES):
        raise ValueError('Unsupported Learning progress document.')
    if len(json.dumps(doc).encode()) > MAX_BYTES:
        raise ValueError('Learning progress document is too large.')

    def hex_id(value, length):
        return isinstance(value, str) and len(value) == length and all(c in '0123456789abcdef' for c in value)

    def bounded_text(value):
        return isinstance(value, str) and 0 < len(value) <= 120 and value.isprintable()

    def bounds(value):
        return all(type(value[k]) is int for k in ('start', 'end')) and 0 <= value['start'] <= value['end'] <= 10000

    if not all(bounded_text(doc[k]) for k in ('exported_at', 'application')) or not hex_id(doc['device'], 32):
        raise ValueError('Invalid Learning progress metadata.')
    seen = {}
    for change in doc['changes']:
        if not isinstance(change, dict) or set(change) != {'id', 'device', 'at', 'target', 'learnt', 'parents'}:
            raise ValueError('Invalid Learning progress change.')
        target = change['target']
        section = target.get('section') if isinstance(target, dict) else None
        if (not isinstance(target, dict) or set(target) != {'piece', 'revision', 'reference', 'chunk', 'start', 'end', 'section', 'hand'}
                or not all(bounded_text(target[k]) for k in ('piece', 'revision'))
                or target['hand'] not in HANDS or not hex_id(target['chunk'], 64) or not hex_id(target['reference'], 64)
                or not isinstance(section, dict) or set(section) != {'start', 'end'}
                or not bounds(section) or not bounds(target) or not section['start'] <= target['start'] <= target['end'] <= section['end']
                or not hex_id(change['id'], 32) or change['id'] in seen or not hex_id(change['device'], 32)
                or not bounded_text(change['at']) or type(change['learnt']) is not bool
                or not isinstance(change['parents'], list) or len(change['parents']) > MAX_CHANGES
                or any(not hex_id(parent, 32) or seen.get(parent) != target for parent in change['parents'])
                or len(set(change['parents'])) != len(change['parents'])):
            raise ValueError('Invalid Learning progress identity or change ancestry.')
        seen[change['id']] = target


def merge_progress(store, doc, *, pieces=BUNDLES, token=None, decisions=None, load_lesson=lesson):
    """Preview without writes, then atomically apply only compatible changes."""
    validate(doc)
    with store.transaction():
        existing = store.setting(KEY, [])
        known = {c['id']: c for c in existing}
        identities = set()
        for piece in pieces:
            bundle = load_lesson(piece)
            profile = load_profile(store, bundle)
            fingerprint = reference_fingerprint(bundle, profile['corrections'])
            identities.update(digest(identity(bundle, profile, chunk, hand, fingerprint))
                              for chunk in profile['chunks'] for hand in HANDS)
        incoming, incompatible = [], {}
        for change in doc['changes']:
            if change['id'] in known and change != known[change['id']]:
                raise ValueError('A change identifier has different contents on this device.')
            key = digest(change['target'])
            if key not in identities:
                incompatible[key] = change['target']
            elif change['id'] not in known:
                incoming.append(change)
        merged = existing + incoming
        preview_token = digest([existing, doc, sorted(identities)])
        conflicts = {}
        for key, group in group_by_flag(merged).items():
            current = heads(group)
            if len({c['learnt'] for c in current}) > 1:
                conflicts[key] = current
        preview = {'token': preview_token, 'compatible': len(incoming),
                   'incompatible': list(incompatible.values()),
                   'conflicts': [{'key': key, 'target': group[0]['target'],
                                  'choices': [{k: c[k] for k in ('device', 'learnt', 'at')} for c in group]}
                                 for key, group in conflicts.items()]}
        if token is None:
            return preview
        if token != preview_token:
            raise ValueError('Learning changed after preview. Preview the file again.')
        if not isinstance(decisions, dict) or set(decisions) != set(conflicts) or any(type(v) is not bool for v in decisions.values()):
            raise ValueError('Choose a learnt status for each conflict before merging.')
        if len(merged) + len(conflicts) > MAX_CHANGES:
            raise ValueError('The merged progress exceeds the Learning progress change limit.')
        for key, group in conflicts.items():
            merged.append(new_change(store, group[0]['target'], decisions[key], group))
        if incoming or conflicts:
            _save_changes(store, merged)
        return preview
