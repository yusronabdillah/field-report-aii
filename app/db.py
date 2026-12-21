"""SQLite persistence layer for field reports, agent step traces, and eval runs."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "field_reports.sqlite"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS field_reports (
    id TEXT PRIMARY KEY,
    site_name TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    inspection_category TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    confidence_score REAL NOT NULL CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
    provider_mode TEXT NOT NULL,
    pipeline_mode TEXT NOT NULL,
    raw_notes TEXT NOT NULL,
    voice_transcript TEXT NOT NULL,
    photo_filename TEXT NOT NULL,
    structured_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_traces (
    id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL REFERENCES field_reports(id) ON DELETE CASCADE,
    step_order INTEGER NOT NULL,
    step_name TEXT NOT NULL,
    step_status TEXT NOT NULL,
    duration_ms REAL NOT NULL,
    output_summary TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    pipeline_mode TEXT NOT NULL,
    total_cases INTEGER NOT NULL,
    schema_validity_pct REAL NOT NULL,
    category_accuracy_pct REAL NOT NULL,
    severity_accuracy_pct REAL NOT NULL,
    conflict_detection_pct REAL NOT NULL,
    action_coverage_pct REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_case_results (
    id TEXT PRIMARY KEY,
    eval_run_id TEXT NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
    case_id TEXT NOT NULL,
    expected_severity TEXT NOT NULL,
    predicted_severity TEXT NOT NULL,
    category_match INTEGER NOT NULL CHECK (category_match IN (0, 1)),
    severity_match INTEGER NOT NULL CHECK (severity_match IN (0, 1)),
    conflict_match INTEGER NOT NULL CHECK (conflict_match IN (0, 1)),
    failure_reason TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_field_reports_analytics
    ON field_reports(inspection_category, severity, created_at);
CREATE INDEX IF NOT EXISTS idx_agent_traces_report
    ON agent_traces(report_id, step_order);
"""


def resolve_db_path(db_path: str | Path | None = None) -> str:
    if db_path is not None:
        return str(db_path)
    is_serverless = bool(
        os.environ.get("VERCEL")
        or os.environ.get("VERCEL_ENV")
        or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    )
    if is_serverless:
        return "/tmp/field_reports.sqlite"
    env_path = os.environ.get("FIELDREPORT_DB_PATH")
    if env_path:
        return env_path
    return str(DEFAULT_DB_PATH)


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    target = resolve_db_path(db_path)
    conn: sqlite3.Connection | None = None
    if target != ":memory:":
        try:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(target, check_same_thread=False)
        except (OSError, sqlite3.Error):
            try:
                conn = sqlite3.connect("/tmp/field_reports.sqlite", check_same_thread=False)
            except (OSError, sqlite3.Error):
                conn = None

    if conn is None:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()
