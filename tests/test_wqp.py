"""Smoke tests for the WQP module."""

from __future__ import annotations

import httpx
import pytest
import respx

from cewaterhub_data.wqp import WQPClient

SAMPLE_CSV = (
    "OrganizationIdentifier,MonitoringLocationIdentifier,CharacteristicName,"
    "ResultMeasureValue,ResultMeasure/MeasureUnitCode,ActivityStartDate\n"
    "USGS-CO,USGS-09064600,Nitrate,0.5,mg/l,2023-04-01\n"
    "USGS-CO,USGS-09064600,Nitrate,0.7,mg/l,2023-05-01\n"
)


@respx.mock
def test_search_results_parses_csv() -> None:
    route = respx.get("https://www.waterqualitydata.us/data/Result/search").mock(
        return_value=httpx.Response(200, text=SAMPLE_CSV)
    )
    with WQPClient() as client:
        resp = client.search_results(
            state_code="US:08",
            characteristic_name="Nitrate",
            start_date="2023-01-01",
            end_date="2023-12-31",
        )
    assert route.called
    assert len(resp) == 2
    df = resp.to_dataframe()
    assert df["CharacteristicName"].tolist() == ["Nitrate", "Nitrate"]


def test_search_results_requires_location() -> None:
    with WQPClient() as client, pytest.raises(ValueError):
        client.search_results(characteristic_name="Nitrate")


@respx.mock
def test_dates_are_reformatted_to_mmddyyyy() -> None:
    route = respx.get("https://www.waterqualitydata.us/data/Result/search").mock(
        return_value=httpx.Response(200, text="")
    )
    with WQPClient() as client:
        client.search_results(
            state_code="US:08", start_date="2023-04-01", end_date="2023-12-31"
        )
    sent_url = str(route.calls.last.request.url)
    assert "startDateLo=04-01-2023" in sent_url
    assert "startDateHi=12-31-2023" in sent_url
