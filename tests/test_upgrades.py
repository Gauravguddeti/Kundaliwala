"""Tests for speed/UX upgrades, Marathi city aliases, Gun Milan engine/routes, and UI."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.engine.calculator import BirthInput, calculate_kundali
from app.engine.geonames import normalize_place_query, search_places
from app.engine.gun_milan import _tara_half_score, _vashya_group, compute_gun_milan
from app.web import app as web_app_mod
from app.web import db as db_mod


def _chart(year: int, month: int, day: int, hour: int, minute: int, name: str = "T"):
    b = BirthInput(name, "Male", year, month, day, hour, minute, 0, "Pune", 18.5196, 73.8554, "Asia/Kolkata")
    return calculate_kundali(b)


def _synth_chart(rashi_idx: int, nak_idx: int, moon_deg_in_rashi: float = 5.0, mars_lagna_h: int | None = 1):
    moon_lon = rashi_idx * 30.0 + moon_deg_in_rashi
    return {
        "bodies": [
            {"key": "Moon", "rashi_index": rashi_idx, "nakshatra_index": nak_idx, "longitude": moon_lon, "pada": 1},
            {"key": "Mars", "rashi_index": (rashi_idx + 1) % 12, "lagna_house": mars_lagna_h},
        ]
    }


def test_marathi_city_aliases_and_ahilyanagar():
    assert normalize_place_query("पुणे") == "Pune"
    assert normalize_place_query("मुंबई") == "Mumbai"
    assert normalize_place_query("अहमदनगर") == "Ahilyanagar"
    assert normalize_place_query("अहिल्यानगर") == "Ahilyanagar"
    assert normalize_place_query("बारामती") == "Baramati"
    assert normalize_place_query("छत्रपती संभाजीनगर") == "Aurangabad"
    assert normalize_place_query("Pune") == "Pune"
    hits = search_places("पुणे", limit=3)
    if hits:  # places.sqlite present locally
        assert hits[0]["name"] == "Pune"
        ah = search_places("अहमदनगर", limit=3)
        assert any(p["name"] == "Ahilyanagar" and p["population"] > 100000 for p in ah)


def test_db_init_warm_start_skip(tmp_path):
    db_file = tmp_path / "warm.sqlite"
    key = str(db_file.resolve())
    db_mod._SQLITE_INITIALIZED_PATHS.discard(key)
    db_mod.init_db(db_file)
    assert key in db_mod._SQLITE_INITIALIZED_PATHS
    # Second call should be a no-op (even if file removed, guard skips DDL unless force=True)
    db_file.unlink()
    db_mod.init_db(db_file)
    assert not db_file.exists()
    db_mod.init_db(db_file, force=True)
    assert db_file.exists()


def test_gun_milan_tara_vashya_nadi_bhakoot_and_totals():
    # Tara rule: 3 (Vipat), 5 (Pratyari), 7 (Vadha) MUST be 0.0; others 1.5
    assert _tara_half_score(0, 0) == (1.5, 1)
    assert _tara_half_score(0, 1) == (1.5, 2)
    assert _tara_half_score(0, 2) == (0.0, 3)  # Vipat
    assert _tara_half_score(0, 3) == (1.5, 4)
    assert _tara_half_score(0, 4) == (0.0, 5)  # Pratyari
    assert _tara_half_score(0, 5) == (1.5, 6)
    assert _tara_half_score(0, 6) == (0.0, 7)  # Vadha
    assert _tara_half_score(0, 7) == (1.5, 8)
    assert _tara_half_score(0, 8) == (1.5, 9)

    # Vashya 15-degree split for Sagittarius (8) and Capricorn (9)
    assert _vashya_group(8 * 30 + 10) == 1  # Dhanu <15 -> Manava
    assert _vashya_group(8 * 30 + 20) == 0  # Dhanu >=15 -> Chatushpada
    assert _vashya_group(9 * 30 + 10) == 0  # Makar <15 -> Chatushpada
    assert _vashya_group(9 * 30 + 20) == 2  # Makar >=15 -> Jalachara

    # Same sign & nakshatra -> Nadi Dosha (0/8), Bhakoot (7/7), Gana (6/6), Maitri (5/5), Yoni (4/4), Tara (3/3), Vashya (2/2), Varna (1/1) = 28
    same = _synth_chart(0, 0)
    res_same = compute_gun_milan(same, same)
    by_k = {k["key"]: k["score"] for k in res_same["kootas"]}
    assert by_k["nadi"] == 0.0
    assert by_k["bhakoot"] == 7.0
    assert by_k["gana"] == 6.0
    assert by_k["maitri"] == 5.0
    assert by_k["yoni"] == 4.0
    assert by_k["tara"] == 3.0
    assert by_k["vashya"] == 2.0
    assert by_k["varna"] == 1.0
    assert res_same["total"] == 28.0
    assert any(d["key"] == "nadi" for d in res_same["doshas"])
    assert res_same["manglik"]["bride"]["is_manglik"] is True

    # Real charts: Bhakoot 6/8 triggers Bhakoot Dosha (Aries=0 vs Virgo=5 -> diff 5 = 6th house -> 0)
    c_aries = _synth_chart(0, 0, mars_lagna_h=3)   # Ashwini (Aadi Nadi)
    c_virgo = _synth_chart(5, 13, mars_lagna_h=None)  # Chitra (Madhya Nadi)
    res_68 = compute_gun_milan(c_aries, c_virgo)
    k68 = {k["key"]: k["score"] for k in res_68["kootas"]}
    assert k68["bhakoot"] == 0.0
    assert k68["nadi"] == 8.0
    assert any(d["key"] == "bhakoot" for d in res_68["doshas"])
    assert res_68["manglik"]["bride"]["is_manglik"] is False
    assert res_68["manglik"]["groom"]["known"] is False

    # Sum of kootas always equals total
    c1 = _chart(1992, 5, 10, 9, 15, "A")
    c2 = _chart(1994, 8, 22, 14, 30, "B")
    res_real = compute_gun_milan(c1, c2)
    assert res_real["total"] == round(sum(k["score"] for k in res_real["kootas"]), 1)
    assert 0.0 <= res_real["total"] <= 36.0
    # Marathi Graha Maitri should use Devanagari planet name
    maitri = next(k for k in res_real["kootas"] if k["key"] == "maitri")
    assert maitri["bride_mr"] != maitri["bride_en"]


def test_gun_milan_routes_enforce_user_isolation(monkeypatch):
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "https://ep-test.neonauth.us-east-1.aws.neon.tech/neondb/auth")
    sessions = {
        "tok_a": {"id": "gm_alice", "email": "a@test.dev", "name": "Alice"},
        "tok_b": {"id": "gm_bob", "email": "b@test.dev", "name": "Bob"},
    }
    monkeypatch.setattr(web_app_mod, "neon_get_session", lambda ck, origin=None: sessions.get(ck))
    monkeypatch.setattr(
        web_app_mod,
        "neon_sign_in",
        lambda email, password, origin=None: (
            {"ok": True, "user": sessions["tok_a"], "cookie_header": "tok_a"}
            if email == "a@test.dev"
            else {"ok": True, "user": sessions["tok_b"], "cookie_header": "tok_b"}
        ),
    )
    monkeypatch.setattr(web_app_mod, "neon_sign_out", lambda ck, origin=None: None)

    created_a = []
    created_b = []
    with TestClient(web_app_mod.app) as alice, TestClient(web_app_mod.app) as bob:
        alice.post("/login", data={"email": "a@test.dev", "password": "x"}, follow_redirects=False)
        bob.post("/login", data={"email": "b@test.dev", "password": "x"}, follow_redirects=False)
        try:
            for nm, yr in [("Alice1", 1993), ("Alice2", 1991)]:
                r = alice.post("/api/kundali", json={
                    "name": nm, "gender": "Female", "year": yr, "month": 4, "day": 15,
                    "hour": 8, "minute": 30, "second": 0, "time_unknown": False,
                    "place_name": "Pune, IN", "lat": 18.5196, "lon": 73.8554, "tz_name": "Asia/Kolkata",
                })
                assert r.status_code == 200
                created_a.append(r.json()["id"])

            rb = bob.post("/api/kundali", json={
                "name": "Bob1", "gender": "Male", "year": 1990, "month": 6, "day": 20,
                "hour": 10, "minute": 0, "second": 0, "time_unknown": False,
                "place_name": "Mumbai, IN", "lat": 19.0728, "lon": 72.8826, "tz_name": "Asia/Kolkata",
            })
            assert rb.status_code == 200
            created_b.append(rb.json()["id"])

            # Alice can match her own two charts
            ok_api = alice.post("/api/gun-milan", json={"bride_id": created_a[0], "groom_id": created_a[1]})
            assert ok_api.status_code == 200
            assert 0 <= ok_api.json()["result"]["total"] <= 36
            ok_html = alice.get(f"/gun-milan?lang=en&bride_id={created_a[0]}&groom_id={created_a[1]}")
            assert ok_html.status_code == 200
            assert "Total Score" in ok_html.text

            # Same-chart match rejected with 422
            same_api = alice.post("/api/gun-milan", json={"bride_id": created_a[0], "groom_id": created_a[0]})
            assert same_api.status_code == 422

            # Cross-user matching MUST return 404!
            assert alice.post("/api/gun-milan", json={"bride_id": created_a[0], "groom_id": created_b[0]}).status_code == 404
            assert bob.get(f"/gun-milan?bride_id={created_a[0]}&groom_id={created_a[1]}").status_code == 404
            assert bob.post("/api/gun-milan", json={"bride_id": created_a[0], "groom_id": created_b[0]}).status_code == 404
        finally:
            for cid in created_a:
                alice.delete(f"/api/kundali/{cid}")
            for cid in created_b:
                bob.delete(f"/api/kundali/{cid}")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_playwright_upgrades_mobile_and_desktop():
    from playwright.sync_api import sync_playwright

    port = _free_port()
    env = dict(os.environ)
    env["DATABASE_URL"] = ""
    env["NEON_AUTH_BASE_URL"] = ""
    env["APP_PIN"] = ""

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.web.app:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(Path(__file__).resolve().parent.parent),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        # Wait for server
        deadline = time.time() + 20
        import urllib.request
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"{base}/api/status", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.3)

        errors: list[str] = []
        created_ids: list[int] = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for vp in [{"width": 360, "height": 800}, {"width": 1366, "height": 768}]:
                ctx = browser.new_context(viewport=vp)
                page = ctx.new_page()
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)

                # Home page: quick-pick city chip
                page.goto(f"{base}/?lang=en", wait_until="networkidle")
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                assert not overflow, f"Home overflow at {vp}"
                pune_chip = page.locator(".city-chip", has_text="Pune")
                box = pune_chip.bounding_box()
                assert box and box["height"] >= 44, f"City chip too small: {box}"
                pune_chip.click()
                assert page.locator("#f-place-search").input_value() == "Pune, IN"
                assert page.locator("#f-lat").input_value() == "18.5196"
                assert page.locator("#f-lon").input_value() == "73.8554"

                if vp["width"] == 360:
                    # Create 2 charts once for testing Gun Milan & Report
                    for nm, dt in [("PW Bride", "1995-03-12"), ("PW Groom", "1992-07-24")]:
                        page.locator("#f-name").fill(nm)
                        page.locator("#f-dob").fill(dt)
                        pune_chip.click()
                        page.locator("#btn-submit").click()
                        page.wait_for_url("**/kundali/**")
                        cid = int(page.url.split("/kundali/")[1].split("?")[0])
                        created_ids.append(cid)
                        page.goto(f"{base}/?lang=en", wait_until="networkidle")

                # Report page: print selected pages + chat starter chips
                page.goto(f"{base}/kundali/{created_ids[0]}?lang=en", wait_until="networkidle")
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                assert not overflow, f"Report overflow at {vp}"
                page.locator("#print-picker summary").click()
                page.locator("#btn-print-summary").click()
                assert "print-skip" in (page.locator("#page-1").get_attribute("class") or "")
                assert "print-skip" not in (page.locator("#page-8").get_attribute("class") or "")
                page.locator("#btn-print-all").click()
                assert "print-skip" not in (page.locator("#page-1").get_attribute("class") or "")

                if vp["width"] == 360:
                    page.locator("#tab-btn-chat").click()
                starters = page.locator(".chat-starter")
                assert starters.count() == 4
                sbox = starters.first.bounding_box()
                assert sbox and sbox["height"] >= 44, f"Chat starter too small: {sbox}"

                # Gun Milan page
                page.goto(f"{base}/gun-milan?lang=en&bride_id={created_ids[0]}&groom_id={created_ids[1]}", wait_until="networkidle")
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                assert not overflow, f"Gun Milan overflow at {vp}"
                assert page.get_by_test_id("gm-score").is_visible()
                assert "36" in page.get_by_test_id("gm-score").inner_text()
                ctx.close()
            browser.close()

        assert not errors, f"Console/page errors: {errors}"
        # Cleanup
        import urllib.request
        for cid in created_ids:
            req = urllib.request.Request(f"{base}/api/kundali/{cid}", method="DELETE")
            urllib.request.urlopen(req, timeout=5)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
