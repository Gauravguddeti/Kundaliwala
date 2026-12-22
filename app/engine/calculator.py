"""Main pure Kundali calculation engine entry point."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .avakahada import compute_avakahada, compute_ghat_chakra, compute_tarachakra
from .config import load_config
from .constants import PLANET_NAMES, RASHIS
from .dasha import compute_vimshottari_dasha
from .divisions import (
    baladi_avastha,
    compute_sripati_bhavas,
    deg_to_sign_dms,
    get_nakshatra_info,
    is_pushkar_navamsa,
    navamsa_sign_index,
    normalize_deg,
    planet_house_in_ranges,
)
from .ephemeris import Ephemeris
from .mandi import compute_mandi
from .panchang import compute_panchang
from .sade_sati import compute_sade_sati_periods
from .timezone_utils import resolve_local_datetime


CORE_PLANETS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
OUTER_PLANETS = ["Uranus", "Neptune", "Pluto"]


@dataclass
class BirthInput:
    name: str
    gender: str
    year: int
    month: int
    day: int
    hour: int | None
    minute: int | None
    second: float = 0.0
    place_name: str = ""
    lat: float | None = None
    lon: float | None = None
    tz_name: str = "Asia/Kolkata"
    time_unknown: bool = False
    fold: int = 0


def _build_body_record(
    key: str,
    lon_deg: float,
    speed_deg: float | None = None,
    compute_avastha: bool = True,
) -> dict[str, Any]:
    dms = deg_to_sign_dms(lon_deg)
    nak = get_nakshatra_info(lon_deg)
    d9_idx = navamsa_sign_index(lon_deg)
    retrograde = (speed_deg is not None and speed_deg < 0.0)
    if key in ("Rahu", "Ketu"):
        retrograde = True
    avastha = baladi_avastha(lon_deg) if compute_avastha and key != "Asc" else None
    pnames = PLANET_NAMES[key]
    return {
        "key": key,
        "name_mr": pnames["mr"],
        "name_mr_short": pnames["mr_short"],
        "name_en": pnames["en"],
        "retrograde": retrograde,
        "speed_deg_per_day": speed_deg,
        "rashi_index": dms["rashi_index"],
        "rashi_num": dms["rashi_num"],
        "rashi_mr": dms["rashi_mr"],
        "rashi_en": dms["rashi_en"],
        "rashi_lord": dms["rashi_lord"],
        "longitude": dms["longitude"],
        "deg_in_sign": dms["deg_in_sign"],
        "deg": dms["deg"],
        "min": dms["min"],
        "sec": dms["sec"],
        "dms": dms["dms"],
        "nakshatra_index": nak["nakshatra_index"],
        "nakshatra_mr": nak["nakshatra_mr"],
        "nakshatra_mr_short": nak["nakshatra_mr_short"],
        "nakshatra_en": nak["nakshatra_en"],
        "nakshatra_lord": nak["nakshatra_lord"],
        "pada": nak["pada"],
        "sub_lord": nak["sub_lord"],
        "avastha_mr": avastha["mr"] if avastha else "-",
        "avastha_en": avastha["en"] if avastha else "-",
        "navamsa_rashi_index": d9_idx,
        "navamsa_rashi_num": d9_idx + 1,
        "navamsa_rashi_mr": RASHIS[d9_idx]["mr"],
        "navamsa_rashi_en": RASHIS[d9_idx]["en"],
        "vargottama": d9_idx == dms["rashi_index"],
        "pushkar_navamsa": is_pushkar_navamsa(lon_deg),
    }


def calculate_kundali(birth: BirthInput, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute a complete, structured Janam Kundali dict from birth details."""
    config = cfg if cfg is not None else load_config()
    ephem = Ephemeris(config)

    if birth.time_unknown or birth.hour is None or birth.minute is None:
        # Use local noon for approximate planetary positions; NEVER produce lagna/houses
        hour_use, min_use, sec_use = 12, 0, 0.0
        time_unknown = True
    else:
        hour_use, min_use, sec_use = birth.hour, birth.minute, birth.second
        time_unknown = False

    resolved_dt = resolve_local_datetime(
        year=birth.year,
        month=birth.month,
        day=birth.day,
        hour=hour_use,
        minute=min_use,
        second=sec_use,
        tz_name=birth.tz_name,
        fold=birth.fold,
    )
    jd_ut = resolved_dt.julian_day_ut
    ayanamsa_deg = ephem.get_ayanamsa(jd_ut)

    # Bodies
    bodies: list[dict[str, Any]] = []
    body_map: dict[str, dict[str, Any]] = {}

    include_outer = bool(config.get("positions", {}).get("include_outer_planets", True))
    planet_keys = list(CORE_PLANETS) + (OUTER_PLANETS if include_outer else [])

    for key in planet_keys:
        lon, spd = ephem.calc_body(jd_ut, key, sidereal=True)
        rec = _build_body_record(key, lon, spd, compute_avastha=True)
        bodies.append(rec)
        body_map[key] = rec

    sunrise_mode = str(config.get("panchang", {}).get("sunrise_mode", "disc_center_no_refraction"))
    panchang = compute_panchang(
        ephem=ephem,
        jd_ut=jd_ut,
        tz_name=birth.tz_name,
        lat=birth.lat,
        lon=birth.lon,
        sunrise_mode=sunrise_mode,
    )

    # Houses, Lagna, Chalit, KP Cusps, Mandi — only when birth time & coords are known
    has_location = birth.lat is not None and birth.lon is not None
    houses_data: dict[str, Any] | None = None
    mandi_data: dict[str, Any] | None = None
    asc_record: dict[str, Any] | None = None
    lagna_kundali: list[dict[str, Any]] | None = None
    chalit_kundali: list[dict[str, Any]] | None = None
    cusp_kundali: list[dict[str, Any]] | None = None

    if not time_unknown and has_location:
        cusp_sys = str(config.get("houses", {}).get("cusp_system", "PLACIDUS"))
        placidus = ephem.calc_houses(jd_ut, float(birth.lat), float(birth.lon), system=cusp_sys)
        asc_lon = placidus["asc"]
        mc_lon = placidus["mc"]

        asc_record = _build_body_record("Asc", asc_lon, None, compute_avastha=False)
        bodies.insert(0, asc_record)
        body_map["Asc"] = asc_record

        # Sripati Chalit
        sripati_bhavas = compute_sripati_bhavas(asc_lon, mc_lon)
        sripati_starts = [b["start"]["longitude"] for b in sripati_bhavas]

        # KP Cusps (Placidus + Lahiri)
        kp_cusps = []
        placidus_starts = placidus["cusps"]
        for i, c_lon in enumerate(placidus_starts):
            dms = deg_to_sign_dms(c_lon)
            nak = get_nakshatra_info(c_lon)
            kp_cusps.append({
                "house": i + 1,
                "longitude": dms["longitude"],
                "rashi_index": dms["rashi_index"],
                "rashi_num": dms["rashi_num"],
                "rashi_mr": dms["rashi_mr"],
                "rashi_en": dms["rashi_en"],
                "dms": dms["dms"],
                "rashi_lord": dms["rashi_lord"],
                "nakshatra_lord": nak["nakshatra_lord"],
                "sub_lord": nak["sub_lord"],
                "nakshatra_mr": nak["nakshatra_mr"],
                "pada": nak["pada"],
            })

        # Assign houses for each body
        asc_rashi = asc_record["rashi_index"]
        for rec in bodies:
            lagna_house = ((rec["rashi_index"] - asc_rashi) % 12) + 1
            chalit_house = planet_house_in_ranges(rec["longitude"], sripati_starts)
            cusp_house = planet_house_in_ranges(rec["longitude"], placidus_starts)
            rec["lagna_house"] = lagna_house
            rec["chalit_house"] = chalit_house
            rec["cusp_house"] = cusp_house
            rec["chalit_shifted"] = (chalit_house != lagna_house) if rec["key"] != "Asc" else False

        # Mandi (if sunrise data available)
        if config.get("positions", {}).get("include_mandi", True) and panchang.get("sunrise"):
            mandi_mode = str(config.get("panchang", {}).get("mandi_mode", "mandi_saturn_part_start"))
            mandi_data = compute_mandi(
                ephem=ephem,
                birth_jd=jd_ut,
                lat=float(birth.lat),
                lon=float(birth.lon),
                tz_name=birth.tz_name,
                sunrise_info=panchang["sunrise"],
                vara_py_weekday=panchang["vara"]["py_weekday"],
                mode=mandi_mode,
            )
            mandi_rec = _build_body_record("Mandi", mandi_data["longitude"], None, compute_avastha=False)
            mandi_rec["lagna_house"] = ((mandi_rec["rashi_index"] - asc_rashi) % 12) + 1
            mandi_rec["chalit_house"] = planet_house_in_ranges(mandi_rec["longitude"], sripati_starts)
            mandi_rec["cusp_house"] = planet_house_in_ranges(mandi_rec["longitude"], placidus_starts)
            mandi_rec["chalit_shifted"] = False
            bodies.append(mandi_rec)
            body_map["Mandi"] = mandi_rec

            # Bhagya Saham (Lot of Fortune): Day = Asc + Moon - Sun; Night = Asc + Sun - Moon
            is_day = bool(mandi_data.get("is_day_birth", True))
            sun_lon = body_map["Sun"]["longitude"]
            moon_lon = body_map["Moon"]["longitude"]
            saham_lon = normalize_deg(asc_lon + moon_lon - sun_lon) if is_day else normalize_deg(asc_lon + sun_lon - moon_lon)
            saham_rec = _build_body_record("BhagyaSaham", saham_lon, None, compute_avastha=False)
            saham_rec["lagna_house"] = ((saham_rec["rashi_index"] - asc_rashi) % 12) + 1
            saham_rec["chalit_house"] = planet_house_in_ranges(saham_rec["longitude"], sripati_starts)
            saham_rec["cusp_house"] = planet_house_in_ranges(saham_rec["longitude"], placidus_starts)
            saham_rec["chalit_shifted"] = False
            bodies.append(saham_rec)
            body_map["BhagyaSaham"] = saham_rec

        houses_data = {
            "asc": asc_record,
            "mc_deg": mc_lon,
            "chalit_system": str(config.get("houses", {}).get("chalit_system", "SRIPATI")),
            "chalit_bhavas": sripati_bhavas,
            "cusp_system": cusp_sys,
            "kp_cusps": kp_cusps,
        }

        lagna_kundali = [{"house": h, "rashi_num": ((asc_rashi + h - 1) % 12) + 1, "bodies": []} for h in range(1, 13)]
        chalit_kundali = [{"house": h, "rashi_num": sripati_bhavas[h - 1]["mid"]["rashi_num"], "bodies": []} for h in range(1, 13)]
        cusp_kundali = [{"house": h, "rashi_num": kp_cusps[h - 1]["rashi_num"], "bodies": []} for h in range(1, 13)]
        for rec in bodies:
            if rec["key"] in ("Mandi", "BhagyaSaham"):
                continue
            lagna_kundali[rec["lagna_house"] - 1]["bodies"].append(rec["key"])
            chalit_kundali[rec["chalit_house"] - 1]["bodies"].append(rec["key"])
            cusp_kundali[rec["cusp_house"] - 1]["bodies"].append(rec["key"])

    # Chandra & Navamsa (D9) Kundalis (always computable from Moon/planet longitudes)
    moon_rec = body_map["Moon"]
    moon_rashi = moon_rec["rashi_index"]
    chandra_kundali = [{"house": h, "rashi_num": ((moon_rashi + h - 1) % 12) + 1, "bodies": []} for h in range(1, 13)]
    navamsa_base_rashi = asc_record["navamsa_rashi_index"] if asc_record else moon_rec["navamsa_rashi_index"]
    navamsa_kundali = [{"house": h, "rashi_num": ((navamsa_base_rashi + h - 1) % 12) + 1, "bodies": []} for h in range(1, 13)]
    for rec in bodies:
        if rec["key"] in ("Mandi", "BhagyaSaham"):
            continue
        ch_h = ((rec["rashi_index"] - moon_rashi) % 12) + 1
        d9_h = ((rec["navamsa_rashi_index"] - navamsa_base_rashi) % 12) + 1
        chandra_kundali[ch_h - 1]["bodies"].append(rec["key"])
        navamsa_kundali[d9_h - 1]["bodies"].append(rec["key"])

    vargottama = [rec["key"] for rec in bodies if rec.get("vargottama") and rec["key"] not in ("Mandi", "BhagyaSaham")]

    # Avakahada, Ghat Chakra, Tarachakra
    avakahada = compute_avakahada(
        moon_rashi_index=moon_rashi,
        moon_nakshatra_index=moon_rec["nakshatra_index"],
        current_yoga_mr=panchang["yoga"]["current"]["mr"],
        current_yoga_en=panchang["yoga"]["current"]["en"],
        current_karana_mr=panchang["karana"]["current"]["mr"],
        current_karana_en=panchang["karana"]["current"]["en"],
        moon_pada=moon_rec["pada"],
    )
    ghat_chakra = compute_ghat_chakra(moon_rashi)
    tarachakra = compute_tarachakra(moon_rec["nakshatra_index"])

    # Vimshottari Dasha
    year_len = float(config.get("dasha", {}).get("year_length_days", 365.25))
    dasha = compute_vimshottari_dasha(
        moon_lon_deg=moon_rec["longitude"],
        birth_local_dt=resolved_dt.local_dt,
        year_length_days=year_len,
    )

    # Sade Sati & Lahan Panoti
    ss_cfg = config.get("sade_sati", {})
    sade_sati = compute_sade_sati_periods(
        ephem=ephem,
        birth_jd=jd_ut,
        moon_rashi_index=moon_rashi,
        tz_name=birth.tz_name,
        years_ahead=int(ss_cfg.get("search_years_from_birth", 100)),
        step_days=max(0.25, float(ss_cfg.get("step_hours_coarse", 24)) / 24.0),
    )

    return {
        "meta": {
            "ayanamsa_name": ephem.ayanamsa_name,
            "ayanamsa_deg": ayanamsa_deg,
            "node_mode": ephem.node_mode,
            "ephe_verified": True,
            "time_unknown": time_unknown,
            "has_location": has_location,
            "julian_day_ut": jd_ut,
            "tz_name": resolved_dt.tz_name,
            "utc_offset_str": resolved_dt.utc_offset_str,
            "utc_offset_seconds": resolved_dt.utc_offset_seconds,
        },
        "input": {
            "name": birth.name,
            "gender": birth.gender,
            "date": f"{birth.day:02d}/{birth.month:02d}/{birth.year:04d}",
            "time": "Unknown" if time_unknown else f"{birth.hour:02d}:{birth.minute:02d}:{int(birth.second):02d}",
            "place_name": birth.place_name,
            "lat": birth.lat,
            "lon": birth.lon,
            "tz_name": birth.tz_name,
            "utc_offset_str": resolved_dt.utc_offset_str,
            "time_unknown": time_unknown,
        },
        "bodies": bodies,
        "houses": houses_data,
        "mandi": mandi_data,
        "charts": {
            "lagna": lagna_kundali,
            "chalit": chalit_kundali,
            "cusp": cusp_kundali,
            "chandra": chandra_kundali,
            "navamsa": navamsa_kundali,
        },
        "vargottama": vargottama,
        "panchang": panchang,
        "avakahada": avakahada,
        "ghat_chakra": ghat_chakra,
        "tarachakra": tarachakra,
        "dasha": dasha,
        "sade_sati": sade_sati,
    }


