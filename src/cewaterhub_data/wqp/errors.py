"""Errors raised by the WQP module."""

from __future__ import annotations

from .._common.errors import HTTPError


class WQPError(HTTPError):
    """A Water Quality Portal request failed."""
