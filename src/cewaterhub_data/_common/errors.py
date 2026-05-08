"""Typed exception hierarchy.

All exceptions raised by this package inherit from ``CEWaterHubError`` so
callers can catch broadly when they want to. Each agency module defines a
subclass for agency-specific failures, and finer-grained subclasses for
common cases (rate limit, auth).
"""

from __future__ import annotations


class CEWaterHubError(Exception):
    """Base for all errors raised by cewaterhub-data clients."""


class HTTPError(CEWaterHubError):
    """Wraps a non-2xx HTTP response.

    The original ``httpx.Response`` is attached as ``.response`` when
    available; some helpers raise this without a response (e.g. on
    connection errors).
    """

    def __init__(self, message: str, *, response=None, status_code: int | None = None):
        super().__init__(message)
        self.response = response
        self.status_code = status_code if status_code is not None else (
            response.status_code if response is not None else None
        )


class RateLimitError(HTTPError):
    """The upstream agency reported a rate-limit (HTTP 429)."""


class AuthError(HTTPError):
    """The upstream agency reported an authentication failure (401 / 403)."""


class ConfigError(CEWaterHubError):
    """The client was misconfigured (e.g. missing required env var)."""
