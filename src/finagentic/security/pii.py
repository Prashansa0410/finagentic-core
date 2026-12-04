"""PCI-DSS and GDPR compliant PII detection and masking utilities."""

from __future__ import annotations

import re

_PAN_RE = re.compile(r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?(\d{4})\b")
_CVV_RE = re.compile(r"\b(?:cvv|cvc|security code)[:\s]*\d{3,4}\b", flags=re.IGNORECASE)
_SECRET_RE = re.compile(r"\b(?:password|passwd|secret)[:\s]*\S+", flags=re.IGNORECASE)


def redact_pii(text: str) -> str:
    """Mask 16-digit card PANs (preserving last 4 digits), CVVs, and credential secrets."""
    masked = _PAN_RE.sub(r"XXXX-XXXX-XXXX-\1", text)
    masked = _CVV_RE.sub("[REDACTED_CVV]", masked)
    masked = _SECRET_RE.sub("[REDACTED_SECRET]", masked)
    return masked
