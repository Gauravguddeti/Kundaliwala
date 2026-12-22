"""A4 PDF generation using headless Chromium (perfect Devanagari shaping + SVG + print CSS)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

_executor = ThreadPoolExecutor(max_workers=1)


def _render_url_to_pdf_sync(url: str) -> bytes:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Server-side PDF export requires Playwright (local install). "
            "Use the browser's Print -> Save as PDF button instead."
        ) from exc
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1024, "height": 1400})
            page.goto(url, wait_until="networkidle", timeout=30000)
            page.emulate_media(media="print")
            pdf_bytes = page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "8mm", "right": "8mm", "bottom": "8mm", "left": "8mm"},
                prefer_css_page_size=True,
            )
            return pdf_bytes
        finally:
            browser.close()


def render_url_to_pdf(url: str) -> bytes:
    """Render a local report URL to A4 PDF bytes in a clean worker thread."""
    future = _executor.submit(_render_url_to_pdf_sync, url)
    return future.result(timeout=60)
