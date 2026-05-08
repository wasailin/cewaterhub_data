# cewaterhub_data.prism

Client for the [PRISM Climate Group](https://prism.oregonstate.edu) data
web service at `services.nacse.org/prism/data/get`.

## Install

```bash
pip install cewaterhub-data[prism]
```

This pulls in `xarray`, `rasterio`, `shapely`, and `numpy`. They are
optional because most users of `cewaterhub-data` only need the tabular
agencies.

## Usage

```python
from cewaterhub_data.prism import PRISMClient
from shapely.geometry import box

with PRISMClient() as client:
    # one daily grid
    ds = client.get_grid(
        variable="ppt",
        date="2024-01-15",
        region="us",
        resolution="4km",
    )
    ds.to_netcdf("ppt_20240115.nc")

    # clip to a bbox
    ds_co = client.get_grid(
        variable="tmean", date="2024-01-15",
        bbox=(-109.06, 36.99, -102.04, 41.00),
    )

    # clip to a polygon
    ds_clip = client.get_grid(
        variable="tmean", date="2024-01-15",
        polygon=box(-109.06, 36.99, -102.04, 41.00),
    )

    # stream a year of data without OOM-ing
    dates = [f"2024{m:02d}{d:02d}" for m in range(1, 13) for d in (1, 15)]
    for grid in client.stream_grids(variable="ppt", dates=dates):
        grid.to_netcdf(f"ppt_{grid.attrs['prism_date']}.nc")
```

## Endpoints covered

| Method | Returns |
| --- | --- |
| `get_grid` | `xarray.Dataset` (one grid) |
| `stream_grids` | Iterator of `xarray.Dataset` |
| `get_grid_to_file` | Path to the raw `.zip` archive on disk |

## Variables

`ppt`, `tmin`, `tmax`, `tmean`, `tdmean`, `vpdmin`, `vpdmax` — see
`VARIABLES` for descriptions.

## Authentication

PRISM is a public service; no token required. Please observe the
[PRISM terms of use](https://prism.oregonstate.edu/documents/PRISM_terms_of_use.pdf).

## Citation

> PRISM Climate Group, Oregon State University,
> https://prism.oregonstate.edu, accessed YYYY-MM-DD.
