import json
import shutil
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from fastapi.testclient import TestClient
from pypdf import PdfWriter
import pytest

from chopin.app import create_app
from chopin.digitization.comparison import compare
from chopin.digitization.jobs import prepare
from chopin.digitization.pages import audiveris_page_ends
from chopin.digitization.engines import save_json
from chopin.score_preference import practice_references

XML = """<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note></measure></part></score-partwise>"""


def test_audiveris_sheet_ends_require_an_ordered_single_work(tmp_path):
    attempt = tmp_path / "audiveris-fixture"
    attempt.mkdir()
    job = dict(
        first=22,
        last=23,
        engines={"audiveris": {"attempt": attempt.name}},
    )
    book = """<book>
      <sheet number="1"><page id="1" delta-measure-id="24"/></sheet>
      <sheet number="2"><page id="1" delta-measure-id="13"/></sheet>
      <score><page sheet-number="1" sheet-page-id="1"/>
        <page sheet-number="2" sheet-page-id="1"/></score></book>"""
    with ZipFile(attempt / "fixture.omr", "w") as archive:
        archive.writestr("book.xml", book)
    assert audiveris_page_ends(tmp_path, job) == [24, 37]
    with ZipFile(attempt / "fixture.omr", "w") as archive:
        archive.writestr(
            "book.xml", book.replace('sheet-number="2"', 'sheet-number="1"')
        )
    assert audiveris_page_ends(tmp_path, job) == []


