"""Exception hierarchy for the Kranth Python SDK."""

from __future__ import annotations

from typing import Any


class KranthError(Exception):
    """Base class — catch this if you want to swallow everything Kranth-flavoured."""


class KranthAPIError(KranthError):
    """Server returned a non-2xx response we couldn't make sense of."""

    def __init__(self, status: int, code: str, message: str, body: dict[str, Any] | None = None):
        super().__init__(f"[{status}] {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.body = body or {}


class KranthAuthError(KranthAPIError):
    """401 — token missing / invalid."""


class KranthValidationError(KranthAPIError):
    """422 — body or query didn't pass server-side validation."""


class KranthPaymentRequired(KranthAPIError):
    """402 — out of credits. Top up or upgrade plan to keep going."""


class KranthRateLimited(KranthAPIError):
    """429 — over the org's RPM. Retry after `retry_after` seconds."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        retry_after: float | None = None,
        body: dict[str, Any] | None = None,
    ):
        super().__init__(status, code, message, body)
        self.retry_after = retry_after
