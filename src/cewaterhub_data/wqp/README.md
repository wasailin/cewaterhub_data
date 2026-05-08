# cewaterhub_data.wqp

Client for the [Water Quality Portal](https://www.waterqualitydata.us)
(USGS / EPA / USDA-NRCS).

## Endpoints covered

| Method | Endpoint |
| --- | --- |
| `search_results` | `/Result/search` |
| `search_stations` | `/Station/search` |
| `search_activities` | `/Activity/search` |

## Usage

```python
from cewaterhub_data.wqp import WQPClient

with WQPClient() as client:
    results = client.search_results(
        state_code="US:08",
        characteristic_name="Nitrate",
        start_date="2023-01-01",
        end_date="2023-12-31",
    )
    df = results.to_dataframe()
    results.to_parquet("nitrate_co_2023.parquet")
```

## Required parameters

WQP requires at least one location filter. The client enforces this
client-side: pass one of `state_code`, `county_code`, `huc`, `bbox`,
`site_ids`, or (lat/long pair).

State codes use the format `US:<FIPS>` (e.g. `US:08` for Colorado).
Date inputs accept `YYYY-MM-DD`; the client reformats to `MM-DD-YYYY`
internally as the API expects.

## Authentication

WQP is a public service. No token required.

## Citation

> National Water Quality Monitoring Council, Water Quality Portal,
> https://www.waterqualitydata.us. Accessed YYYY-MM-DD.
