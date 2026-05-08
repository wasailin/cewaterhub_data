"""Tiny zero-dependency ``.env`` loader.

Only the subset of the syntax most users care about is supported:

* ``KEY=value``
* surrounding single or double quotes are stripped
* ``#`` starts a line comment; blank lines are ignored

Existing environment variables are **not** overridden by default — real
process env always wins, so this is safe to call on import. Set
``override=True`` to flip that.
"""

from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(
    path: str | Path | None = None,
    *,
    override: bool = False,
) -> Path | None:
    """Load variables from a ``.env`` file into ``os.environ``.

    Args:
        path: Explicit file path. If omitted, walks up from the current
            working directory looking for the nearest ``.env``.
        override: If true, replace existing env vars; otherwise keep
            whatever is already set.

    Returns:
        The path that was loaded, or ``None`` if no file was found.
    """
    target = _resolve(path)
    if target is None:
        return None
    for raw in target.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            val = val[1:-1]
        if not key:
            continue
        if override or key not in os.environ:
            os.environ[key] = val
    return target


def _resolve(path: str | Path | None) -> Path | None:
    if path is not None:
        p = Path(path)
        return p if p.is_file() else None
    cwd = Path.cwd().resolve()
    for d in (cwd, *cwd.parents):
        candidate = d / ".env"
        if candidate.is_file():
            return candidate
    return None
