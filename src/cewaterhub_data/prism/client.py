"""PRISM Climate Group HTTP client.

The PRISM data web service returns ZIP archives containing a GeoTIFF
(``.tif``) plus sidecar metadata. This client fetches the archive,
extracts the GeoTIFF in memory, optionally clips to a polygon or bbox
using ``rasterio``, and returns an ``xarray.Dataset``.

URL pattern:
    https://services.nacse.org/prism/data/get/{region}/{resolution}/{variable}/{date}

Where ``date`` is:
* daily  -> ``YYYYMMDD``
* monthly -> ``YYYYMM``
* annual -> ``YYYY``

Heavy dependencies (``xarray``, ``rasterio``, ``shapely``, ``numpy``) are
imported lazily so just importing the package is cheap.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx

from .._common.http import build_client, request
from .._common.logging import get_logger
from .constants import REGIONS, RESOLUTIONS, VARIABLES
from .errors import PRISMError, PRISMValidationError
from .geometry import load_geometry
from .validate import validate_date_range

if TYPE_CHECKING:
    import xarray as xr

logger = get_logger(__name__)

PRISM_BASE = "https://services.nacse.org/prism/data/get"
MAX_ZIP_BYTES = 200 * 1024 * 1024  # safety limit on downloaded archives
ZIP_MAGIC = b"PK\x03\x04"


def _check_prism_payload(content: bytes) -> None:
    """Raise ``PRISMError`` if PRISM returned a throttle message instead of a ZIP.

    PRISM responds with HTTP 200 + ``application/octet-stream`` even for
    rate-limit messages (text body starting with ``"You have tried to
    download..."``). We detect non-ZIP payloads here so callers don't end
    up with a corrupt file on disk.
    """
    if content.startswith(ZIP_MAGIC):
        return
    snippet = content[:300].decode("utf-8", errors="replace").strip()
    if "more than twice" in snippet.lower() or "blocked" in snippet.lower():
        raise PRISMError(
            "PRISM throttled the download (>2 requests for this file in one day). "
            f"Server response: {snippet}"
        )
    raise PRISMError(
        f"PRISM did not return a ZIP archive. Response starts with: {snippet!r}"
    )


class PRISMClient:
    """Synchronous client for the PRISM data service."""

    def __init__(
        self,
        *,
        base_url: str = PRISM_BASE,
        cache_dir: str | None = None,
        client: httpx.Client | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._client = client or build_client(cache_dir=cache_dir)

    def __enter__(self) -> PRISMClient:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ------------------------------------------------------------------
    # tools
    # ------------------------------------------------------------------

    def get_grid(
        self,
        *,
        variable: str,
        date: str,
        region: str = "us",
        resolution: str = "4km",
        temporal: str = "daily",
        bbox: tuple[float, float, float, float] | None = None,
        polygon: Any | None = None,
        polygon_crs: str | None = None,
    ) -> xr.Dataset:
        """Fetch a single PRISM grid as an ``xarray.Dataset``.

        Args:
            variable: One of ``VARIABLES`` (e.g. ``"ppt"``).
            date: ``YYYYMMDD`` (daily), ``YYYYMM`` (monthly), or ``YYYY``
                (annual). Hyphens are tolerated and stripped.
            region: One of ``REGIONS`` (default ``"us"`` = CONUS).
            resolution: One of ``RESOLUTIONS`` (``"4km"`` or ``"800m"``).
            temporal: ``"daily"`` / ``"monthly"`` / ``"annual"``.
            bbox: Optional ``(min_lon, min_lat, max_lon, max_lat)`` clip.
            polygon: Optional clip geometry. Accepts any of:
                * a shapely ``Polygon`` / ``MultiPolygon`` /
                  ``GeometryCollection``
                * a path (``str`` or ``Path``) to a shapefile, GeoJSON,
                  GeoPackage, KML, etc. — anything GDAL/OGR can read
                * a GeoJSON ``dict`` (Geometry, Feature, or
                  FeatureCollection)
                Multi-feature inputs are unioned. Non-WGS84 CRSs are
                reprojected automatically. Wins over ``bbox`` when both
                are given.
            polygon_crs: CRS of ``polygon`` when it's a shapely geometry
                in something other than WGS84. Ignored for file/GeoJSON
                inputs (the CRS comes from the source).

        Returns:
            An ``xarray.Dataset`` with one data variable named after
            ``variable``, dimensions ``(y, x)``, plus georeferencing
            metadata in attrs.
        """
        self._validate(variable, region, resolution, temporal)
        date_str = _normalize_date(date, temporal)
        url = f"{self.base_url}/{region}/{resolution}/{variable}/{date_str}"

        resp = request(self._client, "GET", url)
        content = resp.content
        if len(content) > MAX_ZIP_BYTES:
            raise PRISMError(
                f"PRISM response too large ({len(content)} bytes > {MAX_ZIP_BYTES})",
                response=resp,
            )
        _check_prism_payload(content)

        try:
            tif_bytes = _extract_tif_bytes(content)
        except (zipfile.BadZipFile, KeyError) as exc:
            raise PRISMError(
                f"Could not extract GeoTIFF from PRISM archive: {exc}", response=resp
            ) from exc

        if polygon is not None:
            geom = load_geometry(polygon, source_crs=polygon_crs)
            tif_bytes = _clip_polygon(tif_bytes, geom)
        elif bbox is not None:
            tif_bytes = _clip_bbox(tif_bytes, bbox)

        ds = _tif_bytes_to_dataset(tif_bytes, variable=variable)
        ds.attrs["prism_url"] = url
        ds.attrs["prism_date"] = date_str
        ds.attrs["prism_region"] = region
        ds.attrs["prism_resolution"] = resolution
        ds.attrs["prism_temporal"] = temporal
        ds.attrs["citation"] = (
            "PRISM Climate Group, Oregon State University, "
            "https://prism.oregonstate.edu, accessed "
            f"{datetime.now(timezone.utc).date().isoformat()}"
        )
        return ds

    def stream_grids(
        self,
        *,
        variable: str,
        dates: Iterable[str],
        region: str = "us",
        resolution: str = "4km",
        temporal: str = "daily",
        bbox: tuple[float, float, float, float] | None = None,
        polygon: Any | None = None,
        polygon_crs: str | None = None,
    ) -> Iterator[xr.Dataset]:
        """Yield grids one at a time — useful for long time series.

        Same arguments as :meth:`get_grid`, but takes an iterable of date
        strings. Memory use is bounded to one grid at a time.
        """
        for date in dates:
            yield self.get_grid(
                variable=variable,
                date=date,
                region=region,
                resolution=resolution,
                temporal=temporal,
                bbox=bbox,
                polygon=polygon,
                polygon_crs=polygon_crs,
            )

    def get_grid_to_file(
        self,
        *,
        variable: str,
        date: str,
        path: str | Path,
        region: str = "us",
        resolution: str = "4km",
        temporal: str = "daily",
    ) -> Path:
        """Download a single PRISM ZIP archive directly to disk.

        Use this when you want the original archive (with sidecar
        metadata files) rather than an ``xarray.Dataset``.
        """
        self._validate(variable, region, resolution, temporal)
        date_str = _normalize_date(date, temporal)
        url = f"{self.base_url}/{region}/{resolution}/{variable}/{date_str}"
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        resp = request(self._client, "GET", url)
        _check_prism_payload(resp.content)
        target.write_bytes(resp.content)
        return target

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------

    @staticmethod
    def _validate(variable: str, region: str, resolution: str, temporal: str) -> None:
        if variable not in VARIABLES:
            raise PRISMValidationError(
                f"Unknown variable {variable!r}; expected one of {sorted(VARIABLES)}"
            )
        if region not in REGIONS:
            raise PRISMValidationError(
                f"Unknown region {region!r}; expected one of {sorted(REGIONS)}"
            )
        if resolution not in RESOLUTIONS:
            raise PRISMValidationError(
                f"Unknown resolution {resolution!r}; expected one of {RESOLUTIONS}"
            )
        if temporal not in ("daily", "monthly", "annual"):
            raise PRISMValidationError(
                f"Unknown temporal {temporal!r}; expected daily/monthly/annual"
            )


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------


def _normalize_date(date: str, temporal: str) -> str:
    """Return a PRISM-style date string with no hyphens, validated."""
    raw = date.replace("-", "").strip()
    expected = {"daily": 8, "monthly": 6, "annual": 4}[temporal]
    if len(raw) != expected or not raw.isdigit():
        # Try parsing through validate_date_range for a friendlier error.
        validate_date_range(date, date, temporal)
    return raw


def _extract_tif_bytes(zip_bytes: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        candidates = [n for n in zf.namelist() if n.lower().endswith(".tif")]
        if not candidates:
            raise KeyError(f"No .tif in archive (members: {zf.namelist()})")
        with zf.open(candidates[0]) as fh:
            return fh.read()


def _tif_bytes_to_dataset(tif_bytes: bytes, *, variable: str) -> xr.Dataset:
    """Convert in-memory GeoTIFF bytes to an ``xarray.Dataset``."""
    import numpy as np
    import xarray as xr
    from rasterio.io import MemoryFile

    with MemoryFile(tif_bytes) as memfile, memfile.open() as src:
        arr = src.read(1, masked=True)
        transform = src.transform
        crs = src.crs.to_string() if src.crs else None
        nodata = src.nodata
        height, width = arr.shape

        xs = np.array([(transform * (col + 0.5, 0))[0] for col in range(width)])
        ys = np.array([(transform * (0, row + 0.5))[1] for row in range(height)])
        data = np.where(arr.mask, np.nan, arr.data) if hasattr(arr, "mask") else np.asarray(arr)

        ds = xr.Dataset(
            data_vars={variable: (("y", "x"), data)},
            coords={"y": ys, "x": xs},
            attrs={"crs": crs, "nodata": nodata},
        )
        ds[variable].attrs["long_name"] = VARIABLES.get(variable, variable)
        return ds


def _clip_bbox(tif_bytes: bytes, bbox: tuple[float, float, float, float]) -> bytes:
    """Clip a GeoTIFF to a WGS84 bounding box, returning new TIFF bytes."""
    from rasterio.io import MemoryFile
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds

    with MemoryFile(tif_bytes) as memfile, memfile.open() as src:
        west, south, east, north = transform_bounds(
            "EPSG:4326", src.crs, *bbox
        ) if src.crs and src.crs.to_string() != "EPSG:4326" else bbox
        window = from_bounds(west, south, east, north, transform=src.transform)
        data = src.read(window=window)
        new_transform = src.window_transform(window)
        profile = src.profile.copy()
        profile.update(
            height=data.shape[1],
            width=data.shape[2],
            transform=new_transform,
        )

    out = io.BytesIO()
    with MemoryFile() as memfile:
        with memfile.open(**profile) as dst:
            dst.write(data)
        out.write(memfile.read())
    return out.getvalue()


def _clip_polygon(tif_bytes: bytes, polygon: Any) -> bytes:
    """Clip a GeoTIFF to a shapely polygon (WGS84), returning new TIFF bytes."""
    from rasterio.io import MemoryFile
    from rasterio.mask import mask
    from rasterio.warp import transform_geom
    from shapely.geometry import mapping

    geom = mapping(polygon)
    with MemoryFile(tif_bytes) as memfile, memfile.open() as src:
        if src.crs and src.crs.to_string() != "EPSG:4326":
            geom = transform_geom("EPSG:4326", src.crs, geom)
        data, new_transform = mask(src, [geom], crop=True)
        profile = src.profile.copy()
        profile.update(
            height=data.shape[1],
            width=data.shape[2],
            transform=new_transform,
        )

    out = io.BytesIO()
    with MemoryFile() as memfile:
        with memfile.open(**profile) as dst:
            dst.write(data)
        out.write(memfile.read())
    return out.getvalue()
