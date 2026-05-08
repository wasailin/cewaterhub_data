"""Errors raised by the USGS module."""

from __future__ import annotations

from .._common.errors import HTTPError


class NWISError(HTTPError):
    """A USGS NWIS request failed (non-2xx response or unparseable body)."""
