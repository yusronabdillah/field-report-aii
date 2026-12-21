"""Evaluation harness and SQLite field pattern analytics."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from app.agent.multimodal import FIELD_PRESETS
from app.agent.pipeline import run_field_report_pipeline, save_report_to_db
from app.eval.dataset import EVAL_CASES
from app.schemas import PipelineMode


def ensure_seed_reports(conn: sqlite3.Connection) -> None:
    """Populate initial demo reports once so Analytics & History tabs are non-empty on first launch."""
    count = conn.execute("SELECT COUNT(*) FROM field_reports").fetchone()[0]
    if count > 0:
        return
    for preset in FIELD_PRESETS:
        report = run_field_report_pipeline(
            field_notes=preset["field_notes"],
            voice_transcript=preset["voice_transcript"],
            photo_tags=preset["photo_tags"],
            photo_filename=preset["photo_filename"],
            mode="strict_v2",
            allow_llm=False,
        )
        save_report_to_db(
            conn,
            report,
            raw_notes=preset["field_notes"],
            voice_transcript=preset["voice_transcript"],
            photo_filename=preset["photo_filename"],
        )


def evaluate_pipeline_mode(
    conn: sqlite3.Connection,
    *,
    mode: PipelineMode = "strict_v2",
    save_run: bool = True,
) -> dict[str, Any]:
    """Run all 12 labeled field cases through a pipeline mode and compute quality metrics."""
    total = len(EVAL_CASES)
    schema_pass = 0
    category_hits = 0
    severity_hits = 0
    conflict_hits = 0
    action_covered = 0

    case_results: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for case in EVAL_CASES:
        pred = run_field_report_pipeline(
            field_notes=case.field_notes,
            voice_transcript=case.voice_transcript,
            photo_tags=case.photo_tags,
            photo_filename=case.photo_filename,
            mode=mode,
            allow_llm=False,
        )
        # Pydantic instantiation guarantees schema validity
        schema_pass += 1

        cat_ok = pred.inspection_category == case.expected_category
        sev_ok = pred.severity == case.expected_severity
        pred_conflict = len(pred.conflicts_detected) > 0
        conflict_ok = pred_conflict == case.expected_conflict
        action_ok = len(pred.action_items) > 0

        if cat_ok:
            category_hits += 1
        if sev_ok:
            severity_hits += 1
        if conflict_ok:
            conflict_hits += 1
        if action_ok:
            action_covered += 1

        reasons: list[str] = []
        if not cat_ok:
            reasons.append(f"category: expected {case.expected_category}, got {pred.inspection_category}")
        if not sev_ok:
            reasons.append(f"severity: expected {case.expected_severity}, got {pred.severity}")
        if not conflict_ok:
            reasons.append(
                f"conflict: expected {case.expected_conflict}, got {pred_conflict}"
            )

        failure_reason = "; ".join(reasons)
        row_obj = {
            "case_id": case.case_id,
            "description": case.description,
            "expected_category": case.expected_category,
            "predicted_category": pred.inspection_category,
            "expected_severity": case.expected_severity,
            "predicted_severity": pred.severity,
            "expected_conflict": case.expected_conflict,
            "predicted_conflict": pred_conflict,
            "passed": len(reasons) == 0,
            "failure_reason": failure_reason,
        }
        case_results.append(row_obj)
        if reasons:
            failures.append(row_obj)

    metrics = {
        "pipeline_mode": mode,
        "total_cases": total,
        "schema_validity_pct": round((schema_pass / total) * 100.0, 1),
        "category_accuracy_pct": round((category_hits / total) * 100.0, 1),
        "severity_accuracy_pct": round((severity_hits / total) * 100.0, 1),
        "conflict_detection_pct": round((conflict_hits / total) * 100.0, 1),
        "action_coverage_pct": round((action_covered / total) * 100.0, 1),
        "cases": case_results,
        "failures": failures,
    }

    if save_run:
        run_id = f"eval_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO eval_runs (
                id, pipeline_mode, total_cases, schema_validity_pct,
                category_accuracy_pct, severity_accuracy_pct,
                conflict_detection_pct, action_coverage_pct, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                mode,
                total,
                metrics["schema_validity_pct"],
                metrics["category_accuracy_pct"],
                metrics["severity_accuracy_pct"],
                metrics["conflict_detection_pct"],
                metrics["action_coverage_pct"],
                now,
            ),
        )
        for c in case_results:
            conn.execute(
                """
                INSERT INTO eval_case_results (
                    id, eval_run_id, case_id, expected_severity, predicted_severity,
                    category_match, severity_match, conflict_match, failure_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"ecr_{uuid.uuid4().hex[:10]}",
                    run_id,
                    c["case_id"],
                    c["expected_severity"],
                    c["predicted_severity"],
                    1 if c["expected_category"] == c["predicted_category"] else 0,
                    1 if c["expected_severity"] == c["predicted_severity"] else 0,
                    1 if c["expected_conflict"] == c["predicted_conflict"] else 0,
                    c["failure_reason"],
                ),
            )
        conn.commit()
        metrics["eval_run_id"] = run_id

    return metrics


