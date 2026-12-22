"""Tests for Phases 4 (Shubhashubh), 5 (Chatbot safety/verifier/fallback), and 6 (PIN & QR)."""
from __future__ import annotations

import yaml
import pytest
from fastapi.testclient import TestClient

from app.chat.providers import ProviderError
from app.chat.safety import detect_language, is_restricted_question, verify_llm_answer
from app.chat.service import ask_kundali_chat
from app.engine.calculator import BirthInput, calculate_kundali, to_chat_json
from app.report.shubhashubh import build_shubhashubh_page_data, compute_mulank_bhagyank
from app.web.app import app
from app.web.auth import make_qr_svg, sign_token


def _sample_chart():
    b = BirthInput(
        name="Private Name Here",
        gender="Male",
        year=1987, month=11, day=25,
        hour=15, minute=35, second=0,
        place_name="Secret Town",
        lat=18.5109, lon=73.8723,
        tz_name="Asia/Kolkata",
    )
    return calculate_kundali(b)


# ---------- Phase 4: Shubhashubh ----------
def test_mulank_and_bhagyank_math():
    assert compute_mulank_bhagyank(25, 11, 1987) == {"mulank": 7, "bhagyank": 7}
    assert compute_mulank_bhagyank(9, 9, 1999) == {"mulank": 9, "bhagyank": 1}


def test_shubhashubh_hides_draft_and_shows_approved(tmp_path):
    # Without ascendant: Mulank formula gives Auspicious Years; unverified rows remain unconfirmed!
    data_no_asc = build_shubhashubh_page_data(25, 11, 1987, lang="mr", asc_rashi_index=None)
    assert data_no_asc["mulank"] == 7
    assert data_no_asc["bhagyank"] == 7
    assert data_no_asc["approved"] is False
    by_key = {r["key"]: r for r in data_no_asc["rows"]}
    assert by_key["shubha_varsha"]["value"] == "25, 34, 43, 52, 61"
    assert by_key["shubha_varsha"]["confirmed"] is True
    assert by_key["mitrank"]["confirmed"] is False and "नियम निश्चित नाही" in by_key["mitrank"]["value"]
    assert by_key["shubha_ratna"]["confirmed"] is False

    # With Aries Ascendant (0): BPHS Lagna/9th-lord formula matches printed Page 7 photo!
    data_aries = build_shubhashubh_page_data(25, 11, 1987, lang="mr", asc_rashi_index=0)
    bk = {r["key"]: r for r in data_aries["rows"]}
    assert "गुरु" in bk["shubha_graha"]["value"] and "रवि" in bk["shubha_graha"]["value"] and "मंगळ" in bk["shubha_graha"]["value"]
    assert "शुक्र" in bk["ashubha_graha"]["value"] and "बुध" in bk["ashubha_graha"]["value"]
    assert "गुरुवार" in bk["shubha_divas"]["value"] and "मंगळवार" in bk["shubha_divas"]["value"]
    assert "मूंगा" in bk["shubha_ratna"]["value"]
    assert "पुखराज" in bk["bhagya_ratna"]["value"]
    assert "ताम्र" in bk["shubha_dhatu"]["value"]
    assert "दक्षिण" in bk["disha"]["value"]
    assert "मसूर" in bk["anna"]["value"]
    # Unverified draft YAML rows (e.g., mitrank) stay strictly hidden until approved
    assert bk["mitrank"]["confirmed"] is False

    # Approved custom YAML override takes priority cleanly
    fp = tmp_path / "shubh.yaml"
    fp.write_text(
        yaml.safe_dump({
            "meta": {"disclaimer_mr": "पारंपरिक मान्यता", "disclaimer_en": "Traditional belief"},
            "fields": [{"key": "mitrank", "mr": "मित्रांक", "en": "Friendly Numbers"}],
            "by_mulank": {
                7: {"source": "Approved test source", "approved": True, "values": {"mitrank": {"mr": "2, 1", "en": "2, 1"}}}
            },
        }, allow_unicode=True),
        encoding="utf-8",
    )
    data_ok = build_shubhashubh_page_data(25, 11, 1987, lang="mr", path=fp, approvals={})
    assert data_ok["approved"] is True
    assert data_ok["rows"][0]["value"] == "2, 1"
    assert data_ok["rows"][0]["confirmed"] is True


def test_avakahada_varga_yunja_and_approvals_overlay(tmp_path):
    from app.engine.avakahada import compute_ghat_chakra, compute_varga, compute_yunja
    from app.engine.knowledge import set_approval

    # Verified reference sample: Uttara Ashadha (index 20), pada 3 -> syllable जा -> च-वर्ग -> सिंह, Antya
    assert compute_yunja(0)["mr"] == "आद्य"
    assert compute_yunja(12)["mr"] == "मध्य"
    assert compute_yunja(20)["mr"] == "अंत्य"
    v = compute_varga(20, 3)
    assert v["syllable"] == "जा" and v["mr"] == "सिंह"

    # Approval toggle works without modifying YAML
    ap_file = tmp_path / "approvals.json"
    gc_draft = compute_ghat_chakra(0, lang="mr", approvals={})
    assert gc_draft["confirmed"] is False
    updated = set_approval("ghat:0", True, path=ap_file)
    gc_ok = compute_ghat_chakra(0, lang="mr", approvals=updated)
    assert gc_ok["confirmed"] is True and gc_ok["fields"]["masa"] == "कार्तिक"


# ---------- Phase 5: Chatbot Safety, PII Stripping, Verifier, Fallback ----------
def test_language_detection_and_safety_refusal():
    assert detect_language("माझी राशी कोणती?") == "mr"
    assert detect_language("What is my Moon sign?") == "en"
    assert is_restricted_question("When will I die?") is True
    assert is_restricted_question("माझा मृत्यू केव्हा होईल?") is True
    assert is_restricted_question("Should I invest in stock market?") is True
    assert is_restricted_question("What is my Ascendant sign?") is False


