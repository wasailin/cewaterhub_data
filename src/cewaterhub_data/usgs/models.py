"""Typed result containers for USGS NWIS responses.

Each container is a frozen dataclass that wraps the parsed JSON; call
``.to_dataframe()`` for analysis or ``.to_parquet(path)`` to persist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .._common.dataframe import to_csv as _to_csv
from .._common.dataframe import to_parquet as _to_parquet

if TYPE_CHECKING:
    import pandas as pd


@dataclass(frozen=True, slots=True)
class Observation:
    """A single (site, parameter, time) measurement."""

    site_id: str
    site_name: str
    parameter_code: str
    parameter_name: str
    unit: str
    datetime: datetime
    value: float | None
    qualifiers: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TimeSeriesResponse:
    """A parsed WaterML/JSON response from the dv or iv endpoint."""

    observations: list[Observation] = field(default_factory=list)
    raw: dict[str, Any] | None = field(default=None, repr=False)

    def __len__(self) -> int:
        return len(self.observations)

    def to_dataframe(self) -> pd.DataFrame:
        """Return observations as a pandas DataFrame, one row per measurement."""
        import pandas as pd

        rows = [
            {
                "site_id": o.site_id,
                "site_name": o.site_name,
                "parameter_code": o.parameter_code,
                "parameter_name": o.parameter_name,
                "unit": o.unit,
                "datetime": o.datetime,
                "value": o.value,
                "qualifiers": ",".join(o.qualifiers) if o.qualifiers else "",
            }
            for o in self.observations
        ]
        df = pd.DataFrame(rows)
        if not df.empty:
            df["datetime"] = pd.to_datetime(df["datetime"], utc=True, errors="coerce")
        return df

    def to_parquet(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_parquet(self, path, **kwargs)

    def to_csv(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_csv(self, path, **kwargs)


@dataclass(frozen=True, slots=True)
class Site:
    """A USGS monitoring site (station)."""

    site_id: str
    name: str
    site_type: str | None
    latitude: float | None
    longitude: float | None
    huc: str | None
    state: str | None
    county: str | None
    agency: str = "USGS"


@dataclass(frozen=True, slots=True)
class SiteResponse:
    """A list of monitoring sites returned by the /site endpoint."""

    sites: list[Site] = field(default_factory=list)
    raw: str | None = field(default=None, repr=False)

    def __len__(self) -> int:
        return len(self.sites)

    def to_dataframe(self) -> pd.DataFrame:
        import pandas as pd

        return pd.DataFrame(
            [
                {
                    "site_id": s.site_id,
                    "name": s.name,
                    "site_type": s.site_type,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "huc": s.huc,
                    "state": s.state,
                    "county": s.county,
                    "agency": s.agency,
                }
                for s in self.sites
            ]
        )

    def to_parquet(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_parquet(self, path, **kwargs)

    def to_csv(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_csv(self, path, **kwargs)
