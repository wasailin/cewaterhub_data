"""Live integration tests for the PRISM client.

The full ``get_grid`` requires xarray + rasterio; we still verify the
download path with ``get_grid_to_file`` (no xarray needed) so the basic
agency contract is exercised even when xarray isn't installed.
"""

from __future__ import annotations

import importlib.util
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from cewaterhub_data.prism import PRISMClient, PRISMError

pytestmark = pytest.mark.integration

HAS_XARRAY = importlib.util.find_spec("xarray") is not None

# PRISM throttles each (variable, date, region, resolution) tuple to two
# downloads/day per IP. Vary the date by test to dodge re-runs colliding.
PRISM_DATE_DOWNLOAD = "2024-03-15"
PRISM_DATE_GRID = "2024-04-10"


@pytest.fixture(scope="module")
def client() -> Iterator[PRISMClient]:
    c = PRISMClient()
    yield c
    c.close()


def test_get_grid_to_file_daily(
    client: PRISMClient, tmp_path_factory: pytest.TempPathFactory
) -> None:
    out = tmp_path_factory.mktemp("prism") / "ppt.zip"
    try:
        path = client.get_grid_to_file(
            variable="ppt",
            date=PRISM_DATE_DOWNLOAD,
            path=out,
            region="us",
            resolution="4km",
            temporal="daily",
        )
    except PRISMError as exc:
        if "throttled" in str(exc).lower():
            pytest.skip(f"PRISM throttled the download: {exc}")
        raise
    assert Path(path).exists()
    assert Path(path).stat().st_size > 0
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        assert any(n.lower().endswith(".tif") for n in names), (
            f"expected a .tif in archive; got {names}"
        )


@pytest.mark.skipif(not HAS_XARRAY, reason="xarray not installed; skipping get_grid live test")
def test_get_grid_returns_dataset(client: PRISMClient) -> None:
    try:
        ds = client.get_grid(
            variable="ppt",
            date=PRISM_DATE_GRID,
            region="us",
            resolution="4km",
            temporal="daily",
        )
    except PRISMError as exc:
        if "throttled" in str(exc).lower():
            pytest.skip(f"PRISM throttled the download: {exc}")
        raise
    assert "ppt" in ds.data_vars
    assert ds["ppt"].ndim == 2
    assert ds.attrs.get("prism_date") == PRISM_DATE_GRID.replace("-", "")
