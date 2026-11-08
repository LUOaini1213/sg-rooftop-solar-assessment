import pytest

from sgsolar.economics import avoided_tco2, implied_capex, lcoe, simple_payback_years

BASE = {
    "lifetime_years": 25,
    "discount_rate": 0.05,
    "om_fraction_of_capex": 0.01,
    "insurance_fraction_of_capex": 0.005,
    "opex_inflation": 0.017,
    "degradation_per_year": 0.008,
    "electricity_value_sgd_per_kwh": 0.2,
}


def test_avoided_emissions_units():
    assert avoided_tco2(1000.0, 0.404) == pytest.approx(404.0)
    assert avoided_tco2(0.0, 0.404) == 0.0


def test_lcoe_one_year_no_discount_is_capex_over_energy():
    e = dict(BASE, lifetime_years=1, discount_rate=0.0, om_fraction_of_capex=0.0,
             insurance_fraction_of_capex=0.0, degradation_per_year=0.0)
    assert lcoe(1000.0, 1250.0, e) == pytest.approx(0.8)


def test_lcoe_two_years_hand_worked():
    e = dict(BASE, lifetime_years=2, discount_rate=0.1, om_fraction_of_capex=0.02,
             insurance_fraction_of_capex=0.0, opex_inflation=0.0, degradation_per_year=0.1)
    cost = 1000 + 20 / 1.1 + 20 / 1.1**2
    energy = 1000 / 1.1 + 900 / 1.1**2
    assert lcoe(1000.0, 1000.0, e) == pytest.approx(cost / energy)


def test_implied_capex_inverts_lcoe():
    capex = implied_capex(0.0757, 1282.32, BASE)
    assert lcoe(capex, 1282.32, BASE) == pytest.approx(0.0757, rel=1e-12)


def test_lcoe_falls_with_yield_and_rises_with_capex():
    assert lcoe(1000, 1400, BASE) < lcoe(1000, 1300, BASE)
    assert lcoe(1200, 1400, BASE) > lcoe(1000, 1400, BASE)


def test_simple_payback_hand_worked():
    e = dict(BASE, om_fraction_of_capex=0.0, insurance_fraction_of_capex=0.0)
    assert simple_payback_years(1000.0, 1000.0, e) == pytest.approx(5.0)
    e2 = dict(BASE, om_fraction_of_capex=0.01, insurance_fraction_of_capex=0.0)
    assert simple_payback_years(1000.0, 1000.0, e2) == pytest.approx(1000 / (200 - 10))


def test_payback_infinite_when_savings_do_not_cover_opex():
    e = dict(BASE, electricity_value_sgd_per_kwh=0.0)
    assert simple_payback_years(1000.0, 1000.0, e) == float("inf")


def test_lcoe_rejects_zero_yield():
    with pytest.raises(ValueError):
        lcoe(1000.0, 0.0, BASE)
