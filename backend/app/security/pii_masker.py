import hashlib
import re

from app.config import settings

AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
PHONE_RE = re.compile(r"\b(?:\+91[\s-]?)?[6-9]\d{9}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")


def mask_pii(text: str) -> tuple[str, list[str]]:
    """Redact Aadhaar, IN Phone, Email, and PAN before any external LLM/Langfuse egress."""
    if not text:
        return "", []

    redacted_types: list[str] = []
    masked = text

    if AADHAAR_RE.search(masked):
        masked = AADHAAR_RE.sub("[REDACTED_AADHAAR]", masked)
        redacted_types.append("AADHAAR")
    if PHONE_RE.search(masked):
        masked = PHONE_RE.sub("[REDACTED_PHONE]", masked)
        redacted_types.append("PHONE")
    if EMAIL_RE.search(masked):
        masked = EMAIL_RE.sub("[REDACTED_EMAIL]", masked)
        redacted_types.append("EMAIL")
    if PAN_RE.search(masked):
        masked = PAN_RE.sub("[REDACTED_PAN]", masked)
        redacted_types.append("PAN")

    return masked, redacted_types


def hash_contact(contact: str) -> str:
    """Return salted SHA-256 digest of reporter contact for anti-brigading unique counts."""
    normalized = contact.strip().lower()
    if not normalized:
        return ""
    payload = f"{settings.pii_hash_salt}:{normalized}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def mask_name(name: str) -> str:
    """Mask citizen name for public/log storage while preserving initials."""
    cleaned = name.strip()
    if not cleaned:
        return "Citizen"
    parts = cleaned.split()
    return " ".join(f"{p[0]}***" for p in parts if p)