def test_independent_work_movement_and_visual_approval(tmp_path):
    app = create_app(tmp_path, hardware=False)
    with TestClient(app) as client:
        body = dict(
            composer="Ludwig van Beethoven",
            title="Sonata",
            genre="Sonatas",
            opus="27/2",
            musical_key="",
        )
        parent = client.post("/api/pieces", json=body).json()["id"]
        piece = client.post(
            "/api/pieces", json={**body, "title": "Adagio", "parent_id": parent}
        ).json()["id"]
        assert (
            client.put(
                "/api/pieces/" + parent, json={**body, "parent_id": piece}
            ).status_code
            >= 400
        )
        volume = client.post(
            "/api/volumes", json={"title": "Local edition", "edition": "Test edition"}
        ).json()["id"]
        source = tmp_path / "scores" / "fixture.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=400)
        writer.write(source)
        store = app.state.store
        store.execute(
            "UPDATE volumes SET filename=?,pages=1 WHERE id=?", (source.name, volume)
        )
        store.execute(
            "UPDATE pieces SET volume_id=?,start_page=1,end_page=1 WHERE id=?",
            (volume, piece),
        )
        folder = prepare(
            tmp_path / "digital-studio",
            source,
            {"id": piece, "volume_id": volume, "composer": body["composer"]},
            "Test edition",
            1,
            1,
            {"pixels": 2400},
        )
        job = json.loads((folder / "job.json").read_text())
        save_json(folder / "job.json", {**job, "status": "needs review"})
        response = client.get("/api/digital-studio/jobs")
        assert response.is_success
        assert response.json() == [
            {
                "id": folder.name,
                "piece_id": piece,
                "edition": "Test edition",
                "first": 1,
                "last": 1,
                "status": "needs review",
                "running": False,
                "issue_count": None,
                "error": None,
                "engines": {},
            }
        ]
        (folder / "candidate.musicxml").write_text(XML)
        save_json(folder / "issues.json", [])
        path = "/api/digital-studio/" + folder.name + "/review"
        review = client.get(path).json()

        def change(kind, **kwargs):
            return client.post(
                path, json=dict(version=review["version"], kind=kind, **kwargs)
            )

        assert change("approve", reason="test reviewer").status_code >= 400
        bar = ET.fromstring(review["xml"]).find(".//measure")
        note_id = bar.find("note").get("id")
        bar.find(".//step").text = "D"
        review = change(
            "edit", fragment=ET.tostring(bar, encoding="unicode"), reason="Printed D"
        ).json()
        assert note_id in review["xml"] and "<step>D</step>" in review["xml"]
        review = change("undo").json()
        assert "<step>C</step>" in review["xml"]
        review = change("redo").json()
        for dimension in review["dimensions"]:
            review = change("coverage", dimension=dimension, page=1).json()
        assert change("approve", reason="fixture reviewer").is_success
        assert store.query(
            "SELECT quality FROM practice_scores WHERE piece_id=?", (piece,)
        ) == [{"quality": "verified"}]
        from chopin.reference_review import navigation_map

        approved = store.query(
            "SELECT * FROM practice_scores WHERE piece_id=?", (piece,)
        )[0]
        assert navigation_map(store, approved) == [{"measure": 1, "pdf_page": 1}]
        plan_url = path.removesuffix("/review") + "/lesson"
        plan = client.get(plan_url).json()
        assert client.post(
            plan_url, json={**plan, "reviewer": "fixture reviewer"}
        ).is_success
        assert client.post(
            "/api/learning/selection", json={"piece_id": piece}
        ).is_success
        assert (
            client.get("/api/learning/" + piece).json()["lesson"]["piece_id"] == piece
        )
        from chopin.learning_profiles import load_profile, save_profile
        from chopin.learning_transfer import chunk_flags, mark

        old = store.setting("studio_lesson_" + piece)
        profile = load_profile(store, old)
        first_stage = "0:visible:1:1"
        profile.update(completed=[first_stage], stage_index=1)
        profile["hand_progress"]["left"] = {
            "completed": [first_stage],
            "stage_index": 1,
            "streak": 0,
        }
        save_profile(store, old, profile)
        mark(store, old, profile, 0, True)

        review = client.get(path).json()
        bar = ET.fromstring(review["xml"]).find(".//measure")
        bar.find(".//step").text = "E"
        lead = ET.fromstring(
            '<note><grace slash="yes"/><pitch><step>D</step><octave>4</octave></pitch>'
            "<type>eighth</type></note>"
        )
        bar.insert(1, lead)
        notation = ET.SubElement(bar[-1], "notations")
        ET.SubElement(ET.SubElement(notation, "ornaments"), "trill-mark")
        review = change(
            "edit", fragment=ET.tostring(bar, encoding="unicode"), reason="Printed E"
        ).json()
        for dimension in review["dimensions"]:
            review = change("coverage", dimension=dimension, page=1).json()
        assert change("approve", reason="fixture reviewer").is_success
        revised = client.get(plan_url).json()
        assert revised["migration"]["changed_measures"] == {"1": [1], "2": []}
        assert revised["grace_measures"] == [1]
        ornament = revised["ornaments"][0]
        assert ornament["principal"] == 64
        assert not client.post(
            plan_url, json={**revised, "reviewer": "fixture reviewer"}
        ).is_success
        assert client.post(
            plan_url,
            json={
                **revised,
                "reviewer": "fixture reviewer",
                "migration_token": revised["migration"]["token"],
                "reviewed_special_notation": True,
                "ornament_pitches": {ornament["id"]: [64, 65]},
            },
        ).is_success
        new = store.setting("studio_lesson_" + piece)
        migrated = load_profile(store, new)
        assert new["measures"][0]["staves"][0] == [["-1/64", [62]], ["0", [64]]]
        assert new["ornaments"][0]["pitches"] == [64, 65]
        assert migrated["completed"] == []
        assert migrated["hand_progress"]["left"]["completed"] == [first_stage]
        assert chunk_flags(store, new, migrated)[0]["learnt"]
        assert store.setting("studio_lesson_archive_" + piece + "_" + old["revision"])
        revision = review["head"]
        assert client.delete("/api/digital-studio/" + folder.name + "/job").is_success
        assert client.get("/api/digital-studio/jobs").json() == []
        assert client.get("/api/digital-studio/pieces/" + piece).json()["jobs"] == []
        assert (
            client.post("/api/digital-studio/" + folder.name + "/retry").status_code
            == 404
        )
        assert client.get(path).json()["head"] == revision
        assert (folder / "candidate.musicxml").read_text() == XML
        assert practice_references(store, piece)
        regenerated = client.post(
            "/api/digital-studio/pieces/" + piece,
            json={"volume_id": volume, "first": 1, "last": 1, "pixels": 2400},
        )
        # A request with identical preprocessing reopens an archived job.
        assert regenerated.is_success
        assert regenerated.json()["id"] == folder.name
        assert client.get("/api/digital-studio/jobs").json()[0]["id"] == folder.name
        store.execute("UPDATE volumes SET edition='Other' WHERE id=?", (volume,))
        assert not store.query(
            "SELECT id FROM practice_scores WHERE piece_id=?", (piece,)
        )
        assert store.query("SELECT id FROM symbolic_scores WHERE piece_id=?", (piece,))


