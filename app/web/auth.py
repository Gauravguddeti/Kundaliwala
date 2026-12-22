"""Optional PIN protection & local Wi-Fi QR code helper (Phase 6)."""
from __future__ import annotations

import hashlib
import hmac
import io
import os
import secrets
import socket
import qrcode
import qrcode.image.svg
from dotenv import load_dotenv

from app.engine.config import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=False)

COOKIE_NAME = "kundali_session"
_SECRET_KEY = os.getenv("SESSION_SECRET") or secrets.token_hex(32)


def get_app_pin() -> str:
    return (os.getenv("APP_PIN") or "").strip()


def is_pin_enabled() -> bool:
    return bool(get_app_pin())


def sign_token(purpose: str = "session") -> str:
    pin = get_app_pin()
    msg = f"{purpose}:{pin}".encode("utf-8")
    return hmac.new(_SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_token(token: str | None, purpose: str = "session") -> bool:
    if not token:
        return False
    expected = sign_token(purpose)
    return hmac.compare_digest(token, expected)


def verify_pin(entered: str) -> bool:
    pin = get_app_pin()
    if not pin:
        return True
    return hmac.compare_digest((entered or "").strip(), pin)


def detect_lan_ip() -> str:
    """Best-effort local Wi-Fi/LAN IP detection (no external packets sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def make_qr_svg(url: str) -> str:
    """Generate an offline inline SVG QR code for the Wi-Fi phone URL."""
    qr = qrcode.QRCode(version=None, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    svg = buf.getvalue().decode("utf-8")
    # Remove XML declaration and fixed mm dimensions so CSS scales cleanly with full quiet zone
    if svg.startswith("<?xml"):
        svg = svg.split("?>", 1)[1].lstrip()
    import re
    svg = re.sub(r'\s+(?:width|height)="[^"]*"', "", svg, count=2)
    return svg
