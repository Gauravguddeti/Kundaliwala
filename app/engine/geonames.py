"""Offline GeoNames place search database (all India IN.zip + worldwide cities15000.zip).

Data licence: GeoNames CC-BY 4.0 (https://www.geonames.org/).
"""
from __future__ import annotations

import sqlite3
import zipfile
from pathlib import Path
from typing import Any

from .config import PROJECT_ROOT

GEONAMES_DIR = PROJECT_ROOT / "data" / "geonames"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "places.sqlite"

# Common Marathi / Devanagari city aliases -> ASCII query name for instant search
MARATHI_CITY_ALIASES = {
    "पुणे": "Pune",
    "मुंबई": "Mumbai",
    "ठाणे": "Thane",
    "नाशिक": "Nashik",
    "नागपूर": "Nagpur",
    "अहिल्यानगर": "Ahilyanagar",
    "अहमदनगर": "Ahilyanagar",
    "बारामती": "Baramati",
    "सातारा": "Satara",
    "कोल्हापूर": "Kolhapur",
    "सोलापूर": "Solapur",
    "सांगली": "Sangli",
    "छत्रपती संभाजीनगर": "Aurangabad",
    "संभाजीनगर": "Aurangabad",
    "औरंगाबाद": "Aurangabad",
    "लातूर": "Latur",
    "जळगाव": "Jalgaon",
    "अमरावती": "Amravati",
    "अकोला": "Akola",
    "नांदेड": "Nanded",
    "रत्नागिरी": "Ratnagiri",
    "सिंधुदुर्ग": "Kudal",
    "बीड": "Beed",
    "उस्मानाबाद": "Osmanabad",
    "धाराशिव": "Osmanabad",
    "कल्याण": "Kalyan",
    "नवी मुंबई": "Navi Mumbai",
    "पिंपरी": "Pimpri",
    "दिल्ली": "Delhi",
    "नवी दिल्ली": "New Delhi",
    "बेंगळुरू": "Bengaluru",
    "हैदराबाद": "Hyderabad",
    "चेन्नई": "Chennai",
    "कोलकाता": "Kolkata",
    "अहमदाबाद": "Ahmedabad",
    "सुरत": "Surat",
    "इंदूर": "Indore",
    "जयपूर": "Jaipur",
    "पणजी": "Panaji",
    "बेळगाव": "Belgaum",
    "लंडन": "London",
}


def normalize_place_query(query: str) -> str:
    q = (query or "").strip()
    if q in MARATHI_CITY_ALIASES:
        return MARATHI_CITY_ALIASES[q]
    for mr_name, en_name in MARATHI_CITY_ALIASES.items():
        if mr_name.startswith(q) and len(q) >= 2:
            return en_name
    return q


