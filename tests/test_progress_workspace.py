import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from chopin.analysis_selection import AnalysisReader
from chopin.app import create_app
from chopin.practice_time import (
    DEFAULT_THRESHOLDS,
    PracticeTime,
    calendar,
    midi_intervals,
    per_day,
)
from chopin.progress_problems import lifecycle, problem_history
from chopin.progress_recall import retention_history
from chopin.segment_analysis import analyse_segment
from chopin.store import Store
from test_practice import PITCHES, make_session, reference


def message(t, kind, **fields):
    return {"t": t, "message": {"type": kind, "channel": 0, **fields}}


def test_midi_intervals_cap_holds_and_ignore_pedals():
    events = [
        {"kind": "start", "t": 0, "midi_enabled": True},
        message(1, "note_on", note=60, velocity=70),
        message(2, "note_off", note=60),
        message(4, "note_on", note=61, velocity=70),
        message(5, "note_on", note=61, velocity=0),
        message(7, "control_change", control=64, value=127),
        message(15, "note_on", note=62, velocity=70),
        message(16, "note_off", note=62),
        message(65, "note_on", note=63, velocity=70),
        message(66, "control_change", control=66, value=127),
        {"kind": "stop", "t": 3600},
    ]
    assert midi_intervals(events, 3600, **DEFAULT_THRESHOLDS) == {
        "playing": [(1, 5), (15, 16), (65, 75)],
        "focused": [(1, 16), (65, 75)],
        "simulated": False,
    }
    assert (
        midi_intervals(
            [{"kind": "start", "t": 0, "midi_enabled": False}], 4, **DEFAULT_THRESHOLDS
        )["playing"]
        is None
    )
    assert midi_intervals(
        [{"kind": "simulation_started", "t": 0}, *events], 3600, **DEFAULT_THRESHOLDS
    )["simulated"]


def test_practice_time_unions_intervals_excludes_imports_and_recovers_unavailable(
    tmp_path,
):
    store = Store(tmp_path)
    for sid, source, status in (
        ("practice", "live", "saved"),
        ("learning", "learning", "saved"),
        ("import", "midi", "imported"),
        ("demo", "simulation", "saved"),
        ("cert", "score_certification", "saved"),
        ("unknown", "live", "incomplete"),
    ):
        store.execute(
            "INSERT INTO sessions(id,name,started,status,duration,source) VALUES(?,?,?,?,?,?)",
            (sid, sid, "2026-10-24T21:59:55+00:00", status, 20, source),
        )
    for sid, start, end, discarded in [
        ("practice", 0, 10, 0),
        ("practice", 5, 15, 0),
        ("practice", 14, 20, 1),
        ("import", 0, 20, 0),
        ("demo", 0, 20, 0),
        ("cert", 0, 20, 0),
        ("unknown", 0, 20, 0),
    ]:
        store.execute(
            "INSERT INTO segments(id,session_id,start,end,piece_id,label,complete,discarded) VALUES(?,?,?,?,?,?,?,?)",
            (sid + str(start), sid, start, end, "n9-1", "fixture", 1, discarded),
        )
    store.execute(
        "INSERT INTO learning_attempts VALUES(?,?,?,?,?,?,?,?)",
        (
            "learning",
            "n9-1",
            "learning",
            "example",
            "evaluated",
            "2026-10-24T22:00:00Z",
            "{}",
            "{}",
        ),
    )
    store.execute(
        "INSERT INTO progress_manual_practice VALUES(?,?,?,?,?,?)",
        ("manual", "n9-1", "2026-10-24T22:30:00+00:00", 60, "score study", ""),
    )
    path = store.root / "sessions" / "practice"
    path.mkdir()
    (path / "events.jsonl").write_text(
        "\n".join(
            json.dumps(e)
            for e in [
                message(4, "note_on", note=60, velocity=70),
                message(8, "note_off", note=60),
            ]
        )
    )
    store.execute("""INSERT INTO recording_deletions(id,session_id,segment_id,start,end,scope,status,created)
                  VALUES('deleted','practice','earlier',0,2,'recording','done','now')""")
    time = PracticeTime(store)
    summary = time.summary("n9-1")
    assert summary["recorded_seconds"] == 53
    assert summary["measured_seconds"] == 13
    assert summary["playing_seconds"] == summary["focused_seconds"] == 4
    assert summary["idle_seconds"] == 9
    assert summary["manual_seconds"] == 60
    assert summary["attempts"] == 4
    days = list(
        calendar(
            time, date(2026, 10, 24), date(2026, 10, 26), ZoneInfo("Europe/Warsaw")
        )
    )
    assert [row["recorded_seconds"] for row in days] == [13, 40, 0]
    assert [row["manual_seconds"] for row in days] == [0, 60, 0]
    assert days[2]["focused_seconds"] is None
    assert PracticeTime(store).evidence("practice", persist=True)["focused"] == [(4, 8)]
    assert PracticeTime(store).evidence("practice")["focused"] == [[4, 8]]


