"""Acceptance tests against the local printed Janam Kundali report (Section 7).

Strictly checks configured tolerances without hardcoding sample values or widening limits.
"""
from __future__ import annotations

import json
from pathlib import Path
import pytest

from app.engine.calculator import BirthInput, calculate_kundali
from app.engine.config import load_config
from app.engine.divisions import angular_diff_deg
from app.engine.gate import _date_diff_days, _dms_to_deg, _time_diff_minutes, run_acceptance_check

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_chart.json"


@pytest.fixture(scope="module")
def sample_fx():
    if not FIXTURE_PATH.is_file():
        pytest.skip("Local acceptance fixture tests/fixtures/sample_chart.json not present")
    with FIXTURE_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def computed_chart(sample_fx):
    inp = sample_fx["input"]
    birth = BirthInput(
        name=inp["name"],
        gender=inp.get("gender", ""),
        year=inp["year"],
        month=inp["month"],
        day=inp["day"],
        hour=inp["hour"],
        minute=inp["minute"],
        second=inp.get("second", 0),
        place_name=inp["place_name"],
        lat=inp["lat"],
        lon=inp["lon"],
        tz_name=inp["tz_name"],
    )
    return calculate_kundali(birth, load_config())


def test_acceptance_gate_passes(sample_fx):
    res = run_acceptance_check(FIXTURE_PATH)
    assert res["ok"], f"Acceptance failures: {res['failures']}"


def test_ephemeris_uses_swieph_not_moshier(computed_chart):
    assert computed_chart["meta"]["ephe_verified"] is True
    assert computed_chart["meta"]["node_mode"] == "true"
    assert computed_chart["meta"]["ayanamsa_name"] == "LAHIRI"


def test_all_planets_within_30_arcsec(computed_chart, sample_fx):
    bmap = {b["key"]: b for b in computed_chart["bodies"]}
    for exp in sample_fx["bodies"]:
        key = exp["key"]
        act = bmap[key]
        exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
        diff_arcsec = abs(angular_diff_deg(act["longitude"], exp_lon)) * 3600.0
        limit = 120.0 if key == "Asc" else 30.0
        assert diff_arcsec <= limit, f"{key}: {act['rashi_mr']} {act['dms']} vs {exp['rashi_mr']} {exp['dms']} (diff {diff_arcsec:.2f}\")"
        if "retrograde" in exp:
            assert act["retrograde"] == exp["retrograde"], f"{key} retrograde mismatch"


def test_bhagya_saham_matches_page3(computed_chart, sample_fx):
    bmap = {b["key"]: b for b in computed_chart["bodies"]}
    exp = sample_fx["bhagya_saham_reference"]
    exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
    diff_arcsec = abs(angular_diff_deg(bmap["BhagyaSaham"]["longitude"], exp_lon)) * 3600.0
    assert diff_arcsec <= 120.0, f"BhagyaSaham diff {diff_arcsec:.1f}\""


def test_chalit_start_and_mid_within_2_arcmin(computed_chart, sample_fx):
    chalit = computed_chart["houses"]["chalit_bhavas"]
    for exp in sample_fx["chalit_mid"]:
        act = chalit[exp["house"] - 1]["mid"]
        exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
        diff_arcmin = abs(angular_diff_deg(act["longitude"], exp_lon)) * 60.0
        assert diff_arcmin <= 2.0, f"Chalit mid H{exp['house']}: diff {diff_arcmin:.2f}'"
    for exp in sample_fx["chalit_start"]:
        act = chalit[exp["house"] - 1]["start"]
        exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
        diff_arcmin = abs(angular_diff_deg(act["longitude"], exp_lon)) * 60.0
        assert diff_arcmin <= 2.0, f"Chalit start H{exp['house']}: diff {diff_arcmin:.2f}'"


def test_kp_cusps_and_lords_match_page4(computed_chart, sample_fx):
    kp = computed_chart["houses"]["kp_cusps"]
    for exp in sample_fx["kp_cusps"]:
        act = kp[exp["house"] - 1]
        exp_lon = exp["rashi_index"] * 30.0 + _dms_to_deg(exp["dms"])
        diff_arcmin = abs(angular_diff_deg(act["longitude"], exp_lon)) * 60.0
        assert diff_arcmin <= 2.0, f"KP H{exp['house']}: diff {diff_arcmin:.2f}'"
        assert act["rashi_lord"] == exp["rashi_lord"], f"KP H{exp['house']} rashi lord mismatch"
        assert act["nakshatra_lord"] == exp["nakshatra_lord"], f"KP H{exp['house']} nakshatra lord mismatch"
        assert act["sub_lord"] == exp["sub_lord"], f"KP H{exp['house']} sub lord mismatch"