def build_places_db(
    geonames_dir: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Import IN.zip and cities15000.zip into a fast indexed SQLite DB."""
    gdir = geonames_dir if geonames_dir is not None else GEONAMES_DIR
    out_db = db_path if db_path is not None else DEFAULT_DB_PATH
    out_db.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = out_db.with_suffix(".sqlite.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    conn = sqlite3.connect(str(tmp_db))
    try:
        conn.execute("PRAGMA journal_mode=OFF;")
        conn.execute("PRAGMA synchronous=OFF;")
        conn.execute(
            """
            CREATE TABLE places (
                geonameid INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                asciiname TEXT NOT NULL,
                alternatenames TEXT,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                country_code TEXT NOT NULL,
                admin1 TEXT,
                admin2 TEXT,
                feature_class TEXT,
                feature_code TEXT,
                population INTEGER NOT NULL DEFAULT 0,
                timezone TEXT NOT NULL
            )
            """
        )

        # Keep populated places (feature_class == 'P') plus administrative seats if needed
        sources = [("cities15000.zip", "cities15000.txt"), ("IN.zip", "IN.txt")]
        inserted = 0
        for zip_name, inner_name in sources:
            zp = gdir / zip_name
            if not zp.is_file():
                continue
            with zipfile.ZipFile(zp, "r") as zf:
                with zf.open(inner_name, "r") as f:
                    batch = []
                    for raw_line in f:
                        line = raw_line.decode("utf-8", errors="ignore").rstrip("\n")
                        parts = line.split("\t")
                        if len(parts) < 18:
                            continue
                        fclass = parts[6]
                        if fclass != "P":
                            continue
                        tz = parts[17].strip()
                        if not tz:
                            continue
                        try:
                            gid = int(parts[0])
                            lat = float(parts[4])
                            lon = float(parts[5])
                            pop = int(parts[14]) if parts[14] else 0
                        except ValueError:
                            continue
                        # Keep alternate names compact (truncated to 300 chars for fast search/small DB)
                        alt = parts[3][:300]
                        batch.append((
                            gid, parts[1], parts[2], alt, lat, lon,
                            parts[8], parts[10], parts[11], fclass, parts[7], pop, tz,
                        ))
                        if len(batch) >= 10000:
                            conn.executemany(
                                "INSERT OR REPLACE INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                batch,
                            )
                            inserted += len(batch)
                            batch.clear()
                    if batch:
                        conn.executemany(
                            "INSERT OR REPLACE INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            batch,
                        )
                        inserted += len(batch)

        conn.execute("CREATE INDEX idx_places_ascii ON places(asciiname COLLATE NOCASE);")
        conn.execute("CREATE INDEX idx_places_name ON places(name COLLATE NOCASE);")
        conn.execute("CREATE INDEX idx_places_country_pop ON places(country_code, population DESC);")
        conn.commit()
        total = conn.execute("SELECT COUNT(*) FROM places").fetchone()[0]
        india = conn.execute("SELECT COUNT(*) FROM places WHERE country_code='IN'").fetchone()[0]
    finally:
        conn.close()

    if out_db.exists():
        out_db.unlink()
    tmp_db.replace(out_db)
    return {
        "db_path": str(out_db),
        "total_places": total,
        "india_places": india,
        "rows_processed": inserted,
    }


def search_places(query: str, limit: int = 15, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Offline prefix + substring place search (supports Marathi city aliases)."""
    q = normalize_place_query(query)
    if len(q) < 2:
        return []
    path = db_path if db_path is not None else DEFAULT_DB_PATH
    if not path.is_file():
        # Cloud fallback: query Neon Postgres `places` table if DATABASE_URL is configured
        try:
            from app.web.db import is_postgres, _connect_pg
            if is_postgres() and db_path is None:
                with _connect_pg() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            SELECT geonameid, name, asciiname, lat, lon, country_code, admin1, admin2, population, timezone
                            FROM places
                            WHERE lower(asciiname) LIKE lower(%s) OR lower(name) LIKE lower(%s)
                            ORDER BY
                                CASE WHEN lower(asciiname) LIKE lower(%s) THEN 0 ELSE 1 END,
                                CASE WHEN country_code = 'IN' THEN 0 ELSE 1 END,
                                population DESC
                            LIMIT %s
                            """,
                            (f"{q}%", f"{q}%", f"{q}%", limit),
                        )
                        return [dict(r) for r in cur.fetchall()]
        except Exception:
            pass
        return []
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT geonameid, name, asciiname, lat, lon, country_code, admin1, admin2, population, timezone
            FROM places
            WHERE asciiname LIKE ? OR name LIKE ? OR alternatenames LIKE ?
            ORDER BY
                CASE WHEN asciiname LIKE ? THEN 0 WHEN name LIKE ? THEN 1 ELSE 2 END,
                CASE WHEN country_code = 'IN' THEN 0 ELSE 1 END,
                population DESC
            LIMIT ?
            """,
            (f"{q}%", f"{q}%", f"%{q}%", f"{q}%", f"{q}%", limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
