"""Live integration tests for the PRISM client.

The full ``get_grid`` requires xarray + rasterio; we still verify the
download path with ``get_grid_to_file`` (no xarray needed) so the basic
agency contract is exercised even when xarray isn't installed.
"""

from __future__ import annotations

import importlib.util
import zipfile
from pathlib import Path

import pytest

from cewaterhub_data.prism import PRISMClient

pytestmark = pytest.mark.integration

HAS_XARRAY = importlib.util.find_spec("xarray") is not None


@pytest.fixture(scope="module")
def client() -> PRISMClient:
    c = PRISMClient()
    yield c
    c.close()


def test_get_grid_to_file_daily(client: PRISMClient, tmp_path_factory: pytest.TempPathFactory) -> None:
    out = tmp_path_factory.mktemp("prism") / "ppt_20240115.zip"
    path = client.get_grid_to_file(
        variable="ppt",
        date="2024-01-15",
        path=out,
        region="us",
        resolution="4km",
        temporal="daily",
    )
    assert Path(path).exists()
    assert Path(path).stat().st_size > 0
    # The agency serves a ZIP containing a .tif and sidecar files.
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        assert any(n.lower().endswith(".tif") for n in names), (
            f"expected a .tif in archive; got {names}"
        )


@pytest.mark.skipif(not HAS_XARRAY, reason="xarray not installed; skipping get_grid live test")
def test_get_grid_returns_dataset(client: PRISMClient) -> None:
    ds = client.get_grid(
        variable="ppt",
        date="2024-01-15",
        region="us",
        resolution="4km",
        temporal="daily",
    )
    assert "ppt" in ds.data_vars
    assert ds["ppt"].ndim == 2
    assert ds.attrs.get("prism_date") == "20240115"
