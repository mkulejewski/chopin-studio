import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from chopin.app import create_app
from chopin.platform.linux.usage_study import Action, Panel, Task, UsageStudy
from chopin.studio import StudioPlatform

BASE = '/api/usage-study'
EMPTY = {'actions': {}, 'panels': {}, 'tasks': {}}


def test_custom_platform_has_no_analytics_api(tmp_path):
    study = UsageStudy(tmp_path)
    study.set_enabled(True)
    with TestClient(create_app(tmp_path, platform=StudioPlatform())) as client:
        assert client.get(BASE).status_code == 404
        assert client.get(BASE + '/report').status_code == 404
    assert study.state() == {'enabled': True, 'generation': 1}


def test_analytics_opt_in_pause_resume_and_clear(tmp_path):
    study = UsageStudy(tmp_path)
    with TestClient(create_app(tmp_path, hardware=False)) as client:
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


@pytest.mark.parametrize('enabled', [True, False])
def test_standard_linux_app_reuses_saved_study_state(tmp_path, enabled):
    study = UsageStudy(tmp_path)
    study.set_enabled(True)
    expected = study.set_enabled(enabled)
    with TestClient(create_app(tmp_path, hardware=False)) as client:
        assert client.get(BASE).json() == expected


def test_usage_ids_match_the_frontend():
    import re
    from pathlib import Path

    model = (Path(__file__).parents[1] / 'frontend/src/usage/model.ts').read_text()
    for name, contract in (('actions', Action), ('panels', Panel), ('tasks', Task)):
        definition = model.split(f'export const {name} = {{', 1)[1].split('} as const;', 1)[0]
        keys = re.findall(r'^\s*"?([\w-]+)"?:', definition, re.M)
        assert set(keys) == set(TypeAdapter(contract).json_schema()['enum'])
