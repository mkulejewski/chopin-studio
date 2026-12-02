import json
import time

import mido
import pytest
from fastapi.testclient import TestClient

from chopin.app import create_app
from chopin.certification_matching import written_attacks
from chopin.learning_definition import BUNDLES, lesson
from chopin.learning_profiles import load_profile, save_profile
from chopin.learning_source import LearningSource
from chopin.score_certification import build_review


def synthetic_score(pitches):
    return {'measures': [
        {'number': number, 'pdf_page': number, 'staves': [[[str(i), notes] for i, notes in enumerate(groups)], []]}
        for number, groups in enumerate(pitches, 1)
    ]}


@pytest.mark.parametrize('piece', BUNDLES)
def test_whole_reference_with_reversed_chord_order(piece):
    bundle = lesson(piece)
    pitches = [note['pitch'] for _, notes in written_attacks(bundle) for note in reversed(notes)]
    measures = bundle['measures']
    review = build_review(bundle, pitches, measures[0]['number'], measures[-1]['number'])
    assert review['matched_count'] == len(pitches)
    assert review['missing_count'] == review['extra_count'] == 0
    assert len(review['measures']) == len(measures)


def test_long_omission_resynchronizes_and_isolated_changes_have_proposals():
    bundle = synthetic_score([[[60], [61], [62], [63], [64], [65], [66], [67], [68], [69]]])
    review = build_review(bundle, [60, 95, 62, 68, 69], 1, 1)
    rows = review['measures'][0]['attacks']
    assert (review['matched_count'], review['missing_count'], review['extra_count']) == (4, 6, 1)
    assert rows[1]['suggestion'] == 'replace'
    assert rows[1]['extra'] == [{'pitch': 95, 'played_index': 1}]
    assert all('suggestion' not in row for row in rows[3:8])
    assert rows[-1]['expected'][0]['played_index'] == 4


def test_pause_retains_the_discrepancies_before_cutoff_and_final_extra():
    bundle = synthetic_score([[[60], [61]], [[62], [63], [64]], [[65]]])
    review = build_review(bundle, [60, 62, 63, 90], 1, 3, through_pause=True)
    assert [m['number'] for m in review['measures']] == [1, 2]
    assert review['pause_endpoint'] == {'measure': 2, 'attack': 2, 'partial_measure': True, 'partial_attack': False}
    assert (review['matched_count'], review['missing_count'], review['extra_count']) == (3, 1, 1)
    with pytest.raises(ValueError, match='No matching attack'):
        build_review(bundle, [99], 1, 3, through_pause=True)



def test_pause_inside_chord_leaves_remaining_keys_outside_review():
    bundle = synthetic_score([[[60], [62, 65, 69]], [[71]]])
    review = build_review(bundle, [60, 69], 1, 2, through_pause=True)
    assert review['pause_endpoint'] == {
        'measure': 1, 'attack': 2, 'partial_measure': True, 'partial_attack': True,
    }
    assert review['matched_count'] == 2
    assert review['missing_count'] == 0


def play(recorder, pitches):
    for pitch in pitches:
        recorder.receive(mido.Message('note_on', note=pitch, velocity=70))
        recorder.receive(mido.Message('note_on', note=pitch, velocity=0))


