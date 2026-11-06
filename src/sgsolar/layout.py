"""Row layout on a flat roof: design sun position, ground coverage ratio, capacity."""

from __future__ import annotations

import math
from dataclasses import dataclass

STC_IRRADIANCE_KW_M2 = 1.0  # 1000 W/m2 at standard test conditions


@dataclass(frozen=True)
class Layout:
    name: str
    tilt_deg: float
    azimuth_deg: float
    gcr: float  # module slant area per unit of usable roof area
    pitch_m: float
    row_centre_height_m: float
    design_profile_angle_deg: float


def sun_position(lat_deg: float, decl_deg: float, hour_angle_deg: float) -> tuple[float, float]:
    """Solar elevation and azimuth (deg; azimuth clockwise from north).

    Negative hour angles are mornings (sun east of the meridian).
    """
    lat, dec, ha = map(math.radians, (lat_deg, decl_deg, hour_angle_deg))
    sin_el = math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(ha)
    el = math.asin(max(-1.0, min(1.0, sin_el)))
    cos_az = (math.sin(dec) - math.sin(el) * math.sin(lat)) / (math.cos(el) * math.cos(lat))
    az = math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))
    if hour_angle_deg > 0:
        az = 360.0 - az
    return math.degrees(el), az


def profile_angle(elevation_deg: float, azimuth_deg: float, facing_deg: float) -> float:
    """Sun elevation projected onto the vertical plane normal to the rows (deg).

    Returns 90 when the sun is behind the rows (no front-row shading).
    """
    rel = math.cos(math.radians(azimuth_deg - facing_deg))
    if rel <= 0 or elevation_deg >= 90:
        return 90.0
    if elevation_deg <= 0:
        return 0.0
    return math.degrees(math.atan(math.tan(math.radians(elevation_deg)) / rel))


def unshaded_gcr(tilt_deg: float, profile_deg: float) -> float:
    """Largest GCR with no beam shading at the given profile angle.

    pitch / L = cos(tilt) + sin(tilt) / tan(profile)  ->  GCR = L / pitch.
    """
    if profile_deg <= 0:
        return 0.0
    b = math.radians(tilt_deg)
    return 1.0 / (math.cos(b) + math.sin(b) / math.tan(math.radians(profile_deg)))


def design_layout(name: str, tilt_deg: float, azimuth_deg: float, lat_deg: float, cfg: dict) -> Layout:
    rs = cfg["row_spacing"]
    mod = cfg["module"]
    profiles = []
    for ha in (-rs["design_hour_angle_deg"], rs["design_hour_angle_deg"]):
        el, az = sun_position(lat_deg, rs["design_declination_deg"], ha)
        profiles.append(profile_angle(el, az, azimuth_deg))
    phi = min(profiles)
    gcr = min(unshaded_gcr(tilt_deg, phi), rs["max_gcr"])
    pitch = mod["slant_length_m"] / gcr
    return Layout(name, tilt_deg, azimuth_deg, gcr, pitch, mod["row_centre_height_m"], phi)


def module_area_m2(usable_m2: float, gcr: float) -> float:
    return usable_m2 * gcr


def capacity_kwp(usable_m2: float, gcr: float, efficiency: float) -> float:
    """DC nameplate (kWp) = module area x efficiency x 1 kW/m2."""
    if usable_m2 < 0 or not 0 <= gcr <= 1 or not 0 < efficiency < 1:
        raise ValueError("invalid area, gcr or efficiency")
    return module_area_m2(usable_m2, gcr) * efficiency * STC_IRRADIANCE_KW_M2
