"""Batch driver + cost ledger for the extractor pipeline.

The driver runs the extractor over a list of (doc_id, text)
pairs, aggregates per-run audits into a `BatchReport`, and
enforces a per-batch cost cap (so a hostile payload can't
explode the bill).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from extractor import Extractor, ExtractionAudit, ExtractionFailed
from schema import InvoiceRecord


@dataclass
class BatchItemResult:
    doc_id: str
    record: InvoiceRecord | None
    audit: ExtractionAudit | None
    error: str | None = None
    # Document type used for stratified accuracy reporting. Sourced
    # from the extracted record on success, or from a caller-supplied
    # hint on failure (so failures don't all collapse to "unknown").
    document_type: str = "unknown"

    @property
    def ok(self) -> bool:
        return self.record is not None


@dataclass
class CostLedger:
    """Running token + cost totals across a batch."""
    total_cost_usd: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    extractions: int = 0
    failures: int = 0

    def add(self, audit: ExtractionAudit | None) -> None:
        if audit is None:
            self.failures += 1
            return
        self.total_cost_usd += audit.total_cost_usd
        self.total_input_tokens += audit.total_input_tokens
        self.total_output_tokens += audit.total_output_tokens
        self.extractions += 1


@dataclass
class BatchReport:
    items: list[BatchItemResult] = field(default_factory=list)
    ledger: CostLedger = field(default_factory=CostLedger)

    @property
    def success_count(self) -> int:
        return sum(1 for i in self.items if i.ok)

    @property
    def failure_count(self) -> int:
        return sum(1 for i in self.items if not i.ok)

    @property
    def success_rate(self) -> float:
        return self.success_count / len(self.items) if self.items else 0.0

    @property
    def accuracy_by_type(self) -> dict[str, dict[str, float]]:
        """Stratified accuracy per document_type seen in the batch.

        Each value is ``{"attempts": int, "successes": int,
        "accuracy": float}``. Successes are bucketed by the extracted
        record's ``document_type``; failures use the caller-supplied
        hint if any, else fall back to ``"unknown"``. Reporting only
        ``success_rate`` masks the case where one doc-type silently
        regresses while the others compensate.
        """
        buckets: dict[str, dict[str, float]] = {}
        for item in self.items:
            key = item.document_type or "unknown"
            slot = buckets.setdefault(
                key, {"attempts": 0, "successes": 0, "accuracy": 0.0}
            )
            slot["attempts"] += 1
            if item.ok:
                slot["successes"] += 1
        for slot in buckets.values():
            attempts = slot["attempts"]
            slot["accuracy"] = (slot["successes"] / attempts) if attempts else 0.0
        return buckets


@dataclass
class BatchDriver:
    extractor: Extractor
    per_batch_cost_cap_usd: float = 10.0

    def run(self, invoices: Iterable[tuple]) -> BatchReport:
        """Run extraction over a batch.

        Each item is a tuple ``(doc_id, text)`` or
        ``(doc_id, text, document_type_hint)``. The optional hint is
        used purely for stratified accuracy bucketing on failure;
        success cases use the extracted record's ``document_type``.
        """
        report = BatchReport()
        for item in invoices:
            if len(item) == 2:
                doc_id, text = item
                type_hint: str | None = None
            elif len(item) == 3:
                doc_id, text, type_hint = item
            else:
                raise ValueError(
                    f"batch item must be (doc_id, text) or "
                    f"(doc_id, text, document_type); got len={len(item)}"
                )
            if report.ledger.total_cost_usd > self.per_batch_cost_cap_usd:
                report.items.append(BatchItemResult(
                    doc_id=doc_id, record=None, audit=None,
                    error=f"batch cost cap ${self.per_batch_cost_cap_usd:.2f} reached",
                    document_type=type_hint or "unknown",
                ))
                report.ledger.failures += 1
                continue
            try:
                record, audit = self.extractor.extract(text, doc_id=doc_id)
                report.items.append(BatchItemResult(
                    doc_id=doc_id, record=record, audit=audit,
                    document_type=record.document_type,
                ))
                report.ledger.add(audit)
            except ExtractionFailed as e:
                # Aggregate cost from the failed attempts too.
                cost = sum(a.cost_usd for a in e.attempts)
                in_tok = sum(a.input_tokens for a in e.attempts)
                out_tok = sum(a.output_tokens for a in e.attempts)
                report.ledger.total_cost_usd += cost
                report.ledger.total_input_tokens += in_tok
                report.ledger.total_output_tokens += out_tok
                report.ledger.failures += 1
                report.items.append(BatchItemResult(
                    doc_id=doc_id, record=None, audit=None, error=str(e),
                    document_type=type_hint or "unknown",
                ))
        return report