def test_local_calendar_splits_dst_days_by_elapsed_seconds():
    zone = ZoneInfo("Europe/Warsaw")
    spring = datetime(2026, 3, 28, 23, tzinfo=timezone.utc)
    fall = datetime(2026, 10, 24, 22, tzinfo=timezone.utc)
    for epoch, day, hours in [
        (spring, date(2026, 3, 29), 23),
        (fall, date(2026, 10, 25), 25),
    ]:
        split = list(per_day(epoch, [(0, 27 * 3600)], zone))
        assert split == [
            (day, (0, hours * 3600)),
            (day + timedelta(days=1), (hours * 3600, 27 * 3600)),
        ]


PIECE = "n9-1"
SCORE = [*PITCHES[:8], 66, *PITCHES[9:]]
SCORE[9] = 66


def analysed_take(
    store,
    sid,
    *,
    changes=(),
    complete=True,
    suffix="",
    date=None,
    start_at=0,
    stop_at=None,
):
    pitches = [*SCORE]
    for index, value in changes:
        pitches[index] = value
    recorded = pitches[start_at:stop_at]
    recording = make_session(store, pitches=recorded)
    taken = date or datetime(2026, 11, 1, tzinfo=timezone.utc) + timedelta(days=sid)
    store.execute(
        "UPDATE sessions SET started=? WHERE id=?", (taken.isoformat(), recording)
    )
    duration = store.query("SELECT duration FROM sessions WHERE id=?", (recording,))[0][
        "duration"
    ]
    ident = f"{recording}+segment"
    store.execute(
        """INSERT INTO segments(id,session_id,start,end,piece_id,label,complete,kind)
                  VALUES(?,?,?,?,?,?,?,?)""",
        (
            ident,
            recording,
            0,
            duration,
            PIECE,
            "Progress fixture",
            int(complete),
            "complete" if complete else "passage",
        ),
    )
    segment = store.query("SELECT * FROM segments WHERE id=?", (ident,))[0]
    result = analyse_segment(store, segment)
    result["segment_snapshot"] = segment
    when = taken + timedelta(hours=1, minutes=int(bool(suffix)))
    store.execute(
        "INSERT INTO analyses VALUES(?,?,?,?,?,?)",
        (
            ident + suffix,
            recording,
            ident,
            result["version"],
            when.isoformat(),
            json.dumps(result),
        ),
    )
    store.set_setting("organised:" + recording, True)
    return segment, result


