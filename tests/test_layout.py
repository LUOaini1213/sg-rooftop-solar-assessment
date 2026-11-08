import math

import pytest

from sgsolar.layout import (
    capacity_kwp,
    design_layout,
    module_area_m2,
    profile_angle,
    sun_position,
    unshaded_gcr,
)


def test_noon_sun_at_december_solstice_in_singapore():
    el, az = sun_position(1.35, -23.44, 0.0)
    assert el == pytest.approx(90 - (1.35 + 23.44), abs=1e-6)
    assert az == pytest.approx(180.0, abs=1e-6)  # due south


def test_equinox_noon_at_equator_is_overhead():
    el, _ = sun_position(0.0, 0.0, 0.0)
    assert el == pytest.approx(90.0, abs=1e-6)


def test_morning_east_afternoon_west_and_symmetric():
    el_am, az_am = sun_position(1.35, -23.44, -45)
    el_pm, az_pm = sun_position(1.35, -23.44, 45)
    assert az_am < 180 < az_pm
    assert el_am == pytest.approx(el_pm)
    assert az_am + az_pm == pytest.approx(360.0)


def test_equinox_six_hours_from_noon_on_equator_is_horizon():
    el, az = sun_position(0.0, 0.0, -90.0)
    assert el == pytest.approx(0.0, abs=1e-6)
    assert az == pytest.approx(90.0, abs=1e-6)


def test_profile_angle_cases():
    assert profile_angle(40.0, 180.0, 180.0) == pytest.approx(40.0)  # sun straight ahead
    assert profile_angle(40.0, 0.0, 180.0) == 90.0  # sun behind the rows
    # 60 deg off-axis: tan(profile) = tan(el) / cos(60)
    expected = math.degrees(math.atan(math.tan(math.radians(30)) / 0.5))
    assert profile_angle(30.0, 120.0, 180.0) == pytest.approx(expected)


def test_unshaded_gcr_hand_worked():
    assert unshaded_gcr(0.0, 40.0) == pytest.approx(1.0)
    assert unshaded_gcr(30.0, 45.0) == pytest.approx(1 / (math.cos(math.radians(30)) + 0.5))


def test_unshaded_gcr_falls_with_tilt_and_with_lower_sun():
    gcrs = [unshaded_gcr(t, 50.0) for t in (5, 10, 20, 30, 40)]
    assert all(a > b for a, b in zip(gcrs, gcrs[1:]))
    assert unshaded_gcr(20, 60) > unshaded_gcr(20, 40)


def test_design_layout_respects_cap_and_pitch(cfg):
    for name, lay in cfg["layouts"].items():
        layout = design_layout(name, lay["tilt_deg"], lay["azimuth_deg"], 1.36, cfg)
        assert 0 < layout.gcr <= cfg["row_spacing"]["max_gcr"]
        assert layout.pitch_m == pytest.approx(cfg["module"]["slant_length_m"] / layout.gcr)
        assert layout.gcr == pytest.approx(
            min(unshaded_gcr(lay["tilt_deg"], layout.design_profile_angle_deg), cfg["row_spacing"]["max_gcr"])
        )


def test_design_profile_angle_matches_hand_calculation(cfg):
    # Dec solstice, 08:00 solar time at 1.36 N, rows facing south
    lat, dec, ha = map(math.radians, (1.36, -23.44, -60.0))
    el = math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(ha))
    az = math.acos((math.sin(dec) - math.sin(el) * math.sin(lat)) / (math.cos(el) * math.cos(lat)))
    phi = math.degrees(math.atan(math.tan(el) / math.cos(az - math.pi)))
    layout = design_layout("t", 20, 180, 1.36, cfg)
    assert layout.design_profile_angle_deg == pytest.approx(phi, rel=1e-9)


def test_capacity_hand_worked_and_linear():
    assert capacity_kwp(1000.0, 0.5, 0.2) == pytest.approx(100.0)
    assert capacity_kwp(2000.0, 0.5, 0.2) == pytest.approx(2 * capacity_kwp(1000.0, 0.5, 0.2))
    assert capacity_kwp(0.0, 0.85, 0.215) == 0.0
    assert module_area_m2(1000.0, 0.85) == pytest.approx(850.0)


@pytest.mark.parametrize("args", [(-1.0, 0.5, 0.2), (10.0, 1.2, 0.2), (10.0, 0.5, 0.0), (10.0, 0.5, 1.0)])
def test_capacity_rejects_invalid_inputs(args):
    with pytest.raises(ValueError):
        capacity_kwp(*args)
