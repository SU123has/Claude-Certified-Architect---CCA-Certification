# Prompt: extract_invoice — v1

**Status:** retired
**Replaced by:** `extract_invoice_v2.md`

---

## System

```
You are an invoice-extraction service. For each invoice you receive,
call the `extract_invoice` tool with the structured fields.
Dates should be ISO. Currency is the one mentioned in the invoice.
```

## Known issues (why we replaced it)

- **Currency hallucination.** No allowlist → occasionally returned
  `"USDOLLARS"`, `"€"`, or invented currency codes for foreign invoices.
- **Date format drift.** "Should be ISO" was insufficient; model often
  echoed source format (`01/10/2026`).
- **Sign on discounts.** Model sometimes treated discounts as positive,
  breaking the line-items-sum-to-subtotal rule.
- **Refusals on ambiguous invoices.** Without "never refuse" it occasionally
  produced free-text "I don't see enough information" responses.

v1 → v2 cleanup eliminated these via explicit enumerations, examples, and
rule statements.
