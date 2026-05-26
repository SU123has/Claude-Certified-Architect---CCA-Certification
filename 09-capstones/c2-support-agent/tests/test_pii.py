"""Tests for the PII masker module."""

from __future__ import annotations

import pytest

from pii import _luhn_valid, mask_pii


def test_email_masked() -> None:
    r = mask_pii("ping me at alice@example.com please")
    assert "alice@example.com" not in r.text
    assert "[EMAIL_1]" in r.text
    assert r.findings[0].kind == "email"


def test_repeated_value_collapses_to_same_placeholder() -> None:
    r = mask_pii("a@b.co and a@b.co again, plus c@d.io")
    assert r.text.count("[EMAIL_1]") == 2
    assert "[EMAIL_2]" in r.text
    # Only two distinct findings recorded (one per unique value).
    assert len(r.findings) == 2


def test_ssn_masked_and_invalid_ssn_left_alone() -> None:
    r = mask_pii("SSN 123-45-6789")
    assert "[SSN_1]" in r.text
    # 000- prefix is invalid per SSA; must not be masked.
    r2 = mask_pii("not an ssn: 000-12-3456")
    assert r2.findings == []


def test_credit_card_only_masks_luhn_valid() -> None:
    # 4242 4242 4242 4242 is Stripe's canonical Luhn-valid test card.
    r = mask_pii("card 4242 4242 4242 4242")
    assert "[CREDIT_CARD_1]" in r.text
    # 1234 5678 9012 3456 fails Luhn.
    r2 = mask_pii("card 1234 5678 9012 3456")
    assert r2.findings == []


def test_luhn_validator_unit() -> None:
    assert _luhn_valid("4242424242424242") is True
    assert _luhn_valid("4242 4242 4242 4242") is True
    assert _luhn_valid("1234567890123456") is False
    assert _luhn_valid("abcd") is False
    assert _luhn_valid("12") is False  # too short


def test_phone_masked() -> None:
    r = mask_pii("call (415) 555-2671 anytime")
    assert "(415) 555-2671" not in r.text
    assert any(f.kind == "phone" for f in r.findings)


def test_ipv4_masked_but_not_invalid_octet() -> None:
    r = mask_pii("server 10.0.5.42 is down")
    assert "[IPV4_1]" in r.text
    r2 = mask_pii("not an ip: 999.0.0.1")
    assert all(f.kind != "ipv4" for f in r2.findings)


def test_api_keys_masked() -> None:
    r = mask_pii("token sk-ant-AAAAAAAAAAAAAAAAAA leaked")
    assert "[API_KEY_1]" in r.text
    r2 = mask_pii("aws AKIAIOSFODNN7EXAMPLE leak")
    assert any(f.kind == "api_key" for f in r2.findings)


def test_clean_text_unchanged() -> None:
    r = mask_pii("Just a normal sentence with no PII.")
    assert r.had_pii is False
    assert r.text == "Just a normal sentence with no PII."


def test_mixed_pii_keeps_all_findings() -> None:
    r = mask_pii("alice@x.io, 4242 4242 4242 4242, 10.0.0.1, 123-45-6789")
    kinds = {f.kind for f in r.findings}
    assert kinds == {"email", "credit_card", "ipv4", "ssn"}


def test_mask_pii_rejects_non_str() -> None:
    with pytest.raises(TypeError):
        mask_pii(b"bytes not allowed")  # type: ignore[arg-type]
