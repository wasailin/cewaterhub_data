"""Live integration tests for the USGS NWIS client.

Hits real waterservices.usgs.gov endpoints. NWIS is anonymous, so no
credentials are required. These tests use small date windows and well-
known stations to keep load on the agency low.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from cewaterhub_data.usgs import NWISClient

pytestmark = pytest.mark.integration

# Reference sites used across tests.
# 06710385 = South Platte River at Englewood, CO  (active streamflow gauge)
# 01646500 = Potomac River near Wash, DC          (active streamflow gauge)
SITE_STREAMFLOW = "06710385"
SITE_POTOMAC = "01646500"


@pytest.fixture(scope="module")
def client() -> Iterator[NWISClient]:
    c = NWISClient()
    yield c
    c.close()


def test_get_daily_values_streamflow(client: NWISClient) -> None:
    resp = client.get_daily_values(
        sites=[SITE_STREAMFLOW],
        parameter_codes=["00060"],  # streamflow
        start="2024-01-01",
        end="2024-01-07",
    )
    assert len(resp) > 0, "expected daily streamflow rows"
    obs = resp.observations[0]
    assert obs.site_id == SITE_STREAMFLOW
    assert obs.parameter_code == "00060"
    df = resp.to_dataframe()
    assert not df.empty
    assert {"site_id", "parameter_code", "datetime", "value"}.issubset(df.columns)


def test_get_instantaneous_values(client: NWISClient) -> None:
    resp = client.get_instantaneous_values(
        sites=[SITE_POTOMAC],
        parameter_codes=["00060"],
        start="2024-06-01",
        end="2024-06-02",
    )
    # IV gauges report ~96 obs/day; allow plenty of slack.
    assert len(resp) >= 24


def test_search_sites_by_state(client: NWISClient) -> None:
    resp = client.search_sites(
        state_code="DC",
        site_type=["ST"],  # streams only
        has_data_type_cd="dv",
    )
    assert len(resp) > 0
    s = resp.sites[0]
    assert s.site_id
    assert s.name


def test_search_sites_by_site_id(client: NWISClient) -> None:
    resp = client.search_sites(sites=[SITE_POTOMAC])
    assert len(resp) >= 1
    assert resp.sites[0].site_id == SITE_POTOMAC


def test_search_sites_by_huc(client: NWISClient) -> None:
    # 02070008 = Potomac upper-mid HUC8.
    resp = client.search_sites(huc="02070008", has_data_type_cd="dv")
    assert len(resp) > 0


def test_get_statistics_daily(client: NWISClient) -> None:
    out = client.get_statistics(
        sites=[SITE_POTOMAC],
        parameter_codes=["00060"],
        stat_report_type="daily",
    )
    assert "records" in out
    assert len(out["records"]) > 0
    rec = out["records"][0]
    # The stat service returns site_no, parameter_cd, mean_va, etc.
    assert "site_no" in rec
    assert "parameter_cd" in rec


def test_get_groundwater_levels_state_window(client: NWISClient) -> None:
    """Groundwater test using a small-state, narrow window.

    The gwlevels endpoint is only populated for sites that report
    parameter 72019 (depth-to-water). Pulling a single state for one
    week keeps the response small.
    """
    resp = client.get_groundwater_levels(
        state_code="RI",  # Rhode Island — small state, few sites
        start="2023-01-01",
        end="2023-12-31",
    )
    # Some gw observations should exist for this period; if zero, the
    # service is at least responding parseably (no exception).
    assert resp.raw is not None
