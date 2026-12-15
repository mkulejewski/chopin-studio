import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from chopin.app import create_app
from chopin.platform.linux.usage_study import Action, Panel, Task, UsageStudy
from scripts import launch

BASE = '/api/usage-study'
EMPTY = {'actions': {}, 'panels': {}, 'tasks': {}}


def test_standard_build_leaves_usage_history_unopened(tmp_path):
    study = UsageStudy(tmp_path)
    study.set_enabled(True)
    with TestClient(create_app(tmp_path, hardware=False)) as client:
        assert 'X-Chopin-Usage-Study' not in client.get('/api/status').headers
        assert client.get(BASE).status_code == 404
        assert client.get(BASE + '/report').status_code == 404
    assert study.state() == {'enabled': True, 'generation': 1}


def test_analytics_opt_in_pause_resume_and_clear(tmp_path):
    study = UsageStudy(tmp_path)
    dist = tmp_path / 'dist-usage-study'
    dist.mkdir()
    (dist / 'index.html').write_text('Synthetic analytical frontend')
    with TestClient(create_app(tmp_path, hardware=False, usage_study_dist=dist)) as client:
        assert client.get('/api/status').headers['X-Chopin-Usage-Study'] == '1'
        assert client.get('/').text == 'Synthetic analytical frontend'
        assert client.get(BASE).json() == {'enabled': False, 'generation': 0}
        assert client.get(BASE + '/report').json() == EMPTY
        path = {
            'task': 'return-to-learning', 'presses': 1, 'changes': 1,
            'screens': ['learning-review', 'learning'], 'controls': ['review-return'],
        }
        batch = {'generation': 1, 'actions': {'review-return': 1}, 'panels': {'learning': 8100}, 'journeys': [path]}
        assert client.post(BASE + '/batch', json=batch).json()['enabled'] is False
        assert not study.path.exists()
        assert client.put(BASE, json={'enabled': True}).json() == {'enabled': True, 'generation': 1}
        assert client.post(BASE + '/batch', json=batch).status_code == 200
        assert client.post(BASE + '/batch', json={**batch, 'actions': {'personal text': 1}}).status_code == 422
        assert client.post(BASE + '/batch', json={**batch, 'journeys': [{**path, 'controls': ['private label']}]}).status_code == 422
        assert client.delete(BASE + '/history', headers={'Origin': 'https://other.invalid'}).status_code == 403
        report = client.get(BASE + '/report').json()
        assert report['actions'] == {'review-return': 1}
        assert report['panels'] == {'learning': 8100}
        assert report['tasks']['return-to-learning'] == {
            'completed': 1, 'median_presses': 1, 'median_changes': 1,
            'paths': [{'screens': path['screens'], 'controls': path['controls'], 'count': 1}],
        }
        paused = client.put(BASE, json={'enabled': False}).json()
        assert paused == {'enabled': False, 'generation': 2}
        assert client.post(BASE + '/batch', json={**batch, 'generation': 2}).json() == paused
        assert client.get(BASE + '/report').json() == report
        enabled = client.put(BASE, json={'enabled': True}).json()
        assert enabled == {'enabled': True, 'generation': 3}
        assert client.post(BASE + '/batch', json=batch).json() == enabled
        cleared = client.delete(BASE + '/history').json()
        assert cleared == {'enabled': True, 'generation': 4}
        assert client.post(BASE + '/batch', json={**batch, 'generation': 3}).json() == cleared
        assert client.get(BASE + '/report').json() == EMPTY
    assert study.state() == cleared
    assert study.path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize('running_mode, usage_study', [('standard', True), ('usage-study', False)])
def test_launcher_requires_shutdown_before_changing_builds(tmp_path, monkeypatch, running_mode, usage_study):
    monkeypatch.setattr(launch, 'studio_mode', lambda *_: running_mode)
    monkeypatch.setattr(launch.subprocess, 'Popen', lambda *_a, **_kw: pytest.fail('must not start a second backend'))
    with pytest.raises(RuntimeError, match='Shut down the current Chopin Studio instance'):
        launch.ensure_backend(tmp_path, tmp_path / 'log', [8765], usage_study=usage_study)


def test_usage_ids_match_the_frontend():
    import re
    from pathlib import Path

    model = (Path(__file__).parents[1] / 'frontend/src/usage/model.ts').read_text()
    for name, contract in (('actions', Action), ('panels', Panel), ('tasks', Task)):
        definition = model.split(f'export const {name} = {{', 1)[1].split('} as const;', 1)[0]
        keys = re.findall(r'^\s*"?([\w-]+)"?:', definition, re.M)
        assert set(keys) == set(TypeAdapter(contract).json_schema()['enum'])
