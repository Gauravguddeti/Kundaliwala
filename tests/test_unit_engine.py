"""Unit tests for core engine calculations, Section 0A knowledge/gate, and privacy."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
import yaml

from app.engine.calculator import BirthInput, calculate_kundali, to_chat_json
from app.engine.config import load_config
from app.engine.dasha import compute_vimshottari_dasha
from app.engine.divisions import is_pushkar_navamsa, navamsa_sign_index, navamsa_within_sign
from app.engine.ephemeris import Ephemeris, EphemerisError
from app.engine.gate import run_startup_gate
from app.engine.knowledge import generate_review_markdown, load_all_entries, load_approved_entries
from app.engine.sade_sati import compute_sade_sati_periods
from app.engine.timezone_utils import resolve_local_datetime


def test_dasha_balance_exact_start_and_mid_nakshatra():
    tz = ZoneInfo("Asia/Kolkata")
    dt = datetime(2000, 1, 1, 12, 0, tzinfo=tz)

    # Start of Ashwini (0°): Ketu 7 full years
    d0 = compute_vimshottari_dasha(0.0, dt, 365.25)
    assert d0["birth_dasha_lord"] == "Ketu"
    assert abs(d0["balance_years"] - 7.0) < 1e-9
    assert len(d0["mahadashas"]) == 9
    assert sum(m["years"] for m in d0["mahadashas"]) == 120
    assert all(len(m["antardashas"]) == 9 for m in d0["mahadashas"])

    # Exact midpoint of Rohini (3 * 13°20' + 6°40' = 46.6666667°): Moon half = 5 years
    mid_rohini = 3 * (360.0 / 27.0) + 0.5 * (360.0 / 27.0)
    d1 = compute_vimshottari_dasha(mid_rohini, dt, 365.25)
    assert d1["birth_dasha_lord"] == "Moon"
    assert abs(d1["balance_years"] - 5.0) < 1e-9


def test_navamsa_and_pushkar_navamsa_rules():
    # 0° Aries -> Navamsa Aries (0), not Pushkar
    assert navamsa_sign_index(0.5) == 0
    assert navamsa_within_sign(0.5) == 1
    assert is_pushkar_navamsa(0.5) is False

    # 21° Aries (7th navamsa of Fire sign) -> Libra (6), Pushkar
    assert navamsa_within_sign(21.0) == 7
    assert navamsa_sign_index(21.0) == 6
    assert is_pushkar_navamsa(21.0) is True

    # 2° Cancer (1st navamsa of Water sign) -> Cancer (3), Pushkar
    assert is_pushkar_navamsa(92.0) is True

    # 23°47'41" Libra (Air sign, 8th navamsa) -> Taurus (1), Pushkar
    assert is_pushkar_navamsa(180 + 23 + 47 / 60 + 41 / 3600) is True


def test_sade_sati_retrograde_reentry_preserves_exact_and_merged():
    ep = Ephemeris(load_config())
    jd = resolve_local_datetime(1987, 11, 25, 15, 35, 0, "Asia/Kolkata").julian_day_ut
    ss = compute_sade_sati_periods(ep, jd, moon_rashi_index=9, tz_name="Asia/Kolkata", years_ahead=40)
    # 2017 Sade Sati for Makar Moon has retrograde re-entry (26/01-21/06 and 26/10-29/03/2025)
    exact_2017 = [s for s in ss["exact_segments"] if s["start_display"].endswith("2017")]
    assert len(exact_2017) >= 2
    merged_2017 = [m for m in ss["periods"] if m["start_display"].endswith("2017")]
    assert len(merged_2017) == 1
    assert merged_2017[0]["merged_retrograde_count"] >= 2


def test_historical_timezones_and_pre_1950():
    # Pre-1942 Calcutta/Kolkata was still +05:30; wartime 1942-1945 was +06:30!
    r_1943 = resolve_local_datetime(1943, 6, 15, 12, 0, 0, "Asia/Kolkata")
    assert r_1943.utc_offset_str == "UTC+06:30"

    r_1930 = resolve_local_datetime(1930, 1, 15, 12, 0, 0, "Asia/Kolkata")
    assert r_1930.utc_offset_str == "UTC+05:30"

    # DST outside India (New York summer vs winter)
    ny_summer = resolve_local_datetime(2020, 7, 1, 12, 0, 0, "America/New_York")
    ny_winter = resolve_local_datetime(2020, 1, 1, 12, 0, 0, "America/New_York")
    assert ny_summer.utc_offset_str == "UTC-04:00"
    assert ny_winter.utc_offset_str == "UTC-05:00"


def test_unknown_birth_time_omits_lagna_and_houses():
    b = BirthInput(
        name="No Time",
        gender="",
        year=1990,
        month=5,
        day=10,
        hour=None,
        minute=None,
        place_name="Pune",
        lat=18.5204,
        lon=73.8567,
        tz_name="Asia/Kolkata",
        time_unknown=True,
    )
    chart = calculate_kundali(b)
    assert chart["meta"]["time_unknown"] is True
    assert chart["houses"] is None
    assert chart["charts"]["lagna"] is None
    assert chart["charts"]["chalit"] is None
    assert chart["charts"]["cusp"] is None
    assert all(body["key"] != "Asc" for body in chart["bodies"])
    assert chart["charts"]["chandra"] is not None


def test_missing_ephe_files_raises_error():
    cfg = load_config()
    cfg["ephemeris"]["path"] = "data/nonexistent_ephe_dir"
    with pytest.raises(EphemerisError):
        Ephemeris(cfg)


def test_knowledge_validator_and_draft_isolation(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump([{"id": "x1", "category": "invalid"}]), encoding="utf-8")
    _, errs = load_all_entries(tmp_path)
    assert errs

    good_dir = tmp_path / "good"
    good_dir.mkdir()
    (good_dir / "entries.yaml").write_text(
        yaml.safe_dump([
            {"id": "e1", "category": "rashi", "source": "Test", "approved": False, "mr": "मसुदा", "en": "Draft"},
            {"id": "e2", "category": "rashi", "source": "Test", "approved": True, "mr": "मंजूर", "en": "Approved"},
        ], allow_unicode=True),
        encoding="utf-8",
    )
    approved = load_approved_entries(good_dir)
    assert [e["id"] for e in approved] == ["e2"]
    md = generate_review_markdown(good_dir)
    assert "DRAFT (hidden)" in md and "APPROVED" in md


def test_startup_gate_disables_on_bad_knowledge(tmp_path):
    bad_dir = tmp_path / "kb"
    bad_dir.mkdir()
    (bad_dir / "broken.yaml").write_text("- id: only_id\n", encoding="utf-8")
    gate = run_startup_gate(knowledge_dir=bad_dir)
    assert gate["enabled"] is False
    assert any("Knowledge error" in r for r in gate["reasons"])


def test_chat_json_strips_all_pii():
    b = BirthInput(
        name="Secret Person Name",
        gender="Male",
        year=1992,
        month=8,
        day=14,
        hour=9,
        minute=30,
        place_name="Secret Village Pune",
        lat=18.5204,
        lon=73.8567,
        tz_name="Asia/Kolkata",
    )
    chart = calculate_kundali(b)
    safe = to_chat_json(chart)
    blob = str(safe)
    assert "Secret Person Name" not in blob
    assert "Secret Village" not in blob
    assert "14/08/1992" not in blob
    assert "1992" not in blob
    assert "09:30" not in blob
    assert "18.5204" not in blob
