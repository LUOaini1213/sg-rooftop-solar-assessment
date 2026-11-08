"""Physics and accounting invariants of the energy chain on controlled weather."""

import numpy as np
import pandas as pd
import pvlib
import pytest

from conftest import SG_LAT, SG_LON, make_weather
from sgsolar.config import with_overrides
from sgsolar.energy import LOSS_ITEMS, simulate, sun_for
from sgsolar.layout import capacity_kwp, design_layout


def _sim(weather, cfg, tilt=10.0, layout="rows", offset=0.5):
    sun = sun_for(weather, SG_LAT, SG_LON, 15.0, offset)
    lay = design_layout("t", tilt, 180.0, SG_LAT, cfg) if layout == "rows" else None
    return simulate(weather, sun, tilt, 180.0, cfg, lay)


def test_energy_never_exceeds_irradiation_times_area_times_efficiency(weather, cfg):
    usable = 1000.0
    lay = design_layout("t", 10.0, 180.0, SG_LAT, cfg)
    eff = cfg["module"]["efficiency_stc"]
    kwp = capacity_kwp(usable, lay.gcr, eff)
    sim = _sim(weather, cfg)
    energy_kwh = kwp * sim.specific_yield
    module_area = usable * lay.gcr
    bound_kwh = sim.stages_kwh_per_kwp["reference"] * module_area * eff
    assert 0 < energy_kwh < bound_kwh
    # and the module never sees more than about the horizontal irradiation at 10 deg tilt
    assert sim.stages_kwh_per_kwp["reference"] < 1.05 * sim.ghi_kwh_m2


def test_pr_plus_losses_is_exactly_one(weather, cfg):
    for layout in ("rows", None):
        sim = _sim(weather, cfg, layout=layout)
        assert sim.pr + sum(sim.losses.values()) == pytest.approx(1.0, abs=1e-12)
        assert set(sim.losses) == set(LOSS_ITEMS)


def test_all_losses_non_negative_in_hot_climate(weather, cfg):
    sim = _sim(weather, cfg)
    for name, value in sim.losses.items():
        assert value >= 0.0, name
    assert 0.6 < sim.pr < 0.95


def test_stages_are_monotonically_non_increasing(weather, cfg):
    st = list(_sim(weather, cfg).stages_kwh_per_kwp.values())
    assert all(a >= b for a, b in zip(st, st[1:]))


def test_isolated_row_has_no_row_loss_and_rows_lose_something(weather, cfg):
    assert _sim(weather, cfg, layout=None).losses["rows"] == pytest.approx(0.0, abs=1e-12)
    assert _sim(weather, cfg, tilt=20.0).losses["rows"] > 0.0


def test_no_light_no_energy(cfg):
    dark = make_weather(days=2, scale=0.0)
    sim = _sim(dark, cfg)
    assert sim.specific_yield == 0.0
    assert sim.pr == 0.0


def test_energy_scales_with_irradiance_without_temperature_or_clipping(cfg):
    # Hay-Davies is not linear in irradiance (its anisotropy index is DNI/DNI_extra),
    # so linearity is tested with the isotropic sky model
    flat = with_overrides(cfg, {"module.gamma_pdc_per_c": 0.0, "system.sky_model": "isotropic"})
    lo = _sim(make_weather(scale=0.5), flat, layout=None).stages_kwh_per_kwp["module_other"]
    hi = _sim(make_weather(scale=1.0), flat, layout=None).stages_kwh_per_kwp["module_other"]
    assert hi == pytest.approx(2 * lo, rel=1e-9)


def test_soiling_loss_is_exact_fraction_and_monotonic(weather, cfg):
    s1 = _sim(weather, with_overrides(cfg, {"losses.soiling": 0.01}))
    s5 = _sim(weather, with_overrides(cfg, {"losses.soiling": 0.05}))
    assert s5.specific_yield < s1.specific_yield
    st = s5.stages_kwh_per_kwp
    assert st["soiling"] == pytest.approx(0.95 * st["iam"], rel=1e-12)


def test_fixed_dc_losses_are_applied_exactly(weather, cfg):
    st = _sim(weather, cfg).stages_kwh_per_kwp
    loss = cfg["losses"]
    assert st["mismatch"] == pytest.approx(st["temperature"] * (1 - loss["mismatch"]), rel=1e-12)
    assert st["dc_wiring"] == pytest.approx(st["mismatch"] * (1 - loss["dc_wiring"]), rel=1e-12)
    other = (1 - loss["connections"]) * (1 - loss["lid"]) * (1 - loss["nameplate"])
    assert st["module_other"] == pytest.approx(st["dc_wiring"] * other, rel=1e-12)


