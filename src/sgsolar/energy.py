"""Hourly energy model (pvlib), expressed per kWp of DC nameplate.

Chain (each step is one entry of the loss waterfall):

  reference  plane-of-array irradiance of an unshaded, isolated plane (Hay-Davies)
  rows       row-to-row beam shading, sky-view and ground-view reduction
             (pvlib infinite-sheds model); skipped for an isolated row
  iam        reflection at the module glass (physical IAM; Marion for diffuse)
  soiling    fixed fraction
  temperature  PVWatts DC model with SAPM cell temperature
  mismatch, dc_wiring, module_other (connections + LID + nameplate)
  inverter   PVWatts inverter curve incl. clipping at the DC/AC ratio

Performance ratio PR = final yield / reference yield, so PR + sum(losses) = 1.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import pvlib
from pvlib.bifacial import infinite_sheds

from .layout import Layout

STAGES = (
    "reference",
    "rows",
    "iam",
    "soiling",
    "temperature",
    "mismatch",
    "dc_wiring",
    "module_other",
    "inverter",
)
LOSS_ITEMS = STAGES[1:]
W_PER_KWP = 1000.0


@dataclass(frozen=True)
class Sun:
    zenith: np.ndarray
    azimuth: np.ndarray
    dni_extra: np.ndarray


@dataclass(frozen=True)
class Simulation:
    stages_kwh_per_kwp: dict
    losses: dict  # fraction of the reference yield
    specific_yield: float  # kWh/kWp/yr (AC)
    pr: float
    ghi_kwh_m2: float
    monthly_kwh_per_kwp: pd.Series
    hourly_pac_w_per_kwp: pd.Series
    max_cell_temp_c: float


def sun_for(weather: pd.DataFrame, lat: float, lon: float, altitude: float, time_offset_h: float) -> Sun:
    """Solar geometry at the representative instant of each hourly record.

    PVGIS ERA5 hourly values are averages over the hour; PVGIS reports an
    ``irradiance_time_offset`` (0.5 h) to the representative instant.
    """
    times = weather.index + pd.Timedelta(hours=time_offset_h)
    sp = pvlib.solarposition.get_solarposition(
        times, lat, lon, altitude=altitude, temperature=weather["temp_air"].to_numpy()
    )
    dni_extra = pvlib.irradiance.get_extra_radiation(times)
    return Sun(sp["apparent_zenith"].to_numpy(), sp["azimuth"].to_numpy(), np.asarray(dni_extra, dtype=float))


def _clean(x) -> np.ndarray:
    return np.nan_to_num(np.asarray(x, dtype=float), nan=0.0, posinf=0.0, neginf=0.0).clip(min=0.0)


def beam_normal(ghi: np.ndarray, dhi: np.ndarray, zenith: np.ndarray) -> np.ndarray:
    """Beam normal irradiance from GHI = DHI + DNI cos(zenith), at the given sun position.

    The TMY file's own DNI column satisfies this only with the sun at the full
    hour (its nominal time stamp), while the irradiance is centred on the half
    hour. Combining that column with the half-hour sun counts beam energy that
    is not in the GHI, so the beam is derived here instead.
    """
    return _clean(pvlib.irradiance.dni(ghi, dhi, zenith))


def simulate(
    weather: pd.DataFrame,
    sun: Sun,
    tilt_deg: float,
    azimuth_deg: float,
    cfg: dict,
    layout: Layout | None = None,
) -> Simulation:
    sysc, mod, loss = cfg["system"], cfg["module"], cfg["losses"]
    ghi = weather["ghi"].to_numpy(dtype=float)
    dhi = weather["dhi"].to_numpy(dtype=float)
    dni = beam_normal(ghi, dhi, sun.zenith)
    albedo = float(sysc["roof_albedo"])
    sky = sysc["sky_model"]

    ref = pvlib.irradiance.get_total_irradiance(
        tilt_deg, azimuth_deg, sun.zenith, sun.azimuth, dni, ghi, dhi,
        dni_extra=sun.dni_extra, albedo=albedo, model=sky,
    )
    poa_ref = _clean(ref["poa_global"])

    if layout is None:
        direct, sky_d, ground_d = (_clean(ref[k]) for k in ("poa_direct", "poa_sky_diffuse", "poa_ground_diffuse"))
    else:
        rows = infinite_sheds.get_irradiance_poa(
            tilt_deg, azimuth_deg, sun.zenith, sun.azimuth, layout.gcr,
            layout.row_centre_height_m, layout.pitch_m, ghi, dhi, dni, albedo,
            model=sky, dni_extra=sun.dni_extra,
        )
        direct, sky_d, ground_d = (_clean(rows[k]) for k in ("poa_direct", "poa_sky_diffuse", "poa_ground_diffuse"))
    poa_rows = direct + sky_d + ground_d

    aoi = pvlib.irradiance.aoi(tilt_deg, azimuth_deg, sun.zenith, sun.azimuth)
    iam_beam = _clean(pvlib.iam.physical(aoi))
    iam_diff = pvlib.iam.marion_diffuse(mod["iam_model"], tilt_deg)
    g_iam = direct * iam_beam + sky_d * float(iam_diff["sky"]) + ground_d * float(iam_diff["ground"])

    g_eff = g_iam * (1.0 - float(loss["soiling"]))

    tparams = pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][mod["temperature_model"]]
    t_cell = pvlib.temperature.sapm_cell(
        poa_rows, weather["temp_air"].to_numpy(dtype=float), weather["wind_speed"].to_numpy(dtype=float), **tparams
    )
    pdc_temp = _clean(pvlib.pvsystem.pvwatts_dc(g_eff, t_cell, W_PER_KWP, float(mod["gamma_pdc_per_c"])))

    p_mm = pdc_temp * (1.0 - float(loss["mismatch"]))
    p_wire = p_mm * (1.0 - float(loss["dc_wiring"]))
    other = (1.0 - float(loss["connections"])) * (1.0 - float(loss["lid"])) * (1.0 - float(loss["nameplate"]))
    pdc = p_wire * other

    pac0 = W_PER_KWP / float(sysc["dc_ac_ratio"])
    eta = float(sysc["eta_inv_nom"])
    pac = _clean(pvlib.inverter.pvwatts(pdc, pac0 / eta, eta_inv_nom=eta))

    series = (poa_ref, poa_rows, g_iam, g_eff, pdc_temp, p_mm, p_wire, pdc, pac)
    stages = {name: float(arr.sum()) / 1000.0 for name, arr in zip(STAGES, series)}
    ref_y = stages["reference"]
    names = list(STAGES)
    losses = {
        names[i]: (stages[names[i - 1]] - stages[names[i]]) / ref_y if ref_y > 0 else 0.0
        for i in range(1, len(names))
    }
    final = stages["inverter"]
    pac_s = pd.Series(pac, index=weather.index, name="pac_w_per_kwp")
    monthly = pac_s.groupby(weather.index.month).sum() / 1000.0
    monthly.index.name = "month"
    return Simulation(
        stages_kwh_per_kwp=stages,
        losses=losses,
        specific_yield=final,
        pr=final / ref_y if ref_y > 0 else 0.0,
        ghi_kwh_m2=float(ghi.sum()) / 1000.0,
        monthly_kwh_per_kwp=monthly,
        hourly_pac_w_per_kwp=pac_s,
        max_cell_temp_c=float(np.nanmax(t_cell)),
    )
