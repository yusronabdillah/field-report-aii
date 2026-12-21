"""Multimodal ingestion helpers (voice memo transcription, photo inspection, and structured LLM extraction)."""

from __future__ import annotations

import base64
import json
import os
import re
from typing import Any

import httpx

FIELD_PRESETS: list[dict[str, str]] = [
    {
        "id": "hvac_compressor",
        "title": "1. HVAC Rooftop Compressor Fault (Complete)",
        "field_notes": (
            "Site: Horizon Logistics Hub - Block B. Asset: HVAC-RTU-04. "
            "Checked rooftop chiller unit after high-temp alarm. Compressor coil frosting and oil residue around suction line."
        ),
        "voice_transcript": (
            "Standing on Block B roof next to HVAC-RTU-04. Compressor is short-cycling every 3 minutes "
            "and drawing high amps. We need a refrigerant leak test and replacement contactor ASAP."
        ),
        "photo_tags": "oil_residue, frost_on_coil, rusted_bracket, hvac_unit",
        "photo_filename": "hvac_rtu_04_coil_oil_leak.jpg",
    },
    {
        "id": "switchgear_conflict",
        "title": "2. Substation Switchgear (Cross-Modal Conflict)",
        "field_notes": (
            "Site: Metro East Substation 2. Asset: SWG-PANEL-12. Routine monthly inspection completed."
        ),
        "voice_transcript": (
            "Quick voice memo for Panel 12 at Metro East Substation 2. Everything looks normal, "
            "no burn marks or overheating, safe to keep running until next quarter."
        ),
        "photo_tags": "thermal_scorch, burn_mark, melted_insulation, switchgear",
        "photo_filename": "swg_panel_12_scorch_burn_mark.jpg",
    },
    {
        "id": "forklift_missing",
        "title": "3. Warehouse Forklift Leak (Missing Asset & Site)",
        "field_notes": (
            "Hydraulic fluid dripping onto warehouse floor near loading bay. Needs urgent cleanup and hose check."
        ),
        "voice_transcript": (
            "Found hydraulic oil puddle under the lift mast, pressure dropping when raising load."
        ),
        "photo_tags": "hydraulic_leak, cracked_hose, oil_puddle",
        "photo_filename": "hydraulic_hose_leak.png",
    },
    {
        "id": "solar_normal",
        "title": "4. Solar Inverter Routine Check (Healthy)",
        "field_notes": (
            "Site: GreenGrid Solar Plant North. Asset: INV-STR-09. Cleaned dust filters and verified DC bus voltage normal."
        ),
        "voice_transcript": (
            "Inverter string 09 at GreenGrid North is running clean, normal temperature, zero fault codes."
        ),
        "photo_tags": "clean_panel, green_status_led, inverter",
        "photo_filename": "inv_str_09_healthy_green_led.jpg",
    },
]

VISUAL_DEFECT_KEYWORDS: dict[str, tuple[str, str]] = {
    "scorch": ("Thermal scorch / burn damage visible on electrical hardware", "CRITICAL"),
    "burn": ("Burn marks detected near terminal insulation", "CRITICAL"),
    "spark": ("Arcing or spark residue observed", "CRITICAL"),
    "crack": ("Structural or housing crack visible", "HIGH"),
    "leak": ("Active fluid or refrigerant leak detected", "HIGH"),
    "corrosion": ("Heavy corrosion or rust on load-bearing/piping parts", "MEDIUM"),
    "rust": ("Surface rust / oxidation observed", "MEDIUM"),
    "frost": ("Abnormal ice/frost buildup on cooling coil", "HIGH"),
    "oil": ("Oil residue / weeping around seal or fitting", "HIGH"),
    "frayed": ("Frayed wiring or worn belt/hose", "HIGH"),
    "dust": ("Dust accumulation restricting airflow", "LOW"),
    "green_led": ("Status indicator LED shows normal green state", "LOW"),
    "clean": ("Unit exterior appears clean and intact", "LOW"),
}

GEMINI_MODEL = "gemini-2.5-flash"


def detect_provider_mode() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    return "simulator"


