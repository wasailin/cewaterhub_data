"""Typed result containers for Water Quality Portal responses.

WQP returns CSVs of varying schemas; rather than projecting every column
into a strict dataclass, the response objects hold a list of dicts and
expose ``.to_dataframe()`` for analysis. This keeps the library usable
even when the agency adds new columns.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .._common.dataframe import to_csv as _to_csv
from .._common.dataframe import to_parquet as _to_parquet

if TYPE_CHECKING:
    import pandas as pd


@dataclass(frozen=True, slots=True)
class _BaseResponse:
    records: list[dict[str, Any]] = field(default_factory=list)
    raw: str | None = field(default=None, repr=False)

    def __len__(self) -> int:
        return len(self.records)

    def to_dataframe(self) -> pd.DataFrame:
        import pandas as pd

        return pd.DataFrame(self.records)

    def to_parquet(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_parquet(self, path, **kwargs)

    def to_csv(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_csv(self, path, **kwargs)


@dataclass(frozen=True, slots=True)
class ResultResponse(_BaseResponse):
    """A WQP /Result/search response (water-quality observations)."""


@dataclass(frozen=True, slots=True)
class StationResponse(_BaseResponse):
    """A WQP /Station/search response (monitoring locations)."""


@dataclass(frozen=True, slots=True)
class ActivityResponse(_BaseResponse):
    """A WQP /Activity/search response (sampling activities)."""
