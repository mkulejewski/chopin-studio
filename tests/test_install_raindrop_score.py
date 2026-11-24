from hashlib import sha256
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from chopin.api.library import router as library_router
from chopin.reference_review import navigation_map
from chopin.store import Store
from scripts import install_raindrop_score as raindrop


@pytest.fixture
def library(tmp_path, monkeypatch):
    store = Store(tmp_path / 'library')
    pdf = tmp_path / 'source.pdf'
    writer = PdfWriter()
    for _ in range(7):
        writer.add_blank_page(width=600, height=800)
    writer.write(pdf)
    reference = b'<score-partwise/>'
    notes = '[{"measure":24,"pitch":77,"onset":92,"duration":0.75}]'
    (store.root / 'references' / 'raindrop.musicxml').write_bytes(reference)
    store.execute(
        "INSERT INTO symbolic_scores VALUES('reference','p28-15','raindrop.musicxml',"
        "'source','licence','first edition','provisional',?,'2026-11-24')",
        (notes,),
    )
    monkeypatch.setattr(raindrop, 'PDF_HASH', sha256(pdf.read_bytes()).hexdigest())
    monkeypatch.setattr(raindrop, 'REFERENCE_HASH', sha256(reference).hexdigest())
    monkeypatch.setattr(raindrop, 'NOTES_HASH', sha256(notes.encode()).hexdigest())
    try:
        yield store, pdf
    finally:
        store.db.close()


def test_install_exposes_pdf_and_map_to_practice(library):
    store, pdf = library
    assert raindrop.install(store.root, pdf)
    assert not raindrop.install(store.root, pdf)

    app = FastAPI()
    app.include_router(library_router(store, None))
    with TestClient(app) as client:
        catalogue = client.get('/api/library').json()
        piece = next(piece for piece in catalogue['pieces'] if piece['id'] == 'p28-15')
        assert (piece['start_page'], piece['end_page'], piece['provisional_reference_count']) == (4, 7, 1)
        response = client.get('/api/volumes/schott/pdf')
        assert response.status_code == 200
        assert response.content == pdf.read_bytes()

    reference = store.query("SELECT * FROM symbolic_scores WHERE id='reference'")[0]
    assert reference['quality'] == 'provisional'
    assert navigation_map(store, reference) == [
        {'measure': 1, 'pdf_page': 4}, {'measure': 24, 'pdf_page': 5},
        {'measure': 48, 'pdf_page': 6}, {'measure': 68, 'pdf_page': 7},
    ]


def test_install_preserves_calibration_and_requires_unchanged_numbering(library):
    store, pdf = library
    store.execute("INSERT INTO page_maps VALUES('p28-15', 1, 1)")
    with pytest.raises(ValueError, match='Preserving.*calibration'):
        raindrop.install(store.root, pdf)
    assert store.query("SELECT pdf_page FROM page_maps WHERE piece_id='p28-15'") == [{'pdf_page': 1}]
    store.execute("DELETE FROM page_maps WHERE piece_id='p28-15'")
    store.execute("UPDATE symbolic_scores SET notes='[]' WHERE id='reference'")
    with pytest.raises(ValueError, match='stored numbering differs'):
        raindrop.install(store.root, pdf)
    assert not list((store.root / 'scores').iterdir())


def test_install_retries_after_rolled_back_page_write(library):
    store, pdf = library
    store.execute(
        "CREATE TRIGGER test_failure BEFORE INSERT ON page_maps "
        "BEGIN SELECT RAISE(ABORT, 'test page write failure'); END"
    )
    with pytest.raises(sqlite3.IntegrityError, match='test page write failure'):
        raindrop.install(store.root, pdf)
    assert store.query("SELECT filename FROM volumes WHERE id='schott'") == [{'filename': None}]
    assert store.query("SELECT start_page FROM pieces WHERE id='p28-15'") == [{'start_page': None}]
    store.execute("DROP TRIGGER test_failure")
    assert raindrop.install(store.root, pdf)
