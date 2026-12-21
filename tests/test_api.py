"""End-to-end FastAPI endpoint tests for FieldReport AI."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_field_report_api_end_to_end(tmp_path: Path):
    os.environ["FIELDREPORT_DB_PATH"] = str(tmp_path / "test_field_reports.sqlite")
    os.environ["GEMINI_API_KEY"] = ""
    os.environ["OPENAI_API_KEY"] = ""
    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "FieldReport AI" in home.text

        presets = client.get("/api/presets")
        assert presets.status_code == 200
        assert len(presets.json()["presets"]) == 4

        # Multipart upload with synthetic photo & audio memo bytes
        resp = client.post(
            "/api/reports/generate",
            data={
                "field_notes": "Site: Dock A. Asset: PMP-01. Checked seal.",
                "photo_tags": "leak, oil",
                "mode": "strict_v2",
            },
            files={
                "photo_file": ("pump_leak.jpg", b"\xff\xd8\xff\xe0fakejpg", "image/jpeg"),
                "audio_file": ("voice_note.txt", b"Pump seal is leaking oil onto floor.", "text/plain"),
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["asset_id"] == "PMP-01"
        assert body["severity"] == "HIGH"
        assert len(body["agent_trace"]) == 4

        # History & Analytics
        reports = client.get("/api/reports")
        assert reports.status_code == 200
        assert len(reports.json()["reports"]) >= 5

        analytics = client.get("/api/analytics")
        assert analytics.status_code == 200
        assert analytics.json()["total_reports"] >= 5

        # Eval endpoint
        eval_res = client.post("/api/eval/run", json={"mode": "strict_v2"})
        assert eval_res.status_code == 200
        assert eval_res.json()["comparison"]["strict_v2"]["severity_accuracy_pct"] == 100.0

        # Invalid extension rejection
        bad_file = client.post(
            "/api/reports/generate",
            data={"field_notes": "Test"},
            files={"photo_file": ("malware.exe", b"MZ", "application/octet-stream")},
        )
        assert bad_file.status_code == 400
