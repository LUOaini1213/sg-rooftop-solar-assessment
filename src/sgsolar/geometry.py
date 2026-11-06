"""Roof footprints -> usable PV area."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import MultiPolygon, Polygon, shape

from . import DATA_DIR


@dataclass(frozen=True)
class RoofArea:
    footprint_m2: float
    after_setback_m2: float  # parts >= minimum continuous area only
    usable_m2: float


def load_roofs() -> dict:
    """GeoJSON FeatureCollection of the committed OSM roof outlines."""
    return json.loads((DATA_DIR / "osm" / "roofs.geojson").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _transformer(src: str, dst: str) -> Transformer:
    return Transformer.from_crs(src, dst, always_xy=True)


def reproject(geom, src: str, dst: str):
    tr = _transformer(src, dst)
    return shapely.transform(geom, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))


def to_projected(geom_lonlat, crs: str = "EPSG:3414"):
    """Project a lon/lat shapely geometry to a metric CRS (default SVY21)."""
    return reproject(geom_lonlat, "EPSG:4326", crs)


def _parts(geom) -> list[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]


def shrink(poly_m, setback_m: float):
    """Inward offset of a projected polygon by ``setback_m`` (mitred corners)."""
    if setback_m < 0:
        raise ValueError("setback must be >= 0")
    if setback_m == 0:
        return poly_m
    return poly_m.buffer(-setback_m, join_style="mitre", mitre_limit=10.0)


def usable_area(poly_m, setback_m: float, min_part_m2: float, utilisation: float) -> RoofArea:
    """Usable PV area of one roof (projected polygon, metres).

    1. shrink the outline by the edge setback;
    2. drop any remaining piece smaller than the minimum continuous area;
    3. multiply by the utilisation factor (share of roof free of plant,
       skylights, access ways, etc.).
    """
    if not 0.0 <= utilisation <= 1.0:
        raise ValueError("utilisation must be within [0, 1]")
    footprint = float(poly_m.area)
    kept = sum(p.area for p in _parts(shrink(poly_m, setback_m)) if p.area >= min_part_m2)
    return RoofArea(footprint, float(kept), float(kept) * utilisation)


def site_areas(cfg: dict, utilisation_scale: float = 1.0) -> dict[str, RoofArea]:
    geo = cfg["geometry"]
    roofs = {f["properties"]["site_id"]: f for f in load_roofs()["features"]}
    out = {}
    for site in cfg["sites"]:
        poly = to_projected(shape(roofs[site["id"]]["geometry"]), geo["projected_crs"])
        util = min(1.0, geo["utilisation_factor"][site["kind"]] * utilisation_scale)
        out[site["id"]] = usable_area(poly, geo["edge_setback_m"], geo["min_continuous_area_m2"], util)
    return out
