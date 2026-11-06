"""Run the full assessment offline from committed data; write results/."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from . import DATA_DIR, RESULTS_DIR
from . import economics as econ
from .config import load_config, with_overrides
from .energy import LOSS_ITEMS, simulate, sun_for
from .geometry import site_areas
from .layout import capacity_kwp, design_layout, module_area_m2
from .pvgis import load_manifest, load_pvcalc, load_tmy, pvgis_equivalent_loss_pct

DECIMALS = 6
PACKAGES = ("pvlib", "numpy", "pandas", "shapely", "pyproj")


@lru_cache(maxsize=None)
def _manifest() -> dict:
    return load_manifest()


@lru_cache(maxsize=None)
def _weather(site_id: str) -> pd.DataFrame:
    return load_tmy(site_id)


@lru_cache(maxsize=None)
def _sun(site_id: str):
    m = _manifest()["sites"][site_id]
    loc = m["tmy"]["location"]
    return sun_for(_weather(site_id), m["lat"], m["lon"], loc["elevation"], loc["irradiance_time_offset"])


_SIM_CACHE: dict = {}


def _simulate(sid: str, tilt: float, azimuth: float, cfg: dict, layout):
    """simulate() memoised on every input it reads (efficiency and areas do not enter)."""
    key = (
        sid, float(tilt), float(azimuth), layout,
        json.dumps([cfg["system"], cfg["module"], cfg["losses"]], sort_keys=True),
    )
    if key not in _SIM_CACHE:
        _SIM_CACHE[key] = simulate(_weather(sid), _sun(sid), tilt, azimuth, cfg, layout)
    return _SIM_CACHE[key]


def assess(cfg: dict, layout_names=None, utilisation_scale: float = 1.0):
    """Per-site, per-layout results. Returns (rows, simulations)."""
    areas = site_areas(cfg, utilisation_scale)
    rows, sims = [], {}
    for site in cfg["sites"]:
        sid = site["id"]
        area = areas[sid]
        lat = _manifest()["sites"][sid]["lat"]
        util = min(1.0, cfg["geometry"]["utilisation_factor"][site["kind"]] * utilisation_scale)
        for lname in layout_names or list(cfg["layouts"]):
            lay = cfg["layouts"][lname]
            layout = design_layout(lname, lay["tilt_deg"], lay["azimuth_deg"], lat, cfg)
            kwp = capacity_kwp(area.usable_m2, layout.gcr, cfg["module"]["efficiency_stc"])
            sim = _simulate(sid, lay["tilt_deg"], lay["azimuth_deg"], cfg, layout)
            mwh = kwp * sim.specific_yield / 1000.0
            sims[(sid, lname)] = sim
            rows.append(
                {
                    "site_id": sid,
                    "label": site["label"],
                    "kind": site["kind"],
                    "osm_way": site["osm_way"],
                    "layout": lname,
                    "footprint_m2": area.footprint_m2,
                    "after_setback_m2": area.after_setback_m2,
                    "utilisation": util,
                    "usable_m2": area.usable_m2,
                    "tilt_deg": float(lay["tilt_deg"]),
                    "gcr": layout.gcr,
                    "pitch_m": layout.pitch_m,
                    "design_profile_angle_deg": layout.design_profile_angle_deg,
                    "module_area_m2": module_area_m2(area.usable_m2, layout.gcr),
                    "kwp": kwp,
                    "ghi_kwh_m2": sim.ghi_kwh_m2,
                    "poa_kwh_m2": sim.stages_kwh_per_kwp["reference"],
                    "specific_yield_kwh_kwp": sim.specific_yield,
                    "pr": sim.pr,
                    "annual_mwh": mwh,
                    "avoided_tco2": econ.avoided_tco2(mwh, cfg["carbon"]["grid_emission_factor_kg_per_kwh"]),
                    "avoided_tco2_build_margin": econ.avoided_tco2(mwh, cfg["carbon"]["build_margin_kg_per_kwh"]),
                }
            )
    return rows, sims


def portfolio(rows: list[dict], sims: dict, layout: str) -> dict:
    sel = [r for r in rows if r["layout"] == layout]
    kwp = sum(r["kwp"] for r in sel)
    mwh = sum(r["annual_mwh"] for r in sel)
    ref = sum(r["kwp"] * r["poa_kwh_m2"] for r in sel)  # kWh of reference yield x kWp
    losses = {
        item: sum(r["kwp"] * r["poa_kwh_m2"] * sims[(r["site_id"], layout)].losses[item] for r in sel) / ref
        for item in LOSS_ITEMS
    }
    return {
        "n_sites": len(sel),
        "usable_m2": sum(r["usable_m2"] for r in sel),
        "footprint_m2": sum(r["footprint_m2"] for r in sel),
        "module_area_m2": sum(r["module_area_m2"] for r in sel),
        "kwp": kwp,
        "mwp": kwp / 1000.0,
        "annual_mwh": mwh,
        "annual_gwh": mwh / 1000.0,
        "specific_yield_kwh_kwp": mwh * 1000.0 / kwp,
        "pr": mwh * 1000.0 / ref,
        "avoided_tco2": sum(r["avoided_tco2"] for r in sel),
        "avoided_tco2_build_margin": sum(r["avoided_tco2_build_margin"] for r in sel),
        "kwp_weighted_ghi_kwh_m2": sum(r["kwp"] * r["ghi_kwh_m2"] for r in sel) / kwp,
        "monthly_mwh": [
            sum(r["kwp"] * float(sims[(r["site_id"], layout)].monthly_kwh_per_kwp.get(m, 0.0)) for r in sel) / 1000.0
            for m in range(1, 13)
        ],
        "min_specific_yield": min(r["specific_yield_kwh_kwp"] for r in sel),
        "max_specific_yield": max(r["specific_yield_kwh_kwp"] for r in sel),
        "min_pr": min(r["pr"] for r in sel),
        "max_pr": max(r["pr"] for r in sel),
        "gcr_min": min(r["gcr"] for r in sel),
        "gcr_max": max(r["gcr"] for r in sel),
        "losses": losses,
    }


def crosscheck(cfg: dict) -> list[dict]:
    """Isolated-row model vs PVGIS PVcalc at the same location, tilt and losses."""
    lname = cfg["pvgis"]["pvcalc"]["layout"]
    lay = cfg["layouts"][lname]
    out = []
    for site in cfg["sites"]:
        sid = site["id"]
        sim = _simulate(sid, lay["tilt_deg"], lay["azimuth_deg"], cfg, None)
        pv = load_pvcalc(sid)
        tot = pv["outputs"]["totals"]["fixed"]
        out.append(
            {
                "site_id": sid,
                "label": site["label"],
                "model_yield_kwh_kwp": sim.specific_yield,
                "pvgis_yield_kwh_kwp": float(tot["E_y"]),
                "yield_diff_pct": 100.0 * (sim.specific_yield / float(tot["E_y"]) - 1.0),
                "model_poa_kwh_m2": sim.stages_kwh_per_kwp["reference"],
                "pvgis_poa_kwh_m2": float(tot["H(i)_y"]),
                "poa_diff_pct": 100.0 * (sim.stages_kwh_per_kwp["reference"] / float(tot["H(i)_y"]) - 1.0),
                "model_pr": sim.pr,
                "pvgis_pr": float(tot["E_y"]) / float(tot["H(i)_y"]),
                "model_temperature_loss_pct": 100.0 * sim.losses["temperature"],
                "pvgis_temp_irradiance_loss_pct": -float(tot["l_tg"]),
                "model_iam_loss_pct": 100.0 * sim.losses["iam"],
                "pvgis_aoi_loss_pct": -float(tot["l_aoi"]),
                "pvgis_loss_param_pct": float(pv["inputs"]["pv_module"]["system_loss"]),
                "pvgis_year_min": int(pv["inputs"]["meteo_data"]["year_min"]),
                "pvgis_year_max": int(pv["inputs"]["meteo_data"]["year_max"]),
            }
        )
    return out


def sensitivity(cfg: dict, base_mwh: float) -> list[dict]:
    sens = cfg["sensitivity"]
    lname = sens["layout"]
    keys = {
        "tilt_deg": (f"layouts.{lname}.tilt_deg", cfg["layouts"][lname]["tilt_deg"]),
        "module_efficiency": ("module.efficiency_stc", cfg["module"]["efficiency_stc"]),
        "soiling": ("losses.soiling", cfg["losses"]["soiling"]),
        "utilisation_scale": (None, 1.0),
    }
    out = []
    for param, values in sens["cases"].items():
        path, base_value = keys[param]
        res = []
        for v in values:
            if path is None:
                rows, _ = assess(cfg, [lname], utilisation_scale=float(v))
            else:
                rows, _ = assess(with_overrides(cfg, {path: v}), [lname])
            res.append(sum(r["annual_mwh"] for r in rows))
        pct = [100.0 * (m / base_mwh - 1.0) for m in res]
        out.append(
            {
                "parameter": param,
                "base_value": float(base_value),
                "low_value": float(values[0]),
                "high_value": float(values[1]),
                "mwh_low": res[0],
                "mwh_high": res[1],
                "pct_low": pct[0],
                "pct_high": pct[1],
                "swing_pct": abs(pct[1] - pct[0]),
            }
        )
    out.sort(key=lambda r: r["swing_pct"], reverse=True)
    return out


def economics_summary(cfg: dict, port: dict) -> dict:
    e = cfg["economics"]
    capex = e["capex_sgd_per_kwp"]
    out = {}
    for lname, p in port.items():
        y = p["specific_yield_kwh_kwp"]
        out[lname] = {
            "capex_total_sgd": capex * p["kwp"],
            "lcoe_sgd_per_kwh": econ.lcoe(capex, y, e),
            "simple_payback_years": econ.simple_payback_years(capex, y, e),
        }
    seris_yield = cfg["reference"]["seris_2020"]["long_term_ghi_kwh_m2"] * e["seris_pr_start"]
    out["seris_implied_capex_sgd_per_kwp"] = econ.implied_capex(
        e["seris_lcoe_2019_large_rooftop_sgd_per_kwh"], seris_yield, e
    )
    out["seris_yield_used_kwh_kwp"] = seris_yield
    return out


def provenance(cfg: dict) -> dict:
    osm = json.loads((DATA_DIR / "osm" / "manifest.json").read_text(encoding="utf-8"))
    ema = json.loads((DATA_DIR / "ema" / "manifest.json").read_text(encoding="utf-8"))
    pv = _manifest()
    first = next(iter(pv["sites"].values()))
    md = first["tmy"]["meteo_data"]
    return {
        "python": cfg["project"]["python"],
        "packages": {p: version(p) for p in PACKAGES},
        "retrieval_date": cfg["project"]["retrieval_date"],
        "osm": {
            "base_timestamp": osm["osm_base_timestamp"],
            "retrieved_utc": osm["retrieved_utc"],
            "derived_sha256": osm["derived_sha256"],
        },
        "pvgis": {
            "version": cfg["pvgis"]["api_base"].rsplit("/v", 1)[1].replace("_", "."),
            "database": md["radiation_db"],
            "year_min": md["year_min"],
            "year_max": md["year_max"],
            "irradiance_time_offset_h": first["tmy"]["location"]["irradiance_time_offset"],
            "pvcalc_loss_pct": pv["pvcalc_loss_pct"],
            "credit": pv["credit"],
        },
        "ema": {k: ema[k] for k in ("page_url", "csv_url", "retrieved_utc", "csv_sha256", "year")},
        "config": cfg,
    }


def run(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    if abs(pvgis_equivalent_loss_pct(cfg) - _manifest()["pvcalc_loss_pct"]) > 1e-9:
        raise RuntimeError("losses changed since PVGIS PVcalc was fetched; re-run scripts/fetch_pvgis.py")
    rows, sims = assess(cfg)
    port = {lname: portfolio(rows, sims, lname) for lname in cfg["layouts"]}
    xc = crosscheck(cfg)
    sens_layout = cfg["sensitivity"]["layout"]
    sens = sensitivity(cfg, port[sens_layout]["annual_mwh"])
    seris = cfg["reference"]["seris_2020"]
    base = port[cfg["pvgis"]["pvcalc"]["layout"]]
    summary = {
        "portfolio": port,
        "crosscheck": {
            "pvgis_mean_yield_diff_pct": sum(r["yield_diff_pct"] for r in xc) / len(xc),
            "pvgis_min_yield_diff_pct": min(r["yield_diff_pct"] for r in xc),
            "pvgis_max_yield_diff_pct": max(r["yield_diff_pct"] for r in xc),
            "pvgis_mean_poa_diff_pct": sum(r["poa_diff_pct"] for r in xc) / len(xc),
            "pvgis_mean_pr": sum(r["pvgis_pr"] for r in xc) / len(xc),
            "model_isolated_mean_pr": sum(r["model_pr"] for r in xc) / len(xc),
            "pvgis_mean_temp_irradiance_loss_pct": sum(r["pvgis_temp_irradiance_loss_pct"] for r in xc) / len(xc),
            "model_isolated_mean_temperature_loss_pct": sum(r["model_temperature_loss_pct"] for r in xc) / len(xc),
            "seris": {
                "ghi_ratio_era5_to_seris": base["kwp_weighted_ghi_kwh_m2"] / seris["long_term_ghi_kwh_m2"],
                "yield_vs_seris_bas_pct": 100.0 * (base["specific_yield_kwh_kwp"] / seris["yield_bas_2020_kwh_kwp"] - 1),
                "yield_vs_seris_acc_pct": 100.0 * (base["specific_yield_kwh_kwp"] / seris["yield_acc_2020_kwh_kwp"] - 1),
                "yield_rescaled_to_seris_ghi_kwh_kwp": base["specific_yield_kwh_kwp"]
                * seris["long_term_ghi_kwh_m2"]
                / base["kwp_weighted_ghi_kwh_m2"],
            },
        },
        "economics": economics_summary(cfg, port),
        "sensitivity_base_mwh": port[sens_layout]["annual_mwh"],
    }
    xs = summary["crosscheck"]["seris"]
    xs["rescaled_vs_seris_bas_pct"] = 100.0 * (xs["yield_rescaled_to_seris_ghi_kwh_kwp"] / seris["yield_bas_2020_kwh_kwp"] - 1)
    xs["ghi_excess_pct"] = 100.0 * (xs["ghi_ratio_era5_to_seris"] - 1.0)
    if {"low_tilt", "tilted"} <= set(port):
        lo, ti = port["low_tilt"], port["tilted"]
        summary["layout_comparison"] = {
            "tilted_vs_low_kwp_pct": 100.0 * (ti["kwp"] / lo["kwp"] - 1.0),
            "tilted_vs_low_yield_pct": 100.0 * (ti["specific_yield_kwh_kwp"] / lo["specific_yield_kwh_kwp"] - 1.0),
            "tilted_vs_low_energy_pct": 100.0 * (ti["annual_mwh"] / lo["annual_mwh"] - 1.0),
        }
    monthly = []
    for (sid, lname), sim in sims.items():
        kwp = next(r["kwp"] for r in rows if r["site_id"] == sid and r["layout"] == lname)
        for month, kwh_kwp in sim.monthly_kwh_per_kwp.items():
            monthly.append(
                {"site_id": sid, "layout": lname, "month": int(month), "kwh_per_kwp": float(kwh_kwp),
                 "mwh": float(kwh_kwp) * kwp / 1000.0}
            )
    losses = [
        {"site_id": sid, "layout": lname, **{k: v for k, v in sim.losses.items()}, "pr": sim.pr}
        for (sid, lname), sim in sims.items()
    ]
    return {
        "sites": pd.DataFrame(rows),
        "losses": pd.DataFrame(losses),
        "monthly": pd.DataFrame(monthly),
        "crosscheck": pd.DataFrame(xc),
        "sensitivity": pd.DataFrame(sens),
        "summary": summary,
        "provenance": provenance(cfg),
    }


def _round(obj, nd: int = DECIMALS):
    if isinstance(obj, float):
        if math.isinf(obj) or math.isnan(obj):
            return str(obj)
        return round(obj, nd)
    if isinstance(obj, dict):
        return {k: _round(v, nd) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round(v, nd) for v in obj]
    return obj


def serialise(res: dict) -> dict[str, str]:
    """File name -> exact text, so tests can compare byte-for-byte."""
    out = {}
    for name in ("sites", "losses", "monthly", "crosscheck", "sensitivity"):
        out[f"{name}.csv"] = res[name].to_csv(index=False, float_format=f"%.{DECIMALS}f", lineterminator="\n")
    for name in ("summary", "provenance"):
        out[f"{name}.json"] = json.dumps(_round(res[name]), indent=1, ensure_ascii=False) + "\n"
    return out


def write(res: dict, out_dir: Path = RESULTS_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in serialise(res).items():
        (out_dir / name).write_text(text, encoding="utf-8", newline="\n")