def test_manual_range_and_correction_snapshot_are_separate_from_learning(tmp_path, monkeypatch):
    monkeypatch.setattr(LearningSource, 'status', lambda self, bundle: (True, 'Synthetic edition'))
    app = create_app(tmp_path, hardware=False)
    store = app.state.store
    bundle = lesson()
    profile = load_profile(store, bundle)
    profile['corrections'] = [
        {'note_id': 'm6:s2:g21:n0', 'action': 'replace', 'pitch': 63, 'measure': 6}
    ]
    profile['variants'] = [
        {'note_id': 'm6:s2:g20:n0', 'action': 'omit', 'pitch': 40, 'measure': 6}
    ]
    save_profile(store, bundle, profile)
    original_profile = store.query('SELECT * FROM learning_profiles')

    base = '/api/score-certification/e25-1'
    with TestClient(app) as client:
        assert client.get('/api/score-certification/n9-1').status_code == 404
        assert client.post(base + '/start', json={'start_measure': 7, 'end_measure': 6}).status_code == 400
        response = client.post(base + '/start', json={
            'start_measure': 6, 'end_measure': 6, 'include_corrections': True,
        })
        assert response.status_code == 200, response.text
        take = response.json()['takes'][0]
        ident = take['id']
        assert take['correction_count'] == 1
        assert client.get('/api/status').json()['certification_piece_id'] == 'e25-1'
        assert client.post('/api/record/start').status_code == 400
        assert client.post('/api/learning/e25-1/start').status_code == 400
        pitches = [
            note['pitch'] for _, notes in written_attacks(
                {**bundle, 'measures': [m for m in bundle['measures'] if m['number'] == 6]},
                profile['corrections'],
            ) for note in reversed(notes)
        ]
        play(app.state.recorder, pitches)
        for _ in range(30):
            live = client.get(f'{base}/{ident}/live').json()
            if live['played_count'] == len(pitches):
                break
            time.sleep(0.02)
        assert live['recent'] == pitches[-8:]
        assert live['last_attack'] == len(pitches)
        assert live['measure'] == 6
        assert {group['measure'] for group in live['groups']} == {6}
        assert any(note['duration'] < 0.5 for group in live['groups'] for note in group['score_notes'])
        assert client.post(f'{base}/{ident}/finish').json()['takes'][0]['status'] == 'saved'
        result = client.get(f'{base}/{ident}/review').json()
        assert [m['number'] for m in result['measures']] == [6]
        assert result['matched_count'] == len(pitches)
        assert result['missing_count'] == result['extra_count'] == 0
        assert client.get(f'/api/sessions/{ident}/midi').content.startswith(b'MThd')
        assert client.get('/api/sessions').json() == []
        assert client.get('/api/recordings/library').json()['sessions'] == []
        assert store.query('SELECT * FROM learning_attempts') == []
        assert store.query('SELECT * FROM learning_profiles') == original_profile

    with TestClient(create_app(tmp_path, hardware=False)) as client:
        assert client.get(f'{base}/{ident}/review').json() == result
        assert client.get(base).json()['takes'][0]['id'] == ident


def test_pause_and_external_stop_have_distinct_outcomes(tmp_path, monkeypatch):
    monkeypatch.setattr(LearningSource, 'status', lambda self, bundle: (True, 'Synthetic edition'))
    app = create_app(tmp_path, hardware=False)
    base = '/api/score-certification/e25-1'
    with TestClient(app) as client:
        ident = client.post(base + '/start').json()['takes'][0]['id']
        play(app.state.recorder, [75])
        assert client.post(f'{base}/{ident}/pause').json()['takes'][0]['through_pause']
        result = client.get(f'{base}/{ident}/review').json()
        assert result['pause_endpoint'] == {'measure': 0, 'attack': 1, 'partial_measure': False, 'partial_attack': False}
        assert len(result['measures']) == 1
        assert result['missing_count'] == 0
        assert client.post(f'{base}/{ident}/finish').json()['takes'][0]['through_pause']

        ident = client.post(base + '/start').json()['takes'][0]['id']
        assert client.post('/api/record/stop').json()['id'] == ident
        assert client.get(base).json()['takes'][0]['status'] == 'interrupted'
        assert client.get(f'{base}/{ident}/review').status_code == 400
        assert client.get(f'/api/sessions/{ident}/midi').status_code == 200


def test_interrupted_take_is_retained_on_startup(tmp_path, monkeypatch):
    monkeypatch.setattr(LearningSource, 'status', lambda self, bundle: (True, 'Synthetic edition'))
    app = create_app(tmp_path, hardware=False)
    base = '/api/score-certification/e25-1'
    with TestClient(app) as client:
        ident = client.post(base + '/start').json()['takes'][0]['id']
        play(app.state.recorder, [75])
    with TestClient(create_app(tmp_path, hardware=False)) as client:
        take = client.get(base).json()['takes'][0]
        assert take['status'] == 'interrupted'
        assert client.get(f'/api/sessions/{ident}/midi').status_code == 200



