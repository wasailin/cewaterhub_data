"""Errors raised by the NOAA module."""

from __future__ import annotations

from .._common.errors import HTTPError, RateLimitError


class NOAAError(HTTPError):
    """A NOAA / NCEI request failed."""


class NOAARateLimitError(RateLimitError, NOAAError):
    """The NOAA CDO API returned 429 (rate limit exceeded)."""
