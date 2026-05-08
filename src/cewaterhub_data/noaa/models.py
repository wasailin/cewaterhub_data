"""Typed result containers for NOAA responses."""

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
class CDOObservation:
    """One row from CDO v2 ``/data``."""

    station_id: str
    datatype: str
    datetime: datetime
    value: float | None
    attributes: str | None
    units: str | None = None


@dataclass(frozen=True, slots=True)
class DataResponse:
    """A page (or paginated set of pages) of CDO v2 observations."""

    observations: list[CDOObservation] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.observations)

    def to_dataframe(self) -> pd.DataFrame:
        import pandas as pd

        rows = [
            {
                "station_id": o.station_id,
                "datatype": o.datatype,
                "datetime": o.datetime,
                "value": o.value,
                "attributes": o.attributes,
                "units": o.units,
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
class Station:
    station_id: str
    name: str
    latitude: float | None
    longitude: float | None
    elevation: float | None
    elevation_unit: str | None
    mindate: str | None
    maxdate: str | None
    datacoverage: float | None


@dataclass(frozen=True, slots=True)
class StationResponse:
    stations: list[Station] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.stations)

    def to_dataframe(self) -> pd.DataFrame:
        import pandas as pd

        return pd.DataFrame(
            [
                {
                    "station_id": s.station_id,
                    "name": s.name,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "elevation": s.elevation,
                    "elevation_unit": s.elevation_unit,
                    "mindate": s.mindate,
                    "maxdate": s.maxdate,
                    "datacoverage": s.datacoverage,
                }
                for s in self.stations
            ]
        )

    def to_parquet(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_parquet(self, path, **kwargs)

    def to_csv(self, path: str | Path, **kwargs: Any) -> Path:
        return _to_csv(self, path, **kwargs)
