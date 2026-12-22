"""SQLite storage for saved Janam Kundali records."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.engine.config import PROJECT_ROOT

DEFAULT_KUNDALI_DB = PROJECT_ROOT / "data" / "kundalis.sqlite"


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path if db_path is not None else DEFAULT_KUNDALI_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | None = None) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS kundalis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                gender TEXT NOT NULL DEFAULT '',
                dob_year INTEGER NOT NULL,
                dob_month INTEGER NOT NULL,
                dob_day INTEGER NOT NULL,
                birth_hour INTEGER,
                birth_minute INTEGER,
                birth_second REAL NOT NULL DEFAULT 0.0,
                time_unknown INTEGER NOT NULL DEFAULT 0,
                place_name TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                tz_name TEXT NOT NULL,
                utc_offset_str TEXT NOT NULL,
                chart_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_kundali(
    payload: dict[str, Any],
    chart: dict[str, Any],
    record_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    now = datetime.now(timezone.utc).isoformat()
    conn = _connect(db_path)
    try:
        if record_id is not None:
            conn.execute(
                """
                UPDATE kundalis SET
                    name=?, gender=?, dob_year=?, dob_month=?, dob_day=?,
                    birth_hour=?, birth_minute=?, birth_second=?, time_unknown=?,
                    place_name=?, lat=?, lon=?, tz_name=?, utc_offset_str=?,
                    chart_json=?, updated_at=?
                WHERE id=?
                """,
                (
                    payload["name"], payload.get("gender", ""),
                    int(payload["year"]), int(payload["month"]), int(payload["day"]),
                    None if payload.get("time_unknown") else int(payload["hour"]),
                    None if payload.get("time_unknown") else int(payload["minute"]),
                    float(payload.get("second", 0.0)),
                    1 if payload.get("time_unknown") else 0,
                    payload["place_name"], float(payload["lat"]), float(payload["lon"]),
                    payload["tz_name"], chart["meta"]["utc_offset_str"],
                    json.dumps(chart, ensure_ascii=False), now, record_id,
                ),
            )
            conn.commit()
            return record_id

        cur = conn.execute(
            """
            INSERT INTO kundalis (
                name, gender, dob_year, dob_month, dob_day,
                birth_hour, birth_minute, birth_second, time_unknown,
                place_name, lat, lon, tz_name, utc_offset_str,
                chart_json, created_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                payload["name"], payload.get("gender", ""),
                int(payload["year"]), int(payload["month"]), int(payload["day"]),
                None if payload.get("time_unknown") else int(payload["hour"]),
                None if payload.get("time_unknown") else int(payload["minute"]),
                float(payload.get("second", 0.0)),
                1 if payload.get("time_unknown") else 0,
                payload["place_name"], float(payload["lat"]), float(payload["lon"]),
                payload["tz_name"], chart["meta"]["utc_offset_str"],
                json.dumps(chart, ensure_ascii=False), now, now,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def list_kundalis(db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, name, gender, dob_year, dob_month, dob_day,
                   birth_hour, birth_minute, birth_second, time_unknown,
                   place_name, lat, lon, tz_name, utc_offset_str, created_at, updated_at
            FROM kundalis
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_kundali(record_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM kundalis WHERE id=?", (record_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["chart"] = json.loads(d["chart_json"])
        d["time_unknown"] = bool(d["time_unknown"])
        return d
    finally:
        conn.close()


def delete_kundali(record_id: int, db_path: Path | None = None) -> bool:
    conn = _connect(db_path)
    try:
        cur = conn.execute("DELETE FROM kundalis WHERE id=?", (record_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()
