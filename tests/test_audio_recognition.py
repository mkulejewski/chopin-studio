"""Saved microphone recognition using generated polyphonic signals and journals."""

import json
from threading import Event

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from chopin.app import create_app
from chopin.audio_recognition import suggest_identity
from chopin.microphone import RATE, write_metadata
from chopin.organisation import analyse_segment, organise
from chopin.retention import catalogue, needs_review
from chopin.store import Store

MELODY = (64, 71, 69, 65, 72, 67, 76, 74, 71, 66, 69, 62, 65, 72, 77, 74)
BASS = (48, 50, 53, 48, 52, 47, 52, 50, 55, 46, 53, 50, 46, 48, 50, 53)


def _chords(bass, melody=MELODY):
    return list(zip(bass, melody))


def _reference(store, piece, chords, quality="verified"):
    notes = [
        {"pitch": key, "onset": index / 2, "duration": .4, "measure": index // 4 + 1}
        for index, chord in enumerate(chords)
        for key in chord
    ]
    store.execute(
        "INSERT INTO symbolic_scores VALUES(?,?,?,?,?,?,?,?,?)",
        (piece, piece, "test.xml", "local", "test", "test", quality, json.dumps(notes), "today"),
    )


def _session(store, chords, *, midi=None, signal="piano", capture_error=None, context=None):
    midi = midi or {}
    folder = store.root / "sessions" / "acoustic"
    folder.mkdir()
    # Swing the spacing, offset sample zero and add soft pitched decay and
    # non-pitched background rather than supplying a byte-exact score rendering.
    times = [.75 + .33 * i + .04 * (i % 2) for i in range(len(chords))]
    offset = .23
    duration = times[-1] + 1
    rng = np.random.default_rng(19)
    samples = rng.normal(0, .0006 if signal == "piano" else .025, round((duration - offset) * RATE))
    events = [{"t": 0, "kind": "piece_context", "piece_id": context}] if context else []
    for index, chord in enumerate(chords):
        start = times[index]
        if signal == "piano":
            length = round(.44 * RATE)
            t = np.arange(length) / RATE
            part = 0
            for key in chord:
                frequency = 442 * 2 ** ((key - 69) / 12)
                tone = sum(
                    gain * np.sin(2 * np.pi * harmonic * frequency * t + rng.uniform(0, 2 * np.pi))
                    for harmonic, gain in enumerate((1, .35, .17, .1), 1)
                )
                part = part + tone * .12 * np.minimum(t / .009, 1) * np.exp(-t * 7)
            left = round((start - offset) * RATE)
            samples[left:left + length] += part
        for pitch in midi.get(index, ()):
            events.extend([
                {"t": start - .03, "message": {"type": "note_on", "note": pitch, "velocity": 75}},
                {"t": start + .17, "message": {"type": "note_off", "note": pitch}},
            ])
    (folder / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in sorted(events, key=lambda event: event["t"]))
    )
    sf.write(folder / "microphone.flac", samples, RATE, subtype="PCM_16")
    write_metadata(folder, {
        "offset_seconds": offset, "filename": "microphone.flac",
        "duration": duration - offset, "capture_error": capture_error,
    })
    store.execute(
        "INSERT INTO sessions(id,name,started,status,duration) VALUES('acoustic','test','today','saved',?)",
        (duration,),
    )
    return folder


def test_audio_only_suggests_piece_via_organisation_job_and_protects_audio(tmp_path):
    app = create_app(tmp_path, hardware=False)
    with TestClient(app) as client:
        store = app.state.store
        _reference(store, "n9-2", _chords(BASS), quality="provisional")
        _reference(store, "n-b49", _chords(BASS, MELODY[::-1]))
        folder = _session(store, _chords(BASS), context="n-b49")
        original = (folder / "microphone.flac").read_bytes()
        response = client.post("/api/sessions/acoustic/organise")
        assert response.status_code == 200
        app.state.studio.jobs.drain()
        job = next(job for job in client.get("/api/jobs").json() if job["id"] == response.json()["job_id"])
        assert job["status"] == "done", job.get("error")
        row, = client.get("/api/sessions/acoustic/segments").json()
        match = json.loads(row["details"])["match"]
        assert row["piece_id"] == "n9-2"
        assert row["kind"] == "partial" and not row["complete"]
        assert row["first_measure"] is None and row["last_measure"] is None
        assert match["source"] == "microphone"
        assert row["confidence"] <= .84  # A provisional reference keeps its reported cap.
        analysis = analyse_segment(store, row)
        assert analysis["notes"] == 0 and analysis["accuracy"] is None
        assert analysis["piece_suggestion"] == match
        assert needs_review(row)
        split = (row["start"] + row["end"]) / 2
        edited = client.put("/api/sessions/acoustic/segments", json={
            "expected_revision": row["revision"],
            "segments": [{**row, "end": split}, {**row, "id": "a" * 32, "start": split}],
        })
        assert edited.status_code == 200, edited.text
        assert all(needs_review(part) for part in edited.json())
        app.state.studio.jobs.drain()
        assert {part["action"] for part in catalogue(store)} == {"review"}
        assert (folder / "microphone.flac").read_bytes() == original


