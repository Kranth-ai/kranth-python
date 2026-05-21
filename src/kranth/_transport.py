"""HTTP transport — error normalisation + retry-after parsing.

Sync via httpx.Client, async via httpx.AsyncClient. Both share the same
error-shape decode path so SDK behavior is symmetric across paradigms.
"""

from __future__ import annotations

from typing import Any

import httpx

from kranth._errors import (
    KranthAPIError,
    KranthAuthError,
    KranthPaymentRequired,
    KranthRateLimited,
    KranthValidationError,
)

DEFAULT_BASE_URL = "https://api.kranth.com"


def build_headers(api_key: str, idempotency_key: str | None = None) -> dict[str, str]:
    h: dict[str, str] = {
        "authorization": f"Bearer {api_key}",
        "accept": "application/json",
        "user-agent": "kranth-python/0.1.0",
    }
    if idempotency_key:
        h["idempotency-key"] = idempotency_key
    return h


def raise_for_status(resp: httpx.Response) -> None:
    if resp.is_success:
        return

    body: dict[str, Any] = {}
    try:
        body = resp.json() if resp.content else {}
    except Exception:
        body = {"message": resp.text}

    code = body.get("error") or f"http_{resp.status_code}"
    message = body.get("message") or resp.reason_phrase or "request failed"

    if resp.status_code == 401:
        raise KranthAuthError(resp.status_code, code, message, body)
    if resp.status_code == 402:
        raise KranthPaymentRequired(resp.status_code, code, message, body)
    if resp.status_code == 422:
        raise KranthValidationError(resp.status_code, code, message, body)
    if resp.status_code == 429:
        retry_after = None
        raw = resp.headers.get("retry-after")
        if raw:
            try:
                retry_after = float(raw)
            except ValueError:
                pass
        raise KranthRateLimited(resp.status_code, code, message, retry_after, body)
    raise KranthAPIError(resp.status_code, code, message, body)
