# 05 — Development Phases

Setiap fase dikerjakan berurutan dan diverifikasi sebelum melangkah ke fase berikutnya.

## Fase 1: Foundation, Pydantic Contracts & SQLite Database Layer
- Setup struktur proyek di `field-report-ai-agent/` (`requirements.txt`, `pyproject.toml`, `app/`, `tests/`).
- Implementasi skema Pydantic v2 terstruktur (`app/schemas.py`) dan SQLite layer (`app/db.py`) sesuai `docs/04-erd.md` + seed awal 4 preset lapangan & histori laporan contoh.
- **DoD:** Database ter-inisialisasi bersih, schema validation berfungsi, dan `python -c` smoke check lulus.

## Fase 2: Multimodal Agentic Pipeline & Cross-Modal QualityGuard
- Implementasi `app/agent/multimodal.py` (ekstraksi teks, analisis foto dari nama/konten/metadata atau live Gemini/OpenAI vision, dan transkripsi audio/voice memo).
- Implementasi `app/agent/pipeline.py` (4 langkah: `AudioTranscriber` → `PhotoInspector` → `StructuredExtractor` → `QualityGuard` dengan mode `baseline_v1` vs `strict_v2`).
- **DoD:** Pipeline menghasilkan JSON valid untuk skenario lengkap, parsial, maupun kontradiksi lintas-modal; unit test agent lulus.

## Fase 3: Automated Eval Harness & Field Pattern Analytics
- Implementasi `app/eval/dataset.py` (12 labeled ground-truth inspection cases).
- Implementasi `app/eval/evaluator.py` (menjalankan benchmark `baseline_v1` vs `strict_v2`, menghitung metrik akurasi/recall/conflict detection, dan menghasilkan *error analysis* + query SQL pola lapangan).
- **DoD:** `strict_v2` terukur mengalahkan `baseline_v1` pada deteksi kontradiksi & akurasi severity di test otomatis.

## Fase 4: FastAPI REST API & Interactive 3-Tab Web UI
- Implementasi `app/main.py` (`/api/presets`, `/api/reports/generate`, `/api/reports`, `/api/analytics`, `/api/eval/run`, `/`).
- Implementasi `app/static/index.html` (UI 3 tab bersih & responsif: *Multimodal Report Generator*, *Saved Reports & Analytics*, dan *Quality Eval Lab*).
- **DoD:** Seluruh endpoint lulus `TestClient` tests dan tampilan web UI terverifikasi berjalan mulus.

## Fase 5: Complete Pytest Suite, Deploy Config & README
- Lengkapi `tests/test_pipeline.py`, `tests/test_eval.py`, dan `tests/test_api.py`.
- Tambahkan `Dockerfile`, `.dockerignore`, `render.yaml`, dan `README.md` dalam bahasa Inggris yang jelas.
- Verifikasi akhir `pytest -v` 100% pass.
