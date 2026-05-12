"""Tests for the PRISM geometry coercion helper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

geopandas = pytest.importorskip("geopandas")
shapely_geom = pytest.importorskip("shapely.geometry")

from cewaterhub_data.prism import PRISMError, load_geometry  # noqa: E402  -- after importorskip

COLORADO_BOX_WGS84 = [
    [-109.05, 37.0],
    [-102.05, 37.0],
    [-102.05, 41.0],
    [-109.05, 41.0],
    [-109.05, 37.0],
]


def test_load_geometry_passthrough_for_shapely() -> None:
    poly = shapely_geom.Polygon(COLORADO_BOX_WGS84)
    out = load_geometry(poly)
    assert out.equals(poly)


def test_load_geometry_geojson_geometry() -> None:
    spec = {"type": "Polygon", "coordinates": [COLORADO_BOX_WGS84]}
    out = load_geometry(spec)
    assert out.geom_type == "Polygon"
    assert out.bounds == (-109.05, 37.0, -102.05, 41.0)


def test_load_geometry_geojson_feature() -> None:
    spec = {
        "type": "Feature",
        "properties": {"name": "CO"},
        "geometry": {"type": "Polygon", "coordinates": [COLORADO_BOX_WGS84]},
    }
    out = load_geometry(spec)
    assert out.geom_type == "Polygon"


def test_load_geometry_geojson_feature_collection_unions() -> None:
    box_a = COLORADO_BOX_WGS84
    box_b = [[-100, 37], [-99, 37], [-99, 38], [-100, 38], [-100, 37]]
    spec = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [box_a]}, "properties": {}},
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [box_b]}, "properties": {}},
        ],
    }
    out = load_geometry(spec)
    # Union must extend across both boxes.
    minx, _miny, maxx, _maxy = out.bounds
    assert minx <= -109.05
    assert maxx >= -99.0


def test_load_geometry_from_geojson_file(tmp_path: Path) -> None:
    geojson = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Colorado bbox"},
                "geometry": {"type": "Polygon", "coordinates": [COLORADO_BOX_WGS84]},
            }
        ],
    }
    path = tmp_path / "co.geojson"
    path.write_text(json.dumps(geojson), encoding="utf-8")

    out = load_geometry(path)
    assert out.geom_type == "Polygon"
    assert pytest.approx(out.bounds[0], abs=1e-6) == -109.05


def test_load_geometry_from_shapefile(tmp_path: Path) -> None:
    """Round-trip through an actual ESRI Shapefile.

    Writes a one-feature Polygon shapefile via geopandas, then verifies
    the loader returns an equivalent WGS84 geometry.
    """
    poly = shapely_geom.Polygon(COLORADO_BOX_WGS84)
    gdf = geopandas.GeoDataFrame({"name": ["CO"]}, geometry=[poly], crs="EPSG:4326")
    shp = tmp_path / "co.shp"
    gdf.to_file(shp)

    out = load_geometry(shp)
    assert out.geom_type == "Polygon"
    assert out.bounds == (-109.05, 37.0, -102.05, 41.0)


def test_load_geometry_reprojects_non_wgs84_shapefile(tmp_path: Path) -> None:
    """A shapefile in EPSG:3857 should be reprojected to WGS84 on load."""
    poly = shapely_geom.Polygon(COLORADO_BOX_WGS84)
    gdf = geopandas.GeoDataFrame({"name": ["CO"]}, geometry=[poly], crs="EPSG:4326")
    gdf_3857 = gdf.to_crs(epsg=3857)
    shp = tmp_path / "co_3857.shp"
    gdf_3857.to_file(shp)

    out = load_geometry(shp)
    # Bounds should now be back in degrees, close to the original.
    minx, miny, maxx, maxy = out.bounds
    assert -110 < minx < -108
    assert 36 < miny < 38
    assert -103 < maxx < -101
    assert 40 < maxy < 42


def test_load_geometry_rejects_unknown_extension(tmp_path: Path) -> None:
    bogus = tmp_path / "foo.txt"
    bogus.write_text("not a shapefile")
    with pytest.raises(PRISMError):
        load_geometry(bogus)


def test_load_geometry_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(PRISMError):
        load_geometry(tmp_path / "nope.shp")


def test_load_geometry_rejects_unknown_input_type() -> None:
    with pytest.raises(PRISMError):
        load_geometry(12345)  # type: ignore[arg-type]