@pytest.mark.parametrize("mode", ["ambiguous", "sparse", "clear"])
def test_microphone_supports_ambiguous_or_sparse_midi(tmp_path, mode):
    store = Store(tmp_path)
    chords = _chords(BASS)
    _reference(store, "n9-2", chords)
    _reference(store, "n-b49", _chords(tuple(pitch - 5 for pitch in BASS)))
    midi = {
        "ambiguous": {i: (key,) for i, key in enumerate(MELODY)},
        "sparse": {0: chords[0], len(chords) - 1: chords[-1]},
        "clear": dict(enumerate(chords)),
    }[mode]
    _session(store, chords, midi=midi)
    row, = organise(store, "acoustic")
    match = json.loads(row["details"])["match"]
    assert row["piece_id"] == "n9-2"
    if mode == "clear":
        assert "audio_evidence" not in match and row["complete"]
    else:
        assert match["source"] == {
            "ambiguous": "midi-and-microphone", "sparse": "microphone-fallback",
        }[mode]
        assert needs_review(row)
        assert not row["complete"] and row["first_measure"] is None
        assert analyse_segment(store, row)["notes"] == sum(map(len, midi.values()))


@pytest.mark.parametrize("problem", ["ambiguous", "noise", "fault", "outside-library"])
def test_withholds_unreliable_audio_suggestions(tmp_path, problem):
    store = Store(tmp_path)
    chords = _chords(BASS)
    _reference(store, "n9-2", chords)
    if problem == "ambiguous":
        _reference(store, "n-b49", chords)
    if problem == "outside-library":
        chords = _chords(BASS[::-1], MELODY[::-1])
    _session(store, chords, signal="noise" if problem == "noise" else "piano",
             capture_error="overrun" if problem == "fault" else None)
    assert all(row["piece_id"] is None for row in organise(store, "acoustic"))


def test_independent_partial_windows_require_distinct_passages_and_agreement():
    first = {
        "piece_id": "n9-2", "reference_id": "reference", "confidence": .59,
        "identity_similarity": .59, "query_coverage": 1, "polyphonic_overlap": .72,
        "reference_start": 16, "reference_end": 40,
    }
    later = {**first, "reference_start": 38, "reference_end": 62}
    other = {**later, "piece_id": "p53", "identity_similarity": .92}
    assert suggest_identity([[first]], {}, 0) is None
    assert suggest_identity([[first], [first]], {}, 0) is None
    assert suggest_identity([[first], [later], [other]], {}, 0) is None
    assert suggest_identity([[first], [later]], {}, 0)["piece_id"] == "n9-2"


def test_cancel_or_concurrent_edit_does_not_overwrite_timeline(tmp_path, monkeypatch):
    store = Store(tmp_path)
    chords = _chords(BASS)
    _reference(store, "n9-2", chords)
    _session(store, chords)
    first, = organise(store, "acoustic")
    cancelled = Event()
    cancelled.set()
    with pytest.raises(InterruptedError):
        organise(store, "acoustic", True, cancel=cancelled)
    assert not store.query("SELECT id FROM segment_history")

    def edit_during_analysis(*_):
        store.execute("UPDATE segments SET label='My annotation', revision=revision+1 WHERE id=?", (first["id"],))
        return []

    monkeypatch.setattr("chopin.organisation.acoustic_candidates", edit_during_analysis)
    from chopin.timeline import TimelineConflict
    with pytest.raises(TimelineConflict):
        organise(store, "acoustic", True)
    assert store.query("SELECT label FROM segments")[0]["label"] == "My annotation"
    assert not store.query("SELECT id FROM segment_history")
