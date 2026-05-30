"""Synchronous HTTP client for the PIRD API.

Designed to feel like the OpenAI SDK — short, obvious, typed.

    from pird_client import Client
    client = Client(api_key="pk_live_...")
    result = client.process("flower.jpg", tone="ceremonial", language="zh")

Reuses a single ``httpx.Client`` across calls (connection pooling).
Has built-in retry with exponential backoff for transient 5xx /
network errors. Auth, quota, and rate-limit errors are raised
immediately — those are not retried.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, BinaryIO

import httpx

from .errors import (
    ApiError,
    AuthError,
    InvalidImage,
    QuotaExhausted,
    RateLimited,
    UpstreamError,
)
from .models import (
    CutResult,
    DescribeResult,
    Description,
    ProcessResult,
    Quota,
)

DEFAULT_BASE_URL = "https://api.pird.tools"
DEFAULT_TIMEOUT  = 120.0   # generous — PIRD process can take 30-60s
DEFAULT_RETRIES  = 3
DEFAULT_BACKOFF  = (1.0, 3.0, 8.0)   # seconds, indexed by attempt#


class Client:
    """PIRD API client.

    Args:
        api_key: Bearer token (``pk_live_…`` or ``pk_test_…``). If None,
            reads from ``PIRD_API_KEY`` env var.
        base_url: Server URL. Default ``https://api.pird.tools``;
            override for self-hosted or staging.
        timeout: Per-request timeout in seconds.
        max_retries: How many times to retry transient failures.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_RETRIES,
    ):
        key = api_key or os.environ.get("PIRD_API_KEY")
        if not key:
            raise ValueError(
                "Missing API key. Pass api_key=... or set PIRD_API_KEY env var."
            )
        self._api_key = key
        self._base_url = (base_url or os.environ.get("PIRD_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self._timeout = timeout
        self._max_retries = max_retries
        self._http = httpx.Client(
            base_url=self._base_url,
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "User-Agent": "pird-client-python/0.1.0",
            },
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # -----------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------

    def _post(
        self,
        path: str,
        *,
        files: dict | None = None,
        data: dict | None = None,
    ) -> tuple[dict, dict]:
        """POST with retry. Returns (json_body, response_headers)."""
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                resp = self._http.post(path, files=files, data=data)
            except (httpx.NetworkError, httpx.TimeoutException) as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    time.sleep(DEFAULT_BACKOFF[min(attempt, len(DEFAULT_BACKOFF) - 1)])
                    continue
                raise UpstreamError(f"Network error: {exc}") from exc

            if resp.status_code < 400:
                try:
                    return resp.json(), dict(resp.headers)
                except Exception as exc:
                    raise UpstreamError(f"Non-JSON response: {exc}") from exc

            # Error path — classify and raise.
            try:
                body = resp.json()
            except Exception:
                body = {"error": {"code": f"HTTP_{resp.status_code}", "message": resp.text}}
            err = body.get("error") or {}
            code = err.get("code") or f"HTTP_{resp.status_code}"
            msg  = err.get("message") or str(err)

            # Retry transient upstream issues.
            if resp.status_code in (502, 503, 504) and attempt < self._max_retries:
                time.sleep(DEFAULT_BACKOFF[min(attempt, len(DEFAULT_BACKOFF) - 1)])
                continue

            self._raise_for(resp.status_code, code, msg, err)

        # Defensive — loop should have returned or raised.
        raise UpstreamError(f"Exhausted retries; last error: {last_exc}")

    @staticmethod
    def _raise_for(status: int, code: str, msg: str, payload: dict) -> None:
        if status == 401:
            raise AuthError(msg, code=code, status_code=status, payload=payload)
        if status == 402:
            raise QuotaExhausted(msg, code=code, status_code=status, payload=payload)
        if status == 400 and code == "INVALID_IMAGE":
            raise InvalidImage(msg, code=code, status_code=status, payload=payload)
        if status == 429:
            raise RateLimited(msg, code=code, status_code=status, payload=payload)
        if status >= 500:
            raise UpstreamError(msg, code=code, status_code=status, payload=payload)
        raise ApiError(msg, code=code, status_code=status, payload=payload)

    @staticmethod
    def _quota(headers: dict) -> Quota:
        def _i(name: str) -> int | None:
            try:
                return int(headers.get(name, "")) if headers.get(name) is not None else None
            except (TypeError, ValueError):
                return None
        def _f(name: str) -> float | None:
            try:
                return float(headers.get(name, "")) if headers.get(name) is not None else None
            except (TypeError, ValueError):
                return None
        return Quota(
            free_remaining=_i("x-quota-free-remaining"),
            paid_balance=_f("x-quota-paid-balance"),
            charged=headers.get("x-quota-charged"),
        )

    @staticmethod
    def _open_file(image: str | Path | BinaryIO) -> tuple[str, BinaryIO]:
        if hasattr(image, "read"):
            name = getattr(image, "name", "upload.jpg")
            return os.path.basename(str(name)), image
        path = Path(image)
        if not path.is_file():
            raise FileNotFoundError(f"No such file: {path}")
        return path.name, path.open("rb")

    # -----------------------------------------------------------------
    # Public methods — one per PIRD mode
    # -----------------------------------------------------------------

    def process(
        self,
        image: str | Path | BinaryIO,
        *,
        tone: str = "neutral",
        language: str = "en",
        background: str = "transparent",
    ) -> ProcessResult:
        """Mode A — cut background AND generate listing copy.

        Args:
            image: file path / Path / open file object
            tone: ``neutral`` / ``luxury`` / ``casual`` / ``technical`` / ``ceremonial``
            language: ``en`` / ``zh`` / ``zh-hant`` / ``ja`` / ``ko``
            background: ``transparent`` / ``white``

        Returns:
            ProcessResult with description, image URL/base64, and quota info.
        """
        name, fp = self._open_file(image)
        try:
            body, headers = self._post(
                "/pird/process",
                files={"file": (name, fp, "image/jpeg")},
                data={"tone": tone, "language": language, "background": background},
            )
        finally:
            if hasattr(image, "read") is False:
                fp.close()
        return ProcessResult(
            description=Description(**body["description"]),
            clean_image_url=body.get("clean_image_url"),
            clean_image_expires_at=body.get("clean_image_expires_at"),
            clean_image_base64=body.get("clean_image_base64"),
            clean_image_mime=body.get("clean_image_mime"),
            elapsed_ms=body.get("elapsed_ms", 0),
            fallback=body.get("fallback"),
            quota=self._quota(headers),
        )

    def describe(
        self,
        image: str | Path | BinaryIO,
        *,
        tone: str = "neutral",
        language: str = "en",
    ) -> DescribeResult:
        """Mode B — describe only (no image editing). 0.2 credit per call."""
        name, fp = self._open_file(image)
        try:
            body, headers = self._post(
                "/pird/describe",
                files={"file": (name, fp, "image/jpeg")},
                data={"tone": tone, "language": language},
            )
        finally:
            if hasattr(image, "read") is False:
                fp.close()
        return DescribeResult(
            description=Description(**body["description"]),
            elapsed_ms=body.get("elapsed_ms", 0),
            quota=self._quota(headers),
        )

    def cut(
        self,
        image: str | Path | BinaryIO,
        *,
        background: str = "transparent",
    ) -> CutResult:
        """Mode C — cut background only. 0.8 credit per call."""
        name, fp = self._open_file(image)
        try:
            body, headers = self._post(
                "/pird/cut",
                files={"file": (name, fp, "image/jpeg")},
                data={"background": background},
            )
        finally:
            if hasattr(image, "read") is False:
                fp.close()
        return CutResult(
            clean_image_url=body.get("clean_image_url"),
            clean_image_expires_at=body.get("clean_image_expires_at"),
            clean_image_base64=body.get("clean_image_base64"),
            clean_image_mime=body.get("clean_image_mime"),
            elapsed_ms=body.get("elapsed_ms", 0),
            fallback=body.get("fallback"),
            quota=self._quota(headers),
        )

    # -----------------------------------------------------------------
    # Account helpers
    # -----------------------------------------------------------------

    def me(self) -> dict:
        """Return your own account info + paid balance."""
        resp = self._http.get("/auth/me")
        if resp.status_code >= 400:
            body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            err = body.get("error", {})
            self._raise_for(resp.status_code, err.get("code", "UNKNOWN"), err.get("message", ""), err)
        return resp.json()

    def balance(self) -> dict:
        """Return paid credits + per-product trial quotas."""
        resp = self._http.get("/billing/balance")
        if resp.status_code >= 400:
            body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            err = body.get("error", {})
            self._raise_for(resp.status_code, err.get("code", "UNKNOWN"), err.get("message", ""), err)
        return resp.json()


# ---------------------------------------------------------------------
# Module-level convenience: signup helper (no API key needed)
# ---------------------------------------------------------------------


def signup(
    email: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = 30.0,
) -> dict:
    """Self-serve account creation. Returns the API key ONCE.

    Save the returned ``api_key`` immediately — it cannot be shown again.

    Example:
        info = signup("you@example.com")
        api_key = info["api_key"]
        # Persist api_key somewhere safe (env var, secrets manager, …)
    """
    with httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout) as http:
        resp = http.post("/auth/signup", json={"email": email})
    if resp.status_code >= 400:
        try:
            err = resp.json().get("error", {})
        except Exception:
            err = {}
        raise ApiError(
            err.get("message", f"signup failed (HTTP {resp.status_code})"),
            code=err.get("code"),
            status_code=resp.status_code,
            payload=err,
        )
    return resp.json()
