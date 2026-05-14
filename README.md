# cewaterhub-data

Clean, [MCP](https://modelcontextprotocol.io)-tool-styled Python clients for the four data agencies CEWaterHub draws from: **USGS**, **PRISM**, **WQP**, and **NOAA**.

Developed by **[Lynxce](https://lynxce-env.com)** for [CEWaterHub](https://cewaterhub.com). Support: [support@cewaterhub.com](mailto:support@cewaterhub.com).

This is a plain Python library — not an MCP server. Every public function is small, typed, single-purpose, and easy to wrap in an MCP server, an HTTP API, or a notebook.

- USGS — Water Services (NWIS) daily / instantaneous values, monitoring locations, statistics, groundwater levels
- PRISM — Climate Group gridded raster (precipitation, temperature, dew point, VPD) at 4 km / 800 m
- WQP — Water Quality Portal observations, stations, activities
- NOAA — Climate Data Online (CDO v2) and the NCEI Access Data Service

## Install

### Requirements

- **Python 3.10+** (3.10, 3.11, 3.12, 3.13 supported).
- A recent `pip`.
- Your own Python environment — `cewaterhub-data` does **not** bundle a venv. Create one with `python -m venv .venv`, `conda create`, `uv venv`, etc., and activate it before installing.

### From PyPI

```bash
pip install cewaterhub-data            # USGS, WQP, NOAA
pip install cewaterhub-data[prism]     # adds xarray + rasterio + geopandas for PRISM
pip install cewaterhub-data[cache]     # adds hishel for on-disk HTTP cache
pip install cewaterhub-data[all]       # PRISM + cache
```

### From source

```bash
git clone https://github.com/wasailin/cewaterhub_data_access_modules.git
cd cewaterhub_data_access_modules
pip install .                          # regular install
pip install -e ".[prism,cache,dev]"    # editable, with extras + dev tools
```

### Verify

```bash
python -c "import cewaterhub_data; print(cewaterhub_data.__version__)"
```

### Platform notes

`pip install cewaterhub-data[prism]` resolves binary wheels for `rasterio`, `geopandas`, `shapely`, and `numpy` on Windows, macOS, and Linux (x86_64 / arm64) — no system GDAL build required. If you're on a niche platform without wheels, install GDAL via conda first (`conda install -c conda-forge gdal rasterio geopandas`) and then `pip install cewaterhub-data` (no extras).

## Configure

Two of the four agencies use API tokens. The clients read them from environment variables — they are never hard-coded, never written to disk, and never logged.

```bash
cp .env.example .env
# edit .env, set NOAA_API_KEY=...
```

The package auto-loads the nearest `.env` (walking up from the current
working directory) on import — application code doesn't have to call
anything. Existing process env vars are never overridden. To opt out,
set `CEWATERHUB_DISABLE_DOTENV=1`. To load a specific file explicitly:

```python
from cewaterhub_data import load_dotenv
load_dotenv("/path/to/.env")
```

| Agency | Variable | Required? | Get it at |
| --- | --- | --- | --- |
| NOAA | `NOAA_API_KEY` | Yes for `noaa` module | https://www.ncdc.noaa.gov/cdo-web/token |
| USGS | `USGS_API_TOKEN` | Optional | (anonymous works) |
| PRISM | — | None | — |
| WQP | — | None | — |

## Quickstart

```python
from cewaterhub_data.usgs import NWISClient

client = NWISClient()
response = client.get_daily_values(
    sites=["07191222"],
    parameter_codes=["00060"],   # streamflow
    start="2024-01-01",
    end="2024-01-31",
)
df = response.to_dataframe()
```

```python
from cewaterhub_data.noaa import CDOClient

client = CDOClient()  # reads NOAA_API_KEY
df = client.get_data(
    dataset_id="GHCND",
    station_id="GHCND:USW00094728",  # Central Park
    start="2024-06-01",
    end="2024-06-30",
).to_dataframe()
```

```python
from cewaterhub_data.wqp import WQPClient

client = WQPClient()
df = client.search_results(
    state_code="US:08",
    characteristic_name="Nitrate",
    start_date="2023-01-01",
    end_date="2023-12-31",
).to_dataframe()
```

```python
from cewaterhub_data.prism import PRISMClient

client = PRISMClient()
ds = client.get_grid(
    variable="ppt",
    date="2024-01-15",
    region="us",
    resolution="4km",
)  # returns xarray.Dataset

# Clip to a study area — pass a shapefile, GeoJSON, GeoPackage, etc.
ds_co = client.get_grid(
    variable="ppt",
    date="2024-01-15",
    polygon="watersheds/colorado.shp",   # str / Path / GeoJSON dict / shapely geom
)
```

## Design

- **One class per agency.** Each `*Client` holds an `httpx.Client` with retry/backoff, optional on-disk caching, and (for NOAA) token auth.
- **Tabular data → dataclass + `.to_dataframe()`.** Outputs are typed dataclasses by default, with a one-call escape hatch to pandas. Suits notebooks and JSON/MCP wrappers equally.
- **Gridded data → `xarray.Dataset`.** PRISM is gridded climate data; xarray is the standard container in that ecosystem.
- **Streaming where it matters.** Multi-year time-series pulls expose generators (`stream_*`) so you don't OOM.
- **Optional persistence.** All result objects expose `.to_parquet(path)` / `.to_csv(path)`; PRISM grids expose `.to_netcdf(path)`.
- **Caching.** Install `[cache]` and set `CEWATERHUB_CACHE_DIR` to enable an on-disk HTTP cache shared by all clients.
- **Errors.** Each agency has a typed exception hierarchy (`NWISError`, `NOAARateLimitError`, etc.) so calling code can catch precisely.

## Modules

- [`cewaterhub_data.usgs`](src/cewaterhub_data/usgs) — USGS Water Services
- [`cewaterhub_data.prism`](src/cewaterhub_data/prism) — PRISM Climate Group
- [`cewaterhub_data.wqp`](src/cewaterhub_data/wqp) — Water Quality Portal
- [`cewaterhub_data.noaa`](src/cewaterhub_data/noaa) — NOAA / NCEI

## License

[Apache-2.0](LICENSE). Copyright © 2026 [Lynxce](https://lynxce-env.com). See [NOTICE](NOTICE) for attribution requirements.

Data is owned by the respective agencies — please cite them when you publish. See each module's README for citation guidance.

## Support & contact

- Maintainer: [Lynxce](https://lynxce-env.com) — developer of CEWaterHub
- Support: [support@cewaterhub.com](mailto:support@cewaterhub.com)
- Issues: [GitHub Issues](https://github.com/wasailin/cewaterhub_data_access_modules/issues)
