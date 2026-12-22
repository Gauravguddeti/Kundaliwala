"""Formatting helpers, Navamsa (D9), Pushkar Navamsa, KP lords, and Baladi Avastha."""
from __future__ import annotations

from typing import Any
from .constants import (
    AVASTHA_MR,
    NAKSHATRAS,
    PUSHKAR_NAVAMSA_INDEX_BY_ELEMENT,
    RASHIS,
    VIMSHOTTARI_ORDER,
    VIMSHOTTARI_TOTAL_YEARS,
)

NAKSHATRA_SPAN_DEG = 360.0 / 27.0  # 13°20' = 13.333333...°
PADA_SPAN_DEG = 360.0 / 108.0      # 3°20' = 3.333333...°


def normalize_deg(deg: float) -> float:
    return deg % 360.0


def format_dms(deg_in_sign: float) -> str:
    """Format degrees within a sign as DD:MM:SS (rounded to nearest second)."""
    total_sec = int(round((deg_in_sign % 30.0) * 3600.0))
    if total_sec >= 30 * 3600:
        total_sec = 0
    d, rem = divmod(total_sec, 3600)
    m, s = divmod(rem, 60)
    return f"{d:02d}:{m:02d}:{s:02d}"


def deg_to_sign_dms(lon_deg: float) -> dict[str, Any]:
    lon = normalize_deg(lon_deg)
    rashi_idx = int(lon // 30.0) % 12
    deg_in_sign = lon - rashi_idx * 30.0
    # Avoid rounding to 30:00:00 inside current sign
    total_sec = int(round(deg_in_sign * 3600.0))
    if total_sec >= 30 * 3600:
        total_sec = 0
        rashi_idx = (rashi_idx + 1) % 12
    d, rem = divmod(total_sec, 3600)
    m, s = divmod(rem, 60)
    r = RASHIS[rashi_idx]
    return {
        "longitude": lon,
        "rashi_index": rashi_idx,
        "rashi_num": r["num"],
        "rashi_mr": r["mr"],
        "rashi_en": r["en"],
        "rashi_lord": r["lord"],
        "deg_in_sign": deg_in_sign,
        "deg": d,
        "min": m,
        "sec": s,
        "dms": f"{d:02d}:{m:02d}:{s:02d}",
    }


def kp_sub_lord(lon_deg: float) -> str:
    """Compute KP sub-lord using standard 120-year Vimshottari proportion."""
    lon = normalize_deg(lon_deg)
    nak_idx = int(lon // NAKSHATRA_SPAN_DEG) % 27
    offset_in_nak = lon - nak_idx * NAKSHATRA_SPAN_DEG
    start_lord_idx = nak_idx % 9
    acc = 0.0
    for i in range(9):
        lord_name, years = VIMSHOTTARI_ORDER[(start_lord_idx + i) % 9]
        span = NAKSHATRA_SPAN_DEG * (years / VIMSHOTTARI_TOTAL_YEARS)
        acc += span
        if offset_in_nak < acc or i == 8:
            return lord_name
    return VIMSHOTTARI_ORDER[(start_lord_idx + 8) % 9][0]


def get_nakshatra_info(lon_deg: float) -> dict[str, Any]:
    lon = normalize_deg(lon_deg)
    nak_idx = int(lon // NAKSHATRA_SPAN_DEG) % 27
    pada = int((lon % NAKSHATRA_SPAN_DEG) // PADA_SPAN_DEG) + 1
    if pada > 4:
        pada = 4
    nak = NAKSHATRAS[nak_idx]
    return {
        "nakshatra_index": nak_idx,
        "nakshatra_mr": nak["mr"],
        "nakshatra_mr_short": nak["mr_short"],
        "nakshatra_en": nak["en"],
        "nakshatra_lord": nak["lord"],
        "pada": pada,
        "sub_lord": kp_sub_lord(lon),
    }


def navamsa_sign_index(lon_deg: float) -> int:
    """Return 0-based D9 (Navamsa) rashi index."""
    lon = normalize_deg(lon_deg)
    pada_global = int(lon // PADA_SPAN_DEG) % 108
    return pada_global % 12


def navamsa_within_sign(lon_deg: float) -> int:
    """Return 1-indexed navamsa number (1..9) within the birth rashi."""
    lon = normalize_deg(lon_deg)
    deg_in_sign = lon % 30.0
    idx = int(deg_in_sign // PADA_SPAN_DEG) + 1
    return min(max(idx, 1), 9)


def is_pushkar_navamsa(lon_deg: float) -> bool:
    """True if longitude falls in a classical Pushkar Navamsa."""
    lon = normalize_deg(lon_deg)
    rashi_idx = int(lon // 30.0) % 12
    element = RASHIS[rashi_idx]["element"]
    nav_in_sign = navamsa_within_sign(lon)
    return nav_in_sign in PUSHKAR_NAVAMSA_INDEX_BY_ELEMENT[element]


def baladi_avastha(lon_deg: float) -> dict[str, str]:
    """Classical Baladi Avastha (odd vs even sign, 6° bands)."""
    lon = normalize_deg(lon_deg)
    rashi_idx = int(lon // 30.0) % 12
    deg_in_sign = lon % 30.0
    band = min(int(deg_in_sign // 6.0), 4)
    odd_order = ["Bala", "Kumara", "Yuva", "Vriddha", "Mrita"]
    even_order = list(reversed(odd_order))
    is_odd_sign = (rashi_idx % 2) == 0  # Aries=0 (odd 1st sign)
    key = odd_order[band] if is_odd_sign else even_order[band]
    return {"en": key, "mr": AVASTHA_MR[key]}


def compute_sripati_bhavas(asc: float, mc: float) -> list[dict[str, Any]]:
    """Compute 12 Sripati Bhavas (bhava madhya via Porphyry trisection, arambha = midpoint).

    Returns list of 12 dicts with `house` (1..12), `start` (arambha), `mid` (madhya).
    """
    def arc_cw(a: float, b: float) -> float:
        return (b - a) % 360.0

    ic = normalize_deg(mc + 180.0)
    dsc = normalize_deg(asc + 180.0)

    # Trisect the 4 quadrants in zodiacal order
    q1 = arc_cw(asc, ic) / 3.0    # houses 1 -> 4
    q2 = arc_cw(ic, dsc) / 3.0    # houses 4 -> 7
    q3 = arc_cw(dsc, mc) / 3.0    # houses 7 -> 10
    q4 = arc_cw(mc, asc) / 3.0    # houses 10 -> 1

    madhya = [
        normalize_deg(asc),
        normalize_deg(asc + q1),
        normalize_deg(asc + 2.0 * q1),
        normalize_deg(ic),
        normalize_deg(ic + q2),
        normalize_deg(ic + 2.0 * q2),
        normalize_deg(dsc),
        normalize_deg(dsc + q3),
        normalize_deg(dsc + 2.0 * q3),
        normalize_deg(mc),
        normalize_deg(mc + q4),
        normalize_deg(mc + 2.0 * q4),
    ]

    arambha = []
    for i in range(12):
        prev_m = madhya[(i - 1) % 12]
        curr_m = madhya[i]
        span = arc_cw(prev_m, curr_m)
        arambha.append(normalize_deg(prev_m + span / 2.0))

    bhavas = []
    for i in range(12):
        mid_info = deg_to_sign_dms(madhya[i])
        start_info = deg_to_sign_dms(arambha[i])
        bhavas.append({
            "house": i + 1,
            "start": start_info,
            "mid": mid_info,
        })
    return bhavas


def planet_house_in_ranges(lon_deg: float, starts: list[float]) -> int:
    """Determine 1-based house (1..12) given 12 ordered house-start longitudes."""
    lon = normalize_deg(lon_deg)
    for i in range(12):
        s = normalize_deg(starts[i])
        e = normalize_deg(starts[(i + 1) % 12])
        if s <= e:
            if s <= lon < e:
                return i + 1
        else:
            if lon >= s or lon < e:
                return i + 1
    return 1


def angular_diff_deg(a: float, b: float) -> float:
    """Smallest signed angular distance (a - b) in [-180, 180)."""
    return ((a - b + 180.0) % 360.0) - 180.0
