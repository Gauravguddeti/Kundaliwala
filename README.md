# Kundaliwala — Janam Kundali Web App (Marathi + English)

A browser-based sidereal Vedic astrology (Janam Kundali) web application built with **Python 3.11+**, **FastAPI**, **Jinja2**, and **Swiss Ephemeris** (`.se1` data files — no Moshier fallback).

## Key Features
- **Accurate Sidereal Engine (`app/engine/`):** Lahiri ayanamsa, True Rahu/Ketu, geocentric positions, Sripati Chalit, Placidus KP cusps (with rashi/nakshatra/sub lords), Panchang boundaries to the second, Avakahada Chakra (incl. 108-pada Varga & Yunja), Sade Sati / Lahan Panoti with retrograde re-entry, Navamsa (D9) with Pushkar Navamsa marks, and configurable Vimshottari Dasha (`365.25` days/year default).
- **8 Printable A4 Pages (Marathi & English):** Cover, Panchang/Avakahada/Ghat Chakra/Sade Sati, Graha Table & Lagna SVG, Chalit & KP Cusps, Tarachakra/Chandra/Navamsa, Vimshottari Dasha, Shubhashubh Gyan (formula-based + editable YAML), and a beginner-friendly **Simple Summary (Page 8)**.
- **Verified Knowledge Base & Startup Gate:** Draft entries (`approved: false`) are never shown; 1-click Approve/Draft controls on `/knowledge`; startup gate disables generation if ephemeris/knowledge/acceptance checks fail.
- **PII-Free Chatbot (`app/chat/`):** Gemini (optional primary) + Groq (fallback) using only stripped chart JSON and approved knowledge entries, with strict safety refusals and output verification (never sends name, DOB, birth time, or place).
- **Offline India + Global Place Search:** GeoNames `IN.zip` + `cities15000.zip` indexed into local SQLite (`data/places.sqlite`, CC-BY 4.0) with historical IANA timezone resolution (`tzdata`).
- **Phone & Laptop Access:** One-click `start.bat`, local Wi-Fi QR code (`/connect`), optional PIN auth (`APP_PIN` in `.env`), and Marathi user guide (`MARATHI_GUIDE.md`).

## Quick Start (Windows)
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
# Optional for dev tests & server-side PDF export:
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\playwright install chromium
```
Double-click `start.bat` (or run `uvicorn app.web.app:app --host 0.0.0.0 --port 8000`).

## Environment Variables (`.env`, never committed)
- `GROQ_API_KEY` (or `groq_api`): Groq API key for chatbot fallback
- `GEMINI_API_KEY` (optional): Gemini API key as primary chatbot provider
- `APP_PIN` (optional): 4-digit PIN protecting Wi-Fi phone access (auto-created by `start.bat`)

## License
Licensed under **AGPL-3.0** (matching Swiss Ephemeris / `pyswisseph`).
- Bundled fonts: **Noto Sans Devanagari** & **Noto Sans** (SIL OFL-1.1).
- Place data: **GeoNames** (CC-BY 4.0).
