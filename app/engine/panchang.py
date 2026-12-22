"""Exact Panchang calculations (Tithi, Vara, Nakshatra, Yoga, Karana, Moon Rashi)."""
from __future__ import annotations

from typing import Any, Callable
from .constants import (
    CHARA_KARANAS,
    NAKSHATRAS,
    RASHIS,
    STHIRA_KARANAS,
    WEEKDAYS,
    YOGAS_27,
)
from .ephemeris import Ephemeris
from .timezone_utils import jd_ut_to_local_datetime


def _sun_moon_diff(ephem: Ephemeris, jd: float) -> float:
    sun_lon, _ = ephem.calc_body(jd, "Sun", sidereal=True)
    moon_lon, _ = ephem.calc_body(jd, "Moon", sidereal=True)
    return (moon_lon - sun_lon) % 360.0


def _sun_moon_sum(ephem: Ephemeris, jd: float) -> float:
    sun_lon, _ = ephem.calc_body(jd, "Sun", sidereal=True)
    moon_lon, _ = ephem.calc_body(jd, "Moon", sidereal=True)
    return (moon_lon + sun_lon) % 360.0


def _moon_lon(ephem: Ephemeris, jd: float) -> float:
    moon_lon, _ = ephem.calc_body(jd, "Moon", sidereal=True)
    return moon_lon % 360.0


def _bisect_crossing(
    fn: Callable[[float], float],
    target_deg: float,
    jd_start: float,
    jd_end: float,
    tol_days: float = 1e-6,  # ~0.086 seconds
) -> float:
    """Find JD where monotonic wrapped angle fn(jd) crosses target_deg."""
    def signed_err(jd: float) -> float:
        return ((fn(jd) - target_deg + 180.0) % 360.0) - 180.0

    lo, hi = jd_start, jd_end
    flo = signed_err(lo)
    fhi = signed_err(hi)
    # If already bracketed properly, bisect
    if flo == 0.0:
        return lo
    if fhi == 0.0:
        return hi
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if (hi - lo) < tol_days:
            return mid
        fmid = signed_err(mid)
        if (flo <= 0.0 and fmid >= 0.0) or (flo >= 0.0 and fmid <= 0.0):
            hi = mid
            fhi = fmid
        else:
            lo = mid
            flo = fmid
    return 0.5 * (lo + hi)


def _find_bracket(
    fn: Callable[[float], float],
    target_deg: float,
    jd_ref: float,
    direction: int,
    step_days: float,
    max_steps: int = 80,
) -> float:
    """Walk forward (direction=+1) or backward (-1) until target_deg is crossed."""
    def signed_err(jd: float) -> float:
        return ((fn(jd) - target_deg + 180.0) % 360.0) - 180.0

    jd_prev = jd_ref
    e_prev = signed_err(jd_prev)
    for _ in range(max_steps):
        jd_curr = jd_prev + direction * step_days
        e_curr = signed_err(jd_curr)
        # Detect real crossing near 0 (exclude ±180° wrap jump)
        if abs(e_prev - e_curr) < 180.0:
            if (e_prev <= 0.0 <= e_curr) or (e_curr <= 0.0 <= e_prev):
                a, b = (jd_prev, jd_curr) if jd_prev < jd_curr else (jd_curr, jd_prev)
                return _bisect_crossing(fn, target_deg, a, b)
        jd_prev, e_prev = jd_curr, e_curr
    raise RuntimeError(f"Could not bracket crossing for target {target_deg}° near JD {jd_ref}")


def _tithi_label(idx0: int) -> dict[str, Any]:
    """idx0 in 0..29."""
    if idx0 < 15:
        paksha_mr, paksha_en = "शुक्ल", "Shukla"
        num = idx0 + 1
    else:
        paksha_mr, paksha_en = "कृष्ण", "Krishna"
        num = idx0 - 14
    return {
        "index": idx0,
        "paksha_mr": paksha_mr,
        "paksha_en": paksha_en,
        "num": num,
        "mr": f"{paksha_mr} - {num}",
        "en": f"{paksha_en} {num}",
    }


def _karana_label(idx0: int) -> dict[str, Any]:
    """idx0 in 0..59 (60 half-tithis per lunar month)."""
    if idx0 in STHIRA_KARANAS:
        mr, en = STHIRA_KARANAS[idx0]
    else:
        mr, en = CHARA_KARANAS[(idx0 - 1) % 7]
    return {"index": idx0, "mr": mr, "en": en}


def _fmt_local(jd_ut: float, tz_name: str) -> dict[str, str]:
    dt = jd_ut_to_local_datetime(jd_ut, tz_name)
    return {
        "iso": dt.isoformat(),
        "date": dt.strftime("%d/%m/%Y"),
        "time": dt.strftime("%H:%M"),
        "time_sec": dt.strftime("%H:%M:%S"),
    }


def _build_span(
    fn: Callable[[float], float],
    idx0: int,
    count: int,
    span_deg: float,
    jd_ref: float,
    step_days: float,
    tz_name: str,
    label_fn: Callable[[int], dict[str, Any]],
) -> dict[str, Any]:
    idx0 = idx0 % count
    start_deg = (idx0 * span_deg) % 360.0
    end_deg = ((idx0 + 1) * span_deg) % 360.0
    # Find start strictly at/before jd_ref, end strictly at/after jd_ref
    jd_start = _find_bracket(fn, start_deg, jd_ref, -1, step_days)
    jd_end = _find_bracket(fn, end_deg, jd_ref, +1, step_days)
    lbl = label_fn(idx0)
    lbl.update({
        "start_jd": jd_start,
        "end_jd": jd_end,
        "start": _fmt_local(jd_start, tz_name),
        "end": _fmt_local(jd_end, tz_name),
    })
    return lbl


