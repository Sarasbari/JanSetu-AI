import hashlib
import hmac
import json
import uuid
from typing import Any

from app.config import settings


def sign_webhook_payload(payload: dict[str, Any]) -> tuple[str, str]:
    """Return (X-JanSetu-Signature HMAC-SHA256 hex, X-Idempotency-Key UUID)."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    signature = hmac.new(
        settings.webhook_hmac_secret.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    idempotency_key = str(uuid.uuid4())
    return signature, idempotency_key
