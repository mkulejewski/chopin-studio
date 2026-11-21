"""Synthetic mobile capture, edition gates and cross-host progress contracts."""

import json
from pathlib import Path
import sqlite3
import xml.etree.ElementTree as ET

import mido
import pytest

from chopin.learning_definition import lesson
from chopin.learning_matching import reference_groups
from chopin.learning_transfer import export_progress, mark, merge_progress, reference_fingerprint
from chopin.mobile_content import MobileSource, approve, approved_entry, descriptor, development_manifest, manifest, validate_entry
from chopin.mobile_studio import MobileStudio
from chopin.score_certification import ScoreCertification
from chopin.certification_matching import written_attacks
from chopin.recorder import Recorder
from chopin.store import Store

PIECE = 'e25-1'


def approved_snapshot(piece=PIECE):
    bundle = lesson(piece)
    attacks = sum(len(notes) for _, notes in written_attacks(bundle))
    evidence = {'status': 'approved', 'take': 'synthetic-test-fixture', 'at': '2026-01-01', 'matched': attacks}
    return manifest([descriptor(bundle, [], evidence)])


def send_assignment(studio, target):
    for staff in reference_groups(studio.current.lesson(), target['start'], target['end'], hand=studio.current.profile()['hand']):
        for group in staff:
            for note in group['notes']:
                studio.recorder.receive(mido.Message('note_on', note=note['pitch'], velocity=80))
                studio.recorder.receive(mido.Message('note_off', note=note['pitch'], velocity=47))


def merge(store, document, decisions=None):
    preview = merge_progress(store, document)
    return merge_progress(store, document, token=preview['token'], decisions=decisions or {})


def test_mobile_manifest_rejects_changed_edition_incomplete_coverage_or_approval():
    doc = development_manifest()
    assert MobileSource(doc).certified == set()
    assert MobileSource(approved_snapshot()).certified == {PIECE}
    for field, value in [('coverage', [0, 1]), ('revision', 'obsolete'), ('fingerprint', 'different')]:
        entry = {**doc['lessons'][0], field: value}
        with pytest.raises(ValueError, match='does not match'):
            MobileSource(manifest([entry]))
    approved = approved_snapshot()['lessons'][0]
    approved['approval']['matched'] -= 1
    with pytest.raises(ValueError, match='every expected attack'):
        MobileSource(manifest([approved]))


def test_phone_uses_authoritative_attempts_and_never_restores_recording(tmp_path):
    studio = MobileStudio(tmp_path, approved_snapshot())
    studio.foreground = True
    studio.recorder.set_device_connected(True)
    studio.dispatch('workspace', {'value': 'learning'})
    studio.dispatch('continue', {'enabled': False})
    starter = studio.dispatch('hand', {'hand': 'right'})
    for _ in range(starter['config']['visible']):
        state = studio.dispatch('start', {})
        send_assignment(studio, state['target'])
        result = studio.dispatch('finish', {})
        assert result['latest']['passed']
    assert result['target']['kind'] == 'hidden'
    assert 'visible' in next(iter(studio.current.profile()['automatic_completed']))
    state = studio.dispatch('start', {})
    assert not state['score_visible'] and state['latest'] is None
    with pytest.raises(ValueError, match='concealed'):
        studio.dispatch('score', {'target_id': state['target']['id'], 'hand': 'right'})
    state = studio.dispatch('peek', {})
    assert state['active']['assisted'] and state['score_visible']
    send_assignment(studio, state['target'])
    state = studio.dispatch('finish', {})
    assert state['latest']['assisted'] and not state['latest']['passed']
    assert state['progress']['completed'] == 1
    assert studio.volatile.query('SELECT result FROM learning_attempts')
    studio.dispatch('manual', {'chunk': 0, 'learnt': True})
    studio.dispatch('workspace', {'value': 'practice'})
    studio.dispatch('practice_start', {})
    studio.recorder.receive(mido.Message('control_change', control=88, value=23))
    studio.recorder.receive(mido.Message('note_on', note=60, velocity=80))
    studio.recorder.receive(mido.Message('note_off', note=60, velocity=19))
    current = studio.dispatch('practice_finish', {})['practice']
    assert current['notes'] == 1 and current['resolution']['paired_prefixes'] == 1
    studio.close()

    files = [p for p in tmp_path.rglob('*') if p.is_file()]
    assert files == [tmp_path / 'studio.sqlite3']
    with sqlite3.connect(files[0]) as db:
        assert db.execute('SELECT COUNT(*) FROM sessions').fetchone() == (0,)
        assert db.execute('SELECT COUNT(*) FROM learning_attempts').fetchone() == (0,)
    reopened = MobileStudio(tmp_path, approved_snapshot())
    assert not reopened.volatile.query('SELECT * FROM sessions')
    state = reopened.dispatch('state', {})
    assert state['practice'] is None and state['latest'] is None
    assert state['progress']['completed'] == 1 and state['flags'][0]['learnt']
    reopened.close()


