"""Per-module logger factory.

This package follows the standard library convention: it never adds a
handler, never sets a level, never calls ``basicConfig``. Applications
configure logging; libraries just call ``logging.getLogger(__name__)``.
"""

from __future__ import annotations

import logging


def get_logger(name: str) -> logging.Logger:
    """Return a logger for ``name`` (typically ``__name__``)."""
    return logging.getLogger(name)