def test_saved_occurrences_exposure_reanalysis_reference_revision(tmp_path):
    store = Store(tmp_path)
    ref_id, _ = reference(store, pitches=SCORE)
    failed, result = analysed_take(store, 0, changes=[(8, 54)])
    analysed_take(store, 1, changes=[(8, 54)])
    analysed_take(store, 2, changes=[(9, 54)])
    analysed_take(store, 3, complete=False, stop_at=7)
    for day in range(4, 7):
        analysed_take(store, day)
    store.execute(
        "INSERT INTO analyses VALUES(?,?,?,?,?,?)",
        (
            "reanalyzed",
            failed["session_id"],
            failed["id"],
            result["version"],
            "2026-11-20T00:00:00Z",
            json.dumps(result),
        ),
    )
    candidates = problem_history(
        store, PIECE, AnalysisReader(store).current_rows(PIECE), detail=True
    )
    octaves = {p["beat"]: p for p in candidates if p["kind"] == "octave"}
    assert set(octaves) == {8, 9}
    first = octaves[8]
    assert first["errors"] == 2 and first["error_days"] == 2
    assert first["opportunities"] == 6 and first["successes_after_error"] == 4
    assert first["state"] == "provisionally_resolved"
    assert octaves[9]["id"] != first["id"]
    analysed_take(store, 7, changes=[(8, 54)])
    assert (
        next(
            p
            for p in problem_history(
                store, PIECE, AnalysisReader(store).current_rows(PIECE)
            )
            if p["id"] == first["id"]
        )["state"]
        == "reappeared"
    )
    store.execute(
        "UPDATE symbolic_scores SET edition='Corrected edition' WHERE id=?", (ref_id,)
    )
    assert not problem_history(store, PIECE, AnalysisReader(store).current_rows(PIECE))
    history = problem_history(
        store, PIECE, AnalysisReader(store).current_rows(PIECE, historical=True)
    )
    assert (
        next(p for p in history if p["id"] == first["id"])["state"]
        == "obsolete_reference"
    )
    assert store.query("SELECT count(*) AS n FROM analyses")[0]["n"] == 9


def test_reference_revisions_link_unchanged_attacks_without_pooling_attempts(tmp_path):
    store = Store(tmp_path)
    ref_id, _ = reference(store, pitches=SCORE)
    analysed_take(store, 0, changes=[(8, 54)])
    old = problem_history(store, PIECE, AnalysisReader(store).current_rows(PIECE))[0]
    row = store.query("SELECT notes FROM symbolic_scores WHERE id=?", (ref_id,))[0]
    notes = json.loads(row["notes"])
    notes[-1]["duration"] = 0.75
    store.execute(
        "UPDATE symbolic_scores SET notes=? WHERE id=?", (json.dumps(notes), ref_id)
    )
    analysed_take(store, 1, changes=[(8, 54)])
    found = problem_history(
        store, PIECE, AnalysisReader(store).current_rows(PIECE, historical=True)
    )
    current = next(problem for problem in found if problem["state"] == "new")
    prior = next(problem for problem in found if problem["historical"])
    assert prior["id"] == old["id"]
    assert current["related_versions"] == [prior["id"]]
    assert current["opportunities"] == prior["opportunities"] == 1


def test_lifecycle_needs_later_independent_success():
    rules = {"successes": 3, "days": 2}
    outcomes = [
        {"day": day, "error": not ok, "success": ok}
        for day, ok in [(1, False), (2, False), (2, True), (2, True), (2, True)]
    ]
    assert lifecycle(outcomes, rules) == "improving"
    assert (
        lifecycle(outcomes + [{"day": 3, "error": False, "success": True}], rules)
        == "provisionally_resolved"
    )


def test_recall_delayed_passes_and_assisted_attempts(tmp_path):
    from chopin.learning import desktop_lesson

    store = Store(tmp_path)
    revision = desktop_lesson("e25-1")["revision"]
    items = [
        (1, True, False),
        (1, True, False),
        (2, True, True),
        (3, True, False),
        (4, True, False),
        (6, False, False),
    ]
    for index, (day, passed, assisted) in enumerate(items):
        store.execute(
            "INSERT INTO learning_attempts VALUES(?,?,?,?,?,?,?,?)",
            (
                str(index),
                "e25-1",
                None,
                revision,
                "evaluated",
                f"2026-11-{day:02d}T12:00:00Z",
                json.dumps({"kind": "hidden", "start": 1, "end": 2, "hand": "left"}),
                json.dumps(
                    {"passed": passed, "assisted": assisted, "capture_ok": True}
                ),
            ),
        )
    row = retention_history(
        store, "e25-1", now=datetime(2026, 11, 7, tzinfo=timezone.utc)
    )[0]
    assert row["passes"] == 4 and row["tests"] == 5 and row["assisted"] == 1
    assert row["current"] and row["review_due"] and row["interval_days"] == 1
    assert sum(event["delayed"] and event["passed"] for event in row["events"]) == 2


