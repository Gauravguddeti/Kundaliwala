"""Neon Auth (Managed Better Auth) REST client & session helper.

Server-side integration:
- Uses NEON_AUTH_BASE_URL from environment / .env
- Stores the Neon Auth session token in an HttpOnly SameSite=Lax cookie
- Validates sessions against GET {NEON_AUTH_BASE_URL}/get-session (short TTL cache)
- Never stores user passwords in our app database
"""
from __future__ import annotations

import hashlib
import os
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

from app.engine.config import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=False)

NEON_COOKIE_NAME = "kw_neon_session"
_SESSION_CACHE: dict[str, tuple[float, dict[str, Any] | None]] = {}
_CACHE_TTL_SEC = 30.0


def get_neon_auth_base_url() -> str:
    return (os.getenv("NEON_AUTH_BASE_URL") or "").strip().rstrip("/")


def is_neon_auth_enabled() -> bool:
    return bool(get_neon_auth_base_url())


def _origin_from_base(origin: str | None) -> str:
    if origin:
        p = urlparse(origin)
        if p.scheme and p.netloc:
            return f"{p.scheme}://{p.netloc}"
    return "http://127.0.0.1:8000"


def _extract_session_cookie_header(resp: httpx.Response) -> str | None:
    """Extract Better Auth/Neon Auth session cookie pair(s) from Set-Cookie headers."""
    pairs: list[str] = []
    for raw in resp.headers.get_list("set-cookie"):
        first = raw.split(";", 1)[0].strip()
        if "=" in first and ("session" in first.lower() or "neon-auth" in first.lower() or "better-auth" in first.lower()):
            pairs.append(first)
    if pairs:
        return "; ".join(pairs)
    # Fallback: join all cookies returned by auth endpoint
    all_pairs = [raw.split(";", 1)[0].strip() for raw in resp.headers.get_list("set-cookie") if "=" in raw.split(";", 1)[0]]
    return "; ".join(all_pairs) if all_pairs else None


def _parse_error(resp: httpx.Response, default_msg: str) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            return str(data.get("message") or data.get("error") or default_msg)
    except Exception:
        pass
    return default_msg


def neon_sign_up(name: str, email: str, password: str, origin: str | None = None) -> dict[str, Any]:
    base = get_neon_auth_base_url()
    if not base:
        return {"ok": False, "error": "NEON_AUTH_BASE_URL is not configured"}
    try:
        r = httpx.post(
            f"{base}/sign-up/email",
            headers={"Origin": _origin_from_base(origin), "Content-Type": "application/json"},
            json={"name": name.strip(), "email": email.strip().lower(), "password": password},
            timeout=15.0,
        )
    except Exception as exc:
        return {"ok": False, "error": f"Auth service unreachable: {exc}"}
    if r.status_code not in (200, 201):
        return {"ok": False, "error": _parse_error(r, f"Signup failed (HTTP {r.status_code})")}
    data = r.json() if r.content else {}
    cookie_hdr = _extract_session_cookie_header(r)
    user = data.get("user") if isinstance(data, dict) else None
    return {"ok": True, "user": user, "cookie_header": cookie_hdr}


def neon_sign_in(email: str, password: str, origin: str | None = None) -> dict[str, Any]:
    base = get_neon_auth_base_url()
    if not base:
        return {"ok": False, "error": "NEON_AUTH_BASE_URL is not configured"}
    try:
        r = httpx.post(
            f"{base}/sign-in/email",
            headers={"Origin": _origin_from_base(origin), "Content-Type": "application/json"},
            json={"email": email.strip().lower(), "password": password},
            timeout=15.0,
        )
    except Exception as exc:
        return {"ok": False, "error": f"Auth service unreachable: {exc}"}
    if r.status_code not in (200, 201):
        return {"ok": False, "error": _parse_error(r, "Invalid email or password")}
    data = r.json() if r.content else {}
    cookie_hdr = _extract_session_cookie_header(r)
    user = data.get("user") if isinstance(data, dict) else None
    return {"ok": True, "user": user, "cookie_header": cookie_hdr}


def neon_sign_out(cookie_header: str | None, origin: str | None = None) -> None:
    if not cookie_header:
        return
    ck = hashlib.sha256(cookie_header.encode("utf-8")).hexdigest()
    _SESSION_CACHE.pop(ck, None)
    base = get_neon_auth_base_url()
    if not base:
        return
    try:
        httpx.post(
            f"{base}/sign-out",
            headers={"Origin": _origin_from_base(origin), "Cookie": cookie_header},
            timeout=10.0,
        )
    except Exception:
        pass


def neon_get_session(cookie_header: str | None, origin: str | None = None) -> dict[str, Any] | None:
    """Validate session cookie against Neon Auth and return user dict {id, email, name} or None."""
    if not cookie_header:
        return None
    base = get_neon_auth_base_url()
    if not base:
        return None
    ck = hashlib.sha256(cookie_header.encode("utf-8")).hexdigest()
    now = time.time()
    cached = _SESSION_CACHE.get(ck)
    if cached and cached[0] > now:
        return cached[1]
    try:
        r = httpx.get(
            f"{base}/get-session",
            headers={"Origin": _origin_from_base(origin), "Cookie": cookie_header},
            timeout=10.0,
        )
        if r.status_code != 200:
            _SESSION_CACHE[ck] = (now + 5.0, None)
            return None
        data = r.json()
        user = data.get("user") if isinstance(data, dict) else None
        if not user or not user.get("id"):
            _SESSION_CACHE[ck] = (now + 5.0, None)
            return None
        result = {
            "id": str(user["id"]),
            "email": str(user.get("email", "")),
            "name": str(user.get("name", "") or user.get("email", "")),
        }
        _SESSION_CACHE[ck] = (now + _CACHE_TTL_SEC, result)
        return result
    except Exception:
        return None
