"""Startup verification gate (Section 0A).

Runs Swiss Ephemeris verification, knowledge base validation, and local acceptance test
(if present). Disables kundali generation and exposes exact failure reasons if anything fails.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .calculator import BirthInput, calculate_kundali
from .config import PROJECT_ROOT, load_config
from .divisions import angular_diff_deg
from .ephemeris import Ephemeris, EphemerisError
from .knowledge import load_all_entries

DEFAULT_FIXTURE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "sample_chart.json"


def _dms_to_deg(dms: str) -> float:
    parts = [float(p) for p in dms.strip().split(":")]
    return parts[0] + parts[1] / 60.0 + (parts[2] if len(parts) > 2 else 0.0) / 3600.0


def _time_diff_minutes(expected_hhmm: str, actual_hhmm: str) -> float:
    eh, em = [int(x) for x in expected_hhmm.split(":")[:2]]
    ah, am = [int(x) for x in actual_hhmm.split(":")[:2]]
    diff = (ah * 60 + am) - (eh * 60 + em)
    # Handle midnight wrap
    if diff > 720:
        diff -= 1440
    elif diff < -720:
        diff += 1440
    return abs(diff)


def _date_diff_days(expected_dmy: str, actual_dmy: str) -> int:
    from datetime import datetime
    e = datetime.strptime(expected_dmy, "%d/%m/%Y").date()
    a = datetime.strptime(actual_dmy, "%d/%m/%Y").date()
    return abs((a - e).days)


def run_acceptance_check(
    fixture_path: Path | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare calculated chart against the local printed-report fixture."""
    config = cfg if cfg is not None else load_config()
    fpath = fixture_path if fixture_path is not None else DEFAULT_FIXTURE_PATH
    if not fpath.is_file():
        return {"present": False, "ok": True, "skipped_reason": "No local acceptance fixture found", "failures": []}

    with fpath.open("r", encoding="utf-8") as f:
        fx = json.load(f)

    tols = config.get("gate", {}).get("tolerances", {})
    planet_tol_arcsec = float(tols.get("planet_arcsec", 30.0))
    lagna_tol_arcmin = float(tols.get("lagna_cusp_arcmin", 2.0))
    time_tol_min = float(tols.get("panchang_time_minutes", 2.0))
    date_tol_days = int(tols.get("date_days", 1))

    inp = fx["input"]
    birth = BirthInput(
        name=inp.get("name", "Acceptance"),
        gender=inp.get("gender", ""),
        year=int(inp["year"]),
        month=int(inp["month"]),
        day=int(inp["day"]),
        hour=int(inp["hour"]),
        minute=int(inp["minute"]),
        second=float(inp.get("second", 0.0)),
        place_name=inp.get("place_name", ""),
        lat=float(inp["lat"]),
        lon=float(inp["lon"]),
        tz_name=inp.get("tz_name", "Asia/Kolkata"),
    )
    chart = calculate_kundali(birth, config)
    body_map = {b["key"]: b for b in chart["bodies"]}
    failures: list[str] = []
    diffs: list[dict[str, Any]] = []

    # Planets & Lagna
    for exp in fx.get("bodies", []):
        key = exp["key"]
        if key not in body_map:
            failures.append(f"Body {key} missing from computed chart")
            continue
        act = body_map[key]
        exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
        diff_deg = angular_diff_deg(act["longitude"], exp_lon)
        diff_arcsec = abs(diff_deg) * 3600.0
        limit_arcsec = (lagna_tol_arcmin * 60.0) if key in ("Asc", "Mandi") else planet_tol_arcsec
        ok = diff_arcsec <= limit_arcsec
        diffs.append({
            "item": key,
            "expected": f"{exp['rashi_mr']} {exp['dms']}",
            "actual": f"{act['rashi_mr']} {act['dms']}",
            "diff_arcsec": round(diff_arcsec, 2),
            "limit_arcsec": limit_arcsec,
            "ok": ok,
        })
        if not ok:
            failures.append(
                f"{key}: expected {exp['rashi_mr']} {exp['dms']}, got {act['rashi_mr']} {act['dms']} "
                f"(diff {diff_arcsec:.1f}\" > {limit_arcsec:.1f}\")"
            )
        if "retrograde" in exp and act["retrograde"] != exp["retrograde"]:
            failures.append(f"{key}: retrograde expected {exp['retrograde']}, got {act['retrograde']}")

    # Chalit Madhya
    if chart.get("houses"):
        chalit = chart["houses"]["chalit_bhavas"]
        for exp in fx.get("chalit_mid", []):
            h = exp["house"]
            act_m = chalit[h - 1]["mid"]
            exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
            diff_arcmin = abs(angular_diff_deg(act_m["longitude"], exp_lon)) * 60.0
            ok = diff_arcmin <= lagna_tol_arcmin
            diffs.append({
                "item": f"ChalitMid-{h}",
                "expected": f"{exp['rashi_mr']} {exp['dms']}",
                "actual": f"{act_m['rashi_mr']} {act_m['dms']}",
                "diff_arcmin": round(diff_arcmin, 2),
                "ok": ok,
            })
            if not ok:
                failures.append(f"Chalit mid H{h}: diff {diff_arcmin:.2f}' > {lagna_tol_arcmin}'")

        # KP Cusps
        kp = chart["houses"]["kp_cusps"]
        for exp in fx.get("kp_cusps", []):
            h = exp["house"]
            act_c = kp[h - 1]
            exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
            diff_arcmin = abs(angular_diff_deg(act_c["longitude"], exp_lon)) * 60.0
            ok = diff_arcmin <= lagna_tol_arcmin
            diffs.append({
                "item": f"KPCusp-{h}",
                "expected": f"{exp['rashi_mr']} {exp['dms']}",
                "actual": f"{act_c['rashi_mr']} {act_c['dms']}",
                "diff_arcmin": round(diff_arcmin, 2),
                "ok": ok,
            })
            if not ok:
                failures.append(f"KP cusp H{h}: diff {diff_arcmin:.2f}' > {lagna_tol_arcmin}'")

    # Panchang boundary times
    for pkey, exp_p in fx.get("panchang", {}).items():
        act_curr = chart["panchang"][pkey]["current"]
        if exp_p.get("name_mr") and act_curr["mr"] != exp_p["name_mr"]:
            failures.append(f"Panchang {pkey}: expected {exp_p['name_mr']}, got {act_curr['mr']}")
        if exp_p.get("start_time"):
            dt_min = _time_diff_minutes(exp_p["start_time"], act_curr["start"]["time"])
            if dt_min > time_tol_min:
                failures.append(f"Panchang {pkey} start: expected {exp_p['start_time']}, got {act_curr['start']['time']} (diff {dt_min}m)")
        if exp_p.get("end_time"):
            dt_min = _time_diff_minutes(exp_p["end_time"], act_curr["end"]["time"])
            if dt_min > time_tol_min:
                failures.append(f"Panchang {pkey} end: expected {exp_p['end_time']}, got {act_curr['end']['time']} (diff {dt_min}m)")

    # Sade Sati & Lahan Panoti dates
    act_ss = chart["sade_sati"]["periods"]
    for exp_ss in fx.get("sade_sati", []):
        matched = False
        for a in act_ss:
            if a["type"] != exp_ss["type"]:
                continue
            ds = _date_diff_days(exp_ss["start"], a["start_display"])
            de = _date_diff_days(exp_ss["end"], a["end_display"])
            if ds <= date_tol_days and de <= date_tol_days:
                matched = True
                break
        if not matched:
            failures.append(f"SadeSati {exp_ss['type']} {exp_ss['start']}-{exp_ss['end']} not matched within {date_tol_days}d")

    return {
        "present": True,
        "ok": len(failures) == 0,
        "failures": failures,
        "diffs": diffs,
    }


