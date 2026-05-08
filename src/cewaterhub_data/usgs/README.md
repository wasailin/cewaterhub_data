# cewaterhub_data.usgs

Client for the USGS Water Services / NWIS REST APIs.

## Endpoints covered

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `get_daily_values` | `/nwis/dv` | Daily aggregates (mean / min / max) |
| `get_instantaneous_values` | `/nwis/iv` | ~15-minute observations |
| `get_groundwater_levels` | `/nwis/gwlevels` | Groundwater levels (param 72019) |
| `search_sites` | `/nwis/site` | Station discovery |
| `get_statistics` | `/nwis/stat` | Period-of-record statistics |

## Usage

```python
from cewaterhub_data.usgs import NWISClient

with NWISClient() as client:
    ts = client.get_daily_values(
        sites=["07191222"],
        parameter_codes=["00060"],
        start="2024-01-01",
        end="2024-01-31",
    )
    df = ts.to_dataframe()
    ts.to_parquet("flow.parquet")
```

## Site selectors

Exactly one selector per call:

- `sites=["07191222", ...]` — explicit site IDs (zero-padded automatically)
- `state_code="CO"` — two-letter state
- `huc="10190005"` — Hydrologic Unit Code (2/4/6/8/10/12 digit)
- `bbox=(west, south, east, north)` — WGS84 lon/lat

## Parameter codes

A subset of common codes is exposed as `PARAMETER_NAMES`. The full
dictionary is documented at
<https://help.waterdata.usgs.gov/codes-and-parameters/parameters>.

## Authentication

NWIS is anonymous. If `USGS_API_TOKEN` is set, the client sends it as the
`X-Api-Key` header — useful only when the agency raises the rate limit
for token holders.

## Citation

> U.S. Geological Survey, USGS Water Data for the Nation, NWIS,
> https://waterdata.usgs.gov/nwis. Accessed YYYY-MM-DD.
