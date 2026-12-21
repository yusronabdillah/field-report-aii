"""4-Step Multimodal Agentic Pipeline: AudioTranscriber -> PhotoInspector -> StructuredExtractor -> QualityGuard."""

from __future__ import annotations

import json
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.agent.multimodal import (
    detect_provider_mode,
    extract_structured_with_llm,
    inspect_site_photo,
    transcribe_voice_memo,
)
from app.schemas import (
    ActionItem,
    AgentTraceStep,
    FieldReportPayload,
    InspectionCategory,
    PipelineMode,
    ReportStatus,
    SeverityLevel,
)

CATEGORY_KEYWORDS: dict[InspectionCategory, tuple[str, ...]] = {
    "hvac": ("hvac", "ac ", "compressor", "chiller", "refrigerant", "coil", "cooling"),
    "electrical": ("switchgear", "panel", "breaker", "inverter", "voltage", "amps", "scorch", "wire", "substation"),
    "mechanical": ("forklift", "hydraulic", "pump", "ball bearing", "motor", "hose", "mast", "valve"),
    "structural": ("wall", "beam", "roof", "crack", "concrete", "foundation", "bracket"),
    "safety": ("fire exit", "fire door", "spill", "hazard", "ppe", "alarm", "emergency", "smoke"),
    "general": (),
}

SEVERITY_ORDER: dict[SeverityLevel, int] = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2,
    "CRITICAL": 3,
}

CLAIM_NORMAL_PHRASES = (
    "looks normal",
    "everything normal",
    "all normal",
    "no burn",
    "no leak",
    "no defect",
    "safe to keep running",
    "all clear",
    "no issues",
    "running clean",
)

DEFECT_EVIDENCE_PHRASES = (
    "scorch",
    "burn",
    "melt",
    "leak",
    "crack",
    "frost",
    "spark",
    "smoke",
    "corrosion",
    "oil residue",
)


