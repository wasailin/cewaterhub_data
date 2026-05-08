"""Smoke tests for the USGS module — uses respx to mock httpx, no live API."""

from __future__ import annotations

import httpx
import pytest
import respx

from cewaterhub_data.usgs import NWISClient, normalize_site_id
from cewaterhub_data.usgs.client import _parse_site_rdb, _parse_waterml_json


def test_normalize_site_id_pads_short_numeric() -> None:
    assert normalize_site_id("7194800") == "07194800"
    assert normalize_site_id(7194800) == "07194800"
    assert normalize_site_id("07194800") == "07194800"
    assert normalize_site_id("ABC123") == "ABC123"


SAMPLE_DV_JSON = {
    "value": {
        "timeSeries": [
            {
                "sourceInfo": {
                    "siteName": "Example Creek",
                    "siteCode": [{"value": "07194800"}],
                },
                "variable": {
                    "variableCode": [{"value": "00060"}],
                    "variableName": "Streamflow, ft^3/s",
                    "unit": {"unitCode": "ft3/s"},
                },
                "values": [
                    {
                        "value": [
                            {
                                "value": "12.3",
                                "dateTime": "2024-01-01T00:00:00.000-05:00",
                                "qualifiers": ["P"],
                            },
                            {
                                "value": "-999999",
                                "dateTime": "2024-01-02T00:00:00.000-05:00",
                                "qualifiers": ["P", "e"],
                            },
                        ]
                    }
                ],
            }
        ]
    }
}


def test_parse_waterml_json_handles_missing_values() -> None:
    response = _parse_waterml_json(SAMPLE_DV_JSON)
    assert len(response) == 2
    assert response.observations[0].value == 12.3
    assert response.observations[1].value is None  # -999999 -> None
    assert response.observations[0].qualifiers == ("P",)


@respx.mock
def test_get_daily_values_calls_correct_endpoint() -> None:
    route = respx.get("https://waterservices.usgs.gov/nwis/dv").mock(
        return_value=httpx.Response(200, json=SAMPLE_DV_JSON)
    )
    with NWISClient() as client:
        ts = client.get_daily_values(
            sites=["7194800"],
            parameter_codes=["00060"],
            start="2024-01-01",
            end="2024-01-02",
        )
    assert route.called
    sent = route.calls.last.request.url
    assert "sites=07194800" in str(sent)  # padded
    assert "parameterCd=00060" in str(sent)
    assert len(ts) == 2


def test_search_sites_requires_one_selector() -> None:
    with NWISClient() as client, pytest.raises(ValueError):
        client.search_sites()


SAMPLE_SITE_RDB = """\
# comment
agency_cd\tsite_no\tstation_nm\tsite_tp_cd\tdec_lat_va\tdec_long_va\thuc_cd\tstate_cd\tcounty_cd
5s\t15s\t50s\t7s\t16s\t16s\t12s\t2s\t3s
USGS\t07194800\tExample Creek\tST\t36.0\t-94.0\t11110103\t05\t007
"""


def test_parse_site_rdb_skips_typespec_line() -> None:
    sites = _parse_site_rdb(SAMPLE_SITE_RDB)
    assert len(sites) == 1
    assert sites[0].site_id == "07194800"
    assert sites[0].latitude == 36.0
    assert sites[0].longitude == -94.0
