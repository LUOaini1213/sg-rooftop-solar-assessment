from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib
import pytest

from sgsolar.config import load_config

SG_LAT, SG_LON = 1.35, 103.82


@pytest.fixture(scope="session")
def cfg() -> dict:
    return load_config()


def make_weather(days: int = 6, temp_air: float = 30.0, wind: float = 1.0, scale: float = 1.0) -> pd.DataFrame:
    """Hourly clear-sky weather for Singapore, irradiance valid at the half hour."""
    times = pd.date_range("2025-03-01", periods=24 * days, freq="h", tz="UTC")
    loc = pvlib.location.Location(SG_LAT, SG_LON, altitude=15)
    cs = loc.get_clearsky(times + pd.Timedelta(minutes=30), model="ineichen")
    cs.index = times
    return pd.DataFrame(
        {
            "ghi": cs["ghi"].to_numpy() * scale,
            "dni": cs["dni"].to_numpy() * scale,
            "dhi": cs["dhi"].to_numpy() * scale,
            "temp_air": np.full(len(times), temp_air),
            "wind_speed": np.full(len(times), wind),
        },
        index=times,
    )


@pytest.fixture(scope="session")
def weather() -> pd.DataFrame:
    return make_weather()


@pytest.fixture(scope="session")
def full_run():
    from sgsolar.pipeline import run

    return run()
