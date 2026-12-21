"""Evaluation harness tests proving strict_v2 improves over baseline_v1."""

from __future__ import annotations

from app.db import get_connection, init_db
from app.eval.evaluator import compare_v1_vs_v2, compute_field_analytics


def test_eval_v2_beats_v1_on_severity_and_conflict_detection():
    conn = get_connection(":memory:")
    init_db(conn)
    comparison = compare_v1_vs_v2(conn)
    v1 = comparison["baseline_v1"]
    v2 = comparison["strict_v2"]

    assert v1["total_cases"] == 12
    assert v2["total_cases"] == 12
    assert v2["schema_validity_pct"] == 100.0
    assert v2["severity_accuracy_pct"] > v1["severity_accuracy_pct"]
    assert v2["conflict_detection_pct"] > v1["conflict_detection_pct"]
    assert v2["severity_accuracy_pct"] == 100.0
    assert v2["conflict_detection_pct"] == 100.0

    analytics = compute_field_analytics(conn)
    assert analytics["total_reports"] >= 4
    conn.close()
