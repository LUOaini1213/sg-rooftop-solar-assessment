"""Accounting invariants on a fresh pipeline run over the real committed data.

These do not compare with the committed results (see test_golden.py); they
check relations that must hold whatever the inputs are.
"""

import pytest

from sgsolar.energy import LOSS_ITEMS, simulate, sun_for
from sgsolar.pipeline import assess
from sgsolar.pvgis import load_manifest, load_tmy


def test_energy_bounded_by_irradiation_area_efficiency(full_run, cfg):
    eff = cfg["module"]["efficiency_stc"]
    for r in full_run["sites"].itertuples():
        bound_mwh = r.poa_kwh_m2 * r.module_area_m2 * eff / 1000.0
        assert 0 < r.annual_mwh < bound_mwh, r.site_id


def test_site_rows_are_internally_consistent(full_run, cfg):
    gef = cfg["carbon"]["grid_emission_factor_kg_per_kwh"]
    eff = cfg["module"]["efficiency_stc"]
    for r in full_run["sites"].itertuples():
        assert r.annual_mwh == pytest.approx(r.kwp * r.specific_yield_kwh_kwp / 1000.0)
        assert r.avoided_tco2 == pytest.approx(r.annual_mwh * gef)
        assert r.kwp == pytest.approx(r.usable_m2 * r.gcr * eff)
        assert r.usable_m2 == pytest.approx(r.after_setback_m2 * r.utilisation)
        assert r.usable_m2 <= r.after_setback_m2 <= r.footprint_m2
        assert r.pr == pytest.approx(r.specific_yield_kwh_kwp / r.poa_kwh_m2)


def test_portfolio_totals_are_sums_of_sites(full_run):
    sites = full_run["sites"]
    for lname, p in full_run["summary"]["portfolio"].items():
        sel = sites[sites["layout"] == lname]
        assert p["kwp"] == pytest.approx(sel["kwp"].sum())
        assert p["annual_mwh"] == pytest.approx(sel["annual_mwh"].sum())
        assert p["avoided_tco2"] == pytest.approx(sel["avoided_tco2"].sum())
        assert p["specific_yield_kwh_kwp"] == pytest.approx(1000 * sel["annual_mwh"].sum() / sel["kwp"].sum())
        assert p["pr"] + sum(p["losses"].values()) == pytest.approx(1.0, abs=1e-9)


def test_loss_table_closes_for_every_site(full_run):
    for r in full_run["losses"].itertuples():
        assert r.pr + sum(getattr(r, k) for k in LOSS_ITEMS) == pytest.approx(1.0, abs=1e-9)


def test_monthly_sums_to_annual(full_run):
    m = full_run["monthly"].groupby(["site_id", "layout"])["mwh"].sum()
    for r in full_run["sites"].itertuples():
        assert m[(r.site_id, r.layout)] == pytest.approx(r.annual_mwh)
    assert set(full_run["monthly"]["month"]) == set(range(1, 13))
    for lname, p in full_run["summary"]["portfolio"].items():
        assert len(p["monthly_mwh"]) == 12
        assert sum(p["monthly_mwh"]) == pytest.approx(p["annual_mwh"])


def test_capacity_and_energy_scale_with_area(cfg):
    base, _ = assess(cfg, ["low_tilt"])
    half, _ = assess(cfg, ["low_tilt"], utilisation_scale=0.5)
    for b, h in zip(base, half):
        assert h["kwp"] == pytest.approx(0.5 * b["kwp"])
        assert h["annual_mwh"] == pytest.approx(0.5 * b["annual_mwh"])
        assert h["specific_yield_kwh_kwp"] == pytest.approx(b["specific_yield_kwh_kwp"])


def test_zero_area_gives_zero_capacity_and_energy(cfg):
    rows, _ = assess(cfg, ["low_tilt"], utilisation_scale=0.0)
    assert all(r["kwp"] == 0.0 and r["annual_mwh"] == 0.0 for r in rows)


def test_pr_and_yield_are_plausible_for_singapore(full_run):
    # SERIS: SolarNova minimum PR ~75 %, well-designed systems > 80 %; this is a
    # broad alarm band, not a calibration target
    for r in full_run["sites"].itertuples():
        assert 0.70 < r.pr < 0.90
        assert 1100 < r.specific_yield_kwh_kwp < 1700


def test_pvgis_crosscheck_within_alarm_band(full_run):
    x = full_run["crosscheck"]
    assert x["yield_diff_pct"].abs().max() < 5.0
    assert x["poa_diff_pct"].abs().max() < 5.0


def test_sensitivity_linear_parameters_and_ordering(full_run, cfg):
    s = full_run["sensitivity"].set_index("parameter")
    lo, hi = cfg["sensitivity"]["cases"]["utilisation_scale"]
    assert s.loc["utilisation_scale", "pct_low"] == pytest.approx(100 * (lo - 1))
    assert s.loc["utilisation_scale", "pct_high"] == pytest.approx(100 * (hi - 1))
    base_eff = cfg["module"]["efficiency_stc"]
    e_lo, e_hi = cfg["sensitivity"]["cases"]["module_efficiency"]
    assert s.loc["module_efficiency", "pct_low"] == pytest.approx(100 * (e_lo / base_eff - 1))
    assert s.loc["module_efficiency", "pct_high"] == pytest.approx(100 * (e_hi / base_eff - 1))
    assert s.loc["soiling", "pct_low"] > 0 > s.loc["soiling", "pct_high"]
    swings = list(full_run["sensitivity"]["swing_pct"])
    assert swings == sorted(swings, reverse=True)


def test_economics_summary_consistent(full_run, cfg):
    from sgsolar.economics import lcoe

    e = cfg["economics"]
    for lname, p in full_run["summary"]["portfolio"].items():
        ec = full_run["summary"]["economics"][lname]
        assert ec["lcoe_sgd_per_kwh"] == pytest.approx(lcoe(e["capex_sgd_per_kwp"], p["specific_yield_kwh_kwp"], e))
        assert ec["capex_total_sgd"] == pytest.approx(e["capex_sgd_per_kwp"] * p["kwp"])


def test_crosscheck_differences_are_model_relative_to_pvgis(full_run):
    for r in full_run["crosscheck"].itertuples():
        assert r.yield_diff_pct == pytest.approx(100 * (r.model_yield_kwh_kwp / r.pvgis_yield_kwh_kwp - 1))
        assert r.poa_diff_pct == pytest.approx(100 * (r.model_poa_kwh_m2 / r.pvgis_poa_kwh_m2 - 1))
        assert r.pvgis_pr == pytest.approx(r.pvgis_yield_kwh_kwp / r.pvgis_poa_kwh_m2)


def test_horizontal_plane_receives_exactly_the_horizontal_irradiation(cfg):
    """On a flat, unshaded plane the in-plane irradiation must be the TMY's GHI.

    Fails (about +1 %) if the TMY's DNI column, which PVGIS computes for the sun
    at the full hour, is combined with the sun position at the half hour.
    """
    for sid, m in load_manifest()["sites"].items():
        w, loc = load_tmy(sid), m["tmy"]["location"]
        sun = sun_for(w, m["lat"], m["lon"], loc["elevation"], loc["irradiance_time_offset"])
        flat = simulate(w, sun, 0.0, 180.0, cfg, None)
        assert flat.stages_kwh_per_kwp["reference"] == pytest.approx(flat.ghi_kwh_m2, rel=2e-3), sid
