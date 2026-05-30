"""Typed return models for SDK methods.

These mirror the server's response JSON. ``client.process()`` returns
a ``ProcessResult``, etc. Each result carries quota headers so the
caller can show "N free remaining" in their UI without an extra round
trip.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------
# Description schema (must match server-side Description model)
# ---------------------------------------------------------------------


class Description(BaseModel):
    """Structured product listing copy returned by Mode A / B."""

    title: str
    short_description: str
    long_description: str
    key_features: list[str]
    suggested_tags: list[str]
    detected_category: str
    detected_colors: list[str]
    detected_materials: list[str]


# ---------------------------------------------------------------------
# Result wrappers — share a Quota mixin
# ---------------------------------------------------------------------


@dataclass(frozen=True)
class Quota:
    """The X-Quota-* headers parsed off a successful response."""

    free_remaining: int | None = None
    paid_balance: float | None = None
    charged: str | None = None      # "trial" or "paid:0.20"


@dataclass(frozen=True)
class ProcessResult:
    """Mode A — cut + describe."""

    description: Description
    clean_image_url: str | None
    clean_image_expires_at: str | None
    clean_image_base64: str | None
    clean_image_mime: str | None
    elapsed_ms: int
    fallback: str | None = None
    quota: Quota = field(default_factory=Quota)

    @property
    def quota_remaining(self) -> int | None:
        return self.quota.free_remaining


@dataclass(frozen=True)
class DescribeResult:
    """Mode B — describe only."""

    description: Description
    elapsed_ms: int
    quota: Quota = field(default_factory=Quota)


@dataclass(frozen=True)
class CutResult:
    """Mode C — cut background only."""

    clean_image_url: str | None
    clean_image_expires_at: str | None
    clean_image_base64: str | None
    clean_image_mime: str | None
    elapsed_ms: int
    fallback: str | None = None
    quota: Quota = field(default_factory=Quota)
