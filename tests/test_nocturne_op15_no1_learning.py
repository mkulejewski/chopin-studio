"""Isolated scan-study tests: no personal library and no physical devices."""
from collections import Counter
import copy
from fractions import Fraction
import hashlib
import importlib.util
from pathlib import Path
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient
import mido
import pytest

from chopin.app import create_app
from chopin.learning import Learning, desktop_lesson, evaluate, lesson, reference_groups, stages
from chopin.learning_profiles import load_profile, save_profile
from chopin.learning_transfer import mark
from chopin.store import Store
from chopin.learning_score import attack_score_xml


def test_nocturne_form_pages_and_section_connections():
    b=desktop_lesson('n15-1')
    shared=lesson('n15-1')
    assert b['source']['volume_id']=='nocturnes'
    assert b['source']['pdf_pages']==[22,25]
    assert [m['number'] for m in b['measures']]==list(range(75))
    assert [n for c in b['chunks'] for n in range(c['start'],c['end']+1)]==list(range(75))
    assert [(c['start'],c['end']) for c in b['chunks']] == [
        (0,4), (5,8), (9,12), (13,16), (17,20), (21,24),
        *((n,n+1) for n in range(25,49,2)),
        (49,52), (53,56), (57,60), (61,64), (65,68), (69,70), (71,74),
    ]
    assert b['chunks'][0]['label']=='pickup + 1–4'
    assert b['measures']==shared['measures']
    assert b['revision']==shared['revision']
    assert len(shared['chunks'])==37
    assert [c for c in b['chunks'] if 25<=c['start']<=48] == [
        c for c in shared['chunks'] if 25<=c['start']<=48
    ]
    assert [b['measures'][n]['pdf_page'] for n in (0,24,25,36,37,49,50,74)]==[22,22,23,23,24,24,25,25]
    assert b['measures'][36]['time_signature']==b['measures'][48]['time_signature']==[6,8]
    plan=stages(b['chunks'],b)
    assert plan[0]['start']==0 and plan[0]['end']==4
    assert [t['start'] for t in plan if t['kind']=='visible'][:8]==[0,5,9,13,17,21,71,49]
    assert len(plan)==78
    for t in plan:
        if t['kind']=='connection':
            section=b['sections'][b['chunks'][t['chunk']]['section']]
            assert section['start']<=t['start']<=t['end']<=section['end']
    assert len([t for t in plan if t['kind']=='transition'])==11
    assert (plan[-1]['start'],plan[-1]['end'])==(0,74)


def test_desktop_defaults_preserve_saved_map_and_stages(tmp_path):
    store=Store(tmp_path)
    shared=lesson('n15-1')
    old=load_profile(store,shared)
    old.update(stage_index=1, completed=[stages(old['chunks'],shared)[0]['id']])
    save_profile(store,shared,old)
    learning=Learning(store,None,'n15-1',desktop_plan=True)
    snap=learning.snapshot()
    assert snap['profile']==old
    assert (snap['target']['start'],snap['target']['end'])==(0,2)
    assert (snap['default_chunks'][0]['start'],snap['default_chunks'][0]['end'])==(0,4)
    store.db.close()


def test_reviewed_export_and_scan_landmarks():
    b=lesson('n15-1')
    root=ET.fromstring(attack_score_xml(b))
    assert 'PROVISIONAL' not in root.findtext('work/work-title')
    assert b['reference_status']=='model-reviewed'
    assert not b['review_gaps']
    assert len(b['measure_reviews'])==75
    assert all(r['status']=='model-reviewed' for r in b['measure_reviews'])
    assert all(m['review_status']=='model-reviewed' for m in b['measures'])
    assert len(root.findall('part/measure'))==75
    for m,bar in zip(b['measures'],root.findall('part/measure')):
        expected=Counter((s+1,n['step'],n['alter'],n['octave']) for s in (0,1) for group in m['spellings'][s] for n in group)
        actual=Counter((int(n.findtext('staff')),n.findtext('pitch/step'),int(n.findtext('pitch/alter')),int(n.findtext('pitch/octave'))) for n in bar.findall('note') if n.find('pitch') is not None)
        assert actual==expected,m['number']
    assert all(m['staves'][1] for m in b['measures'] if m['number'] not in (0,36))
    # Sparse held basses do not become repeated key attacks.
    assert b['measures'][30]['staves'][1][0][1]==[56]  # Ab3; tied Db3 continues.
    assert b['measures'][32]['staves'][1][0][1]==[58]  # Bb3; same tied Db3.
    assert b['measures'][43]['staves'][0][1][1]==[62,70]  # Printed D natural4 / Bb4.
    run=b['measures'][68]['grace_notes']
    assert [g['spellings'][0] for g in run]==[
        {'step':step,'alter':alter,'octave':5} for step,alter in
        [('E',0),('F',0),('E',0),('D',0),('E',0),('E',0),('G',1),('F',0),('D',0)]]
    assert len([g for g in b['measures'][73]['grace_notes'] if g['staff']==2])==5
    assert len([g for g in b['measures'][74]['grace_notes'] if g['staff']==2])==3
    assert b['measures'][74]['grace_notes'][3]['staff']==1
    assert run[5]['nested_grace']


