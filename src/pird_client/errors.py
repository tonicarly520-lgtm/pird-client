"""Exception hierarchy raised by the SDK.

  ApiError                        ← base
    ├─ AuthError                  401 INVALID_TOKEN / MISSING_BEARER
    ├─ QuotaExhausted             402 QUOTA_EXHAUSTED (includes buy_url)
    ├─ InvalidImage               400 INVALID_IMAGE
    ├─ RateLimited                429 RATE_LIMIT
    └─ UpstreamError              500-level / 503 / network failure

Catch ``ApiError`` to handle anything from the server cleanly.
"""

from __future__ import annotations


class ApiError(Exception):
    """Base for everything the SDK raises after a server response."""

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        payload: dict | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.payload = payload or {}

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"{self.__class__.__name__}(code={self.code!r}, status={self.status_code})"


class AuthError(ApiError):
    """401 — API key missing, invalid, or revoked."""


class QuotaExhausted(ApiError):
    """402 — out of free trial AND paid credits.

    Inspect ``self.buy_url`` for the link the user should follow to top up.
    """

    @property
    def buy_url(self) -> str | None:
        return self.payload.get("buy_url")


class InvalidImage(ApiError):
    """400 — file unreadable / wrong format / too small."""


class RateLimited(ApiError):
    """429 — too many requests in a window."""


class UpstreamError(ApiError):
    """500 / 503 — upstream service failed transiently. Often safe to retry."""
