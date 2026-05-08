"""Token loading from environment variables.

Tokens are NEVER read from positional arguments by default, NEVER logged,
and NEVER included in dataclass ``repr``. Callers may pass a token
explicitly to a client constructor for testing — when they do, that wins
over the environment.
"""

from __future__ import annotations

import os

from .errors import ConfigError


def load_token(env_var: str, *, explicit: str | None = None, required: bool = True) -> str | None:
    """Resolve an API token, preferring an explicit value over the environment.

    Args:
        env_var: Name of the env var to read when ``explicit`` is None.
        explicit: A token passed directly by the caller (overrides env).
        required: If True, raise :class:`ConfigError` when no token is
            found. If False, return ``None``.

    Returns:
        The token string, or ``None`` when not required and not set.
    """
    if explicit is not None and explicit != "":
        return explicit
    value = os.environ.get(env_var, "").strip()
    if value:
        return value
    if required:
        raise ConfigError(
            f"Missing required token: set {env_var} in the environment "
            f"or pass it explicitly to the client constructor."
        )
    return None


class _RedactedToken:
    """Stand-in for a token used in repr / log output."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "<redacted>"

    def __str__(self) -> str:
        return "<redacted>"


REDACTED = _RedactedToken()
