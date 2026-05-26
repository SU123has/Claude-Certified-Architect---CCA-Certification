# C1 Architecture

```mermaid
flowchart TB
    subgraph ingest[Ingestion]
        raw[Raw invoice text] --> norm[Normalize whitespace<br/>strip control chars]
        norm --> fence[Fence as untrusted<br/>&lt;untrusted_invoice&gt;]
    end

    subgraph extract[Extraction loop · max 3 attempts]
        fence --> call[client.messages.create<br/>tool_choice = extract_invoice]
        call --> struct{Structural<br/>schema valid?}
        struct -- no --> feedback[Build feedback msg<br/>cite missing/invalid fields]
        feedback --> call
        struct -- yes --> sem{Semantic<br/>validation pass?}
        sem -- no --> feedback
        sem -- yes --> rec[InvoiceRecord]
    end

    subgraph post[Post-processing]
        rec --> norm2[Normalize currency code<br/>parse dates]
        norm2 --> prov[Attach provenance<br/>span ids, raw indices]
    end

    subgraph obs[Observability]
        call -. tokens, cost .-> ledger[(CostLedger)]
        sem  -. attempt, errors .-> ledger
    end

    prov --> out[InvoiceRecord · final]
```

Three loops worth noticing:

1. **Inner loop** (call → validate → feedback): bounded retry.
   Default max 3 attempts; raises `ExtractionFailed` after.
2. **Per-record provenance**: each accepted record carries
   `raw_text_hash`, `attempt_count`, `cost_usd`, and the field-
   level rationales the model produced.
3. **Batch driver** (not shown): wraps the inner pipeline,
   parallel up to `concurrency_limit`, with a single global
   `CostLedger` aggregating across all records.
