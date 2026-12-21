# FieldReport AI — Multimodal Agentic Field Reporting & Eval Lab

A Python + FastAPI + Pydantic v2 prototype that turns unstructured field notes, site photos, and voice memos into **validated structured inspection reports**, complete with cross-modal contradiction detection and an automated evaluation harness.

## Core Capabilities

1. **4-Step Agentic Workflow (`app/agent/pipeline.py`)**
   - `AudioTranscriber` → transcribes uploaded voice memos (supports OpenAI Whisper when `OPENAI_API_KEY` is set, or deterministic local simulation).
   - `PhotoInspector` → inspects uploaded site photos (supports Gemini Vision when `GEMINI_API_KEY` is set, or deterministic tag/image analysis).
   - `StructuredExtractor` → fuses notes, transcript, and visual findings into a strict **Pydantic v2** `FieldReportPayload`.
   - `QualityGuard` → catches missing critical metadata (`site_name`, `asset_id`) and **cross-modal contradictions** (e.g., audio claims "everything normal" while photo shows thermal scorch or fluid leak).
2. **Automated Evaluation & Error Analysis (`app/eval/evaluator.py`)**
   - Benchmarks `baseline_v1` vs. `strict_v2` across 12 labeled inspection cases (`app/eval/dataset.py`), tracking schema validity, category accuracy, severity accuracy, and conflict detection.
3. **SQLite Persistence & Pattern Analytics (`app/db.py`)**
   - Logs generated reports, step-level agent execution traces, and evaluation runs for pattern review.

## Quick Start

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

Open:
- **Interactive UI:** `http://127.0.0.1:8001/`
- **OpenAPI Docs:** `http://127.0.0.1:8001/docs`

## Run Tests

```bash
pytest -v
```