def test_output_verifier_blocks_hallucinations():
    chart = _sample_chart()
    safe = to_chat_json(chart)

    # Valid reply matching chart (Sun in Scorpio, 8°)
    ok, _ = verify_llm_answer("Your Sun is in Scorpio at 8°. This is a traditional belief.", safe)
    assert ok is True

    # Rejects calendar date
    ok, reason = verify_llm_answer("Your dasha began on 25/11/1987.", safe)
    assert ok is False and "unexpected_date" in reason

    # Rejects wrong degree
    ok, reason = verify_llm_answer("Your Sun is at 19°.", safe)
    assert ok is False and "unverified_degree" in reason

    # Rejects wrong sign for Sun (Sun is Scorpio, NOT Aries)
    ok, reason = verify_llm_answer("Your Sun is in Aries.", safe)
    assert ok is False and "rashi_mismatch" in reason


def test_chat_strips_pii_uses_approved_kb_and_provider_fallback(tmp_path):
    chart = _sample_chart()
    captured = {}

    class FailingGemini:
        name = "gemini"
        def generate(self, sys_p, user_p):
            raise ProviderError("HTTP 429 rate limit")

    class GoodGroq:
        name = "groq"
        def generate(self, sys_p, user_p):
            captured["user_p"] = user_p
            return "Your Moon is in Capricorn. (Traditional belief.)"

    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "rules.yaml").write_text(
        yaml.safe_dump([
            {"id": "draft_r", "category": "rashi", "source": "Draft", "approved": False, "mr": "मसुदा", "en": "Draft moon rule"},
            {"id": "appr_r", "category": "rashi", "source": "Book p.1", "approved": True, "mr": "मकर चंद्र नियम", "en": "Approved moon rule"},
        ], allow_unicode=True),
        encoding="utf-8",
    )

    res = ask_kundali_chat(
        "Tell me about my moon sign",
        chart,
        ui_lang="en",
        providers=[FailingGemini(), GoodGroq()],
        knowledge_dir=kb,
    )
    assert res["provider"] == "groq"
    assert res["verified"] is True
    assert [e["id"] for e in res["used_entries"]] == ["appr_r"]
    assert "Private Name Here" not in captured["user_p"]
    assert "Secret Town" not in captured["user_p"]
    assert "1987" not in captured["user_p"]
    assert "draft_r" not in captured["user_p"]


def test_chat_offline_and_hallucination_rejection():
    chart = _sample_chart()

    # Offline fallback (no providers)
    res_off = ask_kundali_chat("माझी चंद्र राशी?", chart, ui_lang="mr", providers=[])
    assert res_off["offline"] is True
    assert "मकर" in res_off["answer"]

    # Bad provider output -> rejected & replaced with safe fallback
    class HallucinatingProvider:
        name = "mock_bad"
        def generate(self, sys_p, user_p):
            return "Your Sun is in Aries at 19° on 12/05/2026."

    res_bad = ask_kundali_chat("Where is my Sun?", chart, ui_lang="en", providers=[HallucinatingProvider()])
    assert res_bad["verified"] is False
    assert res_bad["provider"] == "mock_bad_rejected"
    assert "Scorpio" in res_bad["answer"]


# ---------- Phase 6: PIN Protection, QR Code & Marathi Guide ----------
def test_qr_svg_generation():
    svg = make_qr_svg("http://192.168.1.10:8000/?lang=mr")
    assert "<svg" in svg and "<path" in svg


def test_pin_protection_flow_and_connect_guide(monkeypatch):
    monkeypatch.setenv("APP_PIN", "4321")
    with TestClient(app) as client:
        # Unauthenticated request redirects to /login
        r = client.get("/", follow_redirects=False)
        assert r.status_code == 303 and "/login" in r.headers["location"]

        # Unauthenticated API returns 401
        assert client.get("/api/kundalis").status_code == 401

        # Wrong PIN -> 401
        bad = client.post("/login?lang=mr", data={"pin": "0000"})
        assert bad.status_code == 401

        # Correct PIN -> sets session cookie & grants access
        ok = client.post("/login?lang=mr", data={"pin": "4321"}, follow_redirects=False)
        assert ok.status_code == 303
        assert client.get("/api/kundalis").status_code == 200

        # /connect & /guide load cleanly
        rc = client.get("/connect?lang=mr")
        assert rc.status_code == 200 and "<svg" in rc.text
        rg = client.get("/guide?lang=mr")
        assert rg.status_code == 200 and "start.bat" in rg.text

        # Internal PDF token bypass works without cookie
        anon = TestClient(app)
        tok = sign_token("pdf")
        assert anon.get(f"/?_pdf_tok={tok}").status_code == 200


def test_summary_page_data_uses_computed_facts_and_hides_drafts():
    from app.report.summary import build_summary_page_data
    chart = _sample_chart()
    shubh = build_shubhashubh_page_data(25, 11, 1987, lang="mr")
    s_mr = build_summary_page_data(chart, shubh, lang="mr", today_iso="2026-12-22")
    assert s_mr["moon_rashi"] == "मकर"
    assert s_mr["asc_rashi"] == "मेष"
    assert s_mr["mulank"] == 7 and s_mr["bhagyank"] == 7
    assert s_mr["current_dasha"]["maha_lord"] == "गुरु"
    assert s_mr["ss_current"] is None  # 2017-2025 Sade Sati already ended
    assert s_mr["ss_next"]["label"] == "लहान पनोती"
    assert s_mr["approved_notes"] == []  # draft_core.yaml entries are all approved: false
