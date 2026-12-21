# 03 — Product Requirements Document (PRD)

## 1. Fitur Utama

### F1. Multimodal Field Report Generator (`POST /api/reports/generate`)
- **Input (Multipart Form atau JSON Preset):**
  - `field_notes` (teks catatan lapangan)
  - `voice_memo` (file audio atau teks transkrip/preset)
  - `site_photo` (file gambar `.jpg`/`.png`/`.webp` atau preset)
  - `mode` (`baseline_v1` | `strict_v2` — untuk menunjukkan perbedaan kualitas sebelum & sesudah perbaikan prompt/guardrail)
- **Output Terstruktur (`FieldReportResponse` tervalidasi Pydantic v2):**
  - `report_id`, `site_name`, `asset_id`, `inspection_category` (`electrical` | `mechanical` | `hvac` | `structural` | `safety` | `general`)
  - `severity` (`LOW` | `MEDIUM` | `HIGH` | `CRITICAL`)
  - `summary` (ringkasan eksekutif 2–3 kalimat)
  - `visual_findings[]`, `audio_claims[]`, `action_items[]` (masing-masing dengan `owner` & `priority`)
  - `conflicts_detected[]`, `missing_fields[]`, `follow_up_questions[]`
  - `confidence_score` (`0.0..1.0`), `status` (`VERIFIED_READY` | `NEEDS_REVIEW` | `NEEDS_FOLLOWUP`)
  - `agent_trace[]` (log setiap step agent: nama step, durasi ms, status, ringkasan output)

### F2. Built-In Realistic Field Presets (`GET /api/presets`)
- Menyediakan 4 skenario lapangan siap klik agar recruiter bisa langsung mencoba dalam 1 detik:
  1. **HVAC Rooftop Compressor Fault** (Normal lengkap: notes + photo tags + voice memo → `HIGH` severity, `VERIFIED_READY`).
  2. **Substation Switchgear Conflict** (Kasus Kontradiksi: voice memo bilang *"semua aman"*, foto menunjukkan *thermal scorch / burn mark* → memicu `CROSS_MODAL_CONFLICT`).
  3. **Warehouse Forklift Hydraulic Leak** (Data kurang: hanya foto + catatan singkat tanpa lokasi/asset ID → memicu `NEEDS_FOLLOWUP`).
  4. **Solar Inverter Routine Check** (Kondisi sehat → `LOW` severity).

### F3. Saved Reports & Pattern Analytics (`GET /api/reports`, `GET /api/analytics`)
- Menampilkan histori laporan yang sudah digenerate dari SQLite, lengkap dengan agregasi pola:
  - Distribusi `severity`, kategori isu terbanyak, persentase laporan yang kena *cross-modal conflict*, dan rata-rata `confidence_score`.

### F4. Automated Eval Harness & Comparison (`POST /api/eval/run`)
- Menguji pipeline pada **12 labeled ground-truth cases** (`app/eval/dataset.py`).
- Membandingkan **`baseline_v1`** (ekstraksi naif tanpa validasi konflik & schema tightening) vs **`strict_v2`** (dengan cross-modal verification + confidence calibration).
- Menampilkan metrik terukur:
  - `schema_validity_pct`
  - `category_accuracy_pct`
  - `severity_accuracy_pct`
  - `conflict_detection_f1_pct`
  - `action_item_coverage_pct`
  - `failure_cases[]` (menjelaskan kasus mana yang meleset dan mengapa — menunjukkan pola pikir *error analysis*).

### F5. Interactive Web UI (`GET /`)
- Single-page Clean Light UI disajikan langsung oleh FastAPI (`app/static/index.html`) dengan 3 tab:
  1. **Generate Report** (pilih preset atau input teks/upload foto & audio sendiri → lihat Agent Trace + Structured JSON + Human-Readable Report Card).
  2. **Reports & Field Patterns** (daftar laporan tersimpan + ringkasan analitik SQLite).
  3. **Quality Eval Lab** (jalankan benchmark 12 kasus `baseline_v1` vs `strict_v2` dan inspeksi tabel *error analysis*).

## 2. Kebutuhan Non-Fungsional
- **Zero Friction Setup:** Bisa langsung dijalankan dengan `pip install -r requirements.txt` & `uvicorn app.main:app --reload` tanpa GPU atau Docker wajib, namun tetap siap deploy dengan `Dockerfile` + `render.yaml`.
- **Strict Type & Schema Safety:** Semua output agent wajib lolos validasi Pydantic v2 sebelum disimpan ke database.
- **Reproducible:** Hasil evaluasi dan simulator deterministik sehingga unit test `pytest` selalu konsisten 100%.

## 3. Tech Stack
- **Language:** Python 3.11+
- **API & Validation:** FastAPI + Uvicorn + Pydantic v2 + `python-multipart`
- **Database:** SQLite (`sqlite3`)
- **Optional Live AI Provider:** `httpx` (direct REST call ke Gemini / OpenAI multimodal endpoint jika env key diisi, tanpa dependency berat)
- **Testing:** `pytest` + `fastapi.testclient`
