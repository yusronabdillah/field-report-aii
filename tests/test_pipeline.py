"""Unit tests for the 4-step multimodal field reporting pipeline."""

from __future__ import annotations

from app.agent.pipeline import run_field_report_pipeline


def test_complete_hvac_report_is_verified_ready():
    report = run_field_report_pipeline(
        field_notes="Site: Horizon Logistics Hub. Asset: HVAC-RTU-04. Oil residue on suction line.",
        voice_transcript="Compressor short-cycling and drawing high amps. Refrigerant leak test needed.",
        photo_tags="oil_residue, frost_on_coil",
        photo_filename="hvac_rtu_04.jpg",
        mode="strict_v2",
    )
    assert report.site_name == "Horizon Logistics Hub"
    assert report.asset_id == "HVAC-RTU-04"
    assert report.inspection_category == "hvac"
    assert report.severity == "HIGH"
    assert report.status == "VERIFIED_READY"
    assert len(report.agent_trace) == 4
    assert len(report.action_items) >= 1


def test_cross_modal_contradiction_triggers_needs_review_and_upgrades_severity():
    report = run_field_report_pipeline(
        field_notes="Site: Metro East Substation 2. Asset: SWG-PANEL-12. Routine check.",
        voice_transcript="Everything looks normal, no burn marks, safe to keep running.",
        photo_tags="thermal_scorch, burn_mark",
        photo_filename="panel12_scorch.jpg",
        mode="strict_v2",
    )
    assert report.severity == "CRITICAL"
    assert report.status == "NEEDS_REVIEW"
    assert len(report.conflicts_detected) == 1
    assert "CROSS_MODAL_CONFLICT" in report.conflicts_detected[0]
    assert report.confidence_score < 0.80


def test_missing_site_and_asset_triggers_follow_up_questions():
    report = run_field_report_pipeline(
        field_notes="Hydraulic oil dripping onto floor near bay.",
        voice_transcript="Pressure dropping under load.",
        photo_tags="hydraulic_leak, oil",
        photo_filename="leak.png",
        mode="strict_v2",
    )
    assert report.status == "NEEDS_FOLLOWUP"
    assert "site_name" in report.missing_fields
    assert "asset_id" in report.missing_fields
    assert len(report.follow_up_questions) >= 2
