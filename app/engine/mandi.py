"""Sunrise-based Mandi / Gulika calculation (configurable modes)."""
from __future__ import annotations

from typing import Any
from .ephemeris import Ephemeris
from .divisions import deg_to_sign_dms
from .timezone_utils import jd_ut_to_local_datetime

# Standard 1-indexed part of Saturn (out of 8) for each weekday (py_weekday: Mon=0..Sun=6)
# Day births: Sun=7, Mon=6, Tue=5, Wed=4, Thu=3, Fri=2, Sat=1
DAY_SATURN_PART = {6: 7, 0: 6, 1: 5, 2: 4, 3: 3, 4: 2, 5: 1}
# Night births: Sun=3, Mon=2, Tue=1, Wed=7, Thu=6, Fri=5, Sat=4
NIGHT_SATURN_PART = {6: 3, 0: 2, 1: 1, 2: 7, 3: 6, 4: 5, 5: 4}

# Classical Parashari Mandi ghatis (for standard 30-ghati day / night)
# Expressed as fraction of day/night length (ghati / 30)
MANDI_DAY_FRAC = {6: 26/30, 0: 22/30, 1: 18/30, 2: 14/30, 3: 10/30, 4: 6/30, 5: 2/30}
MANDI_NIGHT_FRAC = {6: 10/30, 0: 6/30, 1: 2/30, 2: 26/30, 3: 22/30, 4: 18/30, 5: 14/30}


def compute_mandi_jd(
    sunrise_jd: float,
    sunset_jd: float,
    next_sunrise_jd: float,
    birth_jd: float,
    vara_py_weekday: int,
    mode: str = "mandi_saturn_part_start",
) -> tuple[float, bool]:
    """Return (mandi_jd_ut, is_day_birth)."""
    is_day = sunrise_jd <= birth_jd < sunset_jd
    if is_day:
        start_jd = sunrise_jd
        duration = sunset_jd - sunrise_jd
        part = DAY_SATURN_PART[vara_py_weekday]
        mandi_frac = MANDI_DAY_FRAC[vara_py_weekday]
    else:
        start_jd = sunset_jd
        duration = next_sunrise_jd - sunset_jd
        part = NIGHT_SATURN_PART[vara_py_weekday]
        mandi_frac = MANDI_NIGHT_FRAC[vara_py_weekday]

    octant = duration / 8.0
    if mode in ("mandi_saturn_part_start", "gulika_saturn_part_start"):
        return start_jd + (part - 1) * octant, is_day
    if mode == "saturn_part_mid":
        return start_jd + (part - 0.5) * octant, is_day
    if mode == "saturn_part_end":
        return start_jd + part * octant, is_day
    if mode == "parashari_ghati":
        return start_jd + mandi_frac * duration, is_day
    raise ValueError(f"Unknown mandi mode: {mode}")


def compute_mandi(
    ephem: Ephemeris,
    birth_jd: float,
    lat: float,
    lon: float,
    tz_name: str,
    sunrise_info: dict[str, Any],
    vara_py_weekday: int,
    mode: str = "mandi_saturn_part_start",
) -> dict[str, Any]:
    """Compute Mandi longitude as the Ascendant at the Mandi instant."""
    mandi_jd, is_day = compute_mandi_jd(
        sunrise_jd=sunrise_info["sunrise_jd"],
        sunset_jd=sunrise_info["sunset_jd"],
        next_sunrise_jd=sunrise_info["next_sunrise_jd"],
        birth_jd=birth_jd,
        vara_py_weekday=vara_py_weekday,
        mode=mode,
    )
    h = ephem.calc_houses(mandi_jd, lat, lon, system="PLACIDUS")
    info = deg_to_sign_dms(h["asc"])
    info["mode"] = mode
    info["is_day_birth"] = is_day
    info["mandi_jd"] = mandi_jd
    info["mandi_local"] = jd_ut_to_local_datetime(mandi_jd, tz_name).strftime("%Y-%m-%d %H:%M:%S")
    return info
