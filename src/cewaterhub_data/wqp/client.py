"""Water Quality Portal (WQP) client.

The WQP exposes RESTful CSV / JSON endpoints at
``https://www.waterqualitydata.us/data/<resource>/search``. Resources:

* ``Result``    - water-quality observations
* ``Station``   - monitoring locations
* ``Activity``  - sampling activities
* ``Project``   - sampling projects

This client wraps the three most common resources behind named methods
and returns dataclasses with ``.to_dataframe()`` for analysis.

WQP requires at least one location filter (state, county, HUC, bbox, or
lat/long/within) to keep responses bounded. The client enforces this
client-side for clearer error messages.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

import httpx

from .._common.http import build_client, request
from .._common.logging import get_logger
from .errors import WQPError
from .models import ActivityResponse, ResultResponse, StationResponse

logger = get_logger(__name__)

WQP_BASE = "https://www.waterqualitydata.us/data"

_LOCATION_KEYS = ("statecode", "countycode", "huc", "bBox", "siteid", "lat")


class WQPClient:
    """Synchronous client for the Water Quality Portal."""

    def __init__(
        self,
        *,
        base_url: str = WQP_BASE,
        cache_dir: str | None = None,
        client: httpx.Client | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._client = client or build_client(cache_dir=cache_dir)

    def __enter__(self) -> WQPClient:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ------------------------------------------------------------------
    # tools
    # ------------------------------------------------------------------

    def search_results(
        self,
        *,
        state_code: str | None = None,
        county_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        site_ids: list[str] | None = None,
        characteristic_name: str | list[str] | None = None,
        characteristic_type: str | None = None,
        sample_media: str | None = None,
        analytical_method: str | None = None,
        start_date: str | datetime | None = None,
        end_date: str | datetime | None = None,
        providers: list[str] | None = None,
        organization: str | None = None,
        data_profile: str = "resultPhysChem",
    ) -> ResultResponse:
        """Search the ``/Result/search`` endpoint for water-quality observations.

        At least one location filter must be provided.

        Args:
            state_code: e.g. ``"US:08"``.
            county_code: e.g. ``"US:08:013"``.
            huc: Hydrologic Unit Code.
            bbox: ``(west, south, east, north)`` WGS84.
            site_ids: Specific monitoring location IDs.
            characteristic_name: One or more characteristics
                (``"Nitrate"`` or ``["Nitrate", "Phosphorus"]``).
            characteristic_type: Group filter (``"Nutrient"``, etc.).
            sample_media: e.g. ``"Water"``, ``"Sediment"``.
            analytical_method: Method identifier filter.
            start_date / end_date: ``YYYY-MM-DD`` or datetime.
            providers: Subset of ``["NWIS", "STORET", "STEWARDS"]``.
            organization: Organization identifier filter.
            data_profile: WQP data profile name (default
                ``"resultPhysChem"``); see WQP docs for alternatives.

        Returns:
            :class:`ResultResponse`.
        """
        params = self._build_params(
            statecode=state_code,
            countycode=county_code,
            huc=huc,
            bBox=_format_bbox(bbox),
            siteid=_join(site_ids),
            characteristicName=_join(characteristic_name),
            characteristicType=characteristic_type,
            sampleMedia=sample_media,
            analyticalMethod=analytical_method,
            startDateLo=_to_date(start_date),
            startDateHi=_to_date(end_date),
            providers=_join(providers),
            organization=organization,
            dataProfile=data_profile,
            mimeType="csv",
        )
        text = self._fetch_csv("/Result/search", params)
        return ResultResponse(records=_parse_csv(text), raw=text)

    def search_stations(
        self,
        *,
        state_code: str | None = None,
        county_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        site_ids: list[str] | None = None,
        site_type: str | None = None,
        organization: str | None = None,
        providers: list[str] | None = None,
    ) -> StationResponse:
        """Search the ``/Station/search`` endpoint for monitoring locations."""
        params = self._build_params(
            statecode=state_code,
            countycode=county_code,
            huc=huc,
            bBox=_format_bbox(bbox),
            siteid=_join(site_ids),
            siteType=site_type,
            organization=organization,
            providers=_join(providers),
            mimeType="csv",
        )
        text = self._fetch_csv("/Station/search", params)
        return StationResponse(records=_parse_csv(text), raw=text)

    def search_activities(
        self,
        *,
        state_code: str | None = None,
        county_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        site_ids: list[str] | None = None,
        start_date: str | datetime | None = None,
        end_date: str | datetime | None = None,
        organization: str | None = None,
    ) -> ActivityResponse:
        """Search the ``/Activity/search`` endpoint for sampling activities."""
        params = self._build_params(
            statecode=state_code,
            countycode=county_code,
            huc=huc,
            bBox=_format_bbox(bbox),
            siteid=_join(site_ids),
            startDateLo=_to_date(start_date),
            startDateHi=_to_date(end_date),
            organization=organization,
            mimeType="csv",
        )
        text = self._fetch_csv("/Activity/search", params)
        return ActivityResponse(records=_parse_csv(text), raw=text)

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------

    def _fetch_csv(self, path: str, params: dict[str, Any]) -> str:
        url = f"{self.base_url}{path}"
        try:
            resp = request(
                self._client,
                "GET",
                url,
                params=params,
                on_error_message=f"WQP {path} request failed",
            )
        except WQPError:
            raise
        return resp.text

    def _build_params(self, **kwargs: Any) -> dict[str, Any]:
        params = {k: v for k, v in kwargs.items() if v not in (None, "", [])}
        if not any(k in params for k in _LOCATION_KEYS):
            raise ValueError(
                "WQP requires a location filter — pass one of: "
                "state_code, county_code, huc, bbox, site_ids, lat/long."
            )
        return params


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------


def _join(value: str | list[str] | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return ";".join(value) if value else None
    return value


def _format_bbox(bbox: tuple[float, float, float, float] | None) -> str | None:
    if bbox is None:
        return None
    if len(bbox) != 4:
        raise ValueError("bbox must be (west, south, east, north)")
    return ",".join(f"{x:.6f}" for x in bbox)


def _to_date(value: str | datetime | None) -> str | None:
    if value is None:
        return None
    d = value.date() if isinstance(value, datetime) else datetime.fromisoformat(value).date()
    return d.strftime("%m-%d-%Y")  # WQP expects MM-DD-YYYY


def _parse_csv(text: str) -> list[dict[str, Any]]:
    if not text.strip():
        return []
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]
