"""HTTP boundary for edition-bound score read-throughs."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..mobile_content import approve, approved_entry, manifest
from ..score_certification import CertificationEnded, CertificationNotFound, CertificationUnavailable


class CertificationRange(BaseModel):
    start_measure: int | None = Field(default=None, ge=0)
    end_measure: int | None = Field(default=None, ge=0)
    include_corrections: bool = False


class UndoAttack(BaseModel):
    attack_index: int = Field(gt=0)


def certification_router(studio):
    router = APIRouter(prefix='/api/score-certification')
    certification = studio.certification

    def call(operation, *args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except CertificationNotFound as exc:
            raise HTTPException(404, str(exc)) from exc
        except CertificationEnded as exc:
            raise HTTPException(409, str(exc)) from exc
        except CertificationUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc

    @router.get('/{piece}')
    def certification_state(piece: str):
        return call(certification.state, piece)

    @router.get('/{piece}/mobile-content')
    def export_mobile_content(piece: str):
        certification.bundle(piece)
        with certification.lifecycle_lock:
            return manifest([approved_entry(studio.store, piece)])

    @router.post('/{piece}/{ident}/approve-mobile')
    def approve_mobile(piece: str, ident: str):
        return call(approve, certification, piece, ident)

    @router.post('/{piece}/start')
    def start_certification(piece: str, scope: CertificationRange = CertificationRange()):
        return call(certification.start, piece, studio, **scope.model_dump())

    @router.post('/{piece}/{ident}/finish')
    def finish_certification(piece: str, ident: str):
        return call(certification.stop, piece, ident)

    @router.post('/{piece}/{ident}/pause')
    def pause_certification(piece: str, ident: str):
        return call(certification.stop, piece, ident, through_pause=True)

    @router.post('/{piece}/{ident}/undo-attack')
    def undo_certification_attack(piece: str, ident: str, request: UndoAttack):
        call(certification.undo_attack, piece, ident, request.attack_index)
        return {'undone_attack': request.attack_index}

    @router.post('/{piece}/{ident}/undo')
    def undo_certification_take(piece: str, ident: str):
        return call(certification.undo_take, piece, ident)

    @router.get('/{piece}/{ident}/live')
    def certification_live(piece: str, ident: str):
        return call(certification.live, piece, ident)

    @router.get('/{piece}/{ident}/review')
    def certification_review(piece: str, ident: str):
        return call(certification.review, piece, ident)

    return router
