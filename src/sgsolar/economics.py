"""Avoided emissions and ILLUSTRATIVE economics (simple payback, LCOE)."""

from __future__ import annotations


def avoided_tco2(annual_mwh: float, factor_kg_per_kwh: float) -> float:
    """kg/kWh is numerically equal to t/MWh."""
    return annual_mwh * factor_kg_per_kwh


def _opex_factor(om: float, ins: float, inflation: float, rate: float, years: int) -> float:
    """Present value of yearly O&M + insurance, per unit of capex."""
    return sum((om + ins) * (1 + inflation) ** (t - 1) / (1 + rate) ** t for t in range(1, years + 1))


def _energy_factor(degradation: float, rate: float, years: int) -> float:
    """Present value of a 1 kWh/yr first-year output with linear-rate degradation."""
    return sum((1 - degradation) ** (t - 1) / (1 + rate) ** t for t in range(1, years + 1))


def lcoe(capex_per_kwp: float, yield_kwh_per_kwp: float, e: dict) -> float:
    """Levelised cost (SGD/kWh), no tax, no residual value, no financing structure."""
    if yield_kwh_per_kwp <= 0:
        raise ValueError("yield must be positive")
    n, r = int(e["lifetime_years"]), float(e["discount_rate"])
    cost = capex_per_kwp * (
        1 + _opex_factor(e["om_fraction_of_capex"], e["insurance_fraction_of_capex"], e["opex_inflation"], r, n)
    )
    return cost / (yield_kwh_per_kwp * _energy_factor(e["degradation_per_year"], r, n))


def implied_capex(lcoe_sgd_per_kwh: float, yield_kwh_per_kwp: float, e: dict) -> float:
    """Inverse of :func:`lcoe`: capex (SGD/kWp) that reproduces a given LCOE."""
    n, r = int(e["lifetime_years"]), float(e["discount_rate"])
    energy = yield_kwh_per_kwp * _energy_factor(e["degradation_per_year"], r, n)
    opex = _opex_factor(e["om_fraction_of_capex"], e["insurance_fraction_of_capex"], e["opex_inflation"], r, n)
    return lcoe_sgd_per_kwh * energy / (1 + opex)


def simple_payback_years(capex_per_kwp: float, yield_kwh_per_kwp: float, e: dict) -> float:
    """Undiscounted payback on first-year savings net of first-year O&M and insurance."""
    net = yield_kwh_per_kwp * e["electricity_value_sgd_per_kwh"] - capex_per_kwp * (
        e["om_fraction_of_capex"] + e["insurance_fraction_of_capex"]
    )
    if net <= 0:
        return float("inf")
    return capex_per_kwp / net
