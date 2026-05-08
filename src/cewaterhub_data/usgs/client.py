"""USGS Water Services (NWIS) client.

Each public method on :class:`NWISClient` is one logical "tool":

* :meth:`get_daily_values` -> dv endpoint, daily aggregates
* :meth:`get_instantaneous_values` -> iv endpoint, ~15-minute observations
* :meth:`search_sites` -> site endpoint, station discovery
* :meth:`get_groundwater_levels` -> gwlevels endpoint
* :meth:`get_statistics` -> stat endpoint, period-of-record statistics

All methods return typed dataclasses (``TimeSeriesResponse`` /
``SiteResponse``); call ``.to_dataframe()`` to lift into pandas.

Auth: NWIS is anonymous for most endpoints. ``USGS_API_TOKEN`` is sent as
the ``X-Api-Key`` header when set, but never required.
"""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any

import httpx

from .._common.auth import load_token
from .._common.http import build_client, request
from .._common.logging import get_logger
from .errors import NWISError
from .models import Observation, Site, SiteResponse, TimeSeriesResponse
from .parameters import PARAMETER_NAMES, normalize_site_id

logger = get_logger(__name__)

NWIS_BASE = "https://waterservices.usgs.gov/nwis"


class NWISClient:
    """Synchronous client for the USGS NWIS REST APIs."""

    def __init__(
        self,
        *,
        token: str | None = None,
        base_url: str = NWIS_BASE,
        cache_dir: str | None = None,
        client: httpx.Client | None = None,
    ):
        """Construct a client.

        Args:
            token: Optional API token; if omitted, ``USGS_API_TOKEN`` from
                the environment is used. Tokens are not required by NWIS.
            base_url: NWIS base URL (override only for testing).
            cache_dir: On-disk HTTP cache directory; falls back to
                ``CEWATERHUB_CACHE_DIR``.
            client: Pre-built ``httpx.Client``; if given, the client takes
                ownership for the lifetime of this object.
        """
        self.base_url = base_url.rstrip("/")
        self._token = load_token("USGS_API_TOKEN", explicit=token, required=False)
        headers: dict[str, str] = {"Accept": "application/json"}
        if self._token:
            headers["X-Api-Key"] = self._token
        self._client = client or build_client(headers=headers, cache_dir=cache_dir)

    def __enter__(self) -> NWISClient:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ------------------------------------------------------------------
    # tools
    # ------------------------------------------------------------------

    def get_daily_values(
        self,
        *,
        sites: list[str] | None = None,
        state_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        parameter_codes: list[str] | None = None,
        start: str | datetime | None = None,
        end: str | datetime | None = None,
    ) -> TimeSeriesResponse:
        """Daily values from NWIS (one observation per site/parameter/day).

        At least one site selector is required: ``sites``, ``state_code``,
        ``huc``, or ``bbox``.

        Args:
            sites: USGS site IDs (zero-padding handled automatically).
            state_code: Two-letter state code (``"CO"``).
            huc: Hydrologic Unit Code (2/4/6/8/10/12-digit).
            bbox: ``(min_lon, min_lat, max_lon, max_lat)`` in WGS84.
            parameter_codes: 5-digit USGS parameter codes (e.g. ``"00060"``
                for streamflow). Defaults to streamflow.
            start: ``YYYY-MM-DD`` string or datetime; required.
            end: ``YYYY-MM-DD`` string or datetime; required.

        Returns:
            :class:`TimeSeriesResponse`.
        """
        return self._fetch_timeseries(
            "dv",
            sites=sites,
            state_code=state_code,
            huc=huc,
            bbox=bbox,
            parameter_codes=parameter_codes,
            start=start,
            end=end,
        )

    def get_instantaneous_values(
        self,
        *,
        sites: list[str] | None = None,
        state_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        parameter_codes: list[str] | None = None,
        start: str | datetime | None = None,
        end: str | datetime | None = None,
    ) -> TimeSeriesResponse:
        """Instantaneous (~15 min) values from NWIS.

        Same selectors as :meth:`get_daily_values`. Time range is limited
        by the agency to ~120 days for many parameters; the client does
        not paginate automatically — pull in chunks if you need more.
        """
        return self._fetch_timeseries(
            "iv",
            sites=sites,
            state_code=state_code,
            huc=huc,
            bbox=bbox,
            parameter_codes=parameter_codes,
            start=start,
            end=end,
        )

    def get_groundwater_levels(
        self,
        *,
        sites: list[str] | None = None,
        state_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        start: str | datetime | None = None,
        end: str | datetime | None = None,
    ) -> TimeSeriesResponse:
        """Groundwater level observations (parameter 72019).

        The /gwlevels endpoint only serves RDB and WaterML — it rejects
        ``format=json``. We fetch RDB and translate to ``Observation``
        rows so callers see the same shape as ``get_daily_values``.
        """
        if start is None or end is None:
            raise ValueError("start and end are required")
        params = self._site_selectors(
            sites=sites, state_code=state_code, huc=huc, bbox=bbox
        )
        params["format"] = "rdb"
        params["startDT"] = _to_iso_date(start)
        params["endDT"] = _to_iso_date(end)
        url = f"{self.base_url}/gwlevels"
        resp = request(self._client, "GET", url, params=params)
        try:
            observations = _parse_gwlevels_rdb(resp.text)
        except Exception as exc:
            raise NWISError(
                f"Could not parse gwlevels RDB response: {exc}", response=resp
            ) from exc
        return TimeSeriesResponse(observations=observations, raw={"rdb": resp.text})

    def search_sites(
        self,
        *,
        sites: list[str] | None = None,
        state_code: str | None = None,
        huc: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        site_type: list[str] | None = None,
        has_data_type_cd: str | None = None,
    ) -> SiteResponse:
        """Discover monitoring sites matching the given filters.

        Args:
            sites: Specific site IDs to look up.
            state_code: Two-letter state code.
            huc: HUC string.
            bbox: ``(min_lon, min_lat, max_lon, max_lat)`` in WGS84.
            site_type: e.g. ``["ST"]`` (stream), ``["LK"]`` (lake), ``["GW"]``.
            has_data_type_cd: Filter to sites reporting a data type
                (``"dv"``, ``"iv"``, ``"qw"``, ``"sv"``).

        Returns:
            :class:`SiteResponse`. The agency returns RDB (tab-delimited)
            for /site; the raw text is preserved on ``.raw``.
        """
        params = self._site_selectors(
            sites=sites, state_code=state_code, huc=huc, bbox=bbox
        )
        params["format"] = "rdb"
        params["siteOutput"] = "expanded"
        if site_type:
            params["siteType"] = ",".join(site_type)
        if has_data_type_cd:
            params["hasDataTypeCd"] = has_data_type_cd

        url = f"{self.base_url}/site"
        resp = request(self._client, "GET", url, params=params)
        try:
            sites_out = _parse_site_rdb(resp.text)
        except Exception as exc:
            raise NWISError(
                f"Could not parse site RDB response: {exc}", response=resp
            ) from exc
        return SiteResponse(sites=sites_out, raw=resp.text)

    def get_statistics(
        self,
        *,
        sites: list[str],
        parameter_codes: list[str] | None = None,
        stat_report_type: str = "daily",
    ) -> dict[str, Any]:
        """Return period-of-record statistics for one or more sites.

        Args:
            sites: USGS site IDs (zero-padding handled automatically).
            parameter_codes: 5-digit codes to filter on.
            stat_report_type: ``"daily"``, ``"monthly"``, or ``"annual"``.

        Returns:
            Parsed RDB content as a list of dicts under
            ``{"records": [...], "raw": "<text>"}``.
        """
        params: dict[str, Any] = {
            "format": "rdb",
            "sites": ",".join(normalize_site_id(s) for s in sites),
            "statReportType": stat_report_type,
        }
        if parameter_codes:
            params["parameterCd"] = ",".join(parameter_codes)
        url = f"{self.base_url}/stat"
        resp = request(self._client, "GET", url, params=params)
        return {"records": _parse_generic_rdb(resp.text), "raw": resp.text}

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------

    def _fetch_timeseries(
        self,
        endpoint: str,
        *,
        sites: list[str] | None,
        state_code: str | None,
        huc: str | None,
        bbox: tuple[float, float, float, float] | None,
        parameter_codes: list[str] | None,
        start: str | datetime | None,
        end: str | datetime | None,
    ) -> TimeSeriesResponse:
        if start is None or end is None:
            raise ValueError("start and end are required")
        params = self._site_selectors(
            sites=sites, state_code=state_code, huc=huc, bbox=bbox
        )
        params["format"] = "json"
        params["startDT"] = _to_iso_date(start)
        params["endDT"] = _to_iso_date(end)
        params["parameterCd"] = ",".join(parameter_codes or ["00060"])

        url = f"{self.base_url}/{endpoint}"
        resp = request(self._client, "GET", url, params=params)
        try:
            payload = resp.json()
        except ValueError as exc:
            raise NWISError(
                f"NWIS returned non-JSON response from {endpoint}", response=resp
            ) from exc
        return _parse_waterml_json(payload)

    @staticmethod
    def _site_selectors(
        *,
        sites: list[str] | None,
        state_code: str | None,
        huc: str | None,
        bbox: tuple[float, float, float, float] | None,
    ) -> dict[str, Any]:
        chosen = [x for x in (sites, state_code, huc, bbox) if x]
        if not chosen:
            raise ValueError(
                "Provide one of: sites, state_code, huc, bbox"
            )
        if len(chosen) > 1:
            raise ValueError(
                "Provide only one of: sites, state_code, huc, bbox"
            )
        params: dict[str, Any] = {}
        if sites:
            params["sites"] = ",".join(normalize_site_id(s) for s in sites)
        elif state_code:
            params["stateCd"] = state_code.lower()
        elif huc:
            params["huc"] = huc
        elif bbox:
            params["bBox"] = ",".join(f"{x:.6f}" for x in bbox)
        return params


