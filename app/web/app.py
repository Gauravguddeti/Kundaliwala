"""FastAPI web application for Kundaliwala (Phases 1-6 complete)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote
from zoneinfo import available_timezones

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.chat.service import ask_kundali_chat
from app.engine.avakahada import compute_avakahada, compute_ghat_chakra, load_approvals, load_ghat_chakra_table
from app.engine.calculator import BirthInput, calculate_kundali
from app.engine.config import load_config
from app.engine.constants import PLANET_NAMES, RASHIS
from app.engine.gate import run_startup_gate
from app.engine.geonames import search_places
from app.engine.gun_milan import compute_gun_milan
from app.engine.knowledge import load_all_entries, set_approval
from app.engine.timezone_utils import resolve_local_datetime
from app.report.i18n import get_lang, get_translations
from app.report.shubhashubh import build_shubhashubh_page_data, load_shubhashubh_yaml
from app.report.summary import build_summary_page_data
from app.report.svg_charts import render_north_indian_chart_svg
from app.web.auth import (
    COOKIE_NAME,
    detect_lan_ip,
    get_app_pin,
    is_pin_enabled,
    make_qr_svg,
    sign_token,
    verify_pin,
    verify_token,
)
from app.web.db import (
    DEFAULT_USER_ID,
    delete_kundali,
    get_kundali,
    init_db,
    is_postgres,
    list_kundalis,
    load_user_approvals,
    save_kundali,
    set_user_approval,
)
from app.web.neon_auth import (
    NEON_COOKIE_NAME,
    is_neon_auth_enabled,
    neon_get_session,
    neon_sign_in,
    neon_sign_out,
    neon_sign_up,
)
from app.web.pdf import render_url_to_pdf

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"

ALL_TIMEZONES = sorted(available_timezones())

GATE_STATUS: dict[str, Any] = {"enabled": False, "reasons": ["Startup gate not run yet"]}
APP_CONFIG: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global GATE_STATUS, APP_CONFIG
    APP_CONFIG = load_config()
    init_db()
    GATE_STATUS = run_startup_gate(cfg=APP_CONFIG)
    yield


app = FastAPI(title="Kundaliwala", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

PUBLIC_PREFIXES = ("/static/", "/login", "/signup", "/logout", "/api/status", "/favicon.ico")


def _current_user(request: Request) -> dict[str, Any]:
    return getattr(request.state, "user", None) or {"id": DEFAULT_USER_ID, "email": "", "name": ""}


def _current_uid(request: Request) -> str:
    return str(_current_user(request)["id"])


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    request.state.user = {"id": DEFAULT_USER_ID, "email": "", "name": ""}

    # 1. Neon Auth mode (multi-user per-account isolation!)
    if is_neon_auth_enabled():
        if any(path.startswith(p) for p in PUBLIC_PREFIXES):
            return await call_next(request)
        pdf_tok = request.query_params.get("_pdf_tok")
        pdf_uid = request.query_params.get("_pdf_uid")
        if pdf_tok and pdf_uid and verify_token(pdf_tok, purpose=f"pdf:{pdf_uid}"):
            request.state.user = {"id": pdf_uid, "email": "", "name": ""}
            return await call_next(request)
        cookie_hdr = request.cookies.get(NEON_COOKIE_NAME)
        user = neon_get_session(cookie_hdr, origin=str(request.base_url))
        if user:
            request.state.user = user
            resp = await call_next(request)
            resp.headers["Cache-Control"] = "private, no-store, max-age=0"
            resp.headers["Vary"] = "Cookie"
            return resp
        if path.startswith("/api/"):
            return Response(
                content='{"detail":"Authentication required"}',
                status_code=401,
                media_type="application/json",
            )
        lang = get_lang(request.query_params.get("lang"))
        return RedirectResponse(url=f"/login?lang={lang}", status_code=303)

    # 2. Local offline Wi-Fi PIN mode (when Neon Auth is not configured)
    if not is_pin_enabled():
        return await call_next(request)
    if any(path.startswith(p) for p in PUBLIC_PREFIXES):
        return await call_next(request)
    pdf_tok = request.query_params.get("_pdf_tok")
    if pdf_tok and verify_token(pdf_tok, purpose="pdf"):
        return await call_next(request)
    cookie_tok = request.cookies.get(COOKIE_NAME)
    if verify_token(cookie_tok, purpose="session"):
        return await call_next(request)
    if path.startswith("/api/"):
        return Response(
            content='{"detail":"PIN authentication required"}',
            status_code=401,
            media_type="application/json",
        )
    lang = get_lang(request.query_params.get("lang"))
    return RedirectResponse(url=f"/login?lang={lang}", status_code=303)


def _ensure_gate_open() -> None:
    if not GATE_STATUS.get("enabled", False):
        raise HTTPException(
            status_code=503,
            detail={
                "error": "gate_failed",
                "reasons": GATE_STATUS.get("reasons", ["Verification failed"]),
            },
        )


def _lord_display(lord_key: str, lang: str) -> str:
    info = PLANET_NAMES.get(lord_key)
    if not info:
        return lord_key
    return info["mr"] if lang == "mr" else info["en"]


class KundaliPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    gender: str = Field(default="", max_length=20)
    year: int = Field(..., ge=1800, le=2399)
    month: int = Field(..., ge=1, le=12)
    day: int = Field(..., ge=1, le=31)
    hour: int | None = Field(default=None, ge=0, le=23)
    minute: int | None = Field(default=None, ge=0, le=59)
    second: float = Field(default=0.0, ge=0.0, lt=60.0)
    time_unknown: bool = False
    place_name: str = Field(..., min_length=1, max_length=200)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    tz_name: str = Field(default="Asia/Kolkata", min_length=1, max_length=80)


class ResolveTzPayload(BaseModel):
    year: int = Field(..., ge=1800, le=2399)
    month: int = Field(..., ge=1, le=12)
    day: int = Field(..., ge=1, le=31)
    hour: int = Field(default=12, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)
    second: float = Field(default=0.0, ge=0.0, lt=60.0)
    tz_name: str = Field(default="Asia/Kolkata")


class ChatPayload(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    lang: str = Field(default="mr")


class ApprovalPayload(BaseModel):
    key: str = Field(..., min_length=3, max_length=120)
    approved: bool


class GunMilanPayload(BaseModel):
    bride_id: int
    groom_id: int


def _compute_from_payload(payload: KundaliPayload) -> dict[str, Any]:
    if not payload.time_unknown and (payload.hour is None or payload.minute is None):
        raise HTTPException(status_code=422, detail="Birth hour and minute are required unless time is unknown.")
    birth = BirthInput(
        name=payload.name.strip(),
        gender=payload.gender.strip(),
        year=payload.year,
        month=payload.month,
        day=payload.day,
        hour=None if payload.time_unknown else payload.hour,
        minute=None if payload.time_unknown else payload.minute,
        second=0.0 if payload.time_unknown else payload.second,
        place_name=payload.place_name.strip(),
        lat=payload.lat,
        lon=payload.lon,
        tz_name=payload.tz_name.strip(),
        time_unknown=payload.time_unknown,
    )
    try:
        return calculate_kundali(birth, APP_CONFIG or load_config())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, lang: str = "mr"):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    tmpl = "auth.html" if is_neon_auth_enabled() else "login.html"
    return templates.TemplateResponse(
        request=request,
        name=tmpl,
        context={
            "lang": lcode,
            "t": t,
            "mode": "login",
            "gate": GATE_STATUS,
            "error": None,
            "current_user": None,
            "switch_url": f"/login?lang={t['lang_switch_code']}",
        },
    )


@app.post("/login", response_class=HTMLResponse)
async def login_submit(
    request: Request,
    pin: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    lang: str = "mr",
):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    if is_neon_auth_enabled():
        res = neon_sign_in(email=email, password=password, origin=str(request.base_url))
        if res["ok"] and res.get("cookie_header"):
            resp = RedirectResponse(url=f"/?lang={lcode}", status_code=303)
            resp.set_cookie(
                key=NEON_COOKIE_NAME,
                value=res["cookie_header"],
                httponly=True,
                samesite="lax",
                secure=(request.url.scheme == "https"),
                max_age=60 * 60 * 24 * 30,
            )
            return resp
        return templates.TemplateResponse(
            request=request,
            name="auth.html",
            status_code=401,
            context={
                "lang": lcode,
                "t": t,
                "mode": "login",
                "gate": GATE_STATUS,
                "error": res.get("error") or ("चुकीचा ईमेल किंवा पासवर्ड." if lcode == "mr" else "Invalid email or password."),
                "current_user": None,
                "switch_url": f"/login?lang={t['lang_switch_code']}",
            },
        )

    if verify_pin(pin):
        resp = RedirectResponse(url=f"/?lang={lcode}", status_code=303)
        resp.set_cookie(
            key=COOKIE_NAME,
            value=sign_token("session"),
            httponly=True,
            samesite="lax",
            max_age=60 * 60 * 24 * 30,
        )
        return resp
    err = "चुकीचा PIN. कृपया पुन्हा प्रयत्न करा." if lcode == "mr" else "Incorrect PIN. Please try again."
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        status_code=401,
        context={
            "lang": lcode,
            "t": t,
            "gate": GATE_STATUS,
            "error": err,
            "current_user": None,
            "switch_url": f"/login?lang={t['lang_switch_code']}",
        },
    )


@app.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request, lang: str = "mr"):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    if not is_neon_auth_enabled():
        return RedirectResponse(url=f"/login?lang={lcode}", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="auth.html",
        context={
            "lang": lcode,
            "t": t,
            "mode": "signup",
            "gate": GATE_STATUS,
            "error": None,
            "current_user": None,
            "switch_url": f"/signup?lang={t['lang_switch_code']}",
        },
    )


@app.post("/signup", response_class=HTMLResponse)
async def signup_submit(
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    lang: str = "mr",
):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    if not is_neon_auth_enabled():
        return RedirectResponse(url=f"/login?lang={lcode}", status_code=303)
    if len(password) < 8 or not email.strip() or not name.strip():
        return templates.TemplateResponse(
            request=request,
            name="auth.html",
            status_code=422,
            context={
                "lang": lcode,
                "t": t,
                "mode": "signup",
                "gate": GATE_STATUS,
                "error": "कृपया नाव, वैध ईमेल आणि किमान ८ अक्षरांचा पासवर्ड भरा." if lcode == "mr" else "Please enter name, valid email, and a password of at least 8 characters.",
                "current_user": None,
                "switch_url": f"/signup?lang={t['lang_switch_code']}",
            },
        )
    res = neon_sign_up(name=name, email=email, password=password, origin=str(request.base_url))
    if res["ok"] and res.get("cookie_header"):
        resp = RedirectResponse(url=f"/?lang={lcode}", status_code=303)
        resp.set_cookie(
            key=NEON_COOKIE_NAME,
            value=res["cookie_header"],
            httponly=True,
            samesite="lax",
            secure=(request.url.scheme == "https"),
            max_age=60 * 60 * 24 * 30,
        )
        return resp
    if res["ok"]:
        # Some auth configs require signing in explicitly or email verification
        return RedirectResponse(url=f"/login?lang={lcode}", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="auth.html",
        status_code=400,
        context={
            "lang": lcode,
            "t": t,
            "mode": "signup",
            "gate": GATE_STATUS,
            "error": res.get("error") or "Signup failed.",
            "current_user": None,
            "switch_url": f"/signup?lang={t['lang_switch_code']}",
        },
    )


@app.post("/logout")
async def logout_submit(request: Request, lang: str = "mr"):
    lcode = get_lang(lang)
    if is_neon_auth_enabled():
        neon_sign_out(request.cookies.get(NEON_COOKIE_NAME), origin=str(request.base_url))
    resp = RedirectResponse(url=f"/login?lang={lcode}", status_code=303)
    resp.delete_cookie(NEON_COOKIE_NAME)
    resp.delete_cookie(COOKIE_NAME)
    return resp


@app.get("/api/status")
async def api_status():
    return {
        **GATE_STATUS,
        "db_backend": "postgres" if is_postgres() else "sqlite",
        "auth_mode": "neon" if is_neon_auth_enabled() else ("pin" if is_pin_enabled() else "open"),
    }


@app.get("/api/places")
async def api_places(q: str = Query("", min_length=0), limit: int = Query(15, ge=1, le=50)):
    results = search_places(q, limit=limit)
    return {"query": q, "results": results, "attribution": "GeoNames (CC-BY 4.0)"}


@app.post("/api/resolve-tz")
async def api_resolve_tz(payload: ResolveTzPayload):
    try:
        res = resolve_local_datetime(
            payload.year, payload.month, payload.day,
            payload.hour, payload.minute, payload.second,
            payload.tz_name.strip(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "tz_name": res.tz_name,
        "utc_offset_str": res.utc_offset_str,
        "utc_offset_seconds": res.utc_offset_seconds,
        "local_iso": res.local_dt.isoformat(),
        "utc_iso": res.utc_dt.isoformat(),
    }


@app.get("/api/kundalis")
async def api_list_kundalis(request: Request):
    return {"items": list_kundalis(user_id=_current_uid(request))}


@app.post("/api/kundali")
async def api_create_kundali(request: Request, payload: KundaliPayload):
    _ensure_gate_open()
    chart = _compute_from_payload(payload)
    rec_id = save_kundali(payload.model_dump(), chart, user_id=_current_uid(request))
    return {"id": rec_id, "name": payload.name, "utc_offset_str": chart["meta"]["utc_offset_str"]}


@app.get("/api/kundali/{record_id}")
async def api_get_kundali(request: Request, record_id: int):
    rec = get_kundali(record_id, user_id=_current_uid(request))
    if not rec:
        raise HTTPException(status_code=404, detail="Kundali not found")
    return {
        "id": rec["id"],
        "input": {
            "name": rec["name"],
            "gender": rec["gender"],
            "year": rec["dob_year"],
            "month": rec["dob_month"],
            "day": rec["dob_day"],
            "hour": rec["birth_hour"],
            "minute": rec["birth_minute"],
            "second": rec["birth_second"],
            "time_unknown": rec["time_unknown"],
            "place_name": rec["place_name"],
            "lat": rec["lat"],
            "lon": rec["lon"],
            "tz_name": rec["tz_name"],
            "utc_offset_str": rec["utc_offset_str"],
        },
        "chart": rec["chart"],
    }


@app.put("/api/kundali/{record_id}")
async def api_update_kundali(request: Request, record_id: int, payload: KundaliPayload):
    _ensure_gate_open()
    uid = _current_uid(request)
    existing = get_kundali(record_id, user_id=uid)
    if not existing:
        raise HTTPException(status_code=404, detail="Kundali not found")
    chart = _compute_from_payload(payload)
    save_kundali(payload.model_dump(), chart, record_id=record_id, user_id=uid)
    return {"id": record_id, "name": payload.name, "utc_offset_str": chart["meta"]["utc_offset_str"]}


@app.delete("/api/kundali/{record_id}")
async def api_delete_kundali(request: Request, record_id: int):
    ok = delete_kundali(record_id, user_id=_current_uid(request))
    if not ok:
        raise HTTPException(status_code=404, detail="Kundali not found")
    return {"deleted": True, "id": record_id}


@app.post("/api/approvals")
def api_set_approval(request: Request, payload: ApprovalPayload):
    key = payload.key.strip()
    if not (key.startswith("kb:") or key.startswith("ghat:") or key.startswith("shubh:")):
        raise HTTPException(status_code=422, detail="Invalid approval key prefix")
    updated = set_user_approval(key, payload.approved, user_id=_current_uid(request))
    return {"ok": True, "key": key, "approved": payload.approved, "total_overrides": len(updated)}


@app.post("/api/gun-milan")
def api_gun_milan(request: Request, payload: GunMilanPayload):
    uid = _current_uid(request)
    if payload.bride_id == payload.groom_id:
        raise HTTPException(status_code=422, detail="Please pick two different kundalis.")
    bride = get_kundali(payload.bride_id, user_id=uid)
    groom = get_kundali(payload.groom_id, user_id=uid)
    if not bride or not groom:
        raise HTTPException(status_code=404, detail="Kundali not found")
    res = compute_gun_milan(bride["chart"], groom["chart"])
    return {
        "bride": {"id": bride["id"], "name": bride["name"]},
        "groom": {"id": groom["id"], "name": groom["name"]},
        "result": res,
    }


@app.get("/gun-milan", response_class=HTMLResponse)
async def gun_milan_page(
    request: Request,
    lang: str = "mr",
    bride_id: int | None = None,
    groom_id: int | None = None,
):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    uid = _current_uid(request)
    kundalis = list_kundalis(user_id=uid)
    result = None
    bride_rec = None
    groom_rec = None
    error = None

    if bride_id is not None and groom_id is not None:
        if bride_id == groom_id:
            error = t["gm_err_same"]
        else:
            bride_rec = get_kundali(bride_id, user_id=uid)
            groom_rec = get_kundali(groom_id, user_id=uid)
            if not bride_rec or not groom_rec:
                raise HTTPException(status_code=404, detail="Kundali not found")
            result = compute_gun_milan(bride_rec["chart"], groom_rec["chart"])

    switch_q = f"/gun-milan?lang={t['lang_switch_code']}"
    if bride_id is not None and groom_id is not None:
        switch_q += f"&bride_id={bride_id}&groom_id={groom_id}"

    return templates.TemplateResponse(
        request=request,
        name="gun_milan.html",
        context={
            "lang": lcode,
            "t": t,
            "gate": GATE_STATUS,
            "kundalis": kundalis,
            "bride_id": bride_id,
            "groom_id": groom_id,
            "bride_rec": bride_rec,
            "groom_rec": groom_rec,
            "result": result,
            "error": error,
            "current_user": _current_user(request),
            "switch_url": switch_q,
        },
    )


@app.post("/api/kundali/{record_id}/chat")
def api_chat(request: Request, record_id: int, payload: ChatPayload):
    rec = get_kundali(record_id, user_id=_current_uid(request))
    if not rec:
        raise HTTPException(status_code=404, detail="Kundali not found")
    result = ask_kundali_chat(
        question=payload.question,
        chart=rec["chart"],
        ui_lang=get_lang(payload.lang),
    )
    return result


@app.get("/", response_class=HTMLResponse)
async def home_page(request: Request, lang: str = "mr", edit: int | None = None):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    uid = _current_uid(request)
    edit_record = None
    if edit is not None:
        rec = get_kundali(edit, user_id=uid)
        if rec:
            edit_record = {
                "id": rec["id"],
                "name": rec["name"],
                "gender": rec["gender"],
                "date_iso": f"{rec['dob_year']:04d}-{rec['dob_month']:02d}-{rec['dob_day']:02d}",
                "hour": "" if rec["birth_hour"] is None else rec["birth_hour"],
                "minute": "" if rec["birth_minute"] is None else rec["birth_minute"],
                "second": int(rec["birth_second"] or 0),
                "time_unknown": rec["time_unknown"],
                "place_name": rec["place_name"],
                "lat": rec["lat"],
                "lon": rec["lon"],
                "tz_name": rec["tz_name"],
                "utc_offset_str": rec["utc_offset_str"],
            }
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "lang": lcode,
            "t": t,
            "gate": GATE_STATUS,
            "kundalis": list_kundalis(user_id=uid),
            "edit_record": edit_record,
            "current_user": _current_user(request),
            "common_timezones": [
                "Asia/Kolkata", "Asia/Dubai", "Europe/London", "America/New_York",
                "America/Chicago", "America/Los_Angeles", "Asia/Singapore",
                "Asia/Tokyo", "Australia/Sydney",
            ],
            "all_timezones": ALL_TIMEZONES,
            "switch_url": f"/?lang={t['lang_switch_code']}" + (f"&edit={edit}" if edit else ""),
        },
    )


@app.get("/kundali/{record_id}", response_class=HTMLResponse)
async def report_page(request: Request, record_id: int, lang: str = "mr", print_mode: int = 0):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    uid = _current_uid(request)
    rec = get_kundali(record_id, user_id=uid)
    if not rec:
        raise HTTPException(status_code=404, detail="Kundali not found")

    chart = rec["chart"]
    body_map = {b["key"]: b for b in chart["bodies"]}
    charts = chart["charts"]

    svgs = {
        "lagna": render_north_indian_chart_svg(charts["lagna"], body_map, t["r_lagna_chart_title"], lcode, "lagna") if charts.get("lagna") else None,
        "chalit": render_north_indian_chart_svg(charts["chalit"], body_map, t["r_chalit_chart_title"], lcode, "plain") if charts.get("chalit") else None,
        "cusp": render_north_indian_chart_svg(charts["cusp"], body_map, t["r_cusp_chart_title"], lcode, "plain") if charts.get("cusp") else None,
        "chandra": render_north_indian_chart_svg(charts["chandra"], body_map, t["r_chandra_chart_title"], lcode, "plain"),
        "navamsa": render_north_indian_chart_svg(charts["navamsa"], body_map, t["r_navamsa_chart_title"], lcode, "navamsa"),
    }

    vargottama_names = [
        PLANET_NAMES[k]["mr"] if lcode == "mr" else PLANET_NAMES[k]["en"]
        for k in chart.get("vargottama", [])
        if k in PLANET_NAMES
    ]

    # Refresh live Avakahada (Varga/Yunja) & approval-gated Ghat Chakra even for older saved charts
    approvals = load_user_approvals(user_id=uid)
    moon_rec = body_map.get("Moon")
    if moon_rec:
        chart = dict(chart)
        chart["avakahada"] = compute_avakahada(
            moon_rashi_index=moon_rec["rashi_index"],
            moon_nakshatra_index=moon_rec["nakshatra_index"],
            current_yoga_mr=chart["panchang"]["yoga"]["current"]["mr"],
            current_yoga_en=chart["panchang"]["yoga"]["current"]["en"],
            current_karana_mr=chart["panchang"]["karana"]["current"]["mr"],
            current_karana_en=chart["panchang"]["karana"]["current"]["en"],
            moon_pada=moon_rec["pada"],
        )
        chart["ghat_chakra"] = compute_ghat_chakra(
            moon_rashi_index=moon_rec["rashi_index"],
            lang=lcode,
            approvals=approvals,
        )

    asc_rashi_idx = chart["houses"]["asc"]["rashi_index"] if chart.get("houses") else None
    shubhashubh = build_shubhashubh_page_data(
        day=rec["dob_day"],
        month=rec["dob_month"],
        year=rec["dob_year"],
        lang=lcode,
        asc_rashi_index=asc_rashi_idx,
        approvals=approvals,
    )
    today_iso = date.today().isoformat()
    summary = build_summary_page_data(
        chart=chart,
        shubhashubh=shubhashubh,
        lang=lcode,
        today_iso=today_iso,
    )

    return templates.TemplateResponse(
        request=request,
        name="report.html",
        context={
            "lang": lcode,
            "t": t,
            "record": rec,
            "chart": chart,
            "svgs": svgs,
            "vargottama_names": vargottama_names,
            "shubhashubh": shubhashubh,
            "summary": summary,
            "lord_display": lambda k: _lord_display(k, lcode),
            "rashi_names": RASHIS,
            "cfg": APP_CONFIG or load_config(),
            "gate": GATE_STATUS,
            "print_mode": bool(print_mode),
            "today_iso": today_iso,
            "current_user": _current_user(request),
            "switch_url": f"/kundali/{record_id}?lang={t['lang_switch_code']}",
        },
    )


@app.get("/kundali/{record_id}/pdf")
def download_pdf(request: Request, record_id: int, lang: str = "mr"):
    uid = _current_uid(request)
    rec = get_kundali(record_id, user_id=uid)
    if not rec:
        raise HTTPException(status_code=404, detail="Kundali not found")
    lcode = get_lang(lang)
    base = str(request.base_url).rstrip("/")
    if is_neon_auth_enabled():
        tok_q = f"&_pdf_tok={sign_token(f'pdf:{uid}')}&_pdf_uid={quote(uid)}"
    elif is_pin_enabled():
        tok_q = f"&_pdf_tok={sign_token('pdf')}"
    else:
        tok_q = ""
    target_url = f"{base}/kundali/{record_id}?lang={lcode}&print_mode=1{tok_q}"
    try:
        pdf_bytes = render_url_to_pdf(target_url)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}") from exc
    ascii_name = "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in rec["name"]).strip("_")[:40] or "kundali"
    utf8_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in rec["name"]).strip()[:60] or "kundali"
    ascii_filename = f"kundali_{ascii_name}_{lcode}.pdf"
    utf8_filename = f"kundali_{utf8_name}_{lcode}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=\"{ascii_filename}\"; filename*=UTF-8''{quote(utf8_filename)}"},
    )


@app.get("/knowledge", response_class=HTMLResponse)
async def knowledge_page(request: Request, lang: str = "mr"):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    uid = _current_uid(request)
    approvals = load_user_approvals(user_id=uid)
    entries, errors = load_all_entries()
    for e in entries:
        ov_k = f"kb:{e['id']}"
        if ov_k in approvals:
            e["approved"] = approvals[ov_k]

    # Ghat Chakra (12 Moon Rashis)
    ghat_table = load_ghat_chakra_table()
    ghat_rows = []
    for r_idx in sorted(ghat_table.keys()):
        row = ghat_table[r_idx]
        ov_key = f"ghat:{r_idx}"
        is_appr = approvals.get(ov_key, bool(row.get("approved") is True))
        ghat_rows.append({
            "key": ov_key,
            "rashi": row.get("rashi_mr" if lcode == "mr" else "rashi_en", str(r_idx)),
            "approved": is_appr,
            "summary": (
                f"{row['masa']['mr']} · {row['tithi']['mr']} · {row['divas']['mr']} · {row['nakshatra']['mr']} · {row['yoga']['mr']} · {row['karana']['mr']}"
                if lcode == "mr"
                else f"{row['masa']['en']} · {row['tithi']['en']} · {row['divas']['en']} · {row['nakshatra']['en']} · {row['yoga']['en']} · {row['karana']['en']}"
            ),
            "source": row.get("source", ""),
        })

    # Shubhashubh optional Mulank overrides
    shubh = load_shubhashubh_yaml()
    shubh_rules = []
    for mulank, block in (shubh.get("by_mulank") or {}).items():
        ov_key = f"shubh:{mulank}"
        is_appr = approvals.get(ov_key, bool(block.get("approved") is True))
        shubh_rules.append({
            "key": ov_key,
            "mulank": mulank,
            "approved": is_appr,
            "source": block.get("source", ""),
            "count": len(block.get("values") or {}),
        })

    return templates.TemplateResponse(
        request=request,
        name="knowledge.html",
        context={
            "lang": lcode,
            "t": t,
            "entries": entries,
            "errors": errors,
            "ghat_rows": ghat_rows,
            "shubh_rules": shubh_rules,
            "gate": GATE_STATUS,
            "current_user": _current_user(request),
            "switch_url": f"/knowledge?lang={t['lang_switch_code']}",
        },
    )


@app.get("/connect", response_class=HTMLResponse)
async def connect_page(request: Request, lang: str = "mr"):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    lan_ip = detect_lan_ip()
    port = request.url.port or 8000
    phone_url = f"http://{lan_ip}:{port}/?lang={lcode}"
    qr_svg = make_qr_svg(phone_url)
    client_host = request.client.host if request.client else ""
    is_local = client_host in ("127.0.0.1", "::1", "localhost")
    return templates.TemplateResponse(
        request=request,
        name="connect.html",
        context={
            "lang": lcode,
            "t": t,
            "phone_url": phone_url,
            "qr_svg": qr_svg,
            "pin_enabled": is_pin_enabled(),
            "show_pin": is_local and is_pin_enabled(),
            "app_pin": get_app_pin() if (is_local and is_pin_enabled()) else "",
            "gate": GATE_STATUS,
            "current_user": _current_user(request),
            "switch_url": f"/connect?lang={t['lang_switch_code']}",
        },
    )


@app.get("/guide", response_class=HTMLResponse)
async def guide_page(request: Request, lang: str = "mr"):
    lcode = get_lang(lang)
    t = get_translations(lcode)
    return templates.TemplateResponse(
        request=request,
        name="guide.html",
        context={
            "lang": lcode,
            "t": t,
            "gate": GATE_STATUS,
            "current_user": _current_user(request),
            "switch_url": f"/guide?lang={t['lang_switch_code']}",
        },
    )
