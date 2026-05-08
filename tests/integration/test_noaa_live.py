"""Live integration tests for the NOAA CDO and NCEI Access clients.

CDO requires NOAA_API_KEY; tests are skipped when it's unset.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from cewaterhub_data.noaa import AccessClient, CDOClient

pytestmark = pytest.mark.integration

NOAA_TOKEN_PRESENT = bool(os.environ.get("NOAA_API_KEY", "").strip())

# Central Park, NY (long historical record, very stable)
GHCND_STATION = "GHCND:USW00094728"
ACCESS_STATION = "USW00094728"


def _skip_if_no_token() -> None:
    if not NOAA_TOKEN_PRESENT:
        pytest.skip("NOAA_API_KEY not set; CDO live tests skipped")


# ---------------------------------------------------------------------------
# CDO v2 client
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def cdo() -> Iterator[CDOClient]:
    _skip_if_no_token()
    c = CDOClient()
    yield c
    c.close()


def test_cdo_list_datasets(cdo: CDOClient) -> None:
    datasets = cdo.list_datasets()
    assert datasets, "expected at least one dataset"
    ids = {d.get("id") for d in datasets}
    # GHCND is one of the headline datasets exposed by CDO v2.
    assert "GHCND" in ids


def test_cdo_list_datatypes_for_dataset(cdo: CDOClient) -> None:
    datatypes = cdo.list_datatypes(dataset_id="GHCND")
    assert datatypes
    type_ids = {d.get("id") for d in datatypes}
    # Standard daily summary types should appear.
    assert {"TMAX", "TMIN", "PRCP"} & type_ids


def test_cdo_search_locations(cdo: CDOClient) -> None:
    # Pull the FIPS location category — the most common one, used by the UI.
    locs = cdo.search_locations(location_category="ST", max_pages=1)
    assert locs
    assert any(loc.get("id", "").startswith("FIPS:") for loc in locs)


def test_cdo_search_stations(cdo: CDOClient) -> None:
    resp = cdo.search_stations(
        location_id="FIPS:36061",  # New York County, NY
        dataset_id="GHCND",
        max_pages=1,
    )
    assert len(resp) > 0
    s = resp.stations[0]
    assert s.station_id
    assert s.latitude is not None and s.longitude is not None


def test_cdo_get_station(cdo: CDOClient) -> None:
    s = cdo.get_station(GHCND_STATION)
    assert s.station_id == GHCND_STATION
    assert s.name


def test_cdo_get_data_ghcnd(cdo: CDOClient) -> None:
    resp = cdo.get_data(
        dataset_id="GHCND",
        station_id=GHCND_STATION,
        datatype_ids=["TMAX", "TMIN", "PRCP"],
        start="2024-06-01",
        end="2024-06-07",
    )
    assert len(resp) > 0
    types = {o.datatype for o in resp.observations}
    assert types & {"TMAX", "TMIN", "PRCP"}
    df = resp.to_dataframe()
    assert not df.empty
    assert "datetime" in df.columns


def test_cdo_stream_data(cdo: CDOClient) -> None:
    it = cdo.stream_data(
        dataset_id="GHCND",
        station_id=GHCND_STATION,
        datatype_ids=["TMAX"],
        start="2024-06-01",
        end="2024-06-03",
    )
    rows = list(it)
    assert rows
    assert all(o.datatype == "TMAX" for o in rows)


# ---------------------------------------------------------------------------
# NCEI Access (no token)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def access() -> Iterator[AccessClient]:
    c = AccessClient()
    yield c
    c.close()


def test_access_get_daily_summaries(access: AccessClient) -> None:
    rows = access.get_data(
        dataset="daily-summaries",
        stations=[ACCESS_STATION],
        data_types=["TMAX", "TMIN", "PRCP"],
        start="2024-06-01",
        end="2024-06-07",
        format="json",
    )
    assert rows, "expected at least one daily summary row"
    sample = rows[0]
    # Access API returns flat dicts; the station / date keys should be present.
    keys = {k.lower() for k in sample.keys()}
    assert "station" in keys or "STATION".lower() in keys
    assert any(k.lower() == "date" for k in sample.keys())