def test_hotter_air_gives_less_energy(cfg):
    cool = _sim(make_weather(temp_air=24.0), cfg)
    hot = _sim(make_weather(temp_air=34.0), cfg)
    assert hot.specific_yield < cool.specific_yield
    assert hot.losses["temperature"] > cool.losses["temperature"] > 0


def test_temperature_loss_matches_pvwatts_by_hand(cfg):
    # constant 1000 W/m2 effective irradiance and a known cell temperature
    g, t = np.array([1000.0]), np.array([45.0])
    p = pvlib.pvsystem.pvwatts_dc(g, t, 1000.0, cfg["module"]["gamma_pdc_per_c"])
    assert p[0] == pytest.approx(1000.0 * (1 + cfg["module"]["gamma_pdc_per_c"] * 20.0))


def test_inverter_output_never_exceeds_ac_rating(weather, cfg):
    sim = _sim(weather, with_overrides(cfg, {"system.dc_ac_ratio": 1.6}))
    assert sim.hourly_pac_w_per_kwp.max() <= 1000.0 / 1.6 + 1e-9
    assert sim.losses["inverter"] > _sim(weather, cfg).losses["inverter"]


def test_iam_loss_is_small_but_positive(weather, cfg):
    loss = _sim(weather, cfg, layout=None).losses["iam"]
    assert 0.005 < loss < 0.08


def test_monthly_sum_equals_annual(weather, cfg):
    sim = _sim(weather, cfg)
    assert sim.monthly_kwh_per_kwp.sum() == pytest.approx(sim.specific_yield)


def test_ghi_unit_conversion(weather, cfg):
    assert _sim(weather, cfg).ghi_kwh_m2 == pytest.approx(weather["ghi"].sum() / 1000.0)


def test_sun_is_evaluated_at_half_hour_offset(weather):
    sun = sun_for(weather, SG_LAT, SG_LON, 15.0, 0.5)
    ref = pvlib.solarposition.get_solarposition(
        weather.index + pd.Timedelta(minutes=30), SG_LAT, SG_LON, altitude=15.0,
        temperature=weather["temp_air"].to_numpy(),
    )
    np.testing.assert_allclose(sun.zenith, ref["apparent_zenith"].to_numpy())


def test_time_offset_reaches_the_energy_result(cfg):
    # the offset must actually flow through to the transposition, not only to sun_for
    w = make_weather()
    right = _sim(w, cfg, layout=None, offset=0.5)
    wrong = _sim(w, cfg, layout=None, offset=0.0)
    assert right.specific_yield != pytest.approx(wrong.specific_yield, rel=1e-4)


def test_steeper_tilt_lowers_reference_yield_near_equator(weather, cfg):
    flat = _sim(weather, cfg, tilt=5.0, layout=None).stages_kwh_per_kwp["reference"]
    steep = _sim(weather, cfg, tilt=30.0, layout=None).stages_kwh_per_kwp["reference"]
    assert steep < flat


def test_reflection_loss_applies_to_direct_beam(cfg):
    # beam only (no sky diffuse, black roof): any IAM loss must come from the beam
    w = make_weather()
    w["dhi"] = 0.0
    beam_only = with_overrides(cfg, {"system.roof_albedo": 0.0})
    sim = _sim(w, beam_only, layout=None)
    assert sim.stages_kwh_per_kwp["reference"] > 0
    assert sim.losses["iam"] > 0.005


def test_cell_temperature_follows_irradiance_reaching_the_module(weather, cfg):
    # rows receive less irradiance than an isolated plane, so they must run cooler
    isolated = _sim(weather, cfg, tilt=20.0, layout=None)
    rows = _sim(weather, cfg, tilt=20.0)
    assert rows.stages_kwh_per_kwp["rows"] < isolated.stages_kwh_per_kwp["rows"]
    assert rows.max_cell_temp_c < isolated.max_cell_temp_c


def test_more_wind_cools_modules_and_raises_output(cfg):
    calm = _sim(make_weather(wind=0.5), cfg)
    windy = _sim(make_weather(wind=5.0), cfg)
    assert windy.max_cell_temp_c < calm.max_cell_temp_c
    assert windy.specific_yield > calm.specific_yield