def run_startup_gate(
    cfg: dict[str, Any] | None = None,
    knowledge_dir: Path | None = None,
    fixture_path: Path | None = None,
) -> dict[str, Any]:
    """Run all Section 0A startup checks and return gate status."""
    config = cfg if cfg is not None else load_config()
    reasons: list[str] = []

    # 1. Swiss Ephemeris check
    ephe_status: dict[str, Any]
    try:
        ephem = Ephemeris(config)
        ephe_status = ephem.verify_available()
    except EphemerisError as exc:
        ephe_status = {"ok": False, "error": str(exc)}
        reasons.append(f"Ephemeris check failed: {exc}")

    # 2. Knowledge base schema check
    kb_entries, kb_errors = load_all_entries(knowledge_dir)
    if kb_errors:
        reasons.extend([f"Knowledge error: {e}" for e in kb_errors])

    # 3. Acceptance check (if configured)
    acc_status = {"present": False, "ok": True, "failures": []}
    if config.get("gate", {}).get("run_acceptance_on_startup", True) and ephe_status.get("ok"):
        acc_status = run_acceptance_check(fixture_path=fixture_path, cfg=config)
        if not acc_status["ok"]:
            reasons.extend([f"Acceptance check: {f}" for f in acc_status["failures"]])

    return {
        "enabled": len(reasons) == 0,
        "reasons": reasons,
        "ephemeris": ephe_status,
        "knowledge": {
            "total": len(kb_entries),
            "approved": sum(1 for e in kb_entries if e["approved"]),
            "errors": kb_errors,
        },
        "acceptance": acc_status,
    }