def test_written_notation_comparison(tmp_path):
    a, b = tmp_path / "a.xml", tmp_path / "b.xml"
    a.write_text(XML)
    b.write_text(XML)
    assert compare(a, b) == []
    b.write_text(XML.replace("</duration>", "</duration><voice>2</voice>"))
    assert [i["reason"] for i in compare(a, b)] == ["voice"]


def test_installed_copy_keeps_source_scan_and_revision_history(tmp_path):
    with TestClient(create_app(tmp_path, hardware=False)) as client:
        store = client.app.state.store
        copy_id = client.post(
            "/api/pieces/p28-4/references",
            files={"file": ("draft.musicxml", XML.encode(), "application/xml")},
        ).json()["id"]
        copy_file = tmp_path / "references" / (copy_id + ".musicxml")
        original = copy_file.read_bytes()
        store.execute(
            """INSERT INTO symbolic_scores
            SELECT 'midi-fixture',piece_id,'fixture.mid',source,licence,edition,quality,notes,created
            FROM symbolic_scores WHERE id=?""",
            (copy_id,),
        )
        base = "/api/digital-studio/"
        copies_url = base + "copies"
        open_url = copies_url + "/" + copy_id
        copies = client.get(copies_url).json()
        piece_copies = [row for row in copies if row["piece_id"] == "p28-4"]
        assert [row["id"] for row in piece_copies] == [copy_id]
        assert piece_copies[0]["unavailable"]
        assert client.post(open_url).status_code == 400
        assert client.post(copies_url + "/midi-fixture").status_code == 404
        other_copy = client.post(
            "/api/pieces/n9-2/references",
            files={"file": ("other.musicxml", XML.encode(), "application/xml")},
        ).json()["id"]
        piece_studio = base + "pieces/p28-4"
        assert client.get(piece_studio).json()["copies"] == piece_copies
        assert [
            row["id"] for row in client.get(base + "pieces/n9-2").json()["copies"]
        ] == [other_copy]
        library_piece = next(
            row
            for row in client.get("/api/library").json()["pieces"]
            if row["id"] == "p28-4"
        )
        assert library_piece["reference_count"] == 2
        assert library_piece["musicxml_reference_count"] == 1
        current = base + "jobs?include_reviews=true"
        assert client.get(current).json() == []

        volume = client.post(
            "/api/volumes", json={"title": "Scan", "edition": "Printed edition"}
        ).json()["id"]
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=400)
        writer.add_blank_page(width=300, height=400)
        source = tmp_path / "scores" / "fixture.pdf"
        writer.write(source)
        store.execute(
            "UPDATE volumes SET filename=?,pages=2 WHERE id=?", (source.name, volume)
        )
        store.execute(
            "UPDATE pieces SET volume_id=?,start_page=2,end_page=2 WHERE id='p28-4'",
            (volume,),
        )
        newer = client.post(
            "/api/pieces/p28-4/references",
            files={"file": ("unmatched.musicxml", XML.encode(), "application/xml")},
        ).json()["id"]
        store.execute(
            "UPDATE symbolic_scores SET edition='Other edition' WHERE id=?", (newer,)
        )
        store.execute(
            "UPDATE pieces SET preferred_edition=(SELECT edition FROM symbolic_scores WHERE id=?) WHERE id='p28-4'",
            (copy_id,),
        )
        assert [row["id"] for row in client.get(piece_studio).json()["copies"]] == [
            copy_id
        ]
        opened = client.post(open_url).json()
        ident = opened["id"]
        assert opened["first"] == opened["last"] == 2
        assert opened["edition"] == "Printed edition"
        assert opened["copy_edition"] != opened["edition"]
        assert client.get(base + "jobs").json() == []
        assert client.get(current).json() == [{**opened, "piece_id": "p28-4"}]
        assert client.post(base + ident + "/retry").status_code == 404
        assert client.get(base + ident + "/pdf").content == source.read_bytes()
        path = base + ident + "/review"
        review = client.get(path).json()
        assert review["issues"] == []
        measure = ET.fromstring(review["xml"]).find(".//measure")
        measure.find(".//step").text = "D"

        def change(kind, **fields):
            return client.post(
                path, json={"kind": kind, "version": review["version"], **fields}
            )

        edit = {
            "fragment": ET.tostring(measure, encoding="unicode"),
            "reason": "Printed D",
        }
        response = change("edit", **edit)
        assert response.is_success
        assert change("edit", **edit).status_code == 409
        review = response.json()
        assert client.post(open_url).json() == opened
        assert client.get(piece_studio).json()["copies"][0]["reviews"] == [opened]
        assert client.get(path).json()["head"] == review["head"]
        assert (
            "<step>D</step>"
            in client.get(base + ident + "/revision/" + review["head"]).text
        )
        assert change("approve", reason="Fixture reviewer").status_code == 400
        assert copy_file.read_bytes() == original
        assert store.query(
            "SELECT quality FROM symbolic_scores WHERE id=?", (copy_id,)
        ) == [{"quality": "provisional"}]
        review = change("undo").json()
        assert "<step>C</step>" in review["xml"]
        review = change("redo").json()
        assert "<step>D</step>" in review["xml"]
        for dimension in review["dimensions"]:
            review = change("coverage", dimension=dimension, page=2).json()
        assert change("approve", reason="Fixture reviewer").is_success
        assert client.get(current).json() == []
        approved = store.query(
            "SELECT * FROM practice_scores WHERE quality='verified'"
        )[0]
        installed = client.get(piece_studio).json()["copies"]
        assert [row["id"] for row in installed] == [approved["id"]]
        assert installed[0]["reviews"] == [opened]
        selected = practice_references(store, "p28-4")
        assert [
            row["id"] for row in selected if row["filename"].endswith(".musicxml")
        ] == [approved["id"]]
        assert approved["id"] != copy_id
        assert approved["edition"] == "Printed edition"
        assert copy_id in approved["source"]
        assert json.loads(approved["notes"])[0]["pitch"] == 62
        assert copy_file.read_bytes() == original
        store.execute("UPDATE pieces SET start_page=1,end_page=1 WHERE id='p28-4'")
        assert client.post(open_url).json()["id"] != ident
        assert "<step>D</step>" in client.get(path).json()["xml"]
        assert client.get(base + ident + "/pdf").content == source.read_bytes()
        review = client.get(path).json()
        assert change("approve", reason="Fixture reviewer").status_code == 400


