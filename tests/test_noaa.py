"""Smoke tests for the NOAA module."""

from __future__ import annotations

import httpx
import pytest
import respx

from cewaterhub_data._common.errors import ConfigError
from cewaterhub_data.noaa import CDOClient, NOAARateLimitError


def test_cdo_client_requires_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NOAA_API_KEY", raising=False)
    with pytest.raises(ConfigError):
        CDOClient()


def test_cdo_client_parses_json_array_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOAA_API_KEY", '["t-a", "t-b", "t-c"]')
    client = CDOClient()
    try:
        assert client._tokens == ["t-a", "t-b", "t-c"]
    finally:
        client.close()


def test_cdo_client_parses_csv_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOAA_API_KEY", "t-a, t-b , t-c")
    client = CDOClient()
    try:
        assert client._tokens == ["t-a", "t-b", "t-c"]
    finally:
        client.close()


SAMPLE_DATA_PAGE = {
    "metadata": {"resultset": {"count": 1, "limit": 1000, "offset": 1}},
    "results": [
        {
            "station": "GHCND:USW00094728",
            "datatype": "TMAX",
            "date": "2024-06-01T00:00:00",
            "value": 24.4,
            "attributes": ",,W,",
        }
    ],
}


@respx.mock
def test_get_data_sends_token_header(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOAA_API_KEY", "secret-token")
    route = respx.get("https://www.ncei.noaa.gov/cdo-web/api/v2/data").mock(
        return_value=httpx.Response(200, json=SAMPLE_DATA_PAGE)
    )
    with CDOClient() as client:
        resp = client.get_data(
            dataset_id="GHCND",
            station_id="GHCND:USW00094728",
            start="2024-06-01",
            end="2024-06-01",
        )
    assert route.called
    assert route.calls.last.request.headers.get("token") == "secret-token"
    assert len(resp) == 1
    assert resp.observations[0].value == 24.4


@respx.mock
def test_token_rotation_on_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOAA_API_KEY", '["t-a", "t-b"]')
    route = respx.get("https://www.ncei.noaa.gov/cdo-web/api/v2/data").mock(
        side_effect=[
            httpx.Response(429, text="rate limit"),
            httpx.Response(429, text="rate limit"),
            httpx.Response(429, text="rate limit"),
            httpx.Response(429, text="rate limit"),
            httpx.Response(200, json=SAMPLE_DATA_PAGE),
        ]
    )
    # All 4 attempts of the first token return 429; client rotates and the
    # 5th attempt (first call after rotation) returns 200.
    with CDOClient() as client:
        resp = client.get_data(
            dataset_id="GHCND",
            station_id="GHCND:USW00094728",
            start="2024-06-01",
            end="2024-06-01",
        )
    assert route.call_count >= 5
    # last request used the second token
    assert route.calls.last.request.headers.get("token") == "t-b"
    assert len(resp) == 1


@respx.mock
def test_rate_limit_with_single_token_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOAA_API_KEY", "only-token")
    respx.get("https://www.ncei.noaa.gov/cdo-web/api/v2/data").mock(
        return_value=httpx.Response(429, text="rate limit")
    )
    with CDOClient() as client, pytest.raises(NOAARateLimitError):
        client.get_data(
            dataset_id="GHCND",
            station_id="GHCND:USW00094728",
            start="2024-06-01",
            end="2024-06-01",
        )