# ----------------------------------------------------------------------
# parsers
# ----------------------------------------------------------------------


def _to_iso_date(value: str | datetime) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)


def _parse_waterml_json(payload: dict[str, Any]) -> TimeSeriesResponse:
    """Parse a NWIS WaterML-in-JSON document into observations."""
    obs: list[Observation] = []
    series_list = payload.get("value", {}).get("timeSeries", []) or []
    for series in series_list:
        source_info = series.get("sourceInfo", {}) or {}
        site_name = source_info.get("siteName", "")
        site_codes = source_info.get("siteCode", []) or []
        site_id = site_codes[0]["value"] if site_codes else ""

        variable = series.get("variable", {}) or {}
        var_codes = variable.get("variableCode", []) or []
        param_code = var_codes[0]["value"] if var_codes else ""
        param_name = (
            variable.get("variableName")
            or PARAMETER_NAMES.get(param_code, param_code)
        )
        unit = (variable.get("unit") or {}).get("unitCode") or ""

        for value_block in series.get("values", []) or []:
            for v in value_block.get("value", []) or []:
                raw_value = v.get("value")
                try:
                    value: float | None = float(raw_value) if raw_value not in (None, "", "-999999") else None
                except (TypeError, ValueError):
                    value = None
                ts_str = v.get("dateTime")
                ts = _parse_datetime(ts_str)
                qualifiers = tuple(v.get("qualifiers") or ())
                obs.append(
                    Observation(
                        site_id=site_id,
                        site_name=site_name,
                        parameter_code=param_code,
                        parameter_name=param_name,
                        unit=unit,
                        datetime=ts,
                        value=value,
                        qualifiers=qualifiers,
                    )
                )
    return TimeSeriesResponse(observations=obs, raw=payload)