def test_provisional_and_capture_overflow_cannot_advance(tmp_path):
    studio = MobileStudio(tmp_path / 'dev', development_manifest(), event_limit=10)
    studio.foreground = True
    studio.recorder.set_device_connected(True)
    studio.dispatch('workspace', {'value': 'learning'})
    state = studio.dispatch('start', {})
    send_assignment(studio, state['target'])
    result = studio.dispatch('finish', {})['latest']
    assert not result['passed'] and not result['capture_ok']
    assert studio.dispatch('state', {})['progress']['completed'] == 0
    studio.close()


@pytest.mark.parametrize('piece', ['e25-1', 'p53', 'n15-1'])
@pytest.mark.parametrize('hand', ['both', 'right', 'left'])
def test_phone_notation_matches_selected_attack_spelling_and_staff(tmp_path, piece, hand):
    studio = MobileStudio(tmp_path, development_manifest())
    studio.dispatch('select', {'piece': piece})
    studio.dispatch('workspace', {'value': 'learning'})
    studio.dispatch('hand', {'hand': hand})
    state = studio.dispatch('browse', {'chunk': 0})
    target = state['target']
    scores = studio.dispatch('score', {'target_id': target['id'], 'hand': hand})
    assert [score['number'] for score in scores] == list(range(target['start'], target['end'] + 1))
    rows = {measure['number']: measure for measure in lesson(piece)['measures']}
    staves = [0, 1] if hand == 'both' else [0] if hand == 'right' else [1]
    for result in scores:
        xml = ET.fromstring(result['xml'])
        assert xml.findtext('.//staves') == str(len(staves))
        assert xml.find('.//senza-misura') is not None
        for render_index, staff in enumerate(staves, 1):
            notes = [n for n in xml.findall('.//note') if n.findtext('staff') == str(render_index) and n.find('pitch') is not None and n.find('notehead') is None]
            expected = [note for attack in rows[result['number']]['spellings'][staff] for note in attack]
            assert [(n.findtext('pitch/step'), int(n.findtext('pitch/alter')), int(n.findtext('pitch/octave'))) for n in notes] == [
                (note['step'], note['alter'], note['octave']) for note in expected]
            assert sum(n.find('chord') is not None for n in notes) == sum(len(group) - 1 for group in rows[result['number']]['spellings'][staff])
    studio.close()


def test_progress_roundtrip_conflict_and_incompatible_chunk_are_atomic(tmp_path):
    desktop = Store(tmp_path / 'desktop')
    phone = MobileStudio(tmp_path / 'phone', development_manifest())
    bundle = phone.current.lesson()
    desktop.execute("INSERT INTO sessions(id,name,started,status) VALUES('existing','Keep me','2026','saved')")
    phone.dispatch('manual', {'chunk': 0, 'learnt': True})
    android = phone.dispatch('export', {})
    assert android['application'] == 'chopin-studio-android'
    assert 'midi' not in json.dumps(android).lower()
    assert merge(desktop, android)['compatible'] == 1
    assert merge(desktop, android)['compatible'] == 0

    phone.dispatch('manual', {'chunk': 0, 'learnt': False})
    for val in (False, True):
        mark(desktop, bundle, phone.current.profile(), 0, val)
    # An independent right-hand mark on Linux survives the both-hands conflict.
    mark(desktop, bundle, {**phone.current.profile(), 'hand': 'right'}, 0, True)
    linux = export_progress(desktop, 'chopin-studio-linux')
    preview = phone.dispatch('import', {'document': linux})
    assert len(preview['conflicts']) == 1
    key = preview['conflicts'][0]['key']
    with pytest.raises(ValueError, match='each conflict'):
        phone.dispatch('import', {'document': linux, 'token': preview['token'], 'decisions': {}})
    assert not phone.dispatch('state', {})['flags'][0]['learnt']
    phone.dispatch('import', {'document': linux, 'token': preview['token'], 'decisions': {key: False}})
    assert phone.dispatch('progress', {})['right']['flags'][0]['learnt']
    assert not phone.dispatch('progress', {})['left']['flags'][0]['learnt']
    assert phone.dispatch('state', {})['progress']['completed'] == 0
    merge(desktop, phone.dispatch('export', {}))
    assert desktop.query('SELECT id FROM sessions') == [{'id': 'existing'}]

    unrelated = Store(tmp_path / 'incompatible')
    profile = phone.current.profile()
    edited = [dict(chunk) for chunk in profile['chunks']]
    edited[0]['end'] -= 1
    edited[1]['start'] -= 1
    mark(unrelated, bundle, {**profile, 'chunks': edited}, 0, True)
    doc = export_progress(unrelated, 'chopin-studio-linux')
    preview = phone.dispatch('import', {'document': doc})
    assert len(preview['incompatible']) == 1 and preview['compatible'] == 0
    doc['changes'][0]['target']['revision'] += '-old'
    assert len(phone.dispatch('import', {'document': doc})['incompatible']) == 1
    phone.close()


