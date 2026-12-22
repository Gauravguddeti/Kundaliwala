"""Sade Sati and Lahan Panoti (Dhaiya) transit periods with retrograde re-entry."""
from __future__ import annotations

from typing import Any
from .ephemeris import Ephemeris
from .timezone_utils import jd_ut_to_local_datetime


def _saturn_sign(ephem: Ephemeris, jd_ut: float) -> int:
    lon, _ = ephem.calc_body(jd_ut, "Saturn", sidereal=True)
    return int(lon // 30.0) % 12


def _classify(sat_sign: int, moon_sign: int) -> str | None:
    rel = (sat_sign - moon_sign) % 12  # 0=1st, 1=2nd, 3=4th, 7=8th, 11=12th
    if rel in (11, 0, 1):
        return "sade_sati"
    if rel in (3, 7):
        return "lahan_panoti"
    return None


def _bisect_transition(
    ephem: Ephemeris,
    moon_sign: int,
    jd_lo: float,
    jd_hi: float,
    cls_lo: str | None,
) -> float:
    lo, hi = jd_lo, jd_hi
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if (hi - lo) < 1e-4:  # ~8.6 seconds
            return mid
        if _classify(_saturn_sign(ephem, mid), moon_sign) == cls_lo:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def compute_sade_sati_periods(
    ephem: Ephemeris,
    birth_jd: float,
    moon_rashi_index: int,
    tz_name: str,
    years_ahead: int = 100,
    step_days: float = 5.0,
    merge_retrograde_gap_days: float = 240.0,
) -> dict[str, Any]:
    """Compute both exact ingress segments and merged Sade Sati / Lahan Panoti spans.

    When Saturn briefly retrogrades out of a Sade Sati/Panoti zone and re-enters within
    `merge_retrograde_gap_days`, `merged_periods` joins them into a single span (matching
    standard Marathi Kundali reports), while `exact_segments` preserves every individual entry/exit.
    """
    end_jd = birth_jd + years_ahead * 365.25
    exact_segments: list[dict[str, Any]] = []

    jd_prev = birth_jd
    cls_prev = _classify(_saturn_sign(ephem, jd_prev), moon_rashi_index)
    active_cls = cls_prev
    active_start = jd_prev if active_cls is not None else None

    jd_curr = birth_jd + step_days
    while jd_curr <= end_jd:
        cls_curr = _classify(_saturn_sign(ephem, jd_curr), moon_rashi_index)
        if cls_curr != cls_prev:
            t = _bisect_transition(ephem, moon_rashi_index, jd_prev, jd_curr, cls_prev)
            if active_cls is not None and active_start is not None:
                exact_segments.append({
                    "type": active_cls,
                    "start_jd": active_start,
                    "end_jd": t,
                    "is_ongoing_at_birth": abs(active_start - birth_jd) < 1e-6,
                })
            active_cls = cls_curr
            active_start = t if cls_curr is not None else None
        jd_prev, cls_prev = jd_curr, cls_curr
        jd_curr += step_days

    if active_cls is not None and active_start is not None:
        exact_segments.append({
            "type": active_cls,
            "start_jd": active_start,
            "end_jd": end_jd,
            "is_ongoing_at_birth": abs(active_start - birth_jd) < 1e-6,
        })

    # Format exact segments
    formatted_exact = []
    for seg in exact_segments:
        s_dt = jd_ut_to_local_datetime(seg["start_jd"], tz_name)
        e_dt = jd_ut_to_local_datetime(seg["end_jd"], tz_name)
        formatted_exact.append({
            "type": seg["type"],
            "label_mr": "साडेसाती" if seg["type"] == "sade_sati" else "लहान पनोती",
            "label_en": "Sade Sati" if seg["type"] == "sade_sati" else "Lahan Panoti (Dhaiya)",
            "start_jd": seg["start_jd"],
            "end_jd": seg["end_jd"],
            "start_display": s_dt.strftime("%d/%m/%Y"),
            "end_display": e_dt.strftime("%d/%m/%Y"),
            "start_iso": s_dt.date().isoformat(),
            "end_iso": e_dt.date().isoformat(),
            "is_ongoing_at_birth": seg["is_ongoing_at_birth"],
        })

    # Merge retrograde re-entries of the same type within gap threshold
    merged: list[dict[str, Any]] = []
    for seg in formatted_exact:
        if (
            merged
            and merged[-1]["type"] == seg["type"]
            and (seg["start_jd"] - merged[-1]["end_jd"]) <= merge_retrograde_gap_days
        ):
            merged[-1]["end_jd"] = seg["end_jd"]
            merged[-1]["end_display"] = seg["end_display"]
            merged[-1]["end_iso"] = seg["end_iso"]
            merged[-1]["merged_retrograde_count"] += 1
        else:
            item = dict(seg)
            item["merged_retrograde_count"] = 1
            merged.append(item)

    return {
        "periods": merged,
        "exact_segments": formatted_exact,
        "merge_retrograde_gap_days": merge_retrograde_gap_days,
    }