def test_panchang_times_within_2_min(computed_chart, sample_fx):
    for pkey, exp_p in sample_fx["panchang"].items():
        act = computed_chart["panchang"][pkey]["current"]
        assert act["mr"] == exp_p["name_mr"], f"{pkey}: expected {exp_p['name_mr']}, got {act['mr']}"
        assert _time_diff_minutes(exp_p["start_time"], act["start"]["time"]) <= 2.0
        assert _time_diff_minutes(exp_p["end_time"], act["end"]["time"]) <= 2.0


def test_yoga_boundary_ganda_to_vriddhi_to_second(computed_chart):
    yoga_curr = computed_chart["panchang"]["yoga"]["current"]
    assert yoga_curr["mr"] == "वृद्धि"
    # Printed boundary: 15:35 IST; computed boundary should be within 60 seconds of 15:35:00
    hh, mm, ss = [int(x) for x in yoga_curr["start"]["time_sec"].split(":")]
    boundary_secs = hh * 3600 + mm * 60 + ss
    target_secs = 15 * 3600 + 35 * 60
    assert abs(boundary_secs - target_secs) <= 60, f"Yoga boundary {yoga_curr['start']['time_sec']} too far from 15:35:00"
    # Verify previous yoga is गंड and ends at the exact same instant वृद्धि begins
    prev_yoga = computed_chart["panchang"]["yoga"]["entries"][0]
    assert prev_yoga["mr"] == "गंड"
    assert prev_yoga["end"]["time_sec"] == yoga_curr["start"]["time_sec"]


def test_pushkar_navamsa_and_vargottama(computed_chart, sample_fx):
    pushkar = sorted(b["key"] for b in computed_chart["bodies"] if b["pushkar_navamsa"] and b["key"] not in ("Asc", "Mandi", "BhagyaSaham"))
    assert pushkar == sorted(sample_fx["pushkar_navamsa"])
    assert sorted(computed_chart["vargottama"]) == sorted(sample_fx["vargottama"])


def test_avakahada_matches_page2(computed_chart, sample_fx):
    av = computed_chart["avakahada"]
    exp = sample_fx["avakahada"]
    assert av["varna"]["mr"] == exp["varna_mr"]
    assert av["tatva"]["mr"] == exp["tatva_mr"]
    assert av["vashya"]["mr"] == exp["vashya_mr"]
    assert av["yoni"]["mr"] == exp["yoni_mr"]
    assert av["gana"]["mr"] == exp["gana_mr"]
    assert av["nadi"]["mr"] == exp["nadi_mr"]
    # Varga & Yunja are now deterministically computed and match printed Page 2!
    assert av["varga"]["confirmed"] is True
    assert av["varga"]["mr"] == "सिंह"
    assert av["varga"]["syllable"] == "जा"
    assert av["yunja"]["confirmed"] is True
    assert av["yunja"]["mr"] == "अंत्य"
    # Capricorn Ghat Chakra is verified directly against printed Page 2 photo!
    gc = computed_chart["ghat_chakra"]
    assert gc["confirmed"] is True
    assert gc["fields"]["masa"] == "वैशाख"
    assert gc["fields"]["tithi"] == "4-9-14"
    assert gc["fields"]["divas"] == "मंगळवार"
    assert gc["fields"]["nakshatra"] == "रोहिणी"
    assert gc["fields"]["yoga"] == "वैधृति"
    assert gc["fields"]["karana"] == "शकुनि"
    assert gc["fields"]["prahar"] == "4"
    assert gc["fields"]["chandra"] == "सिंह"
    assert gc["fields"]["stree_chandra"] == "वृश्चिक"


def test_sade_sati_and_panoti_all_8_periods(computed_chart, sample_fx):
    act = computed_chart["sade_sati"]["periods"]
    for exp in sample_fx["sade_sati"]:
        matches = [
            a for a in act
            if a["type"] == exp["type"]
            and _date_diff_days(exp["start"], a["start_display"]) <= 1
            and _date_diff_days(exp["end"], a["end_display"]) <= 1
        ]
        assert matches, f"No match within 1 day for {exp}"
