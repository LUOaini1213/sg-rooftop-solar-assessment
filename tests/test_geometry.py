import pytest
from shapely.geometry import Polygon, box

from sgsolar.geometry import load_roofs, reproject, shrink, site_areas, to_projected, usable_area


def test_rectangle_setback_and_utilisation_hand_worked():
    roof = box(0, 0, 100, 50)  # metres
    a = usable_area(roof, setback_m=1.5, min_part_m2=130, utilisation=0.6)
    assert a.footprint_m2 == pytest.approx(5000.0)
    assert a.after_setback_m2 == pytest.approx(97 * 47)
    assert a.usable_m2 == pytest.approx(97 * 47 * 0.6)


def test_l_shape_setback_keeps_mitred_corners():
    # L-shape: 40x10 bar + 10x30 leg; 1 m setback shrinks every edge by 1 m
    l_shape = Polygon([(0, 0), (40, 0), (40, 10), (10, 10), (10, 40), (0, 40)])
    shrunk = shrink(l_shape, 1.0)
    expected = Polygon([(1, 1), (39, 1), (39, 9), (9, 9), (9, 39), (1, 39)]).area
    assert shrunk.area == pytest.approx(expected)


def test_zero_setback_keeps_footprint():
    roof = box(0, 0, 30, 20)
    a = usable_area(roof, 0.0, 0.0, 1.0)
    assert a.after_setback_m2 == pytest.approx(600.0)
    assert a.usable_m2 == pytest.approx(600.0)


def test_setback_larger_than_roof_gives_zero_area():
    a = usable_area(box(0, 0, 10, 10), setback_m=6.0, min_part_m2=0.0, utilisation=1.0)
    assert a.usable_m2 == 0.0


def test_minimum_continuous_area_filter():
    roof = box(0, 0, 12, 12)  # 10 x 10 = 100 m2 after a 1 m setback
    assert usable_area(roof, 1.0, 130.0, 1.0).usable_m2 == 0.0
    assert usable_area(roof, 1.0, 50.0, 1.0).usable_m2 == pytest.approx(100.0)


def test_utilisation_is_linear():
    roof = box(0, 0, 80, 60)
    half = usable_area(roof, 1.5, 130, 0.3).usable_m2
    full = usable_area(roof, 1.5, 130, 0.6).usable_m2
    assert full == pytest.approx(2 * half)


@pytest.mark.parametrize("setback, util", [(-1.0, 0.5), (1.0, 1.5), (1.0, -0.1)])
def test_invalid_inputs_raise(setback, util):
    with pytest.raises(ValueError):
        usable_area(box(0, 0, 50, 50), setback, 0.0, util)


def test_projection_preserves_known_area():
    square_m = box(28000, 36000, 28100, 36100)  # 100 m x 100 m in SVY21
    square_ll = reproject(square_m, "EPSG:3414", "EPSG:4326")
    assert 103.6 < square_ll.centroid.x < 104.1 and 1.2 < square_ll.centroid.y < 1.5
    assert to_projected(square_ll).area == pytest.approx(10_000.0, rel=1e-6)


def test_real_roofs_are_ordered_and_positive(cfg):
    areas = site_areas(cfg)
    assert set(areas) == {s["id"] for s in cfg["sites"]}
    for a in areas.values():
        assert 0 < a.usable_m2 <= a.after_setback_m2 <= a.footprint_m2
        if cfg["geometry"]["edge_setback_m"] > 0:
            assert a.after_setback_m2 < a.footprint_m2  # the setback must actually be applied


def test_real_roof_utilisation_scale_is_linear(cfg):
    base = site_areas(cfg)
    scaled = site_areas(cfg, utilisation_scale=0.5)
    for k in base:
        assert scaled[k].usable_m2 == pytest.approx(0.5 * base[k].usable_m2)


def test_committed_roofs_are_closed_polygons():
    for f in load_roofs()["features"]:
        ring = f["geometry"]["coordinates"][0]
        assert ring[0] == ring[-1] and len(ring) >= 4
