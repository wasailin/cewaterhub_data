"""Live integration tests for the Water Quality Portal client."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from cewaterhub_data.wqp import WQPClient

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def client() -> Iterator[WQPClient]:
    c = WQPClient()
    yield c
    c.close()


def test_search_results_by_state(client: WQPClient) -> None:
    """Pull a small slice: nitrate in CO, one quarter."""
    resp = client.search_results(
        state_code="US:08",  # Colorado
        characteristic_name="Nitrate",
        start_date="2023-04-01",
        end_date="2023-06-30",
    )
    assert len(resp) > 0, "expected at least one nitrate result for CO Q2 2023"
    df = resp.to_dataframe()
    assert not df.empty
    cols_lower = {c.lower() for c in df.columns}
    assert any("characteristicname" in c for c in cols_lower)


def test_search_stations_by_state(client: WQPClient) -> None:
    resp = client.search_stations(
        state_code="US:08",
        site_type="Stream",
    )
    assert len(resp) > 0
    df = resp.to_dataframe()
    assert "MonitoringLocationIdentifier" in df.columns or any(
        "monitoringlocationidentifier" in c.lower() for c in df.columns
    )


def test_search_activities_by_state(client: WQPClient) -> None:
    resp = client.search_activities(
        state_code="US:08",
        start_date="2023-04-01",
        end_date="2023-04-15",
    )
    # Activities for a 2-week window in CO should always be non-empty.
    assert len(resp) > 0


def test_search_results_by_huc(client: WQPClient) -> None:
    resp = client.search_results(
        huc="14010001",  # upper Colorado HUC8
        characteristic_type="Nutrient",
        start_date="2023-01-01",
        end_date="2023-12-31",
    )
    # Even without records, request should round-trip without error.
    assert resp.raw is not None


def test_search_results_requires_location(client: WQPClient) -> None:
    with pytest.raises(ValueError):
        client.search_results(characteristic_name="Nitrate")
