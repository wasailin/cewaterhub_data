# cewaterhub-data — Full Module Documentation

End-to-end reference for every public class, function, and dataclass in
`cewaterhub-data`. For a high-level pitch see [README.md](README.md); this
file is the deep dive.

- Package: `cewaterhub_data` (installed as `cewaterhub-data`)
- Python: 3.10+
- Layout: one subpackage per agency (`usgs`, `prism`, `wqp`, `noaa`) plus a
  private `_common` shared layer.
- Developed by [Lynxce](https://lynxce-env.com) for [CEWaterHub](https://cewaterhub.com).
  Support: [support@cewaterhub.com](mailto:support@cewaterhub.com).

---

## Table of contents

1. [Architecture overview](#1-architecture-overview)
2. [Installation & configuration](#2-installation--configuration)
3. [The `_common` layer (shared internals)](#3-the-_common-layer)
4. [`cewaterhub_data.usgs` — USGS NWIS](#4-cewaterhub_datausgs--usgs-nwis)
5. [`cewaterhub_data.prism` — PRISM Climate Group](#5-cewaterhub_dataprism--prism-climate-group)
6. [`cewaterhub_data.wqp` — Water Quality Portal](#6-cewaterhub_datawqp--water-quality-portal)
7. [`cewaterhub_data.noaa` — NOAA / NCEI](#7-cewaterhub_datanoaa--noaa--ncei)
8. [Error hierarchy reference](#8-error-hierarchy-reference)
9. [Persistence helpers (`to_dataframe` / `to_parquet` / `to_csv`)](#9-persistence-helpers)
10. [Testing](#10-testing)

---

## 1. Architecture overview

The package is a thin, typed wrapper around four public web services. It is
deliberately *not* an MCP server — every public method is a small,
single-purpose function that can be wrapped by an MCP tool, an HTTP API, or
called directly from a notebook.

### Cross-cutting design rules

| Concern | How it's handled |
| --- | --- |
| HTTP | Single shared `httpx.Client` factory in [`_common/http.py`](src/cewaterhub_data/_common/http.py) — same retry policy, same User-Agent, same optional cache for every agency. |
| Retries | `tenacity` with exponential backoff (1–30s, 4 attempts) on 429/500/502/503/504, connection errors, and timeouts. |
| Auth | Tokens are loaded from environment variables only (never logged, never in `repr`). [`_common/auth.py`](src/cewaterhub_data/_common/auth.py) centralises this. |
| Errors | A typed exception hierarchy rooted at `CEWaterHubError`. Each agency adds its own subclass so callers can catch precisely. |
| Tabular results | Frozen dataclasses with `.to_dataframe()` (lazy pandas), `.to_parquet(path)`, `.to_csv(path)`. |
| Gridded results | `xarray.Dataset` (PRISM only). |
| Streaming | Long pulls expose `stream_*` generators so you don't OOM. |
| `.env` | Auto-loaded from the nearest `.env` on import; opt out with `CEWATERHUB_DISABLE_DOTENV=1`. |
| Caching | Optional, opt-in via `CEWATERHUB_CACHE_DIR` (requires `pip install cewaterhub-data[cache]`). |

### Top-level package — [`src/cewaterhub_data/__init__.py`](src/cewaterhub_data/__init__.py)

- Exports `__version__` and `load_dotenv`.
- On import, calls `load_dotenv()` unless `CEWATERHUB_DISABLE_DOTENV` is
  truthy. Existing process env vars are **never** overridden.
- Submodules are imported lazily so heavy optional deps (`xarray`,
  `rasterio`) are not pulled in unless you touch PRISM.

```python
from cewaterhub_data import load_dotenv, __version__
load_dotenv("/path/to/custom.env")  # explicit override
```

---

## 2. Installation & configuration

### Prerequisites

- Python **3.10+** (3.10 – 3.13 supported and classified in [pyproject.toml](pyproject.toml)).
- A recent `pip`.
- A Python environment you control. `cewaterhub-data` does not ship a venv — bring your own (`python -m venv`, conda, uv, Poetry, etc.) and activate it before installing. The library has no opinions about which environment manager you use; it only declares its own runtime dependencies.

### Install matrix

| Command | What you get |
| --- | --- |
| `pip install cewaterhub-data` | USGS, WQP, NOAA — small dependency footprint (`httpx`, `tenacity`, `python-dateutil`, `pandas`). |
| `pip install cewaterhub-data[prism]` | Adds `xarray`, `rasterio`, `shapely`, `numpy`, `geopandas` for PRISM gridded output and polygon clipping. |
| `pip install cewaterhub-data[cache]` | Adds `hishel` for a shared on-disk HTTP cache. |
| `pip install cewaterhub-data[all]` | PRISM + cache. |
| `pip install cewaterhub-data[dev]` | `pytest`, `respx`, `mypy`, `ruff` for development. |

For development / pre-release installs from a git checkout:

```bash
git clone https://github.com/wasailin/cewaterhub_data_access_modules.git
cd cewaterhub_data_access_modules
pip install -e ".[prism,cache,dev]"
```

Verify the install resolved and the package imports cleanly:

```bash
python -c "import cewaterhub_data; print(cewaterhub_data.__version__)"
```

See [pyproject.toml](pyproject.toml) for exact pins.

### Environment variables

| Variable | Purpose | Required? |
| --- | --- | --- |
| `NOAA_API_KEY` | NOAA CDO v2 token (single token, comma-separated, or JSON array). | Yes for `noaa.CDOClient` |
| `USGS_API_TOKEN` | Optional NWIS API key, sent as `X-Api-Key`. | No (anonymous works) |
| `CEWATERHUB_CACHE_DIR` | Path to an on-disk HTTP cache shared across all clients. | No |
| `CEWATERHUB_DISABLE_DOTENV` | Set to `1` / `true` / `yes` to skip auto-loading `.env`. | No |

Copy `.env.example` to `.env`, fill in the token, and the package will
pick it up automatically when you import it.

---

## 3. The `_common` layer

Internal-only helpers. They are not part of the public API surface, but
understanding them helps when extending the library.

### [`_common/http.py`](src/cewaterhub_data/_common/http.py)

- `DEFAULT_TIMEOUT` — `httpx.Timeout(60.0, connect=10.0)`.
- `DEFAULT_USER_AGENT` — `cewaterhub-data/0.1.0 (+<repo URL>)`.
- `_RETRYABLE_STATUS = {429, 500, 502, 503, 504}`.

#### `build_client(*, base_url=None, headers=None, timeout=None, cache_dir=None) -> httpx.Client`

Constructs the standard `httpx.Client`. If `cache_dir` (or
`CEWATERHUB_CACHE_DIR`) is set and `hishel` is installed, the response is
cached on disk through `hishel.CacheTransport`. If `hishel` is missing
the client logs a warning and falls back to no caching.

#### `request(client, method, url, *, max_attempts=4, on_error_message=None, **kwargs) -> httpx.Response`

Core request helper used by every agency client. Wraps the call with
`tenacity` retries and translates the final HTTP status to typed
exceptions:

| Final status | Raises |
| --- | --- |
| 401 / 403 | `AuthError` |
| 429 (after retries exhausted) | `RateLimitError` |
| Other 4xx / 5xx | `HTTPError` |

### [`_common/auth.py`](src/cewaterhub_data/_common/auth.py)

`load_token(env_var, *, explicit=None, required=True)` — explicit
constructor arg wins; otherwise reads from environment; raises
`ConfigError` when required and missing. There is also a `REDACTED`
sentinel for safe `repr`/log output.

### [`_common/dotenv.py`](src/cewaterhub_data/_common/dotenv.py)

Zero-dependency `.env` parser. Supports `KEY=value`, single/double
quotes, `#` comments, blank lines. Walks up from CWD looking for the
nearest `.env` when no path is supplied. **Never overrides** existing
process env unless `override=True`.

### [`_common/errors.py`](src/cewaterhub_data/_common/errors.py)

Base exception hierarchy — see [§8](#8-error-hierarchy-reference).

### [`_common/dataframe.py`](src/cewaterhub_data/_common/dataframe.py)

Tiny `to_parquet(obj, path)` / `to_csv(obj, path)` that operate on
anything implementing `to_dataframe() -> pd.DataFrame`. Used by every
response dataclass.

### [`_common/logging.py`](src/cewaterhub_data/_common/logging.py)

`get_logger(name)` — wraps `logging.getLogger`. The library never
configures handlers or levels (standard library convention).

---

## 4. `cewaterhub_data.usgs` — USGS NWIS

Client for the USGS Water Services REST APIs at
`https://waterservices.usgs.gov/nwis`.

### Public surface

```python
from cewaterhub_data.usgs import (
    NWISClient,
    NWISError,
    TimeSeriesResponse,
    SiteResponse,
    PARAMETER_NAMES,
    normalize_site_id,
)
```

### `NWISClient` — [`usgs/client.py`](src/cewaterhub_data/usgs/client.py)

```python
NWISClient(
    *,
    token: str | None = None,        # USGS_API_TOKEN if omitted (optional)
    base_url: str = "https://waterservices.usgs.gov/nwis",
    cache_dir: str | None = None,    # falls back to CEWATERHUB_CACHE_DIR
    client: httpx.Client | None = None,
)
```

- Context-manager safe: `with NWISClient() as client: ...`
- Token, when set, is sent as the `X-Api-Key` header. NWIS works
  anonymously; the token only matters for higher rate caps.

#### Site-selector contract

Every method that touches a station endpoint takes **exactly one** of:

| Selector | Meaning |
| --- | --- |
| `sites=["07191222"]` | Specific USGS site IDs (zero-padding handled by `normalize_site_id`). |
| `state_code="CO"` | Two-letter state. |
| `huc="10190005"` | Hydrologic Unit Code (2/4/6/8/10/12 digit). |
| `bbox=(west, south, east, north)` | WGS84 lon/lat. |

Pass zero or more than one and the client raises `ValueError`.

#### `get_daily_values(*, sites=..., state_code=..., huc=..., bbox=..., parameter_codes=None, start, end) -> TimeSeriesResponse`

Hits `/nwis/dv` for daily aggregates (one observation per
site/parameter/day). `parameter_codes` defaults to `["00060"]`
(streamflow). `start` / `end` accept `YYYY-MM-DD` strings or `datetime`.

#### `get_instantaneous_values(...) -> TimeSeriesResponse`

Hits `/nwis/iv` for ~15-minute observations. Same selectors as
`get_daily_values`. The agency limits time ranges to ~120 days for many
parameters; this client does **not** auto-paginate — chunk yourself.

#### `get_groundwater_levels(*, sites=..., state_code=..., huc=..., bbox=..., start, end) -> TimeSeriesResponse`

Hits `/nwis/gwlevels` (parameter 72019). The endpoint only serves RDB
and WaterML — JSON is rejected by USGS — so the client fetches RDB and
synthesises `Observation` rows with the same shape as the dv/iv methods.
Output unit is feet (`"ft"`).

#### `search_sites(*, sites=..., state_code=..., huc=..., bbox=..., site_type=None, has_data_type_cd=None) -> SiteResponse`

Hits `/nwis/site` for station discovery. Returns RDB which is parsed
into `Site` records.

- `site_type=["ST"]` (stream), `["LK"]` (lake), `["GW"]` (groundwater), …
- `has_data_type_cd="dv"` filters to sites that report daily values.

#### `get_statistics(*, sites, parameter_codes=None, stat_report_type="daily") -> dict`

Hits `/nwis/stat`. Returns `{"records": [...], "raw": "<rdb text>"}`.
`stat_report_type` is one of `"daily"`, `"monthly"`, `"annual"`.

### `Observation` (frozen dataclass)

```python
Observation(
    site_id: str,
    site_name: str,
    parameter_code: str,
    parameter_name: str,
    unit: str,
    datetime: datetime,
    value: float | None,
    qualifiers: tuple[str, ...] = (),
)
```

### `TimeSeriesResponse` (frozen dataclass)

```python
TimeSeriesResponse(
    observations: list[Observation],
    raw: dict | None,           # original parsed JSON (or {"rdb": text} for gwlevels)
)
```

- `len(response)` → number of observations.
- `.to_dataframe()` → one row per observation; `datetime` coerced to
  UTC-aware pandas timestamps.
- `.to_parquet(path)` / `.to_csv(path)` — through the shared helpers.

### `Site` and `SiteResponse`

```python
Site(
    site_id: str, name: str, site_type: str | None,
    latitude: float | None, longitude: float | None,
    huc: str | None, state: str | None, county: str | None,
    agency: str = "USGS",
)
SiteResponse(sites: list[Site], raw: str | None)  # raw RDB text preserved
```

### Helpers

- `normalize_site_id(site_id)` — pads numeric IDs to ≥8 digits. Lets
  callers pass `7194800` and get back `"07194800"`.
- `PARAMETER_NAMES` — display dict for ~35 common 5-digit codes
  (`"00060"`: `"Streamflow (cfs)"`, `"00400"`: `"pH"`, etc.). Any 5-digit
  USGS code is valid; this dict is only for friendly labels.

### How it works internally

1. Site selector + format=json are baked into a query string.
2. `_common.http.request` sends the call with retry/backoff.
3. The WaterML-in-JSON payload is parsed into `Observation` rows.
4. `gwlevels` and `site` use RDB; the parser strips `#` comment lines and
   the data-type spec line (`"5s\t15s\t..."`) before zipping into dicts.

### Errors

- `NWISError` — wraps non-2xx responses or unparseable bodies. Inherits
  `HTTPError` so generic catches still work.

### Citation

> U.S. Geological Survey, USGS Water Data for the Nation, NWIS,
> https://waterdata.usgs.gov/nwis. Accessed YYYY-MM-DD.

---

## 5. `cewaterhub_data.prism` — PRISM Climate Group

Gridded climate data from the [PRISM Climate
Group](https://prism.oregonstate.edu) at `services.nacse.org/prism/data/get`.

> Requires the optional install: `pip install cewaterhub-data[prism]`.
> Heavy deps (`xarray`, `rasterio`, `shapely`, `numpy`, `geopandas`) are
> imported lazily so just importing `cewaterhub_data` stays cheap.

### Public surface

```python
from cewaterhub_data.prism import (
    PRISMClient,
    PRISMError,
    REGIONS,
    RESOLUTIONS,
    VARIABLES,
    load_geometry,
    validate_date_range,
)
```

### Constants — [`prism/constants.py`](src/cewaterhub_data/prism/constants.py)

| Constant | Values |
| --- | --- |
| `REGIONS` | `{"us": CONUS, "ak": Alaska, "hi": Hawaii, "pr": Puerto Rico}` |
| `RESOLUTIONS` | `("4km", "800m")` |
| `VARIABLES` | `ppt`, `tmin`, `tmax`, `tmean`, `tdmean`, `vpdmin`, `vpdmax` |
| `TEMPORAL_RESOLUTIONS` | `("daily", "monthly", "annual")` |
| `CONUS_BBOX` | `(-125.0208, 20.9625, -66.4792, 49.3833)` |

### `PRISMClient` — [`prism/client.py`](src/cewaterhub_data/prism/client.py)

```python
PRISMClient(*, base_url="https://services.nacse.org/prism/data/get",
            cache_dir=None, client=None)
```

#### `get_grid(*, variable, date, region="us", resolution="4km", temporal="daily", bbox=None, polygon=None, polygon_crs=None) -> xarray.Dataset`

Downloads the PRISM ZIP, extracts the `.tif` in memory, optionally
clips, and returns an `xarray.Dataset`.

| Argument | Notes |
| --- | --- |
| `variable` | One of `VARIABLES`. |
| `date` | `YYYYMMDD` (daily), `YYYYMM` (monthly), `YYYY` (annual). Hyphens are tolerated and stripped. |
| `region` | `"us"` (default) / `"ak"` / `"hi"` / `"pr"`. |
| `resolution` | `"4km"` (default) or `"800m"`. |
| `temporal` | `"daily"` / `"monthly"` / `"annual"`. |
| `bbox` | `(min_lon, min_lat, max_lon, max_lat)` in WGS84. |
| `polygon` | Shapely geom, GeoJSON dict, or path to any GDAL-readable vector file. Wins over `bbox` when both supplied. Multi-feature inputs are unioned. |
| `polygon_crs` | CRS hint for raw shapely geoms in non-WGS84 projections. Ignored for file/GeoJSON inputs. |

Returned dataset:

- One data variable named after `variable` with dims `(y, x)`.
- Coords `y`, `x` are pixel-centre lat/lon.
- `attrs` include: `crs`, `nodata`, `prism_url`, `prism_date`,
  `prism_region`, `prism_resolution`, `prism_temporal`, `citation`.

#### `stream_grids(*, variable, dates: Iterable[str], ...) -> Iterator[xarray.Dataset]`

Same arguments as `get_grid`, but accepts an iterable of date strings
and yields one grid at a time. Use this for long time series so memory
stays bounded.

#### `get_grid_to_file(*, variable, date, path, region="us", resolution="4km", temporal="daily") -> Path`

Saves the original PRISM ZIP to disk verbatim. Use this when you need
the sidecar metadata files PRISM ships alongside the GeoTIFF.

### `load_geometry(source, *, source_crs=None)` — [`prism/geometry.py`](src/cewaterhub_data/prism/geometry.py)

Coerces any of the following into a single WGS84 shapely geometry:

- A shapely `BaseGeometry` (passes through; reprojected if `source_crs`
  is given and ≠ WGS84).
- A GeoJSON dict — `Geometry`, `Feature`, or `FeatureCollection`.
  Multi-feature inputs are unioned.
- A path / `Path` to any vector file readable by GDAL/OGR (`.shp`,
  `.geojson`, `.json`, `.gpkg`, `.kml`, `.gml`, `.fgb`).

Reading vector files needs `geopandas` (already pulled in by the
`[prism]` extra). If it isn't available the function raises `PRISMError`
with an install hint.

### `validate_date_range(start, end, temporal="daily") -> tuple[datetime, datetime]`

Date-format gate used internally by the client and exposed for callers.

| `temporal` | Expected format |
| --- | --- |
| `daily` | `YYYY-MM-DD` |
| `monthly` | `YYYY-MM` |
| `annual` | `YYYY` |

Raises `PRISMValidationError` on bad format, unknown `temporal`, or end
before start.

### How it works internally

1. Validate variable / region / resolution / temporal.
2. Normalise the date to PRISM's hyphen-less form.
3. Build URL: `{base}/{region}/{resolution}/{variable}/{date}`.
4. Fetch with retry. Reject responses larger than 200 MB.
5. **Throttle detection** — PRISM returns HTTP 200 with an
   `application/octet-stream` body even when it's a rate-limit message.
   `_check_prism_payload` checks for the ZIP magic bytes (`PK\x03\x04`)
   and raises `PRISMError` with the actual message if it isn't a ZIP.
6. Open the ZIP in memory, pull out the first `.tif`.
7. If `polygon` was given, reproject it to the raster CRS and call
   `rasterio.mask.mask(crop=True)`. If `bbox` was given, use
   `rasterio.windows.from_bounds`.
8. Convert the (clipped) raster to an `xarray.Dataset` with
   pixel-centre coordinates and CRS in attrs.

### Errors

- `PRISMError` — HTTP failure, throttle message, bad archive, missing
  geopandas, unsupported geometry, etc.
- `PRISMValidationError` — bad caller input (region, date format, …);
  also subclasses `ValueError`.

### Citation

> PRISM Climate Group, Oregon State University,
> https://prism.oregonstate.edu, accessed YYYY-MM-DD.

---

## 6. `cewaterhub_data.wqp` — Water Quality Portal

Client for the [Water Quality Portal](https://www.waterqualitydata.us)
(USGS / EPA / USDA-NRCS) at `https://www.waterqualitydata.us/data`.

### Public surface

```python
from cewaterhub_data.wqp import (
    WQPClient, WQPError,
    ResultResponse, StationResponse, ActivityResponse,
)
```

### `WQPClient` — [`wqp/client.py`](src/cewaterhub_data/wqp/client.py)

```python
WQPClient(*, base_url="https://www.waterqualitydata.us/data",
          cache_dir=None, client=None)
```

WQP requires **at least one** location filter (`state_code`,
`county_code`, `huc`, `bbox`, `site_ids`, or a `lat/long`). The client
enforces this upfront with a clearer error than the agency would.

#### `search_results(*, state_code=None, county_code=None, huc=None, bbox=None, site_ids=None, characteristic_name=None, characteristic_type=None, sample_media=None, analytical_method=None, start_date=None, end_date=None, providers=None, organization=None, data_profile="resultPhysChem") -> ResultResponse`

Hits `/Result/search`. The big one — actual water-quality
observations.

| Argument | Notes |
| --- | --- |
| `state_code` | Format `US:<FIPS>` (`"US:08"` = Colorado). |
| `county_code` | Format `US:<state-FIPS>:<county-FIPS>`. |
| `huc` | Hydrologic Unit Code. |
| `bbox` | `(west, south, east, north)` WGS84 — formatted as `,`-joined. |
| `site_ids` | List of monitoring location IDs; joined with `;`. |
| `characteristic_name` | Single string or list (`"Nitrate"` / `["Nitrate", "Phosphorus"]`). |
| `characteristic_type` | Group filter — `"Nutrient"`, `"Metal"`, etc. |
| `sample_media` | `"Water"`, `"Sediment"`, … |
| `analytical_method` | Method-id filter. |
| `start_date` / `end_date` | `YYYY-MM-DD` or datetime. WQP expects `MM-DD-YYYY` — the client reformats internally. |
| `providers` | Subset of `["NWIS", "STORET", "STEWARDS"]`. |
| `organization` | Org-id filter. |
| `data_profile` | WQP profile name; default `"resultPhysChem"`. |

#### `search_stations(*, state_code=None, county_code=None, huc=None, bbox=None, site_ids=None, site_type=None, organization=None, providers=None) -> StationResponse`

Hits `/Station/search` for monitoring locations.

#### `search_activities(*, state_code=None, county_code=None, huc=None, bbox=None, site_ids=None, start_date=None, end_date=None, organization=None) -> ActivityResponse`

Hits `/Activity/search` for sampling activities.

### Response containers — [`wqp/models.py`](src/cewaterhub_data/wqp/models.py)

All three (`ResultResponse`, `StationResponse`, `ActivityResponse`)
share the same shape:

```python
records: list[dict[str, Any]]
raw: str | None      # original CSV text (excluded from repr)
```

Why dicts instead of typed columns? WQP's CSV schema varies by
`data_profile` and changes when the agency adds columns. Keeping records
as dicts keeps the library usable across schema drift; pandas does the
typed projection in `.to_dataframe()`.

- `len(response)` → row count.
- `.to_dataframe()` → `pd.DataFrame(records)` (no extra coercion).
- `.to_parquet(path)` / `.to_csv(path)`.

### How it works internally

1. Build a query-param dict from the kwargs, dropping `None`/`""`/`[]`.
2. Reject the call early if no location key is present.
3. Always request `mimeType=csv` (the API also supports xml/json but CSV
   is the smallest payload and the easiest to stream into pandas).
4. Send the request with the shared retry helper.
5. Parse the CSV with `csv.DictReader`.

### Errors

- `WQPError` — non-2xx response, with the original `httpx.Response`
  attached.

### Citation

> National Water Quality Monitoring Council, Water Quality Portal,
> https://www.waterqualitydata.us. Accessed YYYY-MM-DD.

---

## 7. `cewaterhub_data.noaa` — NOAA / NCEI

Two clients live in this module:

| Class | API | Auth | Best for |
| --- | --- | --- | --- |
| `CDOClient` | Climate Data Online v2 (`/cdo-web/api/v2`) | `NOAA_API_KEY` token | Discovery (stations, datasets, datatypes) and small / paginated pulls |
| `AccessClient` | NCEI Access Data Service (`/access/services/data/v1`) | none | Bulk observation downloads |

A common pattern is to use `CDOClient.search_stations` to find what you
need, then switch to `AccessClient.get_data` for the heavy download.

### Public surface

```python
from cewaterhub_data.noaa import (
    CDOClient, AccessClient,
    NOAAError, NOAARateLimitError,
    DataResponse, StationResponse,
)
```

### Token configuration

`NOAA_API_KEY` may be:

- A single token: `NOAA_API_KEY=abcd1234`.
- A comma-separated list: `NOAA_API_KEY=abcd,efgh,ijkl`.
- A JSON array: `NOAA_API_KEY=["abcd","efgh"]`.

When more than one token is supplied, the client rotates to the next
token on `RateLimitError` and retries automatically. Tokens are passed
in the `token` HTTP header and never logged.

### `CDOClient` — [`noaa/cdo_client.py`](src/cewaterhub_data/noaa/cdo_client.py)

```python
CDOClient(
    *,
    token: str | None = None,        # wins over `tokens` and the env
    tokens: list[str] | None = None, # explicit multi-token list
    env_var: str = "NOAA_API_KEY",   # override env var name
    base_url: str = "https://www.ncei.noaa.gov/cdo-web/api/v2",
    cache_dir: str | None = None,
    client: httpx.Client | None = None,
)
```

Page size is fixed at the API maximum (`CDO_PAGE_LIMIT = 1000`).

#### `get_data(*, dataset_id, station_id=None, location_id=None, datatype_ids=None, start, end, units="metric", max_pages=None) -> DataResponse`

`/data` with automatic pagination.

- `dataset_id` — e.g. `"GHCND"` (daily station data), `"GSOM"` (monthly), …
- `station_id` — single string or list. CDO IDs are prefixed
  (`"GHCND:USW00094728"`).
- `location_id` — `"FIPS:08013"` (Boulder County, CO) etc.
- `datatype_ids` — e.g. `["TMAX", "TMIN", "PRCP"]`.
- `units` — `"metric"` (default) or `"standard"`.
- `max_pages` — cap; default unlimited.

#### `stream_data(*, dataset_id, ..., units="metric") -> Iterator[CDOObservation]`

Yields one observation at a time across all pages. Use for multi-year
pulls when you don't want every record in memory at once.

#### `search_stations(*, location_id=None, dataset_id=None, datatype_ids=None, bbox=None, max_pages=None) -> StationResponse`

`/stations`. Note: CDO uses the `extent=lat_min,lon_min,lat_max,lon_max`
order; the client internally translates from the standard
`(west, south, east, north)` WGS84 bbox.

#### `get_station(station_id) -> Station`

Single-record `/stations/{id}`.

#### `search_locations(*, location_category=None, dataset_id=None, max_pages=None) -> list[dict]`

`/locations`. Returns raw dicts — locations are heterogeneous (cities,
ZIPs, FIPS codes, climate regions) and projecting them into a single
dataclass loses information.

#### `list_datasets() -> list[dict]`

`/datasets`. Useful for runtime discovery.

#### `list_datatypes(*, dataset_id=None) -> list[dict]`

`/datatypes`, optionally scoped to a dataset.

### `CDOObservation`, `DataResponse`, `Station`, `StationResponse` — [`noaa/models.py`](src/cewaterhub_data/noaa/models.py)

```python
CDOObservation(
    station_id: str, datatype: str, datetime: datetime,
    value: float | None, attributes: str | None,
    units: str | None = None,
)

DataResponse(
    observations: list[CDOObservation],
    metadata: dict,                 # CDO's resultset metadata
)
# DataResponse: __len__, to_dataframe (utc-aware), to_parquet, to_csv

Station(
    station_id: str, name: str,
    latitude: float | None, longitude: float | None,
    elevation: float | None, elevation_unit: str | None,
    mindate: str | None, maxdate: str | None,
    datacoverage: float | None,
)

StationResponse(stations: list[Station], metadata: dict)
# StationResponse: __len__, to_dataframe, to_parquet, to_csv
```

### `AccessClient` — [`noaa/access_client.py`](src/cewaterhub_data/noaa/access_client.py)

```python
AccessClient(*, base_url="https://www.ncei.noaa.gov/access/services/data/v1",
             cache_dir=None, client=None)
```

#### `get_data(*, dataset, stations=None, bbox=None, data_types=None, start, end, units="metric", format="json") -> list[dict]`

Bulk endpoint — returns a flat list of dicts (one per row).

- `dataset` — e.g. `"daily-summaries"`, `"global-hourly"`.
  See `ACCESS_DATASETS` in [`noaa/constants.py`](src/cewaterhub_data/noaa/constants.py).
- `stations` — list of station IDs **without** the `GHCND:` prefix.
- `bbox` — `(west, south, east, north)` WGS84. The client transposes to
  the agency's `north,west,south,east` order.
- `data_types` — e.g. `["TMAX", "TMIN", "PRCP"]`.
- `format` — `"json"` (default) or `"csv"`. CSV is auto-parsed via
  `csv.DictReader`.

### Constants — [`noaa/constants.py`](src/cewaterhub_data/noaa/constants.py)

- `CDO_DATASETS` — `GHCND`, `GSOM`, `GSOY`, `NORMAL_DLY`, `NORMAL_MLY`,
  `PRECIP_15`, `PRECIP_HLY`.
- `ACCESS_DATASETS` — `daily-summaries`, `global-marine`,
  `global-hourly`, `normals-daily`, …
- `DATA_TYPES` — common labels for `TMAX`/`TMIN`/`TAVG`/`PRCP`/`SNOW`/etc.
- `CDO_BASE`, `ACCESS_BASE` — endpoint roots.

### How CDO pagination works

`_paginate` reads `metadata.resultset.{count, limit, offset}` from each
page, advances `offset += limit`, and stops when `offset > count`. CDO
uses **1-based** offsets — the client starts at `offset=1`.

### How token rotation works

When a request raises `RateLimitError` and more than one token is
configured, `_rotate_token` increments the index, swaps the `token`
header on the existing `httpx.Client`, logs the rotation, and retries
the call once. If only one token is configured, the rate-limit error is
re-raised as `NOAARateLimitError`.

### Errors

- `NOAAError` — generic NOAA / NCEI failure.
- `NOAARateLimitError` — 429 from CDO, after token rotation has been
  exhausted.

### Citation

> NOAA National Centers for Environmental Information (NCEI), Climate
> Data Online, https://www.ncei.noaa.gov/cdo-web, accessed YYYY-MM-DD.

---

## 8. Error hierarchy reference

```
CEWaterHubError
├── ConfigError                     # missing token / misconfiguration
└── HTTPError                       # any non-2xx
    ├── RateLimitError              # 429
    │   └── NOAARateLimitError      # NOAA-specific 429
    ├── AuthError                   # 401 / 403
    ├── NWISError                   # USGS NWIS failures
    ├── PRISMError                  # PRISM failures (incl. throttle)
    ├── WQPError                    # WQP failures
    └── NOAAError                   # NOAA / NCEI failures

PRISMValidationError(CEWaterHubError, ValueError)   # PRISM-specific input errors
```

Catch the broadest level you care about — e.g. `except HTTPError` to
treat all HTTP issues uniformly, or `except NOAARateLimitError` to back
off only when NOAA throttles you.

`HTTPError` exposes:

- `.response` — the `httpx.Response` (when available).
- `.status_code` — convenience accessor.

---

## 9. Persistence helpers

Every tabular response object implements the same trio:

```python
df = response.to_dataframe()       # lazy pandas import
response.to_parquet("path.parquet")  # creates parent dir if missing
response.to_csv("path.csv")
```

The Parquet/CSV helpers go through
[`_common/dataframe.py`](src/cewaterhub_data/_common/dataframe.py), which
calls `to_dataframe()` once and then delegates to pandas. Extra kwargs
are forwarded — e.g. `response.to_parquet("x.parquet", compression="zstd")`.

PRISM grids are `xarray.Dataset` objects; use the standard xarray
methods:

```python
ds.to_netcdf("ppt.nc")
ds.rio.to_raster("ppt.tif")        # if rioxarray is installed
```

---

## 10. Testing

- Unit tests live in [tests/](tests/) and run by default: `pytest`.
- Integration tests (live API hits) are gated by a marker:
  `pytest -m integration` — see [TESTING.md](TESTING.md).
- HTTP is mocked with [respx](https://lundberg.github.io/respx/) for
  unit tests so the suite is offline-clean.

Test files map 1:1 to the modules:

| Test file | Covers |
| --- | --- |
| `test_common.py` | retry/backoff, error mapping, cache wiring |
| `test_dotenv.py` | the zero-dependency `.env` loader |
| `test_usgs.py` | NWIS dv/iv/site/gwlevels parsing |
| `test_prism.py` | client behaviour, throttle detection |
| `test_prism_geometry.py` | shapely / GeoJSON / file inputs |
| `test_wqp.py` | result/station/activity searches |
| `test_noaa.py` | CDO pagination + token rotation, Access client |
| `tests/integration/` | live-API smoke tests (opt-in) |

---

## See also

- Top-level [README.md](README.md) — quickstart and design overview.
- Per-agency READMEs:
  [usgs](src/cewaterhub_data/usgs/README.md) ·
  [prism](src/cewaterhub_data/prism/README.md) ·
  [wqp](src/cewaterhub_data/wqp/README.md) ·
  [noaa](src/cewaterhub_data/noaa/README.md)
- [TESTING.md](TESTING.md) — how to run unit vs. integration tests.
