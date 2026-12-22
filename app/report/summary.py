"""Beginner-friendly plain-language summary builder (Page 8).

Strictly uses computed chart JSON values + approved-only knowledge base entries.
Never invents interpretations, dates, or predictions.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.engine.config import load_config
from app.engine.constants import PLANET_NAMES
from app.engine.divisions import deg_to_sign_dms
from app.engine.ephemeris import Ephemeris
from app.engine.knowledge import load_approved_entries


def _planet_name(key: str, lang: str) -> str:
    info = PLANET_NAMES.get(key)
    if not info:
        return key
    return info["mr"] if lang == "mr" else info["en"]


def build_summary_page_data(
    chart: dict[str, Any],
    shubhashubh: dict[str, Any],
    lang: str = "mr",
    today_iso: str | None = None,
) -> dict[str, Any]:
    """Compute a plain-language summary dict from an already calculated chart."""
    today = today_iso or date.today().isoformat()
    bmap = {b["key"]: b for b in chart.get("bodies", [])}
    moon = bmap.get("Moon")
    sun = bmap.get("Sun")
    asc = bmap.get("Asc")

    # Current Mahadasha & Antardasha
    current_dasha: dict[str, Any] | None = None
    for m in chart.get("dasha", {}).get("mahadashas", []):
        if m["start_iso"] <= today < m["end_iso"]:
            curr_a = None
            for a in m.get("antardashas", []):
                if a["start_iso"] <= today < a["end_iso"]:
                    curr_a = a
                    break
            current_dasha = {
                "maha_lord": _planet_name(m["lord"], lang),
                "maha_start": m["start_display"],
                "maha_end": m["end_display"],
                "antar_lord": _planet_name(curr_a["lord"], lang) if curr_a else "",
                "antar_start": curr_a["start_display"] if curr_a else "",
                "antar_end": curr_a["end_display"] if curr_a else "",
            }
            break

    # Current & next Sade Sati / Lahan Panoti
    ss_current: dict[str, Any] | None = None
    ss_next: dict[str, Any] | None = None
    for p in chart.get("sade_sati", {}).get("periods", []):
        if p["start_iso"] <= today <= p["end_iso"]:
            ss_current = {
                "label": p["label_mr"] if lang == "mr" else p["label_en"],
                "start": p["start_display"],
                "end": p["end_display"],
            }
        elif p["start_iso"] > today and ss_next is None:
            ss_next = {
                "label": p["label_mr"] if lang == "mr" else p["label_en"],
                "start": p["start_display"],
                "end": p["end_display"],
            }

    # Plain lists of notable technical traits
    retrograde = [
        _planet_name(b["key"], lang)
        for b in chart.get("bodies", [])
        if b.get("retrograde") and b["key"] not in ("Asc", "Mandi", "BhagyaSaham")
    ]
    vargottama = [
        _planet_name(k, lang)
        for k in chart.get("vargottama", [])
        if k in PLANET_NAMES
    ]
    pushkar = [
        _planet_name(b["key"], lang)
        for b in chart.get("bodies", [])
        if b.get("pushkar_navamsa") and b["key"] not in ("Asc", "Mandi", "BhagyaSaham")
    ]
    chalit_shifted = [
        {
            "name": _planet_name(b["key"], lang),
            "from_h": b.get("lagna_house"),
            "to_h": b.get("chalit_house"),
        }
        for b in chart.get("bodies", [])
        if b.get("chalit_shifted") and b["key"] not in ("Asc", "Mandi", "BhagyaSaham")
    ]

    # Approved-only knowledge notes matching this chart
    approved_notes: list[dict[str, str]] = []
    try:
        approved = load_approved_entries()
    except Exception:
        approved = []
    moon_en = (moon["rashi_en"].lower() if moon else "")
    asc_en = (asc["rashi_en"].lower() if asc else "")
    for e in approved:
        eid = e["id"].lower()
        include = False
        if eid.startswith("rashi_") and (moon_en in eid or (asc_en and asc_en in eid)):
            include = True
        elif "vargottama" in eid and vargottama:
            include = True
        elif "pushkar" in eid and pushkar:
            include = True
        elif "sade_sati" in eid and ss_current:
            include = True
        if include:
            approved_notes.append({
                "id": e["id"],
                "source": e["source"],
                "text": e["mr"] if lang == "mr" else e["en"],
            })

    # Optional reference Tropical (Western) Sun sign so beginners understand why Vedic differs
    tropical_sun = None
    jd_ut = chart.get("meta", {}).get("julian_day_ut")
    if jd_ut is not None:
        try:
            ep = Ephemeris(load_config())
            trop_lon, _ = ep.calc_body(float(jd_ut), "Sun", sidereal=False)
            td = deg_to_sign_dms(trop_lon)
            tropical_sun = td["rashi_mr"] if lang == "mr" else td["rashi_en"]
        except Exception:
            tropical_sun = None

    return {
        "time_unknown": bool(chart.get("meta", {}).get("time_unknown")),
        "moon_rashi": (moon["rashi_mr"] if lang == "mr" else moon["rashi_en"]) if moon else "—",
        "moon_rashi_lord": _planet_name(moon["rashi_lord"], lang) if moon else "—",
        "sun_rashi": (sun["rashi_mr"] if lang == "mr" else sun["rashi_en"]) if sun else "—",
        "tropical_sun_rashi": tropical_sun,
        "asc_rashi": (asc["rashi_mr"] if lang == "mr" else asc["rashi_en"]) if asc else None,
        "asc_rashi_lord": _planet_name(asc["rashi_lord"], lang) if asc else None,
        "nakshatra": (moon["nakshatra_mr"] if lang == "mr" else moon["nakshatra_en"]) if moon else "—",
        "pada": moon["pada"] if moon else "—",
        "nakshatra_lord": _planet_name(moon["nakshatra_lord"], lang) if moon else "—",
        "vara": chart["panchang"]["vara"]["mr" if lang == "mr" else "en"],
        "tithi": chart["panchang"]["tithi"]["current"]["mr" if lang == "mr" else "en"],
        "mulank": shubhashubh["mulank"],
        "bhagyank": shubhashubh["bhagyank"],
        "current_dasha": current_dasha,
        "ss_current": ss_current,
        "ss_next": ss_next,
        "retrograde": retrograde,
        "vargottama": vargottama,
        "pushkar": pushkar,
        "chalit_shifted": chalit_shifted,
        "approved_notes": approved_notes,
    }
