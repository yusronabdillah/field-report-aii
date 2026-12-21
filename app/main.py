"""FastAPI server for FieldReport AI — Multimodal Agentic Field Reporting & Eval Lab."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

from app.agent.multimodal import FIELD_PRESETS
from app.agent.pipeline import run_field_report_pipeline, save_report_to_db
from app.db import get_connection, init_db
from app.eval.evaluator import (
    compare_v1_vs_v2,
    compute_field_analytics,
    ensure_seed_reports,
    evaluate_pipeline_mode,
)
from app.schemas import EvalRunRequest, GeneratePresetRequest, PipelineMode

STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".txt"}


def _get_ready_conn():
    conn = get_connection()
    init_db(conn)
    ensure_seed_reports(conn)
    return conn


@asynccontextmanager
async def lifespan(_app: FastAPI):
    conn = _get_ready_conn()
    conn.close()
    yield


app = FastAPI(
    title="FieldReport AI — Multimodal Generative & Agentic Field Reporting",
    version="1.0.0",
    description=(
        "Turns messy field notes, site photos, and voice memos into Pydantic-validated structured "
        "inspection reports, with cross-modal contradiction checks and an automated evaluation harness."
    ),
    lifespan=lifespan,
)


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    if not STATIC_INDEX.exists():
        raise HTTPException(status_code=404, detail="UI not found.")
    return HTMLResponse(content=STATIC_INDEX.read_text(encoding="utf-8"))


@app.get("/api/presets")
def get_presets() -> dict[str, Any]:
    return {"presets": FIELD_PRESETS}


@app.post("/api/reports/generate")
async def generate_report_multipart(
    field_notes: str = Form(default=""),
    voice_transcript: str = Form(default=""),
    photo_tags: str = Form(default=""),
    photo_filename: str = Form(default=""),
    mode: PipelineMode = Form(default="strict_v2"),
    photo_file: UploadFile | None = File(default=None),
    audio_file: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    photo_bytes: bytes | None = None
    resolved_photo_name = photo_filename

    if photo_file and photo_file.filename:
        ext = Path(photo_file.filename).suffix.lower()
        if ext not in ALLOWED_IMAGE_EXTS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported image format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}",
            )
        photo_bytes = await photo_file.read()
        resolved_photo_name = photo_file.filename

    audio_bytes: bytes | None = None
    resolved_audio_name = ""
    if audio_file and audio_file.filename:
        ext = Path(audio_file.filename).suffix.lower()
        if ext not in ALLOWED_AUDIO_EXTS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported audio/memo format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTS))}",
            )
        audio_bytes = await audio_file.read()
        resolved_audio_name = audio_file.filename

    if (
        not field_notes.strip()
        and not voice_transcript.strip()
        and not photo_tags.strip()
        and not photo_bytes
        and not audio_bytes
    ):
        raise HTTPException(
            status_code=422,
            detail="Provide at least one input (field notes, voice memo, or site photo).",
        )

    report = run_field_report_pipeline(
        field_notes=field_notes,
        voice_transcript=voice_transcript,
        audio_bytes=audio_bytes,
        audio_filename=resolved_audio_name,
        photo_tags=photo_tags,
        photo_bytes=photo_bytes,
        photo_filename=resolved_photo_name,
        mode=mode,
    )

    conn = _get_ready_conn()
    try:
        save_report_to_db(
            conn,
            report,
            raw_notes=field_notes,
            voice_transcript=voice_transcript or "(audio upload)",
            photo_filename=resolved_photo_name or "(none)",
        )
    finally:
        conn.close()

    return report.model_dump()


@app.post("/api/reports/generate-json")
def generate_report_json(payload: GeneratePresetRequest) -> dict[str, Any]:
    report = run_field_report_pipeline(
        field_notes=payload.field_notes,
        voice_transcript=payload.voice_transcript,
        photo_tags=payload.photo_tags,
        photo_filename=payload.photo_filename,
        mode=payload.mode,
    )
    conn = _get_ready_conn()
    try:
        save_report_to_db(
            conn,
            report,
            raw_notes=payload.field_notes,
            voice_transcript=payload.voice_transcript,
            photo_filename=payload.photo_filename,
        )
    finally:
        conn.close()
    return report.model_dump()


@app.get("/api/reports")
def list_reports() -> dict[str, Any]:
    conn = _get_ready_conn()
    try:
        rows = conn.execute(
            "SELECT id, site_name, asset_id, inspection_category, severity, status, confidence_score, pipeline_mode, created_at, structured_json FROM field_reports ORDER BY created_at DESC LIMIT 30"
        ).fetchall()
        reports = []
        for r in rows:
            item = dict(r)
            item["structured"] = json.loads(item.pop("structured_json"))
            reports.append(item)
        return {"reports": reports}
    finally:
        conn.close()


@app.get("/api/analytics")
def get_analytics() -> dict[str, Any]:
    conn = _get_ready_conn()
    try:
        return compute_field_analytics(conn)
    finally:
        conn.close()


@app.post("/api/eval/run")
def run_eval(payload: EvalRunRequest | None = None) -> dict[str, Any]:
    conn = _get_ready_conn()
    try:
        if payload is not None:
            single = evaluate_pipeline_mode(conn, mode=payload.mode, save_run=True)
            comparison = compare_v1_vs_v2(conn)
            return {"selected": single, "comparison": comparison}
        return {"comparison": compare_v1_vs_v2(conn)}
    finally:
        conn.close()
