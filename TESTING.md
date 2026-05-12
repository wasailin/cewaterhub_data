# Testing

## Test environments

The repository ships two suites:

- **`tests/`** — fast offline smoke tests using `respx` to mock HTTP. Always run.
- **`tests/integration/`** — live integration tests that hit real public APIs (USGS, NOAA CDO + NCEI Access, WQP, PRISM). Network required; rate limited by the agencies.

Live tests are gated behind `pytest -m integration`. They are not collected by default.

```bash
# Offline smoke (fast, deterministic, no network)
pytest

# Live integration (network, slower, may be flaky on agency outages)
pytest -m integration
```

## Dependencies

Verified on Python **3.12.3**; any Python ≥ 3.10 environment that you create yourself (`python -m venv`, conda, uv, etc.) works. The repository does not ship a venv — activate your own before running the suite.

### Required (always)

| Package | Version verified |
| --- | --- |
| python | 3.12.3 (declared `>=3.10`) |
| httpx | 0.28.1 |
| tenacity | 9.1.2 |
| python-dateutil | 2.9.0.post0 |
| pandas | 2.2.3 |

### Test-only

| Package | Version verified |
| --- | --- |
| pytest | 9.0.3 |
| respx | 0.23.1 |

`pytest-mock` is listed in `pyproject.toml [dev]` but is not currently used by any test.

### Optional — PRISM (gridded raster)

| Package | Version verified |
| --- | --- |
| xarray | **MISSING** — install for PRISM live grid tests |
| rasterio | 1.4.3 |
| shapely | 2.1.1 |
| numpy | 1.26.4 |

Install with `pip install cewaterhub-data[prism]`. Without `xarray`, only PRISM date-validation tests run.

### Optional — caching

| Package | Status |
| --- | --- |
| hishel | MISSING |

Only required if you set `CEWATERHUB_CACHE_DIR`.

## Credentials for live tests

`.env` is loaded automatically by `tests/conftest.py` (via a small no-dep loader; `python-dotenv` is **not** required).

| Var | Required for | Get one |
| --- | --- | --- |
| `NOAA_API_KEY` | `tests/integration/test_noaa_live.py` | https://www.ncdc.noaa.gov/cdo-web/token |
| `USGS_API_TOKEN` | optional | — |

Tests that require `NOAA_API_KEY` are skipped automatically if it is unset.