def test_simulation_starting_before_capture_is_excluded_from_progress(tmp_path):
    import time

    from chopin.midi_simulation import MidiSimulation
    from chopin.recorder import Recorder

    store = Store(tmp_path)
    recorder = Recorder(store)
    simulation = MidiSimulation(recorder, None)
    simulation.start(path=None, source_session=None, speed=8)
    try:
        # Learning starts its recorder directly and can begin after simulation.
        sid = recorder.start()
        deadline = time.monotonic() + 2
        while not recorder.simulated_recording and time.monotonic() < deadline:
            time.sleep(0.02)
        assert recorder.stop() == sid
        archived = PracticeTime(store)
        assert archived.evidence(sid)["simulated"]
        assert not list(archived.intervals())
    finally:
        simulation.close()


def test_progress_api_keeps_decisions_practice_context_and_cross_piece_objective(
    tmp_path,
):
    app = create_app(tmp_path, hardware=False)
    store = app.state.store
    reference(store, pitches=SCORE)
    analysed_take(store, 0, changes=[(8, 54)])
    analysed_take(store, 1, changes=[(8, 54)])
    analysed_take(store, 2, changes=[(9, 54)])
    with TestClient(app) as client:
        candidates = client.get("/api/progress/problems").json()
        problem = next(p for p in candidates if p["kind"] == "octave")
        url = f"/api/progress/problems/{PIECE}/{problem['id']}"
        assert client.get(url).json()["evidence"][-1]["excerpt"]
        assert (
            client.put(
                url,
                json={
                    "state": "intentional",
                    "practice_range": {"first_measure": 2, "last_measure": 4},
                },
            ).status_code
            == 200
        )
        assert client.get(url).json()["state"] == "intentional"
        group = client.post(
            "/api/progress/passage-groups",
            json={
                "piece_id": PIECE,
                "title": "Arpeggio entry",
                "members": [p["id"] for p in candidates],
                "first_measure": 2,
                "last_measure": 4,
            },
        ).json()
        assert group["revision"] == 1
        assert client.get("/api/progress/passage-groups").json()[0]["members"] == [
            p["id"] for p in candidates
        ]
        recall = client.post(
            f"/api/progress/pieces/{PIECE}/recall",
            json={
                "practice_range": {"first_measure": 2, "last_measure": 4},
                "scope": "connection",
                "result": "assisted",
            },
        )
        assert recall.status_code == 200
        assert (
            client.get(f"/api/progress/pieces/{PIECE}").json()["self_recall"][0][
                "result"
            ]
            == "assisted"
        )
        assert client.get("/api/progress/suggestions").json()["items"]
        store.execute("UPDATE pieces SET mastery=1.5 WHERE id=?", (PIECE,))
        obj = client.post(
            f"/api/pieces/{PIECE}/objectives",
            json={
                "title": "Balance",
                "state": "improving",
                "linked_pieces": ["e25-1"],
            },
        )
        assert obj.status_code == 200
        assert (
            client.get(f"/api/progress/pieces/{PIECE}").json()["personal"][0]["after"][
                "mastery"
            ]
            == 1.5
        )
        assert (
            client.get("/api/progress/pieces/e25-1").json()["objectives"][0]["title"]
            == "Balance"
        )
        capture = client.post("/api/record/start").json()["id"]
        assert client.put(
            "/api/progress/context",
            json={
                "piece_id": PIECE,
                "problem_id": problem["id"],
                "first_measure": 2,
                "last_measure": 4,
            },
        ).json() == {"saved": True}
        assert client.put("/api/progress/context", json=None).json() == {"saved": True}
        assert (
            store.query(
                "SELECT ended FROM progress_practice_context WHERE session_id=?",
                (capture,),
            )[0]["ended"]
            is not None
        )
        client.post("/api/record/stop")
