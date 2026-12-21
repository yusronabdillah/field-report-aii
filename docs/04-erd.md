# 04 — Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    FIELD_REPORTS ||--o{ AGENT_TRACES : "logs"
    EVAL_RUNS ||--o{ EVAL_CASE_RESULTS : "contains"

    FIELD_REPORTS {
        string id PK
        string site_name
        string asset_id
        string inspection_category "electrical|mechanical|hvac|structural|safety|general"
        string severity "LOW|MEDIUM|HIGH|CRITICAL"
        string status "VERIFIED_READY|NEEDS_REVIEW|NEEDS_FOLLOWUP"
        float confidence_score "0.0..1.0"
        string provider_mode "simulator|gemini|openai"
        string pipeline_mode "baseline_v1|strict_v2"
        string raw_notes
        string voice_transcript
        string photo_filename
        string structured_json
        string created_at
    }

    AGENT_TRACES {
        string id PK
        string report_id FK
        int step_order
        string step_name "AudioTranscriber|PhotoInspector|StructuredExtractor|QualityGuard"
        string step_status "COMPLETED|SKIPPED|WARNED"
        float duration_ms
        string output_summary
    }

    EVAL_RUNS {
        string id PK
        string pipeline_mode "baseline_v1|strict_v2"
        int total_cases
        float schema_validity_pct
        float category_accuracy_pct
        float severity_accuracy_pct
        float conflict_detection_pct
        float action_coverage_pct
        string created_at
    }

    EVAL_CASE_RESULTS {
        string id PK
        string eval_run_id FK
        string case_id
        string expected_severity
        string predicted_severity
        int category_match "0 or 1"
        int severity_match "0 or 1"
        int conflict_match "0 or 1"
        string failure_reason
    }
```

## Catatan Desain & Index
1. **`FIELD_REPORTS.structured_json`**: Menyimpan payload JSON lengkap yang sudah lolos validasi `FieldReportSchema` (Pydantic v2).
2. **`AGENT_TRACES`**: Memberikan observabilitas penuh per langkah agent (*step-by-step trace*) untuk debugging dan audit kualitas.
3. Index pada `field_reports(inspection_category, severity, created_at)` untuk mempercepat query analitik pola lapangan (`GET /api/analytics`).
