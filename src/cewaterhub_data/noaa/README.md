# cewaterhub_data.noaa

Clients for two NOAA / NCEI APIs:

| Class | API | Auth | Best for |
| --- | --- | --- | --- |
| `CDOClient` | Climate Data Online v2 | token (`NOAA_API_KEY`) | Discovery (stations, datasets, datatypes) and small / paginated pulls |
| `AccessClient` | NCEI Access Data Service | none | Bulk observation downloads |

## Get a token

NOAA gives free tokens at <https://www.ncdc.noaa.gov/cdo-web/token>.
Request one, then put it in your environment:

```bash
export NOAA_API_KEY="your-token-here"
```

The token is read at client-construction time and **never logged**. If
you have multiple tokens, set them as a JSON array or comma-separated
list — the client rotates on rate-limit errors:

```bash
export NOAA_API_KEY='["token-a", "token-b", "token-c"]'
```

## Usage — CDO v2

```python
from cewaterhub_data.noaa import CDOClient

with CDOClient() as client:
    df = client.get_data(
        dataset_id="GHCND",
        station_id="GHCND:USW00094728",  # NYC Central Park
        datatype_ids=["TMAX", "TMIN", "PRCP"],
        start="2024-06-01",
        end="2024-06-30",
    ).to_dataframe()

    stations = client.search_stations(
        location_id="FIPS:08013",  # Boulder County, CO
        dataset_id="GHCND",
    )
```

## Usage — Access Data Service

```python
from cewaterhub_data.noaa import AccessClient

with AccessClient() as client:
    rows = client.get_data(
        dataset="daily-summaries",
        stations=["USW00094728"],
        data_types=["TMAX", "TMIN", "PRCP"],
        start="2024-06-01",
        end="2024-06-30",
    )
```

## Authentication safety

The NOAA token is:

- read from `NOAA_API_KEY` (configurable via `env_var=`);
- attached to every request via the `token` header;
- never logged — clients use the standard `logging` module and never log headers;
- never included in dataclass `repr`.

## Citation

> NOAA National Centers for Environmental Information (NCEI),
> Climate Data Online, https://www.ncei.noaa.gov/cdo-web,
> accessed YYYY-MM-DD.
