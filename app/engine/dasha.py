"""Vimshottari Mahadasha and Antardasha calculator (configurable year length)."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from .constants import NAKSHATRAS, VIMSHOTTARI_ORDER, VIMSHOTTARI_TOTAL_YEARS
from .divisions import NAKSHATRA_SPAN_DEG, normalize_deg


def compute_vimshottari_dasha(
    moon_lon_deg: float,
    birth_local_dt: datetime,
    year_length_days: float = 365.25,
) -> dict[str, Any]:
    """Compute full 120-year Vimshottari Mahadasha and Antardasha timeline."""
    moon = normalize_deg(moon_lon_deg)
    nak_idx = int(moon // NAKSHATRA_SPAN_DEG) % 27
    elapsed_in_nak = moon - nak_idx * NAKSHATRA_SPAN_DEG
    fraction_elapsed = elapsed_in_nak / NAKSHATRA_SPAN_DEG
    fraction_remaining = 1.0 - fraction_elapsed

    start_order_idx = nak_idx % 9
    first_lord, first_years = VIMSHOTTARI_ORDER[start_order_idx]
    balance_years = first_years * fraction_remaining
    elapsed_years = first_years * fraction_elapsed

    # Virtual start of the first Mahadasha (before birth)
    cursor = birth_local_dt - timedelta(days=elapsed_years * year_length_days)

    mahadashas: list[dict[str, Any]] = []
    for m_offset in range(9):
        lord, m_years = VIMSHOTTARI_ORDER[(start_order_idx + m_offset) % 9]
        m_start = cursor
        m_days = m_years * year_length_days
        m_end = m_start + timedelta(days=m_days)

        # Antardashas start with the Mahadasha lord
        a_start_idx = (start_order_idx + m_offset) % 9
        a_cursor = m_start
        antardashas: list[dict[str, Any]] = []
        for a_offset in range(9):
            a_lord, a_years = VIMSHOTTARI_ORDER[(a_start_idx + a_offset) % 9]
            a_duration_years = (m_years * a_years) / VIMSHOTTARI_TOTAL_YEARS
            a_end = a_cursor + timedelta(days=a_duration_years * year_length_days)
            antardashas.append({
                "lord": a_lord,
                "start_iso": a_cursor.date().isoformat(),
                "end_iso": a_end.date().isoformat(),
                "start_display": a_cursor.strftime("%d/%m/%Y"),
                "end_display": a_end.strftime("%d/%m/%Y"),
                "duration_years": round(a_duration_years, 6),
                "before_birth": a_end <= birth_local_dt,
            })
            a_cursor = a_end

        mahadashas.append({
            "lord": lord,
            "years": m_years,
            "start_iso": m_start.date().isoformat(),
            "end_iso": m_end.date().isoformat(),
            "start_display": m_start.strftime("%d/%m/%Y"),
            "end_display": m_end.strftime("%d/%m/%Y"),
            "is_birth_dasha": m_offset == 0,
            "antardashas": antardashas,
        })
        cursor = m_end

    # Human-readable balance Y/M/D (approximate calendar breakdown for display)
    bal_y = int(balance_years)
    rem_m = (balance_years - bal_y) * 12.0
    bal_m = int(rem_m)
    bal_d = int(round((rem_m - bal_m) * (year_length_days / 12.0)))

    return {
        "system": "vimshottari",
        "year_length_days": year_length_days,
        "moon_nakshatra_mr": NAKSHATRAS[nak_idx]["mr"],
        "moon_nakshatra_en": NAKSHATRAS[nak_idx]["en"],
        "birth_dasha_lord": first_lord,
        "balance_years": balance_years,
        "balance_ymd": {"years": bal_y, "months": bal_m, "days": bal_d},
        "mahadashas": mahadashas,
    }