def test_draft_cannot_grant_automatic_pass_even_for_its_own_inventory():
    b=copy.deepcopy(lesson('n15-1'))
    b['reference_status']='provisional'
    groups=reference_groups(b,0,2)
    notes=[n['pitch'] for staff in groups for group in staff for n in group['notes']]
    result=evaluate(b,{'start':0,'end':2},notes)
    assert result['uncertain'] and not result['passed']
    assert 'provisional' in result['notice']


def test_exact_scan_gate_and_safe_manual_progress(tmp_path,monkeypatch):
    import copy
    import chopin.learning as module
    original=module.lesson
    b=copy.deepcopy(original('n15-1'))
    fixture=b'Synthetic PDF fixture'
    b['source']['pdf_sha256']=hashlib.sha256(fixture).hexdigest()
    monkeypatch.setattr(module,'lesson',lambda piece_id='e25-1': b if piece_id=='n15-1' else original(piece_id))
    app=create_app(tmp_path,hardware=False)
    (tmp_path/'scores'/'synthetic.pdf').write_bytes(fixture)
    app.state.store.execute("UPDATE volumes SET filename='synthetic.pdf' WHERE id='nocturnes'")
    with TestClient(app) as client:
        assert 'n15-1' in [x['piece_id'] for x in client.get('/api/learning').json()['pieces']]
        other=client.get('/api/learning/e25-1').json()['profile']
        assert client.post('/api/learning/selection',json={'piece_id':'n15-1'}).status_code==200
        snap=client.get('/api/learning/n15-1').json()
        assert snap['ready'] and snap['automatic_ready']
        assert snap['target_page']==22
        assert client.get('/api/learning/n15-1/reference?format=musicxml').status_code==200
        config={**snap['profile']['config'],'auto_continue':False,'auto_restart_on_mistake':False}
        client.put('/api/learning/n15-1',json={'config':config})
        started=client.post('/api/learning/n15-1/start').json()
        app.state.recorder.receive(mido.Message('note_on',note=1,velocity=64))
        app.state.recorder.receive(mido.Message('note_off',note=1))
        app.state.learning.tick()
        assert app.state.learning.active['id']==started['active']['id']
        finished=client.post('/api/learning/n15-1/finish').json()
        assert not finished['history'][0]['result']['passed']
        assert finished['profile']['stage_index']==0
        response=client.post('/api/learning/n15-1/advance',json={'stage_id':finished['target']['id'],'generation':finished['profile']['generation']})
        assert response.status_code==200,response.text
        assert response.json()['profile']['stage_index']==1
        client.post('/api/learning/selection',json={'piece_id':'e25-1'})
        assert client.get('/api/learning/e25-1').json()['profile']==other
        client.post('/api/learning/selection',json={'piece_id':'n15-1'})
        assert client.get('/api/learning/n15-1').json()['profile']['stage_index']==1
        (tmp_path/'scores'/'synthetic.pdf').write_bytes(b'Changed edition')
        assert not client.get('/api/learning/n15-1').json()['ready']