def _series(
    fn: Callable[[float], float],
    span_deg: float,
    count: int,
    jd_ref: float,
    step_days: float,
    tz_name: str,
    label_fn: Callable[[int], dict[str, Any]],
) -> dict[str, Any]:
    val = fn(jd_ref) % 360.0
    curr_idx = int(val // span_deg) % count
    curr = _build_span(fn, curr_idx, count, span_deg, jd_ref, step_days, tz_name, label_fn)
    # Previous ends at curr["start_jd"], Next starts at curr["end_jd"]
    prev_span = _build_span(
        fn, (curr_idx - 1) % count, count, span_deg,
        curr["start_jd"] - 0.001, step_days, tz_name, label_fn,
    )
    next_span = _build_span(
        fn, (curr_idx + 1) % count, count, span_deg,
        curr["end_jd"] + 0.001, step_days, tz_name, label_fn,
    )
    curr["is_current"] = True
    prev_span["is_current"] = False
    next_span["is_current"] = False
    return {
        "current": curr,
        "entries": [prev_span, curr, next_span],
    }


def compute_panchang(
    ephem: Ephemeris,
    jd_ut: float,
    tz_name: str,
    lat: float | None = None,
    lon: float | None = None,
    sunrise_mode: str = "disc_center_no_refraction",
) -> dict[str, Any]:
    """Compute complete Panchang (with prev/current/next spans) for a moment."""
    fn_diff = lambda jd: _sun_moon_diff(ephem, jd)
    fn_sum = lambda jd: _sun_moon_sum(ephem, jd)
    fn_moon = lambda jd: _moon_lon(ephem, jd)

    rashi_series = _series(
        fn_moon, 30.0, 12, jd_ut, 0.25, tz_name,
        lambda i: {"index": i, "mr": RASHIS[i]["mr"], "en": RASHIS[i]["en"]},
    )
    tithi_series = _series(
        fn_diff, 12.0, 30, jd_ut, 0.125, tz_name, _tithi_label
    )
    nakshatra_series = _series(
        fn_moon, 360.0 / 27.0, 27, jd_ut, 0.125, tz_name,
        lambda i: {
            "index": i,
            "mr": NAKSHATRAS[i]["mr"],
            "mr_short": NAKSHATRAS[i]["mr_short"],
            "en": NAKSHATRAS[i]["en"],
            "lord": NAKSHATRAS[i]["lord"],
        },
    )
    yoga_series = _series(
        fn_sum, 360.0 / 27.0, 27, jd_ut, 0.125, tz_name,
        lambda i: {"index": i, "mr": YOGAS_27[i][0], "en": YOGAS_27[i][1]},
    )
    karana_series = _series(
        fn_diff, 6.0, 60, jd_ut, 0.08, tz_name, _karana_label
    )

    # Sunrise-based Vara (weekday)
    local_dt = jd_ut_to_local_datetime(jd_ut, tz_name)
    cal_weekday = local_dt.weekday()
    sunrise_info = None
    vara_weekday = cal_weekday
    if lat is not None and lon is not None:
        # Search for sunrise starting 24h before birth, then pick latest sunrise <= jd_ut
        try:
            sr_prev = ephem.calc_sunrise_sunset(jd_ut - 1.5, lat, lon, mode=sunrise_mode, rise=True)
            sr_curr = ephem.calc_sunrise_sunset(sr_prev + 0.05, lat, lon, mode=sunrise_mode, rise=True)
            if sr_curr <= jd_ut:
                active_sr = sr_curr
                next_sr = ephem.calc_sunrise_sunset(sr_curr + 0.05, lat, lon, mode=sunrise_mode, rise=True)
            else:
                active_sr = sr_prev
                next_sr = sr_curr
            sr_dt = jd_ut_to_local_datetime(active_sr, tz_name)
            vara_weekday = sr_dt.weekday()
            # Sunset between active_sr and next_sr
            ss_jd = ephem.calc_sunrise_sunset(active_sr, lat, lon, mode=sunrise_mode, rise=False)
            sunrise_info = {
                "mode": sunrise_mode,
                "sunrise_jd": active_sr,
                "sunset_jd": ss_jd,
                "next_sunrise_jd": next_sr,
                "sunrise": _fmt_local(active_sr, tz_name),
                "sunset": _fmt_local(ss_jd, tz_name),
                "next_sunrise": _fmt_local(next_sr, tz_name),
            }
        except Exception:
            sunrise_info = None

    vara = dict(WEEKDAYS[vara_weekday])
    vara["calendar_weekday_mr"] = WEEKDAYS[cal_weekday]["mr"]
    vara["sunrise_based"] = sunrise_info is not None

    return {
        "vara": vara,
        "sunrise": sunrise_info,
        "rashi": rashi_series,
        "tithi": tithi_series,
        "nakshatra": nakshatra_series,
        "yoga": yoga_series,
        "karana": karana_series,
    }
