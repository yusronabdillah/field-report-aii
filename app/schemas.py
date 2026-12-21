"""Strict Pydantic v2 schemas for multimodal field reports, agent traces, and evaluations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

InspectionCategory = Literal[
    "electrical", "mechanical", "hvac", "structural", "safety", "general"
]
SeverityLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
ReportStatus = Literal["VERIFIED_READY", "NEEDS_REVIEW", "NEEDS_FOLLOWUP"]
PipelineMode = Literal["baseline_v1", "strict_v2"]


class ActionItem(BaseModel):
    task: str = Field(..., min_length=3)
    owner: str = Field(default="Field Maintenance Team")
    priority: Literal["P1", "P2", "P3"] = "P2"


class AgentTraceStep(BaseModel):
    step_order: int
    step_name: Literal[
        "AudioTranscriber",
        "PhotoInspector",
        "StructuredExtractor",
        "QualityGuard",
    ]
    step_status: Literal["COMPLETED", "SKIPPED", "WARNED"]
    duration_ms: float
    output_summary: str


class FieldReportPayload(BaseModel):
    report_id: str
    site_name: str
    asset_id: str
    inspection_category: InspectionCategory
    severity: SeverityLevel
    summary: str
    visual_findings: list[str] = Field(default_factory=list)
    audio_claims: list[str] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    conflicts_detected: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    status: ReportStatus
    provider_mode: Literal["simulator", "gemini", "openai"]
    pipeline_mode: PipelineMode
    agent_trace: list[AgentTraceStep] = Field(default_factory=list)


class GeneratePresetRequest(BaseModel):
    field_notes: str = Field(default="", max_length=4000)
    voice_transcript: str = Field(default="", max_length=4000)
    photo_tags: str = Field(default="", max_length=500)
    photo_filename: str = Field(default="", max_length=200)
    mode: PipelineMode = "strict_v2"


class EvalRunRequest(BaseModel):
    mode: PipelineMode = "strict_v2"
