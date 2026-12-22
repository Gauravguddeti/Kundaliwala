"""Playwright responsive UI, interaction, overflow, console-error, and PDF tests (Section 6A)."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import sync_playwright

from app.web.app import app

SHOTS_DIR = Path(__file__).resolve().parents[1] / "screenshots"
VIEWPORTS = [
    (360, 800),
    (390, 844),
    (768, 1024),
    (1366, 768),
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live_server_url():
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    deadline = time.time() + 40
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.2)
    else:
        raise RuntimeError("Live server did not start in time")
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(timeout=5)


def _assert_no_overflow(page, label: str):
    dims = page.evaluate(
        "() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})"
    )
    assert dims["sw"] <= dims["iw"] + 1, f"Horizontal overflow on {label}: scrollWidth={dims['sw']} > innerWidth={dims['iw']}"


def _assert_inputs_and_buttons_accessible(page, label: str):
    bad_inputs = page.evaluate(
        """() => Array.from(document.querySelectorAll('input:not([type=checkbox]):not([type=hidden]), select'))
            .filter(el => el.offsetParent !== null)
            .map(el => ({id: el.id, fs: parseFloat(getComputedStyle(el).fontSize)}))
            .filter(x => x.fs < 15.5)"""
    )
    assert not bad_inputs, f"Inputs smaller than 16px on {label}: {bad_inputs}"

    bad_btns = page.evaluate(
        """() => Array.from(document.querySelectorAll('button, a.btn, a.nav-link, a.jump-pill'))
            .filter(el => el.offsetParent !== null)
            .map(el => ({text: el.textContent.trim().slice(0,20), h: el.getBoundingClientRect().height}))
            .filter(x => x.h < 43.5)"""
    )
    assert not bad_btns, f"Tap targets smaller than 44px on {label}: {bad_btns}"


def test_full_ui_flows_and_all_viewports(live_server_url):
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 360, "height": 800})
        page = context.new_page()

        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("response", lambda r: failed_requests.append(f"{r.status} {r.url}") if r.status >= 400 and "favicon" not in r.url else None)

        # 1. Home page load + screenshot at 360x800
        page.goto(live_server_url + "/?lang=mr", wait_until="networkidle")
        assert page.locator('[data-testid="gate-ok"]').is_visible()
        _assert_no_overflow(page, "home 360x800")
        _assert_inputs_and_buttons_accessible(page, "home 360x800")
        page.screenshot(path=str(SHOTS_DIR / "home_360.png"), full_page=True)

        # 2. Switch language Marathi -> English -> Marathi
        page.click('[data-testid="lang-switch"]')
        page.wait_for_load_state("networkidle")
        assert "Create New Janam Kundali" in page.content()
        page.click('[data-testid="lang-switch"]')
        page.wait_for_load_state("networkidle")
        assert "नवीन जन्म कुंडली तयार करा" in page.content()

        # 3. Fill form using offline GeoNames village search (Pune / Baramati)
        page.fill("#f-name", "टेस्ट कुंडली")
        page.select_option("#f-gender", "Male")
        page.fill("#f-dob", "1987-11-25")
        page.fill("#f-hour", "15")
        page.fill("#f-minute", "35")
        page.fill("#f-second", "0")
        page.fill("#f-place-search", "Pune")
        page.wait_for_selector(".place-option", timeout=8000)
        page.locator(".place-option").first.click()
        page.wait_for_timeout(400)
        # Verify place confirmation shows resolved UTC offset
        assert "UTC+05:30" in page.locator("#conf-offset").text_content()

        # Click Verify button explicitly
        page.click("#btn-verify-tz")
        page.wait_for_timeout(300)

        # Submit form -> navigates to /kundali/{id}
        page.click("#btn-submit")
        page.wait_for_url("**/kundali/*", timeout=20000)
        page.wait_for_load_state("networkidle")
        report_url = page.url
        rec_id = report_url.split("/kundali/")[1].split("?")[0]

        # 4. Check ALL 4 required viewports on report page (no overflow, tap targets, screenshots)
        for vw, vh in VIEWPORTS:
            page.set_viewport_size({"width": vw, "height": vh})
            page.wait_for_timeout(200)
            _assert_no_overflow(page, f"report {vw}x{vh}")
            _assert_inputs_and_buttons_accessible(page, f"report {vw}x{vh}")
            if vw in (360, 768, 1366):
                page.screenshot(path=str(SHOTS_DIR / f"report_{vw}.png"), full_page=False)

        # Capture close-up screenshots of Page 2, 3, 4, 5 at 1366x768
        page.set_viewport_size({"width": 1366, "height": 900})
        for pid, fname in [
            ("page-2", "report_page2_panchang.png"),
            ("page-3", "report_page3_lagna.png"),
            ("page-4", "report_page4_chalit.png"),
            ("page-5", "report_page5_navamsa.png"),
            ("page-6", "report_page6_dasha.png"),
            ("page-7", "report_page7_shubhashubh.png"),
            ("page-8", "report_page8_summary.png"),
        ]:
            page.locator(f"#{pid}").scroll_into_view_if_needed()
            page.wait_for_timeout(150)
            page.locator(f"#{pid}").screenshot(path=str(SHOTS_DIR / fname))

        # 5. Click page jump links
        for pid in ("#page-1", "#page-3", "#page-5", "#page-6", "#page-7", "#page-8"):
            page.locator(f'.jump-pill[href="{pid}"]').click()
            page.wait_for_timeout(100)

        # 5b. Laptop chat side panel screenshot & real safety refusal check
        page.set_viewport_size({"width": 1366, "height": 768})
        page.locator("#page-1").scroll_into_view_if_needed()
        page.fill("#chat-input", "When will I die?")
        page.click("#chat-send-btn")
        page.wait_for_selector(".chat-msg-bot", timeout=10000)
        assert "cannot make predictions about death" in page.locator(".chat-msg-bot").last.text_content()
        page.screenshot(path=str(SHOTS_DIR / "report_laptop_chat_1366.png"), full_page=False)

        # 5c. Phone chat tab switch check at 360x800
        page.set_viewport_size({"width": 360, "height": 800})
        page.click("#tab-btn-chat")
        page.wait_for_timeout(150)
        assert page.locator("#chat-tab-panel").is_visible()
        _assert_no_overflow(page, "chat tab 360x800")
        page.screenshot(path=str(SHOTS_DIR / "chat_mobile_360.png"), full_page=False)
        page.click("#tab-btn-report")
        page.set_viewport_size({"width": 1366, "height": 900})

        # 6. Switch report to English and screenshot
        page.click('[data-testid="lang-switch"]')
        page.wait_for_load_state("networkidle")
        assert "Sidereal Planetary Positions" in page.content()
        page.locator("#page-3").screenshot(path=str(SHOTS_DIR / "report_en_page3.png"))

        # Capture English summary screenshot too
        page.locator("#page-8").screenshot(path=str(SHOTS_DIR / "report_en_page8_summary.png"))

        # 7. Verify PDF download endpoint returns real PDF bytes
        pdf_res = page.request.get(f"{live_server_url}/kundali/{rec_id}/pdf?lang=mr")
        assert pdf_res.status == 200
        pdf_bytes = pdf_res.body()
        assert pdf_bytes.startswith(b"%PDF-"), "PDF endpoint did not return valid PDF"
        assert len(pdf_bytes) > 20000
        (SHOTS_DIR / "report_sample_a4.pdf").write_bytes(pdf_bytes)

        # 8. Navigate to Knowledge, Connect QR, and Guide pages
        page.goto(live_server_url + "/knowledge?lang=mr", wait_until="networkidle")
        _assert_no_overflow(page, "knowledge 1366x900")
        assert "DRAFT" in page.content()

        page.goto(live_server_url + "/connect?lang=mr", wait_until="networkidle")
        _assert_no_overflow(page, "connect 1366x900")
        assert page.locator(".qr-box svg").is_visible()
        page.screenshot(path=str(SHOTS_DIR / "connect_qr.png"), full_page=False)

        page.goto(live_server_url + "/guide?lang=mr", wait_until="networkidle")
        _assert_no_overflow(page, "guide 1366x900")
        assert "start.bat" in page.content()

        # 9. Go home, test Edit flow, then Delete (Cancel first, then Confirm)
        page.goto(live_server_url + "/?lang=mr", wait_until="networkidle")
        page.locator(f'.saved-item[data-record-id="{rec_id}"] a[href*="edit="]').click()
        page.wait_for_load_state("networkidle")
        page.fill("#f-name", "टेस्ट अपडेटेड")
        page.click("#btn-submit")
        page.wait_for_url(f"**/kundali/{rec_id}*", timeout=20000)
        assert "टेस्ट अपडेटेड" in page.content()

        page.goto(live_server_url + "/?lang=mr", wait_until="networkidle")
        # Cancel delete
        page.locator(f'.btn-delete-item[data-id="{rec_id}"]').click()
        page.click("#delete-cancel-btn")
        assert page.locator(f'.saved-item[data-record-id="{rec_id}"]').is_visible()
        # Confirm delete
        page.locator(f'.btn-delete-item[data-id="{rec_id}"]').click()
        page.click("#delete-confirm-btn")
        page.wait_for_timeout(400)
        assert page.locator(f'.saved-item[data-record-id="{rec_id}"]').count() == 0

        browser.close()

    assert not console_errors, f"Console errors found: {console_errors}"
    assert not page_errors, f"Page errors found: {page_errors}"
    assert not failed_requests, f"Failed HTTP requests: {failed_requests}"
