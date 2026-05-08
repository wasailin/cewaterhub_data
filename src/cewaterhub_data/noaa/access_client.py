"""NCEI Access Data Service client.

Reference: https://www.ncei.noaa.gov/access/services/data/v1

The Access Data Service is the modern, no-token way to pull bulk NCEI
data. Unlike CDO v2 it returns CSV / JSON directly without pagination
quirks, but it doesn't expose the full station / location search.

Recommended pairing: use :class:`CDOClient` to discover stations, then
use :class:`AccessClient` for bulk data downloads.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

import httpx

from .._common.http import build_client, request
from .._common.logging import get_logger
from .constants import ACCESS_BASE
from .errors import NOAAError

logger = get_logger(__name__)


class AccessClient:
    """Synchronous client for the NCEI Access Data Service."""

    def __init__(
        self,
        *,
        base_url: str = ACCESS_BASE,
        cache_dir: str | None = None,
        client: httpx.Client | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._client = client or build_client(cache_dir=cache_dir)

    def __enter__(self) -> AccessClient:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def get_data(
        self,
        *,
        dataset: str,
        stations: list[str] | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        data_types: list[str] | None = None,
        start: str | datetime,
        end: str | datetime,
        units: str = "metric",
        format: str = "json",
    ) -> list[dict[str, Any]]:
        """Fetch observations from the Access Data Service.

        Args:
            dataset: e.g. ``"daily-summaries"``, ``"global-hourly"``.
            stations: List of station IDs (no ``GHCND:`` prefix needed).
            bbox: ``(west, south, east, north)`` WGS84.
            data_types: e.g. ``["TMAX", "TMIN", "PRCP"]``.
            start / end: ``YYYY-MM-DD`` or datetime.
            units: ``"metric"`` (default) or ``"standard"``.
            format: ``"json"`` (default) or ``"csv"``.

        Returns:
            A list of dicts, one per observation row.
        """
        params: dict[str, Any] = {
            "dataset": dataset,
            "startDate": _to_date(start),
            "endDate": _to_date(end),
            "units": units,
            "format": format,
        }
        if stations:
            params["stations"] = ",".join(stations)
        if bbox:
            west, south, east, north = bbox
            params["bbox"] = f"{north},{west},{south},{east}"
        if data_types:
            params["dataTypes"] = ",".join(data_types)

        try:
            resp = request(self._client, "GET", self.base_url, params=params)
        except Exception as exc:
            raise NOAAError(f"NCEI Access request failed: {exc}") from exc

        content_type = (resp.headers.get("content-type") or "").lower()
        if "json" in content_type or format.lower() == "json":
            try:
                payload = resp.json()
            except ValueError as exc:
                raise NOAAError(
                    "NCEI Access returned non-JSON despite format=json", response=resp
                ) from exc
            if isinstance(payload, list):
                return payload
            if isinstance(payload, dict):
                return [payload]
            return []
        # CSV
        return list(csv.DictReader(io.StringIO(resp.text)))


def _to_date(value: str | datetime) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)
