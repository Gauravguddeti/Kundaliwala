"""Tests for strict per-user kundali isolation and Neon Auth integration."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.engine.calculator import BirthInput, calculate_kundali
from app.web import app as web_app_mod
from app.web.db import delete_kundali, get_kundali, init_db, list_kundalis, save_kundali


def _make_sample_chart(name: str):
    b = BirthInput(name, "Male", 1992, 5, 10, 9, 15, 0, "Pune", 18.5204, 73.8567, "Asia/Kolkata")
    return calculate_kundali(b)


def test_db_strictly_isolates_kundalis_per_user(tmp_path):
    db_file = tmp_path / "iso.sqlite"
    init_db(db_file)
    p_a = {"name": "Alice Chart", "gender": "Female", "year": 1992, "month": 5, "day": 10, "hour": 9, "minute": 15, "second": 0, "time_unknown": False, "place_name": "Pune", "lat": 18.5204, "lon": 73.8567, "tz_name": "Asia/Kolkata"}
    p_b = dict(p_a, name="Bob Chart")

    id_a = save_kundali(p_a, _make_sample_chart("Alice Chart"), user_id="user_a", db_path=db_file)
    id_b = save_kundali(p_b, _make_sample_chart("Bob Chart"), user_id="user_b", db_path=db_file)

    assert [r["name"] for r in list_kundalis(user_id="user_a", db_path=db_file)] == ["Alice Chart"]
    assert [r["name"] for r in list_kundalis(user_id="user_b", db_path=db_file)] == ["Bob Chart"]

    # Cross-user read, delete, and update must fail!
    assert get_kundali(id_a, user_id="user_b", db_path=db_file) is None
    assert get_kundali(id_b, user_id="user_a", db_path=db_file) is None
    assert delete_kundali(id_a, user_id="user_b", db_path=db_file) is False
    try:
        save_kundali(p_b, _make_sample_chart("Hack"), record_id=id_a, user_id="user_b", db_path=db_file)
        assert False, "Expected PermissionError when editing another user's kundali"
    except PermissionError:
        pass

    # Owner can still delete their own
    assert delete_kundali(id_a, user_id="user_a", db_path=db_file) is True
    assert list_kundalis(user_id="user_a", db_path=db_file) == []
    assert len(list_kundalis(user_id="user_b", db_path=db_file)) == 1


def test_neon_auth_middleware_and_signup_login_flow(monkeypatch):
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "https://ep-test.neonauth.us-east-1.aws.neon.tech/neondb/auth")

    sessions = {
        "tok_alice": {"id": "neon_alice", "email": "alice@test.dev", "name": "Alice"},
        "tok_bob": {"id": "neon_bob", "email": "bob@test.dev", "name": "Bob"},
    }

    monkeypatch.setattr(web_app_mod, "neon_get_session", lambda ck, origin=None: sessions.get(ck))
    monkeypatch.setattr(
        web_app_mod,
        "neon_sign_in",
        lambda email, password, origin=None: (
            {"ok": True, "user": sessions["tok_alice"], "cookie_header": "tok_alice"}
            if email == "alice@test.dev" and password == "secret123"
            else {"ok": False, "error": "Invalid credentials"}
        ),
    )
    monkeypatch.setattr(
        web_app_mod,
        "neon_sign_up",
        lambda name, email, password, origin=None: {"ok": True, "user": sessions["tok_bob"], "cookie_header": "tok_bob"},
    )
    monkeypatch.setattr(web_app_mod, "neon_sign_out", lambda ck, origin=None: None)

    with TestClient(web_app_mod.app) as anon:
        # Unauthenticated redirects to /login; API returns 401
        r = anon.get("/", follow_redirects=False)
        assert r.status_code == 303 and "/login" in r.headers["location"]
        assert anon.get("/api/kundalis").status_code == 401
        assert anon.get("/signup").status_code == 200
        assert anon.get("/api/status").json()["auth_mode"] == "neon"

        # Alice signs in & creates a kundali
        assert anon.post("/login", data={"email": "alice@test.dev", "password": "secret123"}, follow_redirects=False).status_code == 303
        cr = anon.post("/api/kundali", json={
            "name": "Alice Private", "gender": "Female", "year": 1995, "month": 1, "day": 1,
            "hour": 10, "minute": 0, "second": 0, "time_unknown": False,
            "place_name": "Pune", "lat": 18.5204, "lon": 73.8567, "tz_name": "Asia/Kolkata",
        })
        assert cr.status_code == 200
        alice_id = cr.json()["id"]

        try:
            # Bob signs up in a separate client -> MUST NOT see or access Alice's kundali!
            with TestClient(web_app_mod.app) as bob:
                assert bob.post("/signup", data={"name": "Bob", "email": "bob@test.dev", "password": "password123"}, follow_redirects=False).status_code == 303
                assert bob.get("/api/kundalis").json()["items"] == []
                assert bob.get(f"/api/kundali/{alice_id}").status_code == 404
                assert bob.get(f"/kundali/{alice_id}").status_code == 404
                assert bob.delete(f"/api/kundali/{alice_id}").status_code == 404
                assert bob.post(f"/api/kundali/{alice_id}/chat", json={"question": "moon?", "lang": "en"}).status_code == 404
        finally:
            # Cleanup Alice's test record
            assert anon.delete(f"/api/kundali/{alice_id}").status_code == 200
            anon.post("/logout", follow_redirects=False)