def test_packaged_learning_study_is_reviewable_without_becoming_a_practice_score(
    tmp_path, monkeypatch
):
    from copy import deepcopy

    from chopin.digitization import copies
    from chopin.digitization.engines import digest

    bundle = deepcopy(copies.lesson("n15-1"))
    with TestClient(create_app(tmp_path, hardware=False)) as client:
        store = client.app.state.store
        imported = client.post(
            "/api/pieces/n15-1/references",
            files={"file": ("first-edition.musicxml", XML.encode(), "application/xml")},
        ).json()["id"]
        base = "/api/digital-studio/"
        piece = base + "pieces/n15-1"
        start = base + "copies/learning:n15-1"
        available = client.get(piece).json()["copies"]
        assert [row["id"] for row in available] == ["learning:n15-1"]
        assert available[0]["quality"] == "learning"
        assert available[0]["unavailable"]
        assert client.post(start).status_code == 400
        source = tmp_path / "scores" / "fixture.pdf"
        writer = PdfWriter()
        for _ in range(25):
            writer.add_blank_page(width=300, height=400)
        writer.write(source)
        store.execute(
            "UPDATE volumes SET filename=?,pages=25 WHERE id='nocturnes'",
            (source.name,),
        )
        assert client.post(start).status_code == 400
        bundle["source"]["pdf_sha256"] = digest(source)
        monkeypatch.setattr(copies, "lesson", lambda _piece: bundle)
        opened = client.post(start).json()
        assert opened["learning_study"] and [opened["first"], opened["last"]] == [
            22,
            25,
        ]
        path = base + opened["id"]
        assert client.get(path + "/pdf").content == source.read_bytes()
        assert client.delete(path + "/job").status_code == 404
        review = client.get(path + "/review").json()
        measures = ET.fromstring(review["xml"]).findall("part/measure")
        assert len(measures) == 75
        assert [
            bar.get("number") for bar in measures if bar.find("print") is not None
        ] == ["25", "37", "50"]
        assert "rhythm, rests and ties" not in review["dimensions"]
        assert (
            client.post(
                path + "/review",
                json={
                    "version": review["version"],
                    "kind": "approve",
                    "reason": "Fixture",
                },
            ).status_code
            == 400
        )
        note = measures[0].find(".//pitch/step")
        note.text = "C" if note.text != "C" else "D"
        response = client.post(
            path + "/review",
            json={
                "version": review["version"],
                "kind": "edit",
                "fragment": ET.tostring(measures[0], encoding="unicode"),
            },
        )
        assert response.is_success, response.text
        assert client.get(base + "jobs?include_reviews=true").json()[0][
            "learning_study"
        ]
        assert [row["id"] for row in practice_references(store, "n15-1")] == [imported]
        assert client.get("/api/references/" + imported + "/musicxml").is_success
        store.execute(
            "UPDATE symbolic_scores SET quality='verified' WHERE id=?", (imported,)
        )
        preferred = client.get(piece).json()["copies"]
        assert [row["id"] for row in preferred] == [imported]
        assert preferred[0]["reviews"] == [opened]


