"""Errors raised by the PRISM module."""

from __future__ import annotations

from .._common.errors import CEWaterHubError, HTTPError


class PRISMError(HTTPError):
    """A PRISM request failed (non-2xx response or unparseable archive)."""


class PRISMValidationError(CEWaterHubError, ValueError):
    """Caller supplied invalid parameters (date format, region, etc.)."""
