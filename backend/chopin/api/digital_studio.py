"""Linux Library endpoints for local transcription, visual edits and approval."""

import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from ..digitization import copies, review
from ..digitization.engines import executable, save_json
from ..digitization.jobs import prepare
from ..digitization.pages import audiveris_page_ends


class Generate(BaseModel):
    volume_id: str = Field(max_length=100)
    first: int = Field(ge=1)
    last: int = Field(ge=1)
    pixels: int = Field(ge=1000, le=3600, default=2400)
    rotate: Literal[0, 90, 180, 270] = 0
    crop: tuple[float, float, float, float] = (0, 0, 1, 1)
    denoise: bool = False
    trim: bool = False
    deskew: bool = False


class Decision(BaseModel):
    version: int = Field(ge=1)
    kind: Literal["edit", "undo", "redo", "resolve", "coverage", "approve"]
    measure: int = 1
    issue: int = 0
    page: int = 1
    reason: str = Field(default="", max_length=1000)
    dimension: str = ""
    fragment: str = Field(default="", max_length=500000)


class DigitalStudio:
    def __init__(self, store):
        self.store = store
        self.root = Path(
            os.environ.get("CHOPIN_SCORE_STUDIO_DIR", store.root / "digital-studio")
        ).resolve()
        self.copy_root = store.root / "digital-studio" / "reference-reviews"
        self.executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="score-studio"
        )
        self.lock = threading.Lock()
        self.pending = set()
        self.closed = False

    def jobs(self):
        return [
            json.loads(path.read_text())
            for path in self.root.glob("*/job.json")
            if not (path.parent / "removed").exists()
        ]

    def enrich(self, pieces):
        reviewed = {
            r["job_id"]: (len(json.loads(r["state"])["decisions"]), bool(r["approved"]))
            for r in self.store.query(
                """SELECT r.job_id,r.state,EXISTS(SELECT 1 FROM studio_approvals a
                WHERE a.job_id=r.job_id AND a.revision=r.head AND a.active=1) AS approved
                FROM studio_reviews r"""
            )
        }
        grouped = {}
        for job in self.jobs():
            counts = grouped.setdefault(job["piece_id"], [0, 0, 0])
            counts[0] += 1
            resolved, approved = reviewed.get(job["id"], (0, False))
            counts[1] += max(0, job.get("issue_count", 0) - resolved)
            counts[2] += job["status"] == "needs review" and not approved
        preferred = copies.preferred(self.store)
        for p in pieces:
            p["omr_jobs"], p["omr_issues"], p["omr_pending"] = grouped.get(
                p["id"], (0, 0, 0)
            )
            p["digital_copy_quality"] = preferred.get(p["id"], {}).get("quality")
        return pieces

    def folder(self, ident, *, engine_only=False):
        if re.fullmatch(r"[0-9a-f]{64}", ident):
            roots = (self.root,) if engine_only else (self.root, self.copy_root)
            for root in roots:
                folder = root / ident
                if (folder / "job.json").is_file():
                    return folder
        raise HTTPException(404, "Unknown Digital Score Studio review or job")

    def generate(self, folder):
        with self.lock:
            if (
                json.loads((folder / "job.json").read_text())["status"]
                != "needs review"
            ):
                self._schedule(folder)
            (folder / "removed").unlink(missing_ok=True)

    def _schedule(self, folder):
        if folder in self.pending:
            return
        if self.closed or len(self.pending) >= 64:
            raise ValueError("Digitization queue is full or closing")
        (folder / "cancel").unlink(missing_ok=True)
        self.pending.add(folder)
        self.executor.submit(self.worker, folder)

    def retry(self, folder):
        with self.lock:
            if (folder / "removed").exists():
                raise HTTPException(404, "Digitization job was removed from the list")
            self._schedule(folder)

    def remove(self, folder):
        with self.lock:
            if folder in self.pending:
                raise HTTPException(
                    409, "Wait for the digitization job to finish or cancel it first"
                )
            (folder / "removed").touch()

    def worker(self, folder):
        try:
            result = subprocess.run(
                [
                    "systemd-run",
                    "--user",
                    "--scope",
                    "--quiet",
                    "--collect",
                    "-p",
                    "CPUQuota=100%",
                    "-p",
                    "MemoryHigh=2G",
                    "-p",
                    "MemoryMax=3G",
                    "-p",
                    "MemorySwapMax=0",
                    "-p",
                    "TasksMax=256",
                    "-p",
                    "CPUWeight=10",
                    "-p",
                    "IOWeight=10",
                    "nice",
                    "-n",
                    "15",
                    sys.executable,
                    "-m",
                    "chopin.digitization.jobs",
                    str(folder),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if result.returncode:
                raise RuntimeError()
        except (OSError, RuntimeError):
            job = json.loads((folder / "job.json").read_text())
            job.update(
                status="failed",
                error="Capped worker unavailable or interrupted. Retry the job.",
            )
            save_json(folder / "job.json", job)
        finally:
            with self.lock:
                self.pending.discard(folder)

    def close(self):
        with self.lock:
            self.closed = True
            for folder in self.pending:
                (folder / "cancel").touch()
        self.executor.shutdown(wait=True, cancel_futures=True)


class TeachingChunk(BaseModel):
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    focus: str = Field(min_length=1, max_length=1000)
    section: int = Field(default=0, ge=0)


class TeachingSection(BaseModel):
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=200)


class TeachingPlan(BaseModel):
    migration_token: str = ""
    rule_decisions: dict[str, str] = Field(default_factory=dict)
    revision: str
    reviewer: str = Field(min_length=1, max_length=200)
    chunks: list[TeachingChunk] = Field(min_length=1, max_length=100)
    sections: list[TeachingSection] = Field(default_factory=list, max_length=100)
    section_order: list[int] = Field(default_factory=list, max_length=100)
    reviewed_special_notation: bool = False
    ornament_pitches: dict[str, list[int]] = Field(default_factory=dict)


def router(studio, selection):
    api = APIRouter(prefix="/api/digital-studio")
    store = studio.store

    @api.get("/copies")
    def installed_copies():
        return copies.inventory(store, studio.copy_root)

    @api.post("/copies/{reference_id}")
    def open_copy(reference_id: str):
        return copies.open_review(store, studio.copy_root, reference_id)

    @api.get("/jobs")
    def all_jobs(include_reviews: bool = False):
        with studio.lock:
            pending = studio.pending.copy()
        jobs = [
            {
                **{
                    key: job[key]
                    for key in ("id", "piece_id", "edition", "first", "last", "status")
                },
                "running": studio.root / job["id"] in pending,
                "issue_count": job.get("issue_count"),
                "error": job.get("error"),
                "engines": {
                    engine: {
                        "version": result.get("version"),
                        "error": result.get("error"),
                    }
                    for engine, result in job["engines"].items()
                },
            }
            for job in studio.jobs()
        ]
        if include_reviews:
            jobs.extend(copies.current_reviews(store, studio.copy_root))
        return jobs

    @api.get("/pieces/{piece}")
    def jobs(piece: str):
        availability = {}
        for engine in ("audiveris", "homr"):
            try:
                executable(engine)
                availability[engine] = "installed"
            except ValueError as exc:
                availability[engine] = str(exc)
        return {
            "jobs": [
                {**job, "running": studio.root / job["id"] in studio.pending}
                for job in studio.jobs()
                if job["piece_id"] == piece
            ],
            "engines": availability,
            "copies": copies.inventory(store, studio.copy_root, piece_id=piece),
        }

    @api.post("/pieces/{piece}")
    def generate(piece: str, body: Generate):
        rows = store.query("SELECT id,composer FROM pieces WHERE id=?", (piece,))
        volume = store.query(
            "SELECT filename,edition FROM volumes WHERE id=?", (body.volume_id,)
        )
        if not rows or not volume or not volume[0]["filename"]:
            raise ValueError("Choose an imported PDF")
        settings = {"pixels": body.pixels}
        if body.rotate:
            settings["rotate"] = body.rotate
        for option in ("denoise", "trim", "deskew"):
            if getattr(body, option):
                settings[option] = True
        if body.crop != (0, 0, 1, 1):
            settings["crop"] = list(body.crop)
        folder = prepare(
            studio.root,
            store.root / "scores" / volume[0]["filename"],
            {**rows[0], "volume_id": body.volume_id},
            volume[0]["edition"],
            body.first,
            body.last,
            settings,
        )
        studio.generate(folder)
        return {"id": folder.name}

    @api.post("/{ident}/retry")
    def retry(ident: str):
        studio.retry(studio.folder(ident, engine_only=True))
        return {"ok": True}

    @api.post("/{ident}/cancel")
    def cancel(ident: str):
        (studio.folder(ident, engine_only=True) / "cancel").touch()
        return {"ok": True}

    @api.delete("/{ident}/job")
    def remove_job(ident: str):
        studio.remove(studio.folder(ident, engine_only=True))
        return {"ok": True}

    @api.get("/{ident}/pdf")
    def pdf(ident: str):
        folder = studio.folder(ident)
        job = json.loads((folder / "job.json").read_text())
        return FileResponse(
            folder.parent / "sources" / (job["pdf_sha256"] + ".pdf"),
            media_type="application/pdf",
        )

    @api.get("/{ident}/review")
    def workspace(ident: str):
        folder = studio.folder(ident)
        result = review.read(store, folder)
        from ..digitization.rules import related_rules

        job = json.loads((folder / "job.json").read_text())
        approval = store.query(
            "SELECT reviewer,approved,active FROM studio_approvals WHERE revision=? ORDER BY approved DESC LIMIT 1",
            (result["head"],),
        )
        return {
            **result,
            "approval": approval[0] if approval else None,
            "audiveris_page_ends": audiveris_page_ends(folder, job),
            "rules": related_rules(store, job, result["xml"])
            if "reference_id" not in job
            else [],
            "issues": json.loads((folder / "issues.json").read_text()),
        }

    @api.get("/{ident}/revision/{revision_id}")
    def export(ident: str, revision_id: str):
        studio.folder(ident)
        row = store.query(
            "SELECT xml FROM studio_revisions WHERE id=? AND job_id=?",
            (revision_id, ident),
        )
        if not row:
            raise HTTPException(404, "Unknown revision")
        return Response(
            row[0]["xml"],
            media_type="application/vnd.recordare.musicxml+xml",
            headers={
                "Content-Disposition": 'attachment; filename="reference.musicxml"'
            },
        )

    @api.post("/{ident}/review")
    def decision(ident: str, body: Decision):
        return review.change(store, studio.folder(ident), body)

    @api.get("/{ident}/lesson")
    def lesson_plan(ident: str):
        from ..digitization.evaluation import suggest_prior_allowances
        from ..digitization.lessons import draft

        b = draft(store, studio.folder(ident))
        from ..digitization.migration import current, preview

        old = current(store, b["piece_id"])
        result = {k: b[k] for k in ("revision", "sections", "chunks")}
        if old:
            suggest_prior_allowances(old, b)
            result["migration"] = preview(store, old, b)
            result["chunks"] = result["migration"]["chunks"]
            result["sections"] = old["sections"]
        result["section_order"] = (old or b).get("section_order", [])
        result["ornaments"] = b["ornaments"]
        result["grace_measures"] = [
            bar["number"] for bar in b["measures"] if bar["grace_notes"]
        ]
        return result

    @api.post("/{ident}/lesson")
    def accept_lesson(ident: str, plan: TeachingPlan):
        from ..digitization.lessons import register

        return register(store, selection, studio.folder(ident), plan)

    return api
