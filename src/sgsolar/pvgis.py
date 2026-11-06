"""PVGIS request building and the offline readers for the committed PVGIS files."""

from __future__ import annotations

import json
from urllib.parse import urlencode

import pandas as pd

from . import DATA_DIR

PVGIS_DIR = DATA_DIR / "pvgis"
TMY_COLUMNS = {
    "G(h)": "ghi",
    "Gb(n)": "dni",
    "Gd(h)": "dhi",
    "T2m": "temp_air",
    "WS10m": "wind_speed",
}


def fixed_losses_product(cfg: dict) -> float:
    """Product of (1 - loss) over the fixed-percentage DC losses in the config."""
    prod = 1.0
    for value in cfg["losses"].values():
        prod *= 1.0 - float(value)
    return prod


def pvgis_equivalent_loss_pct(cfg: dict) -> float:
    """PVGIS ``loss`` parameter that matches this model's non-weather losses.

    PVGIS' "system loss" covers cables, inverter, soiling and module ageing,
    but not temperature, angle-of-incidence or spectral effects (it models
    those itself). We therefore pass the fixed DC losses plus the nominal
    inverter loss (1 - eta_inv_nom).
    """
    total = fixed_losses_product(cfg) * float(cfg["system"]["eta_inv_nom"])
    return round(100.0 * (1.0 - total), 2)


def pvgis_aspect(azimuth_pvlib_deg: float) -> float:
    """pvlib azimuth (0 = north, 180 = south) -> PVGIS aspect (0 = south, 90 = west)."""
    aspect = float(azimuth_pvlib_deg) - 180.0
    return (aspect + 180.0) % 360.0 - 180.0


def tmy_url(cfg: dict, lat: float, lon: float) -> str:
    q = {"lat": lat, "lon": lon, "usehorizon": cfg["pvgis"]["usehorizon"], "outputformat": "json"}
    return f"{cfg['pvgis']['api_base']}/tmy?{urlencode(q)}"


def pvcalc_url(cfg: dict, lat: float, lon: float) -> str:
    pc = cfg["pvgis"]["pvcalc"]
    layout = cfg["layouts"][pc["layout"]]
    q = {
        "lat": lat,
        "lon": lon,
        "peakpower": 1,
        "loss": pvgis_equivalent_loss_pct(cfg),
        "angle": layout["tilt_deg"],
        "aspect": pvgis_aspect(layout["azimuth_deg"]),
        "raddatabase": cfg["pvgis"]["raddatabase"],
        "mountingplace": pc["mountingplace"],
        "pvtechchoice": pc["pvtechchoice"],
        "usehorizon": cfg["pvgis"]["usehorizon"],
        "outputformat": "json",
    }
    return f"{cfg['pvgis']['api_base']}/PVcalc?{urlencode(q)}"


def load_manifest() -> dict:
    return json.loads((PVGIS_DIR / "manifest.json").read_text(encoding="utf-8"))


def load_tmy(site_id: str) -> pd.DataFrame:
    """Hourly TMY for one site, UTC index, columns ghi/dni/dhi/temp_air/wind_speed."""
    df = pd.read_csv(PVGIS_DIR / f"tmy_{site_id}.csv.gz")
    df.index = pd.to_datetime(df.pop("time_utc"), format="%Y%m%d:%H%M", utc=True)
    return df.astype(float)


def load_pvcalc(site_id: str) -> dict:
    return json.loads((PVGIS_DIR / f"pvcalc_{site_id}.json").read_text(encoding="utf-8"))