def test_legacy_copy_edits_can_repair_existing_validation_errors():
    from chopin.digitization.review import validate

    original = XML.replace('<measure number="1"', '<measure vendor="legacy" number="1"')
    corrected = original.replace("<step>C</step>", "<step>D</step>")
    validate(corrected.encode(), original.encode())
    with pytest.raises(ValueError, match="vendor"):
        validate(corrected.encode())
    with pytest.raises(ValueError, match="bad"):
        validate(
            corrected.replace("<note>", '<note bad="extra">').encode(),
            original.encode(),
        )


@pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="Poppler is unavailable")
def test_job_resumes_and_preserves_successful_engine_attempt(tmp_path, monkeypatch):
    from chopin.digitization import jobs

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=300)
    writer.add_blank_page(width=200, height=300)
    source = tmp_path / "source.pdf"
    writer.write(source)
    folder = prepare(
        tmp_path / "jobs",
        source,
        {"id": "test", "volume_id": "test", "composer": "Test"},
        "Fixture edition",
        1,
        2,
        {"pixels": 1000},
    )
    calls = []

    def transcribe(engine, pages, attempt, cancelled):
        assert len(pages) == 2 and all(path.is_file() for path in pages)
        calls.append(engine)
        if calls == ["audiveris", "homr"]:
            raise ValueError("Malformed engine export")
        (attempt / "normalized.xml").write_text(XML)
        return {"xml_sha256": "fixture", "raw_sha256": "fixture"}

    monkeypatch.setattr(jobs, "transcribe", transcribe)
    partial = jobs.execute(folder)
    assert partial["status"] == "failed"
    assert partial["engines"]["homr"]["error"] == "Malformed engine export"
    audited = jobs.execute(folder)
    assert audited["status"] == "needs review"
    assert audited["issue_count"] == 0
    assert audited["engines"]["audiveris"] == partial["engines"]["audiveris"]
    assert jobs.execute(folder) == audited
    assert calls == ["audiveris", "homr", "homr"]


def test_java_sort_retry_uses_the_diagnostic_from_the_exact_attempt(tmp_path):
    from chopin.digitization.jobs import retry_sort

    failed = {"attempt": "audiveris-test", "error": "Engine exited with status 1"}
    attempt = tmp_path / failed["attempt"]
    attempt.mkdir()
    log = attempt / "engine.log"
    log.write_text("Engine failed for insufficient staff resolution")
    assert not retry_sort(tmp_path, failed)
    log.write_text("Comparison method violates its general contract!")
    assert retry_sort(tmp_path, failed)
    assert not retry_sort(tmp_path, {**failed, "legacy_java_sort": True})