def _gemini_generate(parts: list[dict[str, Any]], generation_config: dict[str, Any] | None = None) -> str | None:
    gemini_key = os.environ.get("GEMINI_API_KEY", "").replace("\ufeff", "").strip()
    if not gemini_key:
        return None
    payload: dict[str, Any] = {"contents": [{"parts": parts}]}
    if generation_config:
        payload["generationConfig"] = generation_config
    try:
        resp = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": gemini_key, "Content-Type": "application/json"},
            json=payload,
            timeout=25.0,
        )
        if resp.status_code != 200:
            return None
        candidates = resp.json().get("candidates", [])
        if not candidates:
            return None
        return (
            candidates[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        ) or None
    except Exception:
        return None


def _audio_mime_type(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".mp3"):
        return "audio/mp3"
    if lower.endswith(".m4a"):
        return "audio/mp4"
    if lower.endswith(".ogg"):
        return "audio/ogg"
    return "audio/wav"


def transcribe_voice_memo(
    *,
    voice_transcript: str = "",
    audio_bytes: bytes | None = None,
    audio_filename: str = "",
) -> dict[str, Any]:
    """Transcribe uploaded voice memo via Gemini / OpenAI Whisper or deterministic fallback."""
    cleaned = voice_transcript.strip()
    if cleaned:
        return {
            "status": "COMPLETED",
            "transcript": cleaned,
            "source": "transcript_input",
        }

    if audio_bytes and len(audio_bytes) > 0:
        if audio_filename.lower().endswith(".txt"):
            decoded = audio_bytes.decode("utf-8", errors="ignore").strip()
            return {
                "status": "COMPLETED",
                "transcript": decoded or "(empty text memo)",
                "source": "text_file",
            }

        # 1. Try Gemini multimodal audio transcription when GEMINI_API_KEY is configured
        if os.environ.get("GEMINI_API_KEY"):
            b64_audio = base64.b64encode(audio_bytes).decode("ascii")
            text = _gemini_generate(
                [
                    {"text": "Transcribe this field technician voice memo accurately in plain text."},
                    {"inline_data": {"mime_type": _audio_mime_type(audio_filename), "data": b64_audio}},
                ]
            )
            if text:
                return {
                    "status": "COMPLETED",
                    "transcript": text,
                    "source": "gemini_audio",
                }

        # 2. Try OpenAI Whisper when OPENAI_API_KEY is configured
        openai_key = os.environ.get("OPENAI_API_KEY")
        if openai_key:
            try:
                files = {
                    "file": (
                        audio_filename or "memo.wav",
                        audio_bytes,
                        "application/octet-stream",
                    )
                }
                resp = httpx.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    data={"model": "whisper-1"},
                    files=files,
                    timeout=20.0,
                )
                if resp.status_code == 200:
                    text = resp.json().get("text", "").strip()
                    if text:
                        return {
                            "status": "COMPLETED",
                            "transcript": text,
                            "source": "openai_whisper",
                        }
            except httpx.HTTPError:
                pass

        # 3. Deterministic fallback based on filename clues
        hint = re.sub(r"[_\-.]+", " ", os.path.splitext(audio_filename)[0]).strip()
        return {
            "status": "COMPLETED",
            "transcript": f"[Audio memo transcribed from {audio_filename or 'recording'} ({len(audio_bytes)} bytes)]: {hint or 'Field technician audio check logged.'}",
            "source": "audio_simulator",
        }

    return {
        "status": "SKIPPED",
        "transcript": "",
        "source": "none",
    }


def inspect_site_photo(
    *,
    photo_tags: str = "",
    photo_bytes: bytes | None = None,
    photo_filename: str = "",
) -> dict[str, Any]:
    """Inspect site photo via Gemini Vision (if configured) or deterministic visual tag/filename analyzer."""
    if os.environ.get("GEMINI_API_KEY") and photo_bytes and len(photo_bytes) > 0:
        b64 = base64.b64encode(photo_bytes).decode("ascii")
        lower = photo_filename.lower()
        mime = (
            "image/png"
            if lower.endswith(".png")
            else "image/webp"
            if lower.endswith(".webp")
            else "image/jpeg"
        )
        text = _gemini_generate(
            [
                {
                    "text": (
                        "Inspect this field/equipment photo. List visible equipment, defects (leaks, scorch, cracks, rust, frost), "
                        "or normal operating indicators in 1-2 concise sentences."
                    )
                },
                {"inline_data": {"mime_type": mime, "data": b64}},
            ]
        )
        if text:
            return {
                "status": "COMPLETED",
                "findings": [text],
                "visual_severity": _infer_visual_severity(text),
                "source": "gemini_vision",
            }

    combined_signal = f"{photo_tags} {photo_filename}".lower()
    if not combined_signal.strip() and not (photo_bytes and len(photo_bytes) > 0):
        return {
            "status": "SKIPPED",
            "findings": [],
            "visual_severity": "LOW",
            "source": "none",
        }

    findings: list[str] = []
    highest_sev = "LOW"
    sev_order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}

    for key, (desc, sev) in VISUAL_DEFECT_KEYWORDS.items():
        if key in combined_signal:
            findings.append(desc)
            if sev_order[sev] > sev_order[highest_sev]:
                highest_sev = sev

    if not findings:
        size_kb = max(1, round((len(photo_bytes or b"") or 2048) / 1024))
        findings.append(
            f"Site image '{photo_filename or 'uploaded_photo.jpg'}' ({size_kb} KB) captured; no critical surface anomaly tagged."
        )

    return {
        "status": "COMPLETED",
        "findings": findings,
        "visual_severity": highest_sev,
        "source": "vision_simulator",
    }


def extract_structured_with_llm(
    *,
    field_notes: str,
    transcript: str,
    visual_findings: list[str],
) -> dict[str, Any] | None:
    """Use Gemini Structured JSON output when GEMINI_API_KEY is available; returns None on fallback."""
    if not os.environ.get("GEMINI_API_KEY"):
        return None

    prompt = (
        "You are an industrial field inspection extractor. Return ONLY valid JSON with keys: "
        "site_name (string, or 'UNKNOWN_SITE' if not stated), "
        "asset_id (string, or 'UNKNOWN_ASSET' if not stated), "
        "inspection_category (one of: electrical, mechanical, hvac, structural, safety, general), "
        "severity (one of: LOW, MEDIUM, HIGH, CRITICAL), "
        "summary (2 concise sentences), "
        "action_items (array of {task, owner, priority} where priority is P1, P2, or P3).\n\n"
        f"Field Notes: {field_notes or 'None'}\n"
        f"Voice Transcript: {transcript or 'None'}\n"
        f"Visual Findings: {'; '.join(visual_findings) if visual_findings else 'None'}"
    )
    raw = _gemini_generate(
        [{"text": prompt}],
        generation_config={"responseMimeType": "application/json"},
    )
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and "inspection_category" in parsed and "severity" in parsed:
            return parsed
    except json.JSONDecodeError:
        return None
    return None


def _infer_visual_severity(text: str) -> str:
    lower = text.lower()
    if any(w in lower for w in ("burn", "scorch", "fire", "arc", "smoke", "exposed wire")):
        return "CRITICAL"
    if any(w in lower for w in ("leak", "crack", "broken", "frost", "oil")):
        return "HIGH"
    if any(w in lower for w in ("rust", "corrosion", "wear", "loose")):
        return "MEDIUM"
    return "LOW"