def test_manual_review_uses_only_its_corrections_and_omits_superseded_comparison(tmp_path):
    app = create_app(tmp_path, hardware=False)
    correction = {
        'note_id': 'm6:s2:g21:n0', 'measure': 6, 'staff': 2, 'original_pitch': 64,
        'pitch': 63, 'spelling': {'step': 'E', 'alter': -1, 'octave': 4},
    }
    for ident, origin, status in [
        ('manual', 'corrections', 'saved'), ('prior', 'learning', 'superseded'),
    ]:
        app.state.store.execute(
            """INSERT INTO score_certifications
               (id,piece_id,revision,status,created,start_measure,end_measure,corrections,origin)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (ident, 'e25-1', lesson()['revision'], status, '2026-11-20', 0, 25,
             json.dumps([correction]), origin),
        )
    with TestClient(app) as client:
        endpoint = '/api/score-certification/e25-1'
        takes = client.get(endpoint).json()['takes']
        assert [take['id'] for take in takes] == ['manual']
        assert takes[0]['session_id'] is None
        assert takes[0]['correction_count'] == 1
        assert takes[0]['manual_corrections'] == [correction]
        measure, = takes[0]['manual_measures']
        assert measure['number'] == 6
        notes = [note for attack in measure['attacks'] for note in attack]
        score_measure = next(m for m in lesson()['measures'] if m['number'] == 6)
        assert len(notes) == sum(len(pitches) for staff in score_measure['staves'] for _, pitches in staff)
        assert {note['staff'] for note in notes} == {1, 2}
        original = next(note for note in notes if note['id'] == correction['note_id'])
        assert original['pitch'] == correction['original_pitch']
        assert client.get(endpoint + '/prior/review').status_code == 404
        assert app.state.store.query("SELECT id FROM score_certifications WHERE id='prior'")


def test_undo_excludes_latest_attack_and_archives_only_latest_take(tmp_path, monkeypatch):
    monkeypatch.setattr(LearningSource, 'status', lambda self, bundle: (True, 'Synthetic edition'))
    app = create_app(tmp_path, hardware=False)
    base = '/api/score-certification/e25-1'
    with TestClient(app) as client:
        earlier = client.post(base + '/start', json={'start_measure': 25, 'end_measure': 25}).json()['takes'][0]['id']
        assert client.post(f'{base}/{earlier}/finish').status_code == 200
        ident = client.post(base + '/start', json={'start_measure': 26, 'end_measure': 27}).json()['takes'][0]['id']
        live_endpoint = f'{base}/{ident}/live'
        assert client.get(live_endpoint).json()['measure'] == 26
        bundle = lesson()
        scope = {**bundle, 'measures': [m for m in bundle['measures'] if m['number'] == 26]}
        opening = [note['pitch'] for _, notes in written_attacks(scope)[:4] for note in notes]
        play(app.state.recorder, [*opening, 0])
        for _ in range(30):
            live = client.get(live_endpoint).json()
            if live['played_count'] == len(opening) + 1:
                break
            time.sleep(0.02)
        assert live['recent'][-1] == 0
        undo_endpoint = f'{base}/{ident}/undo-attack'
        assert client.post(undo_endpoint, json={'attack_index': len(opening)}).status_code == 409
        raw_index = live['last_attack']
        assert client.post(undo_endpoint, json={'attack_index': raw_index}).status_code == 200
        for _ in range(30):
            live = client.get(live_endpoint).json()
            if live['played_count'] == len(opening):
                break
            time.sleep(0.02)
        assert live['recent'] == opening[-8:]
        assert live['measure'] == 26
        assert client.post(undo_endpoint, json={'attack_index': raw_index}).status_code == 409
        assert client.post(f'{base}/{ident}/pause').status_code == 200
        result = client.get(f'{base}/{ident}/review').json()
        assert result['extra_count'] == 0
        assert result['played_count'] == result['matched_count'] == len(opening)
        midi = tmp_path / 'sessions' / ident / 'original.mid'
        original = midi.read_bytes()
        assert any(msg.type == 'note_on' and msg.velocity > 0 and msg.note == 0
                   for track in mido.MidiFile(midi).tracks for msg in track)
        assert client.post(f'{base}/{earlier}/undo').status_code == 409
        assert [take['id'] for take in client.post(f'{base}/{ident}/undo').json()['takes']] == [earlier]
        assert client.get(f'{base}/{ident}/review').status_code == 404
        assert client.get(f'/api/sessions/{ident}/midi').content == original


def test_live_certification_advances_at_barline_and_rewinds_on_undo(tmp_path, monkeypatch):
    monkeypatch.setattr(LearningSource, 'status', lambda self, bundle: (True, 'Synthetic edition'))
    app = create_app(tmp_path, hardware=False)
    base = '/api/score-certification/e25-1'
    with TestClient(app) as client:
        response = client.post(base + '/start', json={'start_measure': 0, 'end_measure': 1})
        ident = response.json()['takes'][0]['id']
        live_endpoint = f'{base}/{ident}/live'
        pickup = [note['pitch'] for (measure, _), notes in written_attacks(lesson())
                  if measure == 0 for note in notes]
        play(app.state.recorder, pickup)
        live = client.get(live_endpoint).json()
        assert live['played_count'] == len(pickup)
        assert live['measure'] == 1
        assert live['groups'] == []
        undone = client.post(f'{base}/{ident}/undo-attack', json={'attack_index': live['last_attack']})
        assert undone.status_code == 200
        assert client.get(live_endpoint).json()['measure'] == 0