def test_approval_demands_exact_source_and_explicit_full_score_comparison(tmp_path, monkeypatch):
    from chopin.learning_source import LearningSource
    from types import SimpleNamespace
    import threading

    store = Store(tmp_path)
    recorder = Recorder(store)
    certification = ScoreCertification(store, recorder, threading.RLock())
    monkeypatch.setattr(LearningSource, 'status', lambda *_: (True, 'Synthetic edition'))
    with pytest.raises(ValueError, match='no compatible'):
        approved_entry(store, PIECE)
    stub = SimpleNamespace(shutting_down=False, simulation=SimpleNamespace(running=False))
    certification.start(PIECE, stub, start_measure=1, end_measure=1)
    _, ident = certification.active
    certification.stop(PIECE, ident)
    with pytest.raises(ValueError, match='full-score'):
        approve(certification, PIECE, ident)

    certification.start(PIECE, stub)
    _, ident = certification.active
    certification.stop(PIECE, ident)
    bundle = lesson(PIECE)
    exemplar = approved_snapshot()['lessons'][0]
    review = {'measures': [{'number': n} for n in exemplar['coverage']], 'pause_endpoint': None,
              'matched_count': exemplar['approval']['matched'], 'missing_count': 0, 'extra_count': 1}
    monkeypatch.setattr(certification, 'review', lambda *_: review)
    with pytest.raises(ValueError, match='pitch discrepancies'):
        approve(certification, PIECE, ident)
    review['extra_count'] = 0
    entry = approve(certification, PIECE, ident)
    assert entry['approval']['take'] == ident
    assert approved_entry(store, PIECE)['fingerprint'] == reference_fingerprint(bundle, [])
    certification.undo_take(PIECE, ident)
    with pytest.raises(ValueError, match='no compatible'):
        approved_entry(store, PIECE)
    assert validate_entry(lesson(PIECE), entry)
    store.db.close()


def test_mobile_process_death_does_not_restore_an_active_take(tmp_path):
    import os
    import subprocess
    import sys

    package = str(Path(__file__).resolve().parents[1] / 'backend')
    subprocess.run([sys.executable, '-c', '''
import os, sys, mido
from chopin.mobile_content import development_manifest
from chopin.mobile_studio import MobileStudio
app = MobileStudio(sys.argv[1], development_manifest())
app.dispatch('manual', {'chunk': 0, 'learnt': True})
app.foreground = True
app.recorder.set_device_connected(True)
app.dispatch('workspace', {'value': 'practice'})
app.dispatch('practice_start', {})
app.recorder.receive(mido.Message('note_on', note=75, velocity=81))
assert app.recorder.batch
os._exit(0)
''', str(tmp_path)], env={**os.environ, 'PYTHONPATH': package}, check=True, timeout=20)
    studio = MobileStudio(tmp_path, development_manifest())
    state = studio.dispatch('state', {})
    assert state['capture']['active'] is None and state['practice'] is None
    assert state['flags'][0]['learnt']
    assert not studio.volatile.query('SELECT * FROM sessions')
    assert not studio.persistent.query('SELECT * FROM sessions')
    assert not (tmp_path / 'sessions').exists()
    studio.close()


def test_decoder_loss_invalidates_foreground_capture_fence():
    from types import SimpleNamespace
    from threading import Event
    from chopin.mobile_midi import AndroidInput

    invalid = SimpleNamespace(bytes=[0x90, 0xFF, 0x7F], nanos=1)
    acknowledged = Event()
    reported = Event()
    stream = SimpleNamespace(next=lambda: invalid, error=lambda: None, complete=acknowledged.set,
                             close=lambda: None, flush=lambda: True)
    driver = AndroidInput(SimpleNamespace(open=lambda _: stream))
    connection = driver.open_input('synthetic', lambda event: None, lambda message: reported.set())
    try:
        assert acknowledged.wait(2)
        assert not driver.flush()
        assert reported.wait(2)
    finally:
        connection.close()
