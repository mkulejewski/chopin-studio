"""Desktop Progress projections and explicitly saved musical decisions."""

import csv
import io
import json
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, model_validator

from ..practice_time import timestamp
from ..progress_workspace import (
    development,
    problems,
    repertoire,
    suggestions,
    temporal_summary,
)

Decision = Literal[
    "automatic",
    "confirmed",
    "under_practice",
    "resolved_by_user",
    "reference_issue",
    "edition_difference",
    "intentional",
    "dismissed",
    "insufficient_evidence",
]


def local_zone(tz):
    try:
        return ZoneInfo(tz)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise HTTPException(422, "Choose a valid local timezone") from exc


class MeasureRange(BaseModel):
    first_measure: int = Field(ge=0)
    last_measure: int = Field(ge=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.last_measure < self.first_measure:
            raise ValueError("Set the last measure at or after the first")
        return self


class ProblemDecision(BaseModel):
    state: Decision
    practice_range: MeasureRange | None = None
    notes: str = Field("", max_length=4000)


class PassageGroup(MeasureRange):
    piece_id: str
    title: str = Field(min_length=1, max_length=200)
    members: list[str] = Field(min_length=1, max_length=50)
    revision: int = Field(default=1, ge=1)


class PracticeContextRequest(MeasureRange):
    piece_id: str
    problem_id: str = ""
    tempo: float | None = Field(None, gt=0, le=500)


class ManualPractice(BaseModel):
    piece_id: str | None = None
    started: datetime
    seconds: int = Field(ge=1, le=86400)
    kind: Literal["acoustic piano", "score study", "Android", "other"]
    notes: str = Field("", max_length=4000)


class RecallResult(BaseModel):
    practice_range: MeasureRange | None = None
    hand: Literal["left", "right", "both"] = "both"
    scope: Literal["passage", "connection", "random start", "whole piece"] = "passage"
    result: Literal["recalled", "partial", "forgotten", "assisted"]
    notes: str = Field("", max_length=4000)


class SuggestionPreference(BaseModel):
    state: Literal["available", "pinned", "postponed", "dismissed"]
    until: date | None = None


class ProgressSettings(BaseModel):
    playing_gap: float = Field(3, gt=0, le=30)
    study_gap: float = Field(30, gt=0, le=300)
    max_key_hold: float = Field(10, gt=0, le=60)
    successes: int = Field(3, ge=2, le=30)
    days: int = Field(2, ge=2, le=30)
    recent_attempts: int = Field(5, ge=2, le=50)
    recall_days: list[int] = Field(
        default_factory=lambda: [1, 3, 7, 14, 30, 60], min_length=1, max_length=20
    )

    @model_validator(mode="after")
    def check_ranges(self):
        if self.playing_gap > self.study_gap or self.days > self.successes:
            raise ValueError(
                "Study gaps must cover playing gaps, and resolution days must fit the success count"
            )
        if (
            sorted(set(self.recall_days)) != self.recall_days
            or not 1 <= self.recall_days[0] <= self.recall_days[-1] <= 365
        ):
            raise ValueError(
                "Enter strictly increasing recall intervals between 1 and 365 days"
            )
        return self


def router(context):
    app = APIRouter(prefix="/api/progress")
    store = context.store

    @app.get("/repertoire")
    def repertoire_index():
        return repertoire(store)

    @app.get("/calendar")
    def calendar(start: date | None = None, end: date | None = None, tz: str = "UTC"):
        zone = local_zone(tz)
        end = end or datetime.now(zone).date()
        if (
            start is not None
            and (start > end or (end - start).days > 36525)
            or end > datetime.now(zone).date()
        ):
            raise HTTPException(
                422, "Choose an ordered date range ending today or earlier"
            )
        return temporal_summary(store, start, end, zone)

    @app.get("/pieces/{piece_id}/time")
    def piece_time(piece_id: str):
        from ..practice_time import PracticeTime

        context.piece_exists(piece_id)
        return PracticeTime(store).summary(piece_id)

    @app.get("/pieces/{piece_id}")
    def piece(piece_id: str, tz: str = "UTC"):
        context.piece_exists(piece_id)
        return development(store, piece_id, local_zone(tz))

    @app.get("/problems")
    def problem_list(tz: str = "UTC", piece_id: str | None = None):
        return problems(store, local_zone(tz), piece_id, historical=True)

    def find_problem(piece_id, problem_id, tz, *, detail=False):
        context.piece_exists(piece_id)
        problem = next(
            (
                p
                for p in problems(
                    store, local_zone(tz), piece_id, detail=detail, historical=True
                )
                if p["id"] == problem_id
            ),
            None,
        )
        if problem is None:
            raise HTTPException(404, "This problem has no eligible saved evidence")
        return problem

    @app.get("/passage-groups")
    def passage_groups():
        rows = store.query("SELECT * FROM progress_passage_groups ORDER BY title,id")
        return [{**row, "members": json.loads(row["members"])} for row in rows]

    def save_group(ident, body, tz, creating):
        context.piece_exists(body.piece_id)
        candidates = {
            p["id"]: p
            for p in problems(store, local_zone(tz), body.piece_id, historical=True)
        }
        members = list(dict.fromkeys(body.members))
        if not all(member in candidates for member in members):
            raise HTTPException(422, "Choose saved problems from this piece")
        chosen = [candidates[member] for member in members]
        if len({(p["reference_id"], p["reference_revision"]) for p in chosen}) != 1:
            raise HTTPException(
                422, "Group problems that share a digital reference revision"
            )
        if not body.title.strip():
            raise HTTPException(422, "Enter a passage title")
        fields = (
            body.title.strip(),
            body.first_measure,
            body.last_measure,
            json.dumps(members),
        )
        with store.transaction():
            if creating:
                store.execute(
                    """INSERT INTO progress_passage_groups(id,piece_id,title,first_measure,last_measure,members)
                              VALUES(?,?,?,?,?,?)""",
                    (ident, body.piece_id, *fields),
                )
            else:
                rows = store.query(
                    "SELECT revision FROM progress_passage_groups WHERE id=? AND piece_id=?",
                    (ident, body.piece_id),
                )
                if not rows or rows[0]["revision"] != body.revision:
                    raise HTTPException(
                        409, "Passage group changed. Reload and try again."
                    )
                store.execute(
                    """UPDATE progress_passage_groups SET title=?,first_measure=?,last_measure=?,members=?,
                              revision=revision+1 WHERE id=?""",
                    (*fields, ident),
                )
        return {"id": ident, "revision": 1 if creating else body.revision + 1}

    @app.post("/passage-groups")
    def add_group(body: PassageGroup, tz: str = "UTC"):
        return save_group(uuid4().hex, body, tz, True)

    @app.put("/passage-groups/{ident}")
    def edit_group(ident: str, body: PassageGroup, tz: str = "UTC"):
        return save_group(ident, body, tz, False)

    @app.delete("/passage-groups/{ident}")
    def remove_group(ident: str):
        store.execute("DELETE FROM progress_passage_groups WHERE id=?", (ident,))
        return {"ok": True}

    @app.get("/problems/{piece_id}/{problem_id}")
    def problem_detail(piece_id: str, problem_id: str, tz: str = "UTC"):
        problem = find_problem(piece_id, problem_id, tz, detail=True)
        from ..reference_review import navigation_map

        refs = store.query(
            "SELECT * FROM practice_scores WHERE id=?", (problem["reference_id"],)
        )
        if refs and not problem["historical"]:
            map_rows = navigation_map(store, refs[0])
            locations = [
                row for row in map_rows if row["measure"] <= problem["measure"]
            ]
            source = store.query(
                """SELECT v.id AS volume_id,v.filename,v.edition,
                                   a.reference_id AS reviewed FROM pieces p JOIN volumes v ON p.volume_id=v.id
                                   LEFT JOIN studio_approvals a ON a.volume_id=v.id AND a.reference_id=? AND a.active=1
                                   WHERE p.id=?""",
                (problem["reference_id"], piece_id),
            )
            if (
                locations
                and source
                and source[0]["filename"]
                and (
                    source[0]["reviewed"]
                    or source[0]["edition"] == problem["edition"]
                    or problem["reference_id"].startswith("scan-reviewed-")
                )
            ):
                problem["scan_page"] = {
                    "volume": source[0]["volume_id"],
                    "page": max(locations, key=lambda row: row["measure"])["pdf_page"],
                }
        # Keep a representative success and failure available even after many later attempts.
        representative = {item["analysis_id"] for item in problem["evidence"][-8:]}
        for outcome in ("success", "error"):
            selected = next(
                (item for item in reversed(problem["evidence"]) if item[outcome]), None
            )
            if selected:
                representative.add(selected["analysis_id"])
        for evidence in problem["evidence"]:
            if evidence["analysis_id"] not in representative:
                continue
            rows = store.query(
                "SELECT result FROM analyses WHERE id=?", (evidence["analysis_id"],)
            )
            if rows:
                result = json.loads(rows[0]["result"])
                evidence["excerpt"] = [
                    g
                    for g in result.get("note_comparison", [])
                    if g.get("measure") is not None
                    and problem["first_measure"]
                    <= g["measure"]
                    <= problem["last_measure"]
                ]
        return problem

    @app.put("/problems/{piece_id}/{problem_id}")
    def decide(piece_id: str, problem_id: str, body: ProblemDecision, tz: str = "UTC"):
        find_problem(piece_id, problem_id, tz)
        selected = body.practice_range
        store.execute(
            """INSERT INTO progress_problem_decisions
                      (problem_id,piece_id,changed,state,first_measure,last_measure,notes) VALUES(?,?,?,?,?,?,?)""",
            (
                problem_id,
                piece_id,
                datetime.now(timezone.utc).isoformat(),
                body.state,
                selected.first_measure if selected else None,
                selected.last_measure if selected else None,
                body.notes.strip(),
            ),
        )
        return {"ok": True}

    @app.put("/context")
    def practice_context(body: PracticeContextRequest | None = None):
        recorder = context.recorder
        if body:
            context.piece_exists(body.piece_id)
        with recorder.lock, store.transaction():
            status = recorder.status()
            sid = status["active"]
            if not sid or not store.query(
                "SELECT id FROM sessions WHERE id=? AND source='live' AND status='recording'",
                (sid,),
            ):
                return {"saved": False}
            t = status["duration"]
            store.execute(
                "UPDATE progress_practice_context SET ended=? WHERE session_id=? AND ended IS NULL",
                (t, sid),
            )
            if body:
                store.execute(
                    "INSERT INTO progress_practice_context VALUES(?,?,NULL,?,?,?,?,?)",
                    (
                        sid,
                        t,
                        body.piece_id,
                        body.problem_id,
                        body.first_measure,
                        body.last_measure,
                        body.tempo,
                    ),
                )
            return {"saved": True}

    @app.get("/feedback/{session_id}")
    def targeted_feedback(session_id: str, tz: str = "UTC"):
        context.session(session_id)
        bounds = store.query(
            "SELECT * FROM progress_practice_context WHERE session_id=? ORDER BY started",
            (session_id,),
        )
        if not bounds:
            return {"ready": True, "items": []}
        if not store.setting("progress_analysis_ready:" + session_id, False):
            return {"ready": False, "items": []}
        items = []
        for pid in {row["piece_id"] for row in bounds}:
            for problem in problems(store, local_zone(tz), pid, detail=True):
                items.extend(
                    {
                        "problem_id": problem["id"],
                        "description": problem["description"],
                        "measure": problem["measure"],
                        "success": item["success"],
                        "error": item["error"],
                        "assessed": item["assessed"],
                        "segment_id": item["segment_id"],
                        "bpm": item["bpm"],
                        "target_bpm": item["target_bpm"],
                        "expected": item["expected"],
                        "observed": item["observed"],
                    }
                    for item in problem["evidence"]
                    if item["session_id"] == session_id and item["targeted"]
                )
        return {"ready": True, "items": items[:24]}

    @app.post("/manual")
    def log_practice(body: ManualPractice):
        if body.piece_id:
            context.piece_exists(body.piece_id)
        start = timestamp(body.started.isoformat())
        if start > datetime.now(timezone.utc):
            raise HTTPException(422, "Enter a practice start time in the past")
        ident = uuid4().hex
        store.execute(
            "INSERT INTO progress_manual_practice VALUES(?,?,?,?,?,?)",
            (
                ident,
                body.piece_id,
                start.isoformat(),
                body.seconds,
                body.kind,
                body.notes.strip(),
            ),
        )
        return {"id": ident}

    @app.get("/manual")
    def manual_log():
        from ..practice_time import manual_entries

        return manual_entries(store)

    @app.delete("/manual/{ident}")
    def delete_manual(ident: str):
        store.execute("DELETE FROM progress_manual_practice WHERE id=?", (ident,))
        return {"ok": True}

    @app.post("/pieces/{piece_id}/recall")
    def self_recall(piece_id: str, body: RecallResult):
        context.piece_exists(piece_id)
        ident = uuid4().hex
        span = body.practice_range
        store.execute(
            """INSERT INTO progress_self_recall
               (id,piece_id,tested,first_measure,last_measure,hand,scope,result,notes)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                ident,
                piece_id,
                datetime.now(timezone.utc).isoformat(),
                span.first_measure if span else None,
                span.last_measure if span else None,
                body.hand,
                body.scope,
                body.result,
                body.notes.strip(),
            ),
        )
        return {"id": ident}

    @app.get("/suggestions")
    def practice_suggestions(tz: str = "UTC"):
        zone = local_zone(tz)
        return {
            "items": suggestions(store, zone, problems(store, zone), repertoire(store)),
            "preferences": store.setting("progress_suggestions", {}),
        }

    @app.put("/suggestions/{ident}")
    def set_suggestion(ident: str, body: SuggestionPreference):
        if len(ident) > 160 or (body.state == "postponed" and not body.until):
            raise HTTPException(422, "Choose a date to show this suggestion again")
        with store.transaction():
            preferences = store.setting("progress_suggestions", {})
            preferences[ident] = body.model_dump(mode="json", exclude_none=True)
            store.set_setting("progress_suggestions", preferences)
        return {"ok": True}

    @app.get("/settings")
    def settings():
        from ..practice_time import DEFAULT_THRESHOLDS
        from ..progress_problems import RESOLUTION
        from ..progress_recall import INTERVALS

        return ProgressSettings(
            **store.setting("progress_time_thresholds", DEFAULT_THRESHOLDS),
            **store.setting("progress_resolution", RESOLUTION),
            recall_days=store.setting("progress_recall_days", INTERVALS),
        )

    @app.put("/settings")
    def save_settings(body: ProgressSettings):
        with store.transaction():
            store.set_setting(
                "progress_time_thresholds",
                body.model_dump(include={"playing_gap", "study_gap", "max_key_hold"}),
            )
            store.set_setting(
                "progress_resolution",
                body.model_dump(include={"successes", "days", "recent_attempts"}),
            )
            store.set_setting("progress_recall_days", body.recall_days)
        return body

    @app.get("/export")
    def export(
        kind: Literal["summary", "piece", "problems", "week", "month"],
        format: Literal["json", "csv"] = "json",
        piece_id: str | None = None,
        tz: str = "UTC",
    ):
        zone = local_zone(tz)
        today = datetime.now(zone).date()
        if kind == "piece":
            if not piece_id:
                raise HTTPException(422, "Choose a piece")
            context.piece_exists(piece_id)
            piece = development(store, piece_id, zone)
            rows = piece["attempts"]
            payload = {
                k: piece[k] for k in ("time", "attempts", "references", "retention")
            }
            payload["piece_id"] = piece_id
        elif kind == "problems":
            allowed = (
                "id",
                "piece_id",
                "state",
                "first_measure",
                "last_measure",
                "kind",
                "errors",
                "opportunities",
                "error_days",
                "last_error",
                "reference_revision",
            )
            rows = [
                {key: p[key] for key in allowed}
                for p in problems(store, zone, piece_id, historical=True)
            ]
            payload = rows
        else:
            start = (
                today - timedelta(days=6 if kind == "week" else 29)
                if kind != "summary"
                else None
            )
            payload = temporal_summary(store, start, today, zone)
            rows = payload["days"]
        filename = f"chopin-{kind}-{today.isoformat()}.{format}"
        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
        if format == "json":
            return Response(
                json.dumps(payload, ensure_ascii=False, indent=2),
                media_type="application/json",
                headers=headers,
            )
        buffer = io.StringIO()
        if rows:
            keys = list(
                dict.fromkeys(key for row in rows for key in row if key != "metrics")
            )
            keys.extend(
                key
                for key in dict.fromkeys(
                    k for row in rows for k in row.get("metrics", {})
                )
                if key not in keys
            )
            writer = csv.DictWriter(buffer, fieldnames=keys)
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        **{k: v for k, v in row.items() if k != "metrics"},
                        **row.get("metrics", {}),
                    }
                )
        return Response(buffer.getvalue(), media_type="text/csv", headers=headers)

    return app