def _parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.fromtimestamp(0, tz=timezone.utc)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        from dateutil import parser  # lazy

        dt = parser.isoparse(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt


def _parse_generic_rdb(text: str) -> list[dict[str, str]]:
    """Parse a USGS RDB (tab-separated, '#' comment lines) document."""
    records: list[dict[str, str]] = []
    headers: list[str] | None = None
    buf = io.StringIO(text)
    for line in buf:
        line = line.rstrip("\n").rstrip("\r")
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        if headers is None:
            headers = cells
            continue
        # Skip the data-type line that follows headers (e.g. "5s\t15s\t...")
        if all(_looks_like_rdb_typespec(c) for c in cells):
            continue
        records.append(dict(zip(headers, cells, strict=False)))
    return records


def _looks_like_rdb_typespec(cell: str) -> bool:
    if not cell:
        return True
    return cell[0].isdigit() and cell[-1] in ("s", "n", "d")


def _parse_gwlevels_rdb(text: str) -> list[Observation]:
    """Parse a USGS /gwlevels RDB document into Observation rows.

    Relevant columns: ``site_no``, ``lev_dt`` (date), ``lev_tm`` (time),
    ``lev_tz_cd`` (tz code), ``lev_va`` (depth-to-water in feet),
    ``station_nm`` (sometimes present, often absent — site name lookup
    is callers' responsibility if missing).
    """
    obs: list[Observation] = []
    for record in _parse_generic_rdb(text):
        site_id = record.get("site_no", "")
        if not site_id:
            continue
        date_str = record.get("lev_dt", "").strip()
        time_str = (record.get("lev_tm") or "").strip()
        if not date_str:
            continue
        ts_text = f"{date_str}T{time_str}" if time_str else date_str
        ts = _parse_datetime(ts_text)
        raw_value = record.get("lev_va", "")
        try:
            value: float | None = float(raw_value) if raw_value not in ("", None) else None
        except ValueError:
            value = None
        obs.append(
            Observation(
                site_id=site_id,
                site_name=record.get("station_nm", ""),
                parameter_code="72019",
                parameter_name=PARAMETER_NAMES.get("72019", "Depth to Water (ft)"),
                unit="ft",
                datetime=ts,
                value=value,
                qualifiers=(record.get("lev_status_cd"),) if record.get("lev_status_cd") else (),
            )
        )
    return obs


def _parse_site_rdb(text: str) -> list[Site]:
    sites: list[Site] = []
    for record in _parse_generic_rdb(text):
        sites.append(
            Site(
                site_id=record.get("site_no", ""),
                name=record.get("station_nm", ""),
                site_type=record.get("site_tp_cd"),
                latitude=_to_float(record.get("dec_lat_va")),
                longitude=_to_float(record.get("dec_long_va")),
                huc=record.get("huc_cd"),
                state=record.get("state_cd"),
                county=record.get("county_cd"),
            )
        )
    return sites


def _to_float(s: str | None) -> float | None:
    if s is None or s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None