def _extract_site_name(text: str) -> str:
    match = re.search(r"(?:site|location|facility)\s*:\s*([^.\n;]+)", text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    at_match = re.search(r"\bat\s+([A-Z][A-Za-z0-9\s\-]{3,35}(?:Hub|Substation\s*\d*|Plant(?:\s*\w+)?|Warehouse|Station))", text)
    if at_match:
        return at_match.group(1).strip()
    return "UNKNOWN_SITE"


def _extract_asset_id(text: str) -> str:
    match = re.search(r"(?:asset|unit|equipment)\s*:\s*([A-Za-z0-9\-_]+)", text, re.IGNORECASE)
    if match:
        return match.group(1).strip().upper()
    code_match = re.search(r"\b([A-Z]{2,5}-[A-Z0-9]{2,6}(?:-\d{1,4})?)\b", text)
    if code_match:
        return code_match.group(1)
    return "UNKNOWN_ASSET"


def _infer_category(text: str) -> InspectionCategory:
    lower = f" {text.lower()} "
    best_cat: InspectionCategory = "general"
    best_hits = 0
    for cat, words in CATEGORY_KEYWORDS.items():
        if cat == "general":
            continue
        hits = sum(1 for w in words if w in lower)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def _infer_text_severity(text: str) -> SeverityLevel:
    lower = text.lower()
    has_active_fire = bool(re.search(r"\bfire\b(?!\s+(?:exit|door|alarm|extinguisher))", lower))
    if has_active_fire or any(w in lower for w in ("burn", "scorch", "arcing", "smoke", "critical", "melting", "shutdown")):
        return "CRITICAL"
    if any(w in lower for w in ("leak", "high amps", "short-cycling", "frost", "crack", "urgent", "pressure dropping")):
        return "HIGH"
    if any(w in lower for w in ("rust", "corrosion", "wear", "vibration", "dust buildup", "loose")):
        return "MEDIUM"
    return "LOW"


def _build_action_items(
    category: InspectionCategory,
    severity: SeverityLevel,
    conflicts: list[str],
    combined_text: str,
) -> list[ActionItem]:
    items: list[ActionItem] = []
    lower = combined_text.lower()

    if conflicts:
        items.append(
            ActionItem(
                task="Pause equipment operation and perform immediate on-site visual re-verification due to audio/photo conflict.",
                owner="Lead Safety & Reliability Engineer",
                priority="P1",
            )
        )

    if "leak" in lower or "oil" in lower or "hydraulic" in lower:
        items.append(
            ActionItem(
                task="Isolate line, contain fluid spill, and replace damaged seal/hose before restart.",
                owner="Mechanical Maintenance Team",
                priority="P1" if severity in ("HIGH", "CRITICAL") else "P2",
            )
        )
    if "scorch" in lower or "burn" in lower or category == "electrical":
        if severity in ("HIGH", "CRITICAL"):
            items.append(
                ActionItem(
                    task="De-energize panel under LOTO procedure and run thermographic + insulation resistance test.",
                    owner="Certified Electrical Engineer",
                    priority="P1",
                )
            )
    if "refrigerant" in lower or "frost" in lower or "short-cycling" in lower:
        items.append(
            ActionItem(
                task="Perform nitrogen pressure leak check, inspect contactor, and recharge refrigerant to spec.",
                owner="HVAC Specialist",
                priority="P1" if severity in ("HIGH", "CRITICAL") else "P2",
            )
        )

    if not items:
        items.append(
            ActionItem(
                task="Log routine inspection result and keep standard preventive maintenance schedule.",
                owner="Site Operations",
                priority="P3",
            )
        )
    return items


def run_field_report_pipeline(
    *,
    field_notes: str = "",
    voice_transcript: str = "",
    audio_bytes: bytes | None = None,
    audio_filename: str = "",
    photo_tags: str = "",
    photo_bytes: bytes | None = None,
    photo_filename: str = "",
    mode: PipelineMode = "strict_v2",
    allow_llm: bool = True,
) -> FieldReportPayload:
    """Execute the 4-step multimodal agent pipeline and validate via Pydantic."""
    trace: list[AgentTraceStep] = []

    # Step 1: AudioTranscriber
    t0 = time.perf_counter()
    audio_out = transcribe_voice_memo(
        voice_transcript=voice_transcript,
        audio_bytes=audio_bytes,
        audio_filename=audio_filename,
    )
    transcript = str(audio_out["transcript"])
    audio_claims = (
        [s.strip() for s in re.split(r"[.!?]+", transcript) if len(s.strip()) > 4][:4]
        if transcript
        else []
    )
    trace.append(
        AgentTraceStep(
            step_order=1,
            step_name="AudioTranscriber",
            step_status=audio_out["status"],
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            output_summary=(
                f"Extracted {len(audio_claims)} spoken claim(s) via {audio_out['source']}."
                if transcript
                else "No voice memo supplied."
            ),
        )
    )

    # Step 2: PhotoInspector
    t1 = time.perf_counter()
    photo_out = inspect_site_photo(
        photo_tags=photo_tags,
        photo_bytes=photo_bytes,
        photo_filename=photo_filename,
    )
    visual_findings: list[str] = list(photo_out["findings"])
    visual_sev: SeverityLevel = photo_out["visual_severity"]  # type: ignore[assignment]
    trace.append(
        AgentTraceStep(
            step_order=2,
            step_name="PhotoInspector",
            step_status=photo_out["status"],
            duration_ms=round((time.perf_counter() - t1) * 1000, 2),
            output_summary=(
                f"Detected {len(visual_findings)} visual finding(s); visual severity={visual_sev}."
                if visual_findings
                else "No site photo supplied."
            ),
        )
    )

    # Step 3: StructuredExtractor (Live LLM JSON when configured, deterministic rules as fallback)
    t2 = time.perf_counter()
    combined_all = " ".join([field_notes, transcript, " ".join(visual_findings), photo_tags]).strip()
    llm_extracted = (
        extract_structured_with_llm(
            field_notes=field_notes,
            transcript=transcript,
            visual_findings=visual_findings,
        )
        if (mode == "strict_v2" and allow_llm)
        else None
    )

    valid_categories = {"electrical", "mechanical", "hvac", "structural", "safety", "general"}
    valid_severities = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}

    if llm_extracted:
        site_name = str(llm_extracted.get("site_name") or "UNKNOWN_SITE").strip() or "UNKNOWN_SITE"
        asset_id = str(llm_extracted.get("asset_id") or "UNKNOWN_ASSET").strip() or "UNKNOWN_ASSET"
        raw_cat = str(llm_extracted.get("inspection_category", "general")).lower()
        category = raw_cat if raw_cat in valid_categories else _infer_category(combined_all)  # type: ignore[assignment]
        raw_sev = str(llm_extracted.get("severity", "LOW")).upper()
        llm_sev: SeverityLevel = raw_sev if raw_sev in valid_severities else _infer_text_severity(combined_all)  # type: ignore[assignment]
        severity = (
            visual_sev
            if SEVERITY_ORDER[visual_sev] > SEVERITY_ORDER[llm_sev]
            else llm_sev
        )
        extraction_source = "llm_structured_json"
    else:
        site_name = _extract_site_name(f"{field_notes}\n{transcript}")
        asset_id = _extract_asset_id(f"{field_notes}\n{transcript}")
        category = _infer_category(combined_all)
        text_sev = _infer_text_severity(f"{field_notes} {transcript}")

        if mode == "baseline_v1":
            # Naive v1 trusts text/audio severity alone and ignores visual severity escalation
            severity = text_sev
        else:
            severity = (
                visual_sev
                if SEVERITY_ORDER[visual_sev] > SEVERITY_ORDER[text_sev]
                else text_sev
            )
        extraction_source = "rule_extractor"

    trace.append(
        AgentTraceStep(
            step_order=3,
            step_name="StructuredExtractor",
            step_status="COMPLETED",
            duration_ms=round((time.perf_counter() - t2) * 1000, 2),
            output_summary=f"Mapped via {extraction_source} to category='{category}', severity='{severity}', asset='{asset_id}'.",
        )
    )

    # Step 4: QualityGuard & Cross-Modal Contradiction Detection
    t3 = time.perf_counter()
    conflicts: list[str] = []
    missing_fields: list[str] = []
    follow_ups: list[str] = []
    confidence = 0.91

    spoken_and_written = f"{field_notes} {transcript}".lower()
    visual_blob = " ".join(visual_findings).lower() + " " + photo_tags.lower()

    if mode == "strict_v2":
        claims_normal = any(p in spoken_and_written for p in CLAIM_NORMAL_PHRASES)
        visual_has_defect = any(d in visual_blob for d in DEFECT_EVIDENCE_PHRASES)
        if claims_normal and visual_has_defect:
            conflicts.append(
                "CROSS_MODAL_CONFLICT: Voice/text report states equipment is normal/safe, "
                f"but site photo shows defect evidence ({'; '.join(visual_findings[:2])})."
            )
            confidence -= 0.28

        if site_name == "UNKNOWN_SITE":
            missing_fields.append("site_name")
            follow_ups.append("Which facility or site location was this inspection recorded at?")
            confidence -= 0.14
        if asset_id == "UNKNOWN_ASSET":
            missing_fields.append("asset_id")
            follow_ups.append("What is the exact equipment tag or asset ID?")
            confidence -= 0.14
        if not field_notes.strip() and not transcript:
            missing_fields.append("field_notes_or_voice_memo")
            follow_ups.append("Please attach brief technician notes or a voice memo describing the issue.")
            confidence -= 0.15

    confidence = round(max(0.20, min(0.99, confidence)), 2)

    if missing_fields:
        status: ReportStatus = "NEEDS_FOLLOWUP"
    elif conflicts:
        status = "NEEDS_REVIEW"
    else:
        status = "VERIFIED_READY"

    if llm_extracted and isinstance(llm_extracted.get("action_items"), list) and llm_extracted["action_items"]:
        parsed_actions: list[ActionItem] = []
        for raw_item in llm_extracted["action_items"][:5]:
            if isinstance(raw_item, dict) and raw_item.get("task"):
                prio = str(raw_item.get("priority", "P2")).upper()
                parsed_actions.append(
                    ActionItem(
                        task=str(raw_item["task"]),
                        owner=str(raw_item.get("owner") or "Field Maintenance Team"),
                        priority=prio if prio in ("P1", "P2", "P3") else "P2",  # type: ignore[arg-type]
                    )
                )
        if conflicts:
            parsed_actions.insert(
                0,
                ActionItem(
                    task="Pause equipment operation and perform immediate on-site visual re-verification due to audio/photo conflict.",
                    owner="Lead Safety & Reliability Engineer",
                    priority="P1",
                ),
            )
        action_items = parsed_actions or _build_action_items(category, severity, conflicts, combined_all)
    else:
        action_items = _build_action_items(category, severity, conflicts, combined_all)

    if llm_extracted and isinstance(llm_extracted.get("summary"), str) and llm_extracted["summary"].strip():
        summary_text = llm_extracted["summary"].strip()
        if conflicts:
            summary_text += " Flagged cross-modal contradiction requiring immediate engineer review."
        elif missing_fields:
            summary_text += f" Missing {', '.join(missing_fields)}; follow-up requested."
    else:
        summary_parts = [
            f"{category.upper()} inspection at {site_name} ({asset_id}) rated {severity} severity."
        ]
        if visual_findings:
            summary_parts.append(f"Visual check: {visual_findings[0]}.")
        if conflicts:
            summary_parts.append("Flagged cross-modal contradiction requiring immediate engineer review.")
        elif missing_fields:
            summary_parts.append(f"Missing {', '.join(missing_fields)}; follow-up requested.")
        summary_text = " ".join(summary_parts)

    guard_status = "WARNED" if (conflicts or missing_fields) else "COMPLETED"
    trace.append(
        AgentTraceStep(
            step_order=4,
            step_name="QualityGuard",
            step_status=guard_status,
            duration_ms=round((time.perf_counter() - t3) * 1000, 2),
            output_summary=(
                f"Status={status}, confidence={confidence:.2f}, "
                f"conflicts={len(conflicts)}, missing={len(missing_fields)}."
            ),
        )
    )

    return FieldReportPayload(
        report_id=f"rep_{uuid.uuid4().hex[:10]}",
        site_name=site_name,
        asset_id=asset_id,
        inspection_category=category,
        severity=severity,
        summary=summary_text,
        visual_findings=visual_findings,
        audio_claims=audio_claims,
        action_items=action_items,
        conflicts_detected=conflicts,
        missing_fields=missing_fields,
        follow_up_questions=follow_ups,
        confidence_score=confidence,
        status=status,
        provider_mode=detect_provider_mode(),  # type: ignore[arg-type]
        pipeline_mode=mode,
        agent_trace=trace,
    )


def save_report_to_db(
    conn: sqlite3.Connection,
    report: FieldReportPayload,
    *,
    raw_notes: str,
    voice_transcript: str,
    photo_filename: str,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO field_reports (
            id, site_name, asset_id, inspection_category, severity, status,
            confidence_score, provider_mode, pipeline_mode, raw_notes,
            voice_transcript, photo_filename, structured_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.report_id,
            report.site_name,
            report.asset_id,
            report.inspection_category,
            report.severity,
            report.status,
            report.confidence_score,
            report.provider_mode,
            report.pipeline_mode,
            raw_notes,
            voice_transcript,
            photo_filename,
            json.dumps(report.model_dump()),
            now,
        ),
    )

    for step in report.agent_trace:
        conn.execute(
            """
            INSERT INTO agent_traces (
                id, report_id, step_order, step_name, step_status, duration_ms, output_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"tr_{uuid.uuid4().hex[:10]}",
                report.report_id,
                step.step_order,
                step.step_name,
                step.step_status,
                step.duration_ms,
                step.output_summary,
            ),
        )
    conn.commit()
