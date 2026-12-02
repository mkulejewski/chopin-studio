"""Library metadata, PDF uploads and per-piece viewing preferences."""

from uuid import uuid4
from pydantic import BaseModel, Field
import logging

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse
from ..assessment import library_performance
from ..imports import import_pdf_file

log = logging.getLogger(__name__)


from fastapi import APIRouter

from .models import PieceUpdate, ViewUpdate


class Edition(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    edition: str = Field(min_length=1, max_length=200)
    source: str = Field(default="", max_length=1000)


def router(store, save_upload, digital=None):
    app = APIRouter()

    @app.get("/api/library")
    def library():
        pieces = store.query(
            "SELECT p.*, (SELECT COUNT(*) FROM symbolic_scores s WHERE s.piece_id=p.id) AS reference_count, "
            "(SELECT COUNT(*) FROM symbolic_scores s WHERE s.piece_id=p.id AND lower(s.filename) LIKE '%.musicxml') AS musicxml_reference_count, "
            "(SELECT COUNT(*) FROM practice_scores s WHERE s.piece_id=p.id AND s.quality='verified') AS verified_reference_count, "
            "(SELECT COUNT(*) FROM symbolic_scores s WHERE s.piece_id=p.id AND s.quality='provisional') AS provisional_reference_count "
            "FROM pieces p ORDER BY composer, genre, collection, opus, title"
        )
        return {
            "pieces": digital.enrich(pieces) if digital else pieces,
            "volumes": store.query("SELECT * FROM volumes"),
        }

    @app.get("/api/library/performance")
    def performance():
        return library_performance(store)

    @app.post("/api/volumes")
    def new_edition(body: Edition):
        ident = uuid4().hex
        store.execute(
            "INSERT INTO volumes(id,title,edition,source) VALUES(?,?,?,?)",
            (ident, body.title, body.edition, body.source),
        )
        return {"id": ident}

    def save_piece(ident, piece, creating):
        from ..catalogue import catalogue_path

        with store.transaction():
            if creating:
                store.execute(
                    "INSERT INTO pieces(id,title,genre,opus,musical_key) VALUES(?,?,?,?,?)",
                    (ident, piece.title, piece.genre, piece.opus, piece.musical_key),
                )
            existing = store.query("SELECT * FROM pieces WHERE id=?", (ident,))
            if not existing:
                raise HTTPException(404, "Piece not found")
            fields = piece.model_dump()
            # Older clients do not know about hierarchy or composer fields.
            for key in ("collection", "parent_id", "composer", "preferred_edition"):
                if not creating and key not in piece.model_fields_set:
                    fields[key] = existing[0][key]
            if creating and "preferred_edition" not in piece.model_fields_set:
                fields["preferred_edition"] = ""
            for key in ("title", "genre", "composer"):
                fields[key] = fields[key].strip()
                if not fields[key]:
                    raise ValueError(f"Enter a {key}")
            parent = fields["parent_id"]
            if parent:
                ancestors = store.query(
                    """WITH RECURSIVE parents(id,composer,parent_id) AS (
                    SELECT id,composer,parent_id FROM pieces WHERE id=?
                    UNION SELECT p.id,p.composer,p.parent_id FROM pieces p JOIN parents a ON p.id=a.parent_id
                    ) SELECT * FROM parents""",
                    (parent,),
                )
                if not ancestors or any(
                    row["id"] == ident or row["composer"] != fields["composer"]
                    for row in ancestors
                ):
                    raise ValueError(
                        "Choose a parent work by the same composer outside this work’s descendants"
                    )
            if store.query(
                "SELECT id FROM pieces WHERE parent_id=? AND composer<>?",
                (ident, fields["composer"]),
            ):
                raise ValueError("Move the linked movements before changing composer")
            volume = store.query(
                "SELECT pages FROM volumes WHERE id=?", (piece.volume_id,)
            )
            if piece.volume_id and not volume:
                raise HTTPException(404, "Volume not found")
            if bool(piece.start_page) != bool(piece.end_page) or (
                piece.start_page
                and (
                    not volume
                    or piece.end_page < piece.start_page
                    or (volume[0]["pages"] and piece.end_page > volume[0]["pages"])
                )
            ):
                raise ValueError(
                    "Set both page bounds in order and within the selected PDF"
                )
            fields["catalogue_path"] = catalogue_path(
                piece.genre, piece.opus, fields["composer"], piece.title
            )
            store.execute(
                "UPDATE pieces SET "
                + ",".join(k + "=?" for k in fields)
                + " WHERE id=?",
                (*fields.values(), ident),
            )
        return {"id": ident, "ok": True}

    @app.post("/api/pieces")
    def create_piece(piece: PieceUpdate):
        return save_piece(uuid4().hex, piece, True)

    @app.put("/api/pieces/{ident}")
    def update_piece(ident: str, piece: PieceUpdate):
        return save_piece(ident, piece, False)

    @app.put("/api/pieces/{ident}/view")
    def update_view(ident: str, view: ViewUpdate):
        store.execute(
            "UPDATE pieces SET view=? WHERE id=?", (view.model_dump_json(), ident)
        )
        return {"ok": True}

    @app.post("/api/volumes/{ident}/pdf")
    async def import_pdf(ident: str, file: UploadFile):
        if not store.query("SELECT id FROM volumes WHERE id=?", (ident,)):
            raise HTTPException(404, "Volume not found")
        target = await save_upload(file, store.root / "scores", ".pdf")
        pages = import_pdf_file(store, ident, target)
        return {"pages": pages}

    @app.get("/api/volumes/{ident}/pdf")
    def pdf(ident: str):
        row = store.query("SELECT filename FROM volumes WHERE id=?", (ident,))
        if not row or not row[0]["filename"]:
            raise HTTPException(404, "Import this volume first")
        return FileResponse(
            store.root / "scores" / row[0]["filename"], media_type="application/pdf"
        )

    return app
