"""Coerce shapefile / GeoJSON / shapely inputs to a single WGS84 geometry.

The PRISM client's ``polygon=`` argument originally accepted only
shapely geometries. CEWaterHub-style workflows typically start from a
``.shp`` (or GeoJSON) on disk, so this helper accepts any of:

* a shapely ``BaseGeometry`` (passes through, reprojected if a CRS is
  supplied via ``source_crs``)
* a GeoJSON ``dict`` — a Geometry, Feature, or FeatureCollection
* a path or path-like to any vector file readable by GDAL/OGR
  (``.shp``, ``.geojson``, ``.json``, ``.gpkg``, ``.kml``, …)

All inputs are unioned into a single geometry and reprojected to
``EPSG:4326`` (WGS84) — that's the CRS PRISM's clipping path expects.

Reading vector files needs ``geopandas`` (already pulled in by
``cewaterhub-data[prism]``). If it's not available we raise a
``PRISMError`` with an install hint instead of failing obscurely.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .errors import PRISMError

_VECTOR_SUFFIXES = {".shp", ".geojson", ".json", ".gpkg", ".kml", ".gml", ".fgb"}


def load_geometry(source: Any, *, source_crs: str | None = None) -> Any:
    """Return a single WGS84 shapely geometry built from ``source``.

    Args:
        source: Shapely geometry, GeoJSON dict, or vector file path.
        source_crs: CRS of the source if it cannot be inferred (e.g. when
            you pass a raw shapely geom in a non-WGS84 projection). For
            file inputs the CRS comes from the file itself; this argument
            is then ignored.

    Returns:
        A shapely ``BaseGeometry`` in EPSG:4326.

    Raises:
        PRISMError: on unsupported input or missing optional deps.
    """
    from shapely.geometry import base as _base
    from shapely.geometry import shape as _shape
    from shapely.ops import unary_union as _union

    # 1. Already a shapely geometry.
    if isinstance(source, _base.BaseGeometry):
        return _reproject(source, source_crs, "EPSG:4326")

    # 2. GeoJSON dict.
    if isinstance(source, dict):
        kind = source.get("type")
        if kind == "FeatureCollection":
            geoms = [_shape(f["geometry"]) for f in source.get("features", []) if f.get("geometry")]
            if not geoms:
                raise PRISMError("FeatureCollection has no geometries")
            return _reproject(_union(geoms), source_crs, "EPSG:4326")
        if kind == "Feature":
            return _reproject(_shape(source["geometry"]), source_crs, "EPSG:4326")
        if kind in {
            "Point", "LineString", "Polygon",
            "MultiPoint", "MultiLineString", "MultiPolygon",
            "GeometryCollection",
        }:
            return _reproject(_shape(source), source_crs, "EPSG:4326")
        raise PRISMError(f"Unrecognised GeoJSON type: {kind!r}")

    # 3. File path.
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise PRISMError(f"Vector file not found: {path}")
        if path.suffix.lower() not in _VECTOR_SUFFIXES:
            raise PRISMError(
                f"Unsupported vector file extension: {path.suffix}. "
                f"Expected one of: {sorted(_VECTOR_SUFFIXES)}"
            )
        return _load_from_file(path)

    raise PRISMError(
        f"Cannot interpret {type(source).__name__} as a geometry. "
        "Pass a shapely geometry, a GeoJSON dict, or a path to a vector file."
    )


def _load_from_file(path: Path) -> Any:
    """Read a vector file with geopandas and return one WGS84 geometry."""
    try:
        import geopandas as gpd
    except ImportError as exc:  # pragma: no cover - exercised only without optional deps
        raise PRISMError(
            "Reading vector files requires geopandas. "
            "Install with: pip install cewaterhub-data[prism]"
        ) from exc

    from shapely.ops import unary_union as _union

    gdf = gpd.read_file(path)
    if gdf.empty:
        raise PRISMError(f"Vector file is empty: {path}")
    if gdf.crs is None:
        raise PRISMError(
            f"Vector file has no CRS metadata: {path}. "
            "Assign one (e.g. EPSG:4326) before passing it in."
        )
    if gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    geoms = [g for g in gdf.geometry.values if g is not None and not g.is_empty]
    if not geoms:
        raise PRISMError(f"Vector file has no usable geometries: {path}")
    return _union(geoms)


def _reproject(geom: Any, src_crs: str | None, dst_crs: str) -> Any:
    """Reproject a shapely geometry between CRSs if needed."""
    if not src_crs or src_crs == dst_crs:
        return geom
    from rasterio.warp import transform_geom
    from shapely.geometry import mapping, shape

    return shape(transform_geom(src_crs, dst_crs, mapping(geom)))
