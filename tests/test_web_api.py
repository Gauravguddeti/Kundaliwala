"""FastAPI endpoint tests for Phase 2 (offline search, historical TZ, CRUD, HTML, knowledge)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.web.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_startup_gate_status(client):
    res = client.get("/api/status")
    assert res.status_code == 200
    data = res.json()
    assert data["enabled"] is True, f"Gate failed: {data}"
    assert data["ephemeris"]["used_swieph"] is True


def test_offline_place_search_india_village_and_global(client):
    r1 = client.get("/api/places?q=Baramati")
    assert r1.status_code == 200
    items = r1.json()["results"]
    assert any(p["country_code"] == "IN" and "Baramati" in p["asciiname"] for p in items)

    r2 = client.get("/api/places?q=London")
    assert r2.status_code == 200
    assert any(p["country_code"] == "GB" for p in r2.json()["results"])


def test_resolve_tz_historical_offset(client):
    res = client.post("/api/resolve-tz", json={
        "year": 1943, "month": 6, "day": 15, "hour": 12, "minute": 0, "second": 0,
        "tz_name": "Asia/Kolkata",
    })
    assert res.status_code == 200
    assert res.json()["utc_offset_str"] == "UTC+06:30"


def test_kundali_crud_and_bilingual_report_and_knowledge(client):
    payload = {
        "name": "API Test Person",
        "gender": "Male",
        "year": 1987, "month": 11, "day": 25,
        "hour": 15, "minute": 35, "second": 0,
        "time_unknown": False,
        "place_name": "Pune, IN",
        "lat": 18.5109, "lon": 73.8723,
        "tz_name": "Asia/Kolkata",
    }
    cr = client.post("/api/kundali", json=payload)
    assert cr.status_code == 200
    rec_id = cr.json()["id"]

    try:
        # HTML Marathi & English report pages
        rmr = client.get(f"/kundali/{rec_id}?lang=mr")
        assert rmr.status_code == 200
        assert "पंचांग" in rmr.text
        assert "विंशोत्तरी महादशा व अंतर्दशा" in rmr.text
        assert "लग्न कुंडली" in rmr.text
        assert "वैशाख" in rmr.text  # verified Capricorn Ghat Chakra now shows!
        assert "kundali-svg" in rmr.text

        ren = client.get(f"/kundali/{rec_id}?lang=en")
        assert ren.status_code == 200
        assert "Panchang (Sidereal)" in ren.text
        assert "Lagna Chart (D1)" in ren.text
        assert "Vimshottari Mahadasha &amp; Antardasha" in ren.text or "Vimshottari Mahadasha & Antardasha" in ren.text

        # Update to unknown time -> lagna must disappear
        payload_unk = dict(payload, time_unknown=True, hour=None, minute=None)
        ur = client.put(f"/api/kundali/{rec_id}", json=payload_unk)
        assert ur.status_code == 200
        got = client.get(f"/api/kundali/{rec_id}")
        assert got.json()["chart"]["houses"] is None
        assert got.json()["chart"]["charts"]["lagna"] is None

        # Knowledge review page shows DRAFT entries cleanly
        rk = client.get("/knowledge?lang=mr")
        assert rk.status_code == 200
        assert "DRAFT" in rk.text
    finally:
        dr = client.delete(f"/api/kundali/{rec_id}")
        assert dr.status_code == 200
        assert client.get(f"/api/kundali/{rec_id}").status_code == 404
