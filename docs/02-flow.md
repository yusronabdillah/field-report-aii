# 02 — User Flow & System Flow

## 1. End-to-End Multimodal Agentic Workflow

```mermaid
flowchart TD
    A[User / Field Inspector Input] --> B[1. Field Notes Text + 2. Site Photo + 3. Voice Memo]
    B --> C[FastAPI POST /api/reports/generate]

    C --> D[Step 1: AudioTranscriber Agent]
    D --> D1[Produce Clean Transcript + Spoken Claims]

    C --> E[Step 2: PhotoInspector Agent]
    E --> E1[Extract Visual Findings, Asset Tag, Defect Severity]

    D1 --> F[Step 3: StructuredExtractor Agent]
    E1 --> F
    B --> F

    F --> F1[Build Pydantic FieldReportSchema JSON]
    F1 --> G[Step 4: QualityGuard & Contradiction Validator]

    G --> G1{Missing Required Info or Cross-Modal Conflict?}
    G1 -->|Yes| G2[Attach Warnings + Follow-Up Questions + Lower Confidence]
    G1 -->|No| G3[Mark Status: VERIFIED_READY]

    G2 --> H[Save Report & Trace to SQLite]
    G3 --> H
    H --> I[Return Structured Report + Agent Trace + Printable Summary]
```

## 2. Evaluation & Iteration Loop (Data-Driven Quality Improvement)

```mermaid
sequenceDiagram
    participant U as AI Engineer / Reviewer
    participant API as FastAPI (/api/eval/run)
    participant DS as Labeled Eval Dataset (12 Cases)
    participant AG as Agent Pipeline (v1 / v2)
    participant DB as SQLite (eval_runs)

    U->>API: POST /api/eval/run (mode: strict_v2 | baseline_v1)
    API->>DS: Load ground-truth notes, photo tags, audio transcripts, expected JSON
    loop For each labeled field case
        API->>AG: Run Multimodal Agent Pipeline
        AG-->>API: Predicted FieldReport + Contradiction Flags
        API->>API: Compare vs Ground Truth (Schema, Severity, Category, Contradictions)
    end
    API->>DB: Save Eval Run Metrics & Failure Breakdown
    API-->>U: Return Accuracy %, Schema Pass %, Failure Patterns & Iteration Insights
```

## 3. State & Edge Cases Penting

| Skenario / Edge Case | Penanganan Sistem |
| :--- | :--- |
| **Input Parsial** (misal hanya teks + foto tanpa voice memo, atau hanya voice memo) | Pipeline tetap berjalan; step yang kosong ditandai `SKIPPED` di agent trace, dan sistem mengekstrak dari modalitas yang tersedia. |
| **Cross-Modal Contradiction** (misal catatan teks/audio bilang *"no leak, normal operation"*, tapi foto bertanda *oil leak / rust / crack*) | `QualityGuard` mendeteksi konflik antara klaim teks dan observasi visual, memicu flag `CROSS_MODAL_CONFLICT`, menurunkan `confidence_score`, dan menghasilkan pertanyaan klarifikasi spesifik. |
| **Data Kritis Hilang** (misal tidak ada `asset_id` atau lokasi site) | `QualityGuard` menandai `NEEDS_FOLLOWUP`, mengisi array `missing_fields` dan `follow_up_questions` tanpa membuat laporan gagal crash. |
| **Format File Upload Tidak Didukung / Terlalu Besar** | FastAPI mengembalikan `400 Bad Request` / `422` dengan pesan error terstruktur yang jelas. |
| **API Key Eksternal Tidak Diisi / Quota Habis** | Otomatis fallback bersih ke **Deterministic Multimodal Simulator** sambil mencatat `provider_mode` pada metadata respons. |
