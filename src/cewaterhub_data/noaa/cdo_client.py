"""NOAA Climate Data Online (CDO) v2 REST client.

Reference: https://www.ncdc.noaa.gov/cdo-web/webservices/v2

Authentication
--------------
CDO v2 requires a free token sent in the ``token`` HTTP header. Get one
at https://www.ncdc.noaa.gov/cdo-web/token.

The :class:`CDOClient` reads the token from the ``NOAA_API_KEY`` env var
by default. Multiple comma- or JSON-array-separated tokens may be set;
the client rotates on rate-limit errors so heavy users can split their
budget across keys without code changes.

Endpoints exposed:

* :meth:`get_data`        - ``/data``
* :meth:`search_stations` - ``/stations``
* :meth:`get_station`     - ``/stations/{id}``
* :meth:`search_locations`- ``/locations``
* :meth:`list_datasets`   - ``/datasets``
* :meth:`list_datatypes`  - ``/datatypes``
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import httpx

from .._common.errors import ConfigError
from .._common.http import build_client, request
from .._common.logging import get_logger
from .constants import CDO_BASE
from .errors import NOAAError, NOAARateLimitError
from .models import CDOObservation, DataResponse, Station, StationResponse

logger = get_logger(__name__)

CDO_PAGE_LIMIT = 1000  # API maximum
DEFAULT_ENV_VAR = "NOAA_API_KEY"


class CDOClient:
    """Synchronous client for the NOAA CDO v2 API."""

    def __init__(
        self,
        *,
        token: str | None = None,
        tokens: list[str] | None = None,
        env_var: str = DEFAULT_ENV_VAR,
        base_url: str = CDO_BASE,
        cache_dir: str | None = None,
        client: httpx.Client | None = None,
    ):
        """Construct a client.

        Args:
            token: A single API token. Wins over ``tokens`` and the env.
            tokens: Multiple tokens for round-robin rotation on 429.
            env_var: Name of the env var holding the token(s). The value
                may be a single string or a JSON array of strings.
            base_url: CDO v2 base URL (override only for testing).
            cache_dir: On-disk HTTP cache directory.
            client: Pre-built ``httpx.Client``. Useful for testing.
        """
        self._tokens = self._resolve_tokens(token=token, tokens=tokens, env_var=env_var)
        self._token_index = 0
        self.base_url = base_url.rstrip("/")
        self._client = client or build_client(
            headers=self._auth_headers(),
            cache_dir=cache_dir,
        )

    def __enter__(self) -> CDOClient:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ------------------------------------------------------------------
    # tools
    # ------------------------------------------------------------------

    def get_data(
        self,
        *,
        dataset_id: str,
        station_id: str | list[str] | None = None,
        location_id: str | None = None,
        datatype_ids: list[str] | None = None,
        start: str | datetime,
        end: str | datetime,
        units: str = "metric",
        max_pages: int | None = None,
    ) -> DataResponse:
        """Fetch observations from ``/data``, paginating automatically.

        Args:
            dataset_id: e.g. ``"GHCND"`` (daily station data).
            station_id: Specific station(s); CDO uses prefixed IDs like
                ``"GHCND:USW00094728"``.
            location_id: e.g. ``"FIPS:08013"`` for Boulder County, CO.
            datatype_ids: Filter to specific data types (``["TMAX", "PRCP"]``).
            start / end: Inclusive date range. ``YYYY-MM-DD`` or datetime.
            units: ``"metric"`` (default) or ``"standard"``.
            max_pages: Cap pagination; default unlimited.

        Returns:
            :class:`DataResponse` containing all observations across pages.
        """
        params: dict[str, Any] = {
            "datasetid": dataset_id,
            "startdate": _to_date(start),
            "enddate": _to_date(end),
            "units": units,
            "limit": CDO_PAGE_LIMIT,
        }
        if station_id:
            params["stationid"] = station_id if isinstance(station_id, str) else ",".join(station_id)
        if location_id:
            params["locationid"] = location_id
        if datatype_ids:
            params["datatypeid"] = ",".join(datatype_ids)

        observations: list[CDOObservation] = []
        metadata: dict[str, Any] = {}
        for page in self._paginate("/data", params, max_pages=max_pages):
            for r in page.get("results", []):
                observations.append(_to_observation(r, units=units))
            if not metadata:
                metadata = page.get("metadata", {}) or {}
        return DataResponse(observations=observations, metadata=metadata)

    def stream_data(
        self,
        *,
        dataset_id: str,
        station_id: str | list[str] | None = None,
        location_id: str | None = None,
        datatype_ids: list[str] | None = None,
        start: str | datetime,
        end: str | datetime,
        units: str = "metric",
    ) -> Iterator[CDOObservation]:
        """Yield observations one at a time across all pages.

        Use this for multi-year pulls when you don't want every record in
        memory simultaneously.
        """
        params: dict[str, Any] = {
            "datasetid": dataset_id,
            "startdate": _to_date(start),
            "enddate": _to_date(end),
            "units": units,
            "limit": CDO_PAGE_LIMIT,
        }
        if station_id:
            params["stationid"] = station_id if isinstance(station_id, str) else ",".join(station_id)
        if location_id:
            params["locationid"] = location_id
        if datatype_ids:
            params["datatypeid"] = ",".join(datatype_ids)
        for page in self._paginate("/data", params):
            for r in page.get("results", []):
                yield _to_observation(r, units=units)

    def search_stations(
        self,
        *,
        location_id: str | None = None,
        dataset_id: str | None = None,
        datatype_ids: list[str] | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        max_pages: int | None = None,
    ) -> StationResponse:
        """Search ``/stations`` with the standard filters."""
        params: dict[str, Any] = {"limit": CDO_PAGE_LIMIT}
        if location_id:
            params["locationid"] = location_id
        if dataset_id:
            params["datasetid"] = dataset_id
        if datatype_ids:
            params["datatypeid"] = ",".join(datatype_ids)
        if bbox is not None:
            # CDO uses extent=lat_min,lon_min,lat_max,lon_max
            west, south, east, north = bbox
            params["extent"] = f"{south},{west},{north},{east}"

        stations: list[Station] = []
        metadata: dict[str, Any] = {}
        for page in self._paginate("/stations", params, max_pages=max_pages):
            for r in page.get("results", []):
                stations.append(_to_station(r))
            if not metadata:
                metadata = page.get("metadata", {}) or {}
        return StationResponse(stations=stations, metadata=metadata)

    def get_station(self, station_id: str) -> Station:
        """Fetch a single station record."""
        url = f"{self.base_url}/stations/{station_id}"
        resp = self._request("GET", url)
        return _to_station(resp.json())

    def search_locations(
        self,
        *,
        location_category: str | None = None,
        dataset_id: str | None = None,
        max_pages: int | None = None,
    ) -> list[dict[str, Any]]:
        """Return ``/locations`` records as raw dicts.

        Locations are heterogeneous (cities, ZIPs, FIPS codes, climate
        regions); the raw shape is returned so callers can pick what they
        need.
        """
        params: dict[str, Any] = {"limit": CDO_PAGE_LIMIT}
        if location_category:
            params["locationcategoryid"] = location_category
        if dataset_id:
            params["datasetid"] = dataset_id
        out: list[dict[str, Any]] = []
        for page in self._paginate("/locations", params, max_pages=max_pages):
            out.extend(page.get("results", []))
        return out

    def list_datasets(self) -> list[dict[str, Any]]:
        """Return all datasets exposed by CDO v2."""
        out: list[dict[str, Any]] = []
        for page in self._paginate("/datasets", {"limit": CDO_PAGE_LIMIT}):
            out.extend(page.get("results", []))
        return out

    def list_datatypes(
        self, *, dataset_id: str | None = None
    ) -> list[dict[str, Any]]:
        """Return data types (e.g. ``TMAX``), optionally filtered to a dataset."""
        params: dict[str, Any] = {"limit": CDO_PAGE_LIMIT}
        if dataset_id:
            params["datasetid"] = dataset_id
        out: list[dict[str, Any]] = []
        for page in self._paginate("/datatypes", params):
            out.extend(page.get("results", []))
        return out

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_tokens(
        *, token: str | None, tokens: list[str] | None, env_var: str
    ) -> list[str]:
        if token:
            return [token]
        if tokens:
            return list(tokens)
        raw = os.environ.get(env_var, "").strip()
        if not raw:
            raise ConfigError(
                f"NOAA token not set: set {env_var} (single token, "
                "comma-separated list, or JSON array) or pass token=... "
                "to CDOClient."
            )
        # JSON array form
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(t).strip() for t in parsed if str(t).strip()]
            except ValueError:
                pass
        # Comma-separated
        if "," in raw:
            return [p.strip() for p in raw.split(",") if p.strip()]
        return [raw]

    def _auth_headers(self) -> dict[str, str]:
        return {"token": self._tokens[self._token_index], "Accept": "application/json"}

    def _rotate_token(self) -> bool:
        if len(self._tokens) <= 1:
            return False
        self._token_index = (self._token_index + 1) % len(self._tokens)
        # Replace header on the existing client.
        self._client.headers["token"] = self._tokens[self._token_index]
        logger.info("Rotated NOAA API token (index %d)", self._token_index)
        return True

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            return request(self._client, method, url, **kwargs)
        except NOAARateLimitError:
            raise
        except Exception as exc:
            # tenacity may re-raise httpx errors; remap to NOAAError
            from .._common.errors import HTTPError, RateLimitError

            if isinstance(exc, RateLimitError):
                if self._rotate_token():
                    return request(self._client, method, url, **kwargs)
                raise NOAARateLimitError(str(exc), response=getattr(exc, "response", None)) from exc
            if isinstance(exc, HTTPError):
                raise NOAAError(str(exc), response=getattr(exc, "response", None)) from exc
            raise

    def _paginate(
        self, path: str, params: dict[str, Any], *, max_pages: int | None = None
    ) -> Iterator[dict[str, Any]]:
        url = f"{self.base_url}{path}"
        offset = 1
        page_n = 0
        while True:
            page_n += 1
            if max_pages is not None and page_n > max_pages:
                return
            page_params = {**params, "offset": offset}
            resp = self._request("GET", url, params=page_params)
            try:
                payload = resp.json()
            except ValueError as exc:
                raise NOAAError(
                    f"NOAA returned non-JSON from {path}", response=resp
                ) from exc
            yield payload
            meta = (payload.get("metadata") or {}).get("resultset") or {}
            count = int(meta.get("count", 0))
            limit = int(meta.get("limit", params.get("limit", CDO_PAGE_LIMIT)))
            offset = int(meta.get("offset", offset)) + limit
            if offset > count:
                return


# ----------------------------------------------------------------------
# parsers
# ----------------------------------------------------------------------


def _to_date(value: str | datetime) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)


def _to_observation(record: dict[str, Any], *, units: str) -> CDOObservation:
    raw_value = record.get("value")
    try:
        value: float | None = float(raw_value) if raw_value is not None else None
    except (TypeError, ValueError):
        value = None
    return CDOObservation(
        station_id=record.get("station", ""),
        datatype=record.get("datatype", ""),
        datetime=_parse_dt(record.get("date", "")),
        value=value,
        attributes=record.get("attributes"),
        units=units,
    )


def _parse_dt(value: str) -> datetime:
    if not value:
        return datetime.fromtimestamp(0)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        from dateutil import parser

        return parser.isoparse(value)


def _to_station(record: dict[str, Any]) -> Station:
    return Station(
        station_id=record.get("id", ""),
        name=record.get("name", ""),
        latitude=_maybe_float(record.get("latitude")),
        longitude=_maybe_float(record.get("longitude")),
        elevation=_maybe_float(record.get("elevation")),
        elevation_unit=record.get("elevationUnit"),
        mindate=record.get("mindate"),
        maxdate=record.get("maxdate"),
        datacoverage=_maybe_float(record.get("datacoverage")),
    )


def _maybe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