def test_builder_rejects_unknown_input(tmp_path):
    path=Path(__file__).resolve().parents[1]/'scripts/nocturne_op15_no1_learning_builder.py'
    spec=importlib.util.spec_from_file_location('nocturne_builder',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    (tmp_path/'references').mkdir()
    (tmp_path/'references'/module.REFERENCE).write_text('<score-partwise/>')
    import pytest
    with pytest.raises(ValueError,match='Unrecognized input'):
        module.build(tmp_path)


def observed(bundle,start,end,hand='both'):
    return [pitch for _,pitch in sorted({(g['position'],n['pitch'])
            for staff in reference_groups(bundle,start,end,hand=hand) for g in staff for n in g['notes']})]


def test_reviewed_whole_piece_each_hand_and_required_small_notes():
    b=lesson('n15-1')
    notes=observed(b,0,74)
    assert len(notes)==1801
    assert evaluate(b,{'start':0,'end':74},notes)['passed']
    for hand in ('right','left'):
        target={'start':0,'end':74,'hand':hand}
        notes=observed(b,0,74,hand)
        assert evaluate(b,target,notes)['passed']
        assert not evaluate(b,target,notes[:-1])['passed']
    # The tiny repeated E and G-sharp are direct printed landmarks, not optional.
    notes=observed(b,68,68,'right')
    assert notes==[77,86,76,77,76,74,76,76,80,77,74]
    assert not evaluate(b,{'start':68,'end':68,'hand':'right'},notes[:7]+notes[8:])['passed']
    wrong=notes.copy();wrong[8]=79
    assert not evaluate(b,{'start':68,'end':68,'hand':'right'},wrong)['passed']
    assert observed(b,74,74,'left')==[41,48,57]
    assert observed(b,74,74,'right')==[60,65,69,72,77]


def test_authoritative_capture_grants_reviewed_pass(tmp_path,monkeypatch):
    monkeypatch.setattr(Learning,'source_status',lambda self:(True,'Synthetic exact-scan fixture'))
    app=create_app(tmp_path,hardware=False)
    with TestClient(app) as client:
        client.post('/api/learning/selection',json={'piece_id':'n15-1'})
        snap=client.get('/api/learning/n15-1').json()
        config={**snap['profile']['config'],'visible':1,'hidden':1,'auto_continue':False,'auto_finish':False}
        client.put('/api/learning/n15-1',json={'config':config})
        client.post('/api/learning/n15-1/start')
        for pitch in observed(lesson('n15-1'),0,4):
            app.state.recorder.receive(mido.Message('note_on',note=pitch,velocity=64))
            app.state.recorder.receive(mido.Message('note_off',note=pitch))
        finished=client.post('/api/learning/n15-1/finish').json()
        assert finished['history'][0]['result']['capture_ok']
        assert finished['history'][0]['result']['passed']
        assert finished['profile']['stage_index']==1


@pytest.mark.parametrize('auto_continue', [False, True])
def test_hidden_pass_continues_plan_and_manual_review_remains_available(tmp_path, monkeypatch, auto_continue):
    monkeypatch.setattr(Learning, 'source_status', lambda self: (True, 'Synthetic exact-scan fixture'))
    app = create_app(tmp_path, hardware=False)
    path = '/api/learning/n15-1'
    with TestClient(app) as client:
        client.post('/api/learning/selection', json={'piece_id': 'n15-1'})
        snap = client.get(path).json()
        config = {**snap['profile']['config'], 'hidden': 1, 'auto_continue': auto_continue, 'auto_finish': False}
        client.put(path, json={'config': config})

        client.put(path+'/manual/6', json={'learnt': True})
        flagged = client.post(path+'/review', json={}).json()
        assert (flagged['active']['target']['start'], flagged['active']['target']['end']) == (25, 26)
        client.post(path+'/review/leave')
        client.put(path+'/manual/6', json={'learnt': False})

        def advance(snap):
            response = client.post(path+'/advance', json={
                'stage_id': snap['target']['id'], 'generation': snap['profile']['generation'],
            })
            assert response.status_code == 200, response.text
            return response.json()

        def play_opening():
            assert client.post(path+'/start').status_code == 200
            for pitch in observed(lesson('n15-1'), 0, 4):
                app.state.recorder.receive(mido.Message('note_on', note=pitch, velocity=64))
                app.state.recorder.receive(mido.Message('note_off', note=pitch))
            return client.post(path+'/finish').json()

        advance(client.get(path).json())
        resumed = play_opening()
        assert resumed['history'][0]['result']['passed']
        assert not resumed['review']['active']
        assert (resumed['pending_at'] is not None) == auto_continue
        client.post(path+'/pause')
        assert resumed['target']['kind'] == 'visible'
        assert (resumed['target']['start'], resumed['target']['end']) == (5, 8)
        connection = advance(advance(resumed))
        assert not connection['review']['active']
        assert connection['target']['kind'] == 'connection'
        assert (connection['target']['start'], connection['target']['end']) == (0, 8)
        next_section = advance(connection)
        assert next_section['target']['start'] == 9
        assert (next_section['review']['learned_start'], next_section['review']['learned_end']) == (0, 8)
        client.put(path+'/manual/6', json={'learnt': True})
        manual = client.post(path+'/review', json={}).json()
        assert (manual['active']['target']['start'], manual['active']['target']['end']) == (0, 8)
        for pitch in observed(lesson('n15-1'), 0, 8):
            app.state.recorder.receive(mido.Message('note_on', note=pitch, velocity=64))
            app.state.recorder.receive(mido.Message('note_off', note=pitch))
        next_passage = client.post(path+'/finish').json()
        assert next_passage['history'][0]['result']['passed']
        assert (next_passage['target']['start'], next_passage['target']['end']) == (25, 26)
        assert next_passage['profile'] == next_section['profile']
        client.post(path+'/review/leave')
        manual = client.post(path+'/review', json={'chunk_index': 6}).json()
        assert (manual['active']['target']['start'], manual['active']['target']['end']) == (25, 26)
        client.post(path+'/review/leave')


def test_learned_passage_review_skips_unmarked_completed_nocturne_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(Learning, 'source_status', lambda self: (True, 'Synthetic exact-scan fixture'))
    bundle = desktop_lesson('n15-1')
    store = Store(tmp_path)
    profile = load_profile(store, bundle)
    sequence = stages(profile['chunks'], bundle)
    profile.update(stage_index=len(sequence), completed=[stage['id'] for stage in sequence])
    save_profile(store, bundle, profile)
    store.db.close()

    app = create_app(tmp_path, hardware=False)
    path = '/api/learning/n15-1'
    with TestClient(app) as client:
        client.post('/api/learning/selection', json={'piece_id': 'n15-1'}).raise_for_status()
        original = client.get(path).json()
        for bounds in ((49, 52), (71, 74)):
            index = next(
                i for i, chunk in enumerate(profile['chunks'])
                if (chunk['start'], chunk['end']) == bounds
            )
            assert original['manual_chunks'][index]['learnt']
            cleared = client.put(f'{path}/manual/{index}', json={'learnt': False}).json()
            assert not cleared['manual_chunks'][index]['learnt']
            assert cleared['profile'] == original['profile']
            assert client.post(path+'/review', json={'chunk_index': index}).status_code == 400
        review = client.post(path+'/review', json={}).json()['active']['target']
        assert [(review['start'], review['end']), *map(tuple, review['review_remaining'])] == [
            (0, 48), (53, 70),
        ]
        client.post(path+'/review/leave').raise_for_status()


def test_unlearnt_chunks_resume_in_teaching_order_then_return_to_course(tmp_path, monkeypatch):
    monkeypatch.setattr(Learning, 'source_status', lambda self: (True, 'Synthetic exact-scan fixture'))
    bundle = desktop_lesson('n15-1')
    store = Store(tmp_path)
    profile = load_profile(store, bundle)
    sequence = stages(profile['chunks'], bundle)
    cursor = next(i for i, stage in enumerate(sequence) if stage['start'] == 53 and stage['kind'] == 'visible')
    completed = [stage['id'] for stage in sequence[:cursor]]
    profile.update(stage_index=cursor, completed=completed, streak=1)
    profile['config'] = {**profile['config'], 'hidden': 1, 'auto_continue': False, 'auto_finish': False}
    save_profile(store, bundle, profile)
    for i, chunk in enumerate(profile['chunks']):
        if (chunk['start'], chunk['end']) in {(49, 52), (71, 74)}:
            mark(store, bundle, profile, i, False)
    store.set_setting('learning_piece', 'n15-1')
    store.db.close()

    path = '/api/learning/n15-1'

    def assert_target(snapshot, kind, start, end):
        target = snapshot['target']
        assert (target['kind'], target['start'], target['end']) == (kind, start, end)
        assert snapshot['profile']['stage_index'] == cursor
        assert snapshot['profile']['completed'] == completed

    def advance(client, snapshot):
        response = client.post(path+'/advance', json={
            'stage_id': snapshot['target']['id'], 'generation': snapshot['profile']['generation'],
        })
        assert response.is_success, response.text
        return response.json()

    with TestClient(create_app(tmp_path, hardware=False)) as client:
        opening = client.get(path).json()
        assert_target(opening, 'visible', 71, 74)
        assert opening['profile']['streak'] == 0
        assert_target(advance(client, opening), 'hidden', 71, 74)

    app = create_app(tmp_path, hardware=False)
    with TestClient(app) as client:
        reopened = client.get(path).json()
        assert_target(reopened, 'hidden', 71, 74)
        assert_target(client.post(path+'/start').json(), 'hidden', 71, 74)
        for pitch in observed(lesson('n15-1'), 71, 74):
            app.state.recorder.receive(mido.Message('note_on', note=pitch, velocity=64))
            app.state.recorder.receive(mido.Message('note_off', note=pitch))
        after_ending = client.post(path+'/finish').json()
        assert after_ending['history'][0]['result']['passed']
        assert_target(after_ending, 'visible', 49, 52)
        visible = client.post(path+'/start').json()
        assert not visible['active']['assisted']
        staves = f"{path}/attempts/{visible['active']['id']}/staves"
        notes = observed(lesson('n15-1'), 49, 49)
        for pitch in notes[:-1]:
            app.state.recorder.receive(mido.Message('note_on', note=pitch, velocity=64))
            app.state.recorder.receive(mido.Message('note_off', note=pitch))
        assert client.get(staves, params={'first_measure': 52}).json()['follow_page'] == 24
        app.state.recorder.receive(mido.Message('note_on', note=notes[-1], velocity=64))
        app.state.recorder.receive(mido.Message('note_off', note=notes[-1]))
        assert client.get(staves).json()['follow_page'] == 25
        client.post(path+'/pause').raise_for_status()
        hidden_return = advance(client, after_ending)
        assert_target(hidden_return, 'hidden', 49, 52)
        resumed = advance(client, hidden_return)
        assert_target(resumed, 'visible', 53, 56)
        assert resumed['profile']['streak'] == 1
        assert resumed['manual_chunks'][after_ending['target']['chunk']]['learnt']
        assert resumed['manual_chunks'][opening['target']['chunk']]['learnt']


def test_startup_offers_contiguous_review_from_pickup_across_sections(tmp_path, monkeypatch):
    monkeypatch.setattr(Learning, 'source_status', lambda self: (True, 'Synthetic exact-scan fixture'))
    store = Store(tmp_path)
    bundle = desktop_lesson('n15-1')
    profile = load_profile(store, bundle)
    plan = stages(profile['chunks'], bundle)
    profile['stage_index'] = next(i for i, stage in enumerate(plan) if stage['start'] == 17)
    profile['completed'] = [stage['id'] for stage in plan[:profile['stage_index']]]
    save_profile(store, bundle, profile)
    Learning(store, None, 'n15-1', desktop_plan=True).mark_chunk(6, True)
    reopened = Learning(store, None, 'n15-1', desktop_plan=True)
    snap = reopened.snapshot()
    assert snap['review']['active']
    assert (snap['target']['start'], snap['target']['end']) == (0, 16)
    assert snap['target']['review_remaining'] == [[25, 26]]
    assert snap['learning_target']['start'] == 17
    assert snap['pending_at'] is None
    assert reopened.leave_review()['target'] == snap['learning_target']
    store.db.close()


def test_scan_review_ledger_detects_inventory_drift():
    import json
    root=Path(__file__).resolve().parents[1]
    spec=importlib.util.spec_from_file_location('nocturne_builder',root/'scripts/nocturne_op15_no1_learning_builder.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    b=copy.deepcopy(lesson('n15-1'))
    review=json.loads((root/'data/nocturne_op15_no1_scan_review.json').read_text())
    module.validate_review(b['measures'],review)
    b['measures'][68]['staves'][0][-3][1][0]=79  # Reintroduce G-natural instead of G-sharp.
    import pytest
    with pytest.raises(ValueError,match='measure 68'):
        module.validate_review(b['measures'],review)


def test_old_scan_study_progress_is_archived_not_promoted(tmp_path):
    import json
    store=Store(tmp_path)
    old={'config':{'visible':5},'chunks':lesson('n15-1')['chunks'],'stage_index':6,
         'streak':2,'completed':['manual-stage'],'hand':'left','variants':[], 'generation':2}
    store.execute('INSERT INTO learning_profiles VALUES(?,?,?)',
                  ('n15-1','paderewski-scan-study-v1',json.dumps(old)))
    learning=Learning(store,None,'n15-1')
    fresh=learning.profile()
    assert fresh['stage_index']==0 and not fresh['completed'] and fresh['streak']==0
    assert fresh['previous_profile']['state']==old
    assert fresh['config']['visible']==5 and fresh['hand']=='left'
    learning.save(fresh)
    assert learning.profile()['previous_profile']['state']==old
    store.db.close()