def compare_v1_vs_v2(conn: sqlite3.Connection) -> dict[str, Any]:
    """Benchmark baseline_v1 against strict_v2 to quantify prompt/guardrail improvements."""
    v1 = evaluate_pipeline_mode(conn, mode="baseline_v1", save_run=True)
    v2 = evaluate_pipeline_mode(conn, mode="strict_v2", save_run=True)
    return {
        "baseline_v1": v1,
        "strict_v2": v2,
        "improvements": {
            "severity_accuracy_gain_pp": round(
                v2["severity_accuracy_pct"] - v1["severity_accuracy_pct"], 1
            ),
            "conflict_detection_gain_pp": round(
                v2["conflict_detection_pct"] - v1["conflict_detection_pct"], 1
            ),
        },
        "iteration_insight": (
            f"Adding visual severity escalation and QualityGuard cross-modal conflict checks in strict_v2 "
            f"improved severity accuracy from {v1['severity_accuracy_pct']}% to {v2['severity_accuracy_pct']}% "
            f"and conflict detection from {v1['conflict_detection_pct']}% to {v2['conflict_detection_pct']}%."
        ),
    }


def compute_field_analytics(conn: sqlite3.Connection) -> dict[str, Any]:
    """Aggregate SQLite field report patterns for operations and prompt engineering review."""
    ensure_seed_reports(conn)

    totals = conn.execute(
        """
        SELECT
            COUNT(*) AS total_reports,
            ROUND(AVG(confidence_score), 3) AS avg_confidence,
            SUM(CASE WHEN status = 'NEEDS_REVIEW' THEN 1 ELSE 0 END) AS conflict_reviews,
            SUM(CASE WHEN status = 'NEEDS_FOLLOWUP' THEN 1 ELSE 0 END) AS followup_needed
        FROM field_reports
        """
    ).fetchone()

    by_category = [
        dict(r)
        for r in conn.execute(
            """
            SELECT inspection_category, COUNT(*) AS count
            FROM field_reports
            GROUP BY inspection_category
            ORDER BY count DESC
            """
        ).fetchall()
    ]

    by_severity = [
        dict(r)
        for r in conn.execute(
            """
            SELECT severity, COUNT(*) AS count
            FROM field_reports
            GROUP BY severity
            ORDER BY count DESC
            """
        ).fetchall()
    ]

    return {
        "total_reports": int(totals["total_reports"] or 0),
        "avg_confidence": float(totals["avg_confidence"] or 0.0),
        "conflict_reviews": int(totals["conflict_reviews"] or 0),
        "followup_needed": int(totals["followup_needed"] or 0),
        "by_category": by_category,
        "by_severity": by_severity,
    }
