"""Requested audio production, attachment, playback and export HTTP routes."""

import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ..audio_enhancement import delete_enhancements, enhanced_path, enhancement_status, recording_path
from ..extraction import segment_midi
from .context import PracticeContext
from .models import HardwareRender, RenderRequest


def router(context: PracticeContext):
    app = APIRouter()
    store = context.store
    jobs = context.jobs
    save_upload = context.save_upload
    segment = context.segment

    @app.get("/api/segments/{ident}/audio-status")
    def segment_audio_status(ident: str):
        from ..microphone import audio_layout
        from ..retention import audio_assets

        with store.lock:
            row = segment(ident)
            path, spans = audio_layout(store.root / "sessions" / row["session_id"])
            microphone, files = audio_assets(store, row, (path, spans))
            status = {"microphone": microphone, "rendered_audio_count": len(files)}
            if microphone and context.enhancement:
                status.update(enhancement_status(f"/api/segments/{ident}/microphone", path))
            return status

    @app.get("/api/segments/{ident}/microphone")
    def microphone_segment(ident: str, variant: Literal["original", "enhanced"] = "original"):
        from ..microphone import export_audio, export_stem

        row = segment(ident)
        enhanced = variant == "enhanced"
        if enhanced and not context.enhancement:
            raise HTTPException(404, "Enhanced microphone audio is not available")
        path = export_audio(store, row, enhanced=enhanced)
        suffix = "__enhanced" if enhanced else ""
        return FileResponse(
            path,
            media_type="audio/flac",
            filename=export_stem(store, row) + "__microphone" + suffix + ".flac",
            background=BackgroundTask(path.unlink, missing_ok=True),
        )

    @app.get("/api/segments/{ident}/midi")
    def export_segment(ident: str):
        row = segment(ident)
        path = segment_midi(store, row)
        from ..microphone import export_stem

        return FileResponse(
            path,
            media_type="audio/midi",
            filename=export_stem(store, row) + "__midi.mid",
        )

    @app.get("/api/audio/hardware")
    def hardware():
        return jobs.playback_status()

    @app.post("/api/segments/{ident}/ap470")
    def ap470(ident: str, body: HardwareRender):
        return {"job_id": jobs.playback(recorder=context.recorder, segment=segment(ident),
                                        port=body.port, device=body.capture_device)}

    @app.post("/api/segments/{ident}/audio")
    async def import_audio(ident: str, file: UploadFile):
        import wave

        row = segment(ident)
        path = await save_upload(file, store.root / "imports", ".wav")
        try:
            try:
                with wave.open(str(path)) as recording:
                    if recording.getnframes() == 0:
                        raise ValueError("Empty WAV recording")
                    if (
                        recording.getnchannels() != 2
                        or recording.getsampwidth() != 2
                        or recording.getframerate() != 44100
                    ):
                        raise ValueError(
                            "Choose a stereo 16-bit 44.1 kHz WAV from the AP-470"
                        )
            except (wave.Error, EOFError) as exc:
                raise ValueError("Choose a PCM WAV recording") from exc
            job = uuid.uuid4().hex
            destination = store.root / "audio" / (job + ".wav")
            store.files.replace(path, destination)
            result = {
                "filename": destination.name,
                "segment_id": ident,
                "session_id": row["session_id"],
                "engine": "AP-470 imported WAV",
                "format": "wav",
                "alignment": "User attached; timing has not been verified",
            }
            store.execute(
                "INSERT INTO jobs(id,kind,status,progress,created,result) VALUES(?,?,?,?,?,?)",
                (
                    job,
                    "render",
                    "done",
                    1,
                    datetime.now(timezone.utc).isoformat(),
                    json.dumps(result),
                ),
            )
            return result
        finally:
            path.unlink(missing_ok=True)

    @app.get("/api/audio/engines")
    def engines():
        return jobs.audio_engines()

    @app.get("/api/audio/{ident}")
    def audio(ident: str, variant: Literal["original", "enhanced"] = "original"):
        rows = store.query(
            "SELECT * FROM jobs WHERE id=? AND kind='render' AND status='done'",
            (ident,),
        )
        if not rows:
            raise HTTPException(404, "Finished render not found")
        result = json.loads(rows[0]["result"])
        if not result.get("filename"):
            raise HTTPException(
                404, "Playback completed without computer audio capture"
            )
        path = store.root / "audio" / result["filename"]
        if not path.exists():
            raise HTTPException(
                404, "Rendered audio was removed; original MIDI is retained"
            )
        if variant == "enhanced":
            path = enhanced_path(recording_path(store.root, result)) if context.enhancement else None
            if path is None:
                raise HTTPException(404, "Enhanced audio is not available")
            return FileResponse(path, media_type="audio/flac", filename=ident + "__enhanced.flac")
        return FileResponse(
            path, media_type="audio/flac" if path.suffix == ".flac" else "audio/wav"
        )

    @app.delete("/api/audio/{ident}")
    def delete_audio(ident: str):
        with store.lock:
            rows = store.query(
                "SELECT result FROM jobs WHERE id=? AND kind='render'", (ident,)
            )
            if not rows:
                raise HTTPException(404, "Render not found")
            if rows[0]["result"]:
                filename = json.loads(rows[0]["result"]).get("filename")
                if filename:
                    path = store.root / "audio" / filename
                    delete_enhancements(path)
                    path.unlink(missing_ok=True)
        return {"ok": True}

    @app.post("/api/segments/{ident}/render")
    def render(ident: str, request: RenderRequest):
        return {"job_id": jobs.render(segment(ident), **request.model_dump())}

    return app
