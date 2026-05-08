"""Lightweight helpers shared by the per-agency result dataclasses.

We keep this thin on purpose: each agency's dataclass owns its own
``to_dataframe``, but the persistence helpers (``to_parquet``, ``to_csv``)
are identical, so they live here.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    import pandas as pd


class HasToDataFrame(Protocol):
    def to_dataframe(self) -> pd.DataFrame: ...


def to_parquet(obj: HasToDataFrame, path: str | Path, **kwargs: Any) -> Path:
    """Write the object's dataframe view to a Parquet file."""
    df = obj.to_dataframe()
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(target, **kwargs)
    return target


def to_csv(obj: HasToDataFrame, path: str | Path, **kwargs: Any) -> Path:
    """Write the object's dataframe view to a CSV file."""
    df = obj.to_dataframe()
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target, index=False, **kwargs)
    return target
