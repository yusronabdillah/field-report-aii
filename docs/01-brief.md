# 01 — Project Brief: FieldReport AI Agent (Multimodal Field Reporting & Eval Pipeline)

## 1. Ringkasan Proyek
Membangun **FieldReport AI** (`field-report-ai-agent`) — sebuah proyek **Python + Multimodal Agentic AI** yang dirancang khusus untuk mendemonstrasikan kapabilitas inti posisi **AI Engineer / Data Scientist (Generative AI & Agentic AI) at Afterwalk**.

Aplikasi ini mengubah input lapangan yang tidak terstruktur — **catatan teks (*field notes*)**, **foto kondisi lokasi (*site photos*)**, dan **rekaman suara (*voice memos*)** — menjadi **Structured Inspection Report** berstandar Pydantic/JSON schema, lengkap dengan deteksi kontradiksi lintas-modal (*cross-modal contradiction check*) dan **Automated Evaluation Harness** untuk mengukur kualitas output LLM secara kuantitatif.

## 2. Tujuan Utama
- Membuktikan penguasaan praktis atas 5 kebutuhan utama di job description **Afterwalk**:
  1. **Multimodal Workflows:** Memproses teks + gambar + audio secara terpadu.
  2. **Agentic Components & Structured Outputs:** Orkestrasi multi-step (*Transcribe → Inspect Image → Extract & Merge → Validate Pydantic Schema → Flag Gaps/Contradictions*) yang selalu menghasilkan JSON valid.
  3. **Output Quality Evaluation & Iteration:** Suite evaluasi otomatis untuk mengukur *Schema Pass Rate*, *Field Extraction F1/Accuracy*, *Contradiction Catch Rate*, dan *Error Analysis* per kasus.
  4. **Data Preparation & Pattern Analysis:** Menyimpan riwayat laporan & hasil evaluasi di SQLite untuk mengidentifikasi pola kegagalan (*failure modes*) dan tren isu lapangan.
  5. **Interactive Demo:** Antarmuka web FastAPI yang langsung bisa dicoba recruiter/founder tanpa perlu setup API key terlebih dahulu.

## 3. Target Pengguna
1. **Afterwalk Founding / Engineering Team:** Menguji langsung alur *notes + photo + voice memo → structured report*, melihat *agent trace* per langkah, dan memeriksa metrik evaluasi.
2. **Field Technicians / Inspectors (Simulated Persona):** Mengirim laporan cepat dari lapangan tanpa harus mengisi form panjang secara manual.

## 4. Mode Eksekusi (Dual-Mode Architecture)
- **Live Multimodal Mode (`GEMINI_API_KEY` atau `OPENAI_API_KEY` diisi):** Memanggil API LLM multimodal nyata (Gemini / OpenAI) dengan *structured output JSON schema* dan transkripsi audio.
- **Deterministic Offline Simulator Mode (Default jika API key kosong):** Menggunakan parser/ekstraktor berbasis aturan + analisis metadata/konten file lokal yang deterministik sehingga 100% fitur (termasuk upload foto/audio, deteksi kontradiksi, agent trace, dan eval suite) tetap berjalan penuh di laptop maupun live cloud demo tanpa biaya API atau kegagalan key.

## 5. Ruang Lingkup (Scope)

### In-Scope (MVP)
- **4-Step Agentic Pipeline (`app/agent/pipeline.py`):**
  1. `AudioTranscriber`: Mengubah voice memo (`.wav`/`.mp3`/`.m4a`/`.txt` atau preset sample) menjadi transkrip terstruktur.
  2. `PhotoInspector`: Menganalisis foto lapangan (upload gambar atau preset sample) menjadi observasi visual, objek terdeteksi, dan tingkat keparahan (*severity*).
  3. `StructuredExtractor`: Menggabungkan catatan teks + hasil transkrip + observasi foto ke dalam Pydantic model `FieldReportSchema` (lokasi, kategori aset, temuan, estimasi risiko, action items, spareparts dibutuhkan, confidence score).
  4. `QualityGuard`: Memvalidasi kelengkapan field wajib, mendeteksi kontradiksi antara suara/teks vs foto (misal catatan bilang *"normal"* tapi foto menunjukkan *corrosion/leak*), dan memberi *follow-up questions* jika ada data penting yang kosong.
- **Evaluation & Error Analysis Harness (`app/eval/evaluator.py`):**
  - 12+ *labeled ground-truth field cases* di `app/eval/dataset.py` (mencakup kasus normal, input tidak lengkap, noise audio, dan kontradiksi foto vs catatan).
  - Menjalankan evaluasi end-to-end dan menghitung: `schema_validity_pct`, `field_accuracy_pct`, `action_item_recall_pct`, `contradiction_detection_pct`, serta daftar *error patterns* untuk iterasi prompt/pipeline.
- **SQLite Storage (`app/db.py`):**
  - Menyimpan laporan terstruktur, step trace agent, dan histori run evaluasi untuk analisis tren.
- **FastAPI API + Clean Web UI (`app/main.py` + `app/static/index.html`):**
  - 3 tab interaktif: *1. Multimodal Report Generator (Upload / Sample Presets)*, *2. Saved Reports & Field Analytics*, dan *3. LLM Quality Eval & Error Analysis*.
- **Automated Tests (`tests/`):** `pytest` untuk skema Pydantic, agent pipeline, deteksi kontradiksi, evaluation metrics, dan API endpoints.

### Out-of-Scope
- Integrasi langsung ke mobile app iOS/Android atau WhatsApp/Slack bot eksternal.
- Fine-tuning model weights GPU secara lokal.
