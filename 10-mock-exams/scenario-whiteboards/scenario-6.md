# Scenario 6 — Structured Data Extraction

**Capstone:** [C1](../../09-capstones/c1-structured-extraction/)
**Domains tested:** D4 (tool_use, validation-retry, few-shot) · D5 (per-type metrics)

## Architecture

```mermaid
flowchart TD
    Doc[Unstructured document] --> Extract[Extractor call<br/>tool_use + JSON schema<br/>tool_choice=specific tool]
    Extract --> Parse[Parse tool_use input<br/>STRUCTURE guaranteed]
    Parse --> Semantic[Semantic validator<br/>business rules<br/>line items sum • due ≥ invoice • currency allowlist]
    Semantic -->|valid| Accept[Persist record]
    Semantic -->|invalid| Retry{retry < max?}
    Retry -->|yes| Feedback[Append SPECIFIC field errors<br/>'amount mismatch on line 3']
    Feedback --> Extract
    Retry -->|no| Quarantine[Quarantine for human]

    Doc -->|ambiguous type| OtherEnum[document_type='other'<br/>+ document_type_detail field]

    Accept --> Metrics[(Per-type accuracy<br/>stratified metrics)]
    Quarantine --> Metrics
```

## Key architectural decisions

| Decision                  | ✅ Correct                                                                     | ❌ Anti-pattern                                              |
| ------------------------- | ------------------------------------------------------------------------------ | ------------------------------------------------------------ |
| Guarantee structured JSON | `tool_use` + JSON schema + `tool_choice={specific tool}`                       | "Output as JSON" in prompt; or regex post-processing         |
| Correctness               | `tool_use` guarantees STRUCTURE only — validate semantics separately           | Trust that tool_use output is correct because schema matched |
| Validation failure        | Retry with SPECIFIC field-level error messages                                 | Generic "there were errors, try again"                       |
| Ambiguous document type   | `other` enum + `document_type_detail` free-text field; 2–4 few-shot edge cases | Rigid enum with no escape hatch (forces misclassification)   |
| Quality monitoring        | Per-document-type stratified accuracy metrics                                  | Aggregate accuracy only (hides per-type failures)            |
| Human review trigger      | Validation exhausted retries OR confidence below threshold (programmatic)      | Self-reported confidence as sole trigger                     |