def to_chat_json(chart: dict[str, Any]) -> dict[str, Any]:
    """Strip ALL PII (name, birth date, birth time, place, exact calendar dates) for LLM chat."""
    from datetime import date
    today_iso = date.today().isoformat()

    current_maha = None
    current_antar = None
    for m in chart.get("dasha", {}).get("mahadashas", []):
        if m["start_iso"] <= today_iso < m["end_iso"]:
            current_maha = m["lord"]
            for a in m.get("antardashas", []):
                if a["start_iso"] <= today_iso < a["end_iso"]:
                    current_antar = a["lord"]
                    break
            break

    sade_sati_now = "none"
    for p in chart.get("sade_sati", {}).get("periods", []):
        if p["start_iso"] <= today_iso <= p["end_iso"]:
            sade_sati_now = p["type"]
            break

    safe_bodies = [
        {
            "body": b["key"],
            "rashi_en": b["rashi_en"],
            "rashi_mr": b["rashi_mr"],
            "deg_dms": b["dms"],
            "retrograde": b["retrograde"],
            "nakshatra_en": b["nakshatra_en"],
            "nakshatra_mr": b["nakshatra_mr"],
            "pada": b["pada"],
            "nakshatra_lord": b["nakshatra_lord"],
            "sub_lord": b["sub_lord"],
            "lagna_house": b.get("lagna_house"),
            "chalit_house": b.get("chalit_house"),
            "navamsa_rashi_en": b["navamsa_rashi_en"],
            "vargottama": b["vargottama"],
            "pushkar_navamsa": b["pushkar_navamsa"],
        }
        for b in chart.get("bodies", [])
    ]

    return {
        "ayanamsa": chart["meta"]["ayanamsa_name"],
        "node_mode": chart["meta"]["node_mode"],
        "time_unknown": chart["meta"]["time_unknown"],
        "bodies": safe_bodies,
        "vargottama": chart.get("vargottama", []),
        "current_period": {
            "mahadasha": current_maha,
            "antardasha": current_antar,
            "sade_sati_status": sade_sati_now,
        },
        "panchang_summary": {
            "vara_en": chart["panchang"]["vara"]["en"],
            "tithi_en": chart["panchang"]["tithi"]["current"]["en"],
            "nakshatra_en": chart["panchang"]["nakshatra"]["current"]["en"],
            "yoga_en": chart["panchang"]["yoga"]["current"]["en"],
            "karana_en": chart["panchang"]["karana"]["current"]["en"],
        },
    }
