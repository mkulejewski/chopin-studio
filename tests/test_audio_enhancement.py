import io
import json
import time
from threading import Lock

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from chopin.app import create_app
from chopin.audio_enhancement import enhance_file, enhance_saved, enhanced_path
from chopin.microphone import compact_audio, metadata
from test_retention import fixture_session, take


def test_enhancement_reduces_rumble_preserves_stereo_and_is_idempotent(tmp_path):
    source = tmp_path / 'piano.wav'
    rate = 48000
    t = np.arange(rate * 2) / rate
    music = .05 * np.sin(2 * np.pi * 220 * t)
    rumble = .025 * np.sin(2 * np.pi * 5 * t)
    sf.write(source, np.column_stack((music + rumble, -music / 2 + rumble)), rate)
    original = source.read_bytes()

    lock = Lock()
    assert enhance_file(source, lock)
    copy = enhanced_path(source)
    processed, actual_rate = sf.read(copy)
    assert actual_rate == rate
    assert processed.shape == (len(t), 2)
    middle = t >= .5
    assert abs(processed[middle, 0] @ np.sin(2 * np.pi * 5 * t[middle])) < len(t) * .003
    assert np.sqrt(np.mean(processed[middle, 0] ** 2)) > .06
    assert np.corrcoef(processed[middle].T)[0, 1] < -.99
    assert np.max(np.abs(processed)) < .892
    assert source.read_bytes() == original
    assert not enhance_file(source, lock)


def add_audio_job(store, segment, name, engine):
    path = store.root / 'audio' / (name + '.wav')
    sf.write(path, np.sin(np.arange(4000) / 5) * .25, 44100)
    result = dict(filename=path.name, engine=engine, segment_id=segment['id'],
                  session_id=segment['session_id'])
    store.execute("INSERT INTO jobs(id,kind,status,created,result) VALUES(?,'render','done','now',?)",
                  (name, json.dumps(result)))
    return path


def test_saved_audio_startup_playback_and_retention(tmp_path):
    app = create_app(tmp_path, hardware=False)
    store = app.state.store
    session, folder, samples = fixture_session(store)
    source = folder / 'microphone.flac'
    row = take(store, session, 2, 3)
    attachment = add_audio_job(store, row, 'attachment', 'AP-470 imported WAV')
    rendered = add_audio_job(store, row, 'synth', 'FluidSynth')
    active, active_folder, _ = fixture_session(store)
    store.execute("UPDATE sessions SET status='saving' WHERE id=?", (active,))
    # Check active filtering with the store open, before startup recovery can run.
    assert enhance_saved(store.root, store.query, store.lock)['created'] == 2
    assert enhanced_path(active_folder / 'microphone.flac') is None
    enhanced_path(source).unlink()  # The Linux worker should restore it at startup.

    with TestClient(app) as client:
        for _ in range(100):
            if enhanced_path(source):
                break
            time.sleep(.025)
        assert enhanced_path(source)
        assert enhanced_path(attachment)
        assert enhanced_path(rendered) is None

        url = f"/api/segments/{row['id']}/microphone"
        variant = url + '?variant=enhanced'
        status = client.get(f"/api/segments/{row['id']}/audio-status").json()
        assert status['enhanced_url'] == variant
        take_row, = client.get('/api/recordings/library').json()['segments']
        assert take_row['audio_sources'][0]['enhanced_url'] == variant
        assert take_row['audio_sources'][1]['enhanced_url'] == '/api/audio/attachment?variant=enhanced'
        assert 'enhanced_url' not in take_row['audio_sources'][2]

        response = client.get(url)
        np.testing.assert_array_equal(sf.read(io.BytesIO(response.content), dtype='int16')[0], samples[2000:])
        response = client.get(variant)
        assert response.status_code == 200
        assert '__enhanced.flac' in response.headers['content-disposition']
        clip, _ = sf.read(io.BytesIO(response.content), dtype='int32')
        np.testing.assert_array_equal(clip, sf.read(enhanced_path(source), dtype='int32')[0][2000:])
        full = client.get(f'/api/sessions/{session}/microphone?variant=enhanced')
        assert full.content == enhanced_path(source).read_bytes()
        assert client.get('/api/audio/attachment?variant=enhanced').status_code == 200
        assert client.get('/api/audio/synth?variant=enhanced').status_code == 404
        attachment_copy = enhanced_path(attachment)
        assert client.delete('/api/audio/attachment').status_code == 200
        assert not attachment_copy.exists()

        old_copy = enhanced_path(source)
        with store.lock:
            compact_audio(folder, 0, 2, 'test-retention')
        assert not old_copy.exists()
        assert enhance_saved(store.root, store.query, store.lock)['created'] == 1
        retained = folder / metadata(folder)['filename']
        assert sf.info(enhanced_path(retained)).frames == 1000
        assert client.get(variant).status_code == 200
