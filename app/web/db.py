"""Dual-backend persistence: Pooled Neon Postgres (when DATABASE_URL set) or local SQLite.

Performance optimizations:
- Uses a singleton psycopg_pool.ConnectionPool for Neon Postgres (no TCP/TLS handshake per query).
- Skips CREATE TABLE DDL on warm starts via per-target initialization guards.
Security:
- Every kundali and approval record is strictly scoped by `user_id`.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from dotenv import load_dotenv

from app.engine.config import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=False)

DEFAULT_KUNDALI_DB = PROJECT_ROOT / "data" / "kundalis.sqlite"
DEFAULT_USER_ID = "local"

_POOL_LOCK = threading.Lock()
_PG_POOL = None
_PG_INITIALIZED = False
_SQLITE_INITIALIZED_PATHS: set[str] = set()


def get_database_url() -> str:
    return (os.getenv("DATABASE_URL") or "").strip()


def is_postgres() -> bool:
    url = get_database_url()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def _get_pg_pool():
    global _PG_POOL
    if _PG_POOL is not None:
        return _PG_POOL
    with _POOL_LOCK:
        if _PG_POOL is None:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool
            _PG_POOL = ConnectionPool(
                conninfo=get_database_url(),
                min_size=1,
                max_size=5,
                timeout=15.0,
                open=True,
                kwargs={"row_factory": dict_row, "autocommit": False},
                check=ConnectionPool.check_connection,
            )
    return _PG_POOL


@contextmanager
def _connect_pg() -> Iterator[Any]:
    """Borrow a pooled Postgres connection (returns to pool automatically)."""
    pool = _get_pg_pool()
    with pool.connection() as conn:
        yield conn


def _connect_sqlite(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path if db_path is not None else DEFAULT_KUNDALI_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | None = None, force: bool = False) -> None:
    """Initialize schema ONCE per process/cold start (skipped on warm starts)."""
    global _PG_INITIALIZED
    if is_postgres() and db_path is None:
        if _PG_INITIALIZED and not force:
            return
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS kundalis (
                        id BIGSERIAL PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        name TEXT NOT NULL,
                        gender TEXT NOT NULL DEFAULT '',
                        dob_year INTEGER NOT NULL,
                        dob_month INTEGER NOT NULL,
                        dob_day INTEGER NOT NULL,
                        birth_hour INTEGER,
                        birth_minute INTEGER,
                        birth_second DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                        time_unknown BOOLEAN NOT NULL DEFAULT FALSE,
                        place_name TEXT NOT NULL,
                        lat DOUBLE PRECISION NOT NULL,
                        lon DOUBLE PRECISION NOT NULL,
                        tz_name TEXT NOT NULL,
                        utc_offset_str TEXT NOT NULL,
                        chart_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_kundalis_user_updated
                        ON kundalis (user_id, updated_at DESC, id DESC);
                    CREATE TABLE IF NOT EXISTS user_approvals (
                        user_id TEXT NOT NULL,
                        rule_key TEXT NOT NULL,
                        approved BOOLEAN NOT NULL,
                        PRIMARY KEY (user_id, rule_key)
                    );
                    """
                )
            conn.commit()
        _PG_INITIALIZED = True
        return

    target_key = str((db_path if db_path is not None else DEFAULT_KUNDALI_DB).resolve())
    if target_key in _SQLITE_INITIALIZED_PATHS and not force:
        return
    conn = _connect_sqlite(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS kundalis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL DEFAULT 'local',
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
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(kundalis)").fetchall()}
        if "user_id" not in cols:
            conn.execute("ALTER TABLE kundalis ADD COLUMN user_id TEXT NOT NULL DEFAULT 'local'")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_kundalis_user_updated ON kundalis(user_id, updated_at DESC, id DESC)"
        )
        conn.commit()
        _SQLITE_INITIALIZED_PATHS.add(target_key)
    finally:
        conn.close()


def save_kundali(
    payload: dict[str, Any],
    chart: dict[str, Any],
    record_id: int | None = None,
    user_id: str = DEFAULT_USER_ID,
    db_path: Path | None = None,
) -> int:
    now = datetime.now(timezone.utc).isoformat()
    uid = str(user_id or DEFAULT_USER_ID)
    chart_str = json.dumps(chart, ensure_ascii=False)
    time_unk = bool(payload.get("time_unknown"))
    bh = None if time_unk else int(payload["hour"])
    bm = None if time_unk else int(payload["minute"])
    bs = float(payload.get("second", 0.0))

    if is_postgres() and db_path is None:
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                if record_id is not None:
                    cur.execute(
                        """
                        UPDATE kundalis SET
                            name=%s, gender=%s, dob_year=%s, dob_month=%s, dob_day=%s,
                            birth_hour=%s, birth_minute=%s, birth_second=%s, time_unknown=%s,
                            place_name=%s, lat=%s, lon=%s, tz_name=%s, utc_offset_str=%s,
                            chart_json=%s, updated_at=%s
                        WHERE id=%s AND user_id=%s
                        RETURNING id
                        """,
                        (
                            payload["name"], payload.get("gender", ""),
                            int(payload["year"]), int(payload["month"]), int(payload["day"]),
                            bh, bm, bs, time_unk,
                            payload["place_name"], float(payload["lat"]), float(payload["lon"]),
                            payload["tz_name"], chart["meta"]["utc_offset_str"],
                            chart_str, now, int(record_id), uid,
                        ),
                    )
                    row = cur.fetchone()
                    conn.commit()
                    if not row:
                        raise PermissionError("Kundali not found or owned by another user")
                    return int(row["id"])
                cur.execute(
                    """
                    INSERT INTO kundalis (
                        user_id, name, gender, dob_year, dob_month, dob_day,
                        birth_hour, birth_minute, birth_second, time_unknown,
                        place_name, lat, lon, tz_name, utc_offset_str,
                        chart_json, created_at, updated_at
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    RETURNING id
                    """,
                    (
                        uid, payload["name"], payload.get("gender", ""),
                        int(payload["year"]), int(payload["month"]), int(payload["day"]),
                        bh, bm, bs, time_unk,
                        payload["place_name"], float(payload["lat"]), float(payload["lon"]),
                        payload["tz_name"], chart["meta"]["utc_offset_str"],
                        chart_str, now, now,
                    ),
                )
                row = cur.fetchone()
            conn.commit()
            return int(row["id"])

    conn = _connect_sqlite(db_path)
    try:
        if record_id is not None:
            cur = conn.execute(
                """
                UPDATE kundalis SET
                    name=?, gender=?, dob_year=?, dob_month=?, dob_day=?,
                    birth_hour=?, birth_minute=?, birth_second=?, time_unknown=?,
                    place_name=?, lat=?, lon=?, tz_name=?, utc_offset_str=?,
                    chart_json=?, updated_at=?
                WHERE id=? AND user_id=?
                """,
                (
                    payload["name"], payload.get("gender", ""),
                    int(payload["year"]), int(payload["month"]), int(payload["day"]),
                    bh, bm, bs, 1 if time_unk else 0,
                    payload["place_name"], float(payload["lat"]), float(payload["lon"]),
                    payload["tz_name"], chart["meta"]["utc_offset_str"],
                    chart_str, now, record_id, uid,
                ),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise PermissionError("Kundali not found or owned by another user")
            return record_id

        cur = conn.execute(
            """
            INSERT INTO kundalis (
                user_id, name, gender, dob_year, dob_month, dob_day,
                birth_hour, birth_minute, birth_second, time_unknown,
                place_name, lat, lon, tz_name, utc_offset_str,
                chart_json, created_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                uid, payload["name"], payload.get("gender", ""),
                int(payload["year"]), int(payload["month"]), int(payload["day"]),
                bh, bm, bs, 1 if time_unk else 0,
                payload["place_name"], float(payload["lat"]), float(payload["lon"]),
                payload["tz_name"], chart["meta"]["utc_offset_str"],
                chart_str, now, now,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def list_kundalis(user_id: str = DEFAULT_USER_ID, db_path: Path | None = None) -> list[dict[str, Any]]:
    uid = str(user_id or DEFAULT_USER_ID)
    if is_postgres() and db_path is None:
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, user_id, name, gender, dob_year, dob_month, dob_day,
                           birth_hour, birth_minute, birth_second, time_unknown,
                           place_name, lat, lon, tz_name, utc_offset_str, created_at, updated_at
                    FROM kundalis
                    WHERE user_id = %s
                    ORDER BY updated_at DESC, id DESC
                    """,
                    (uid,),
                )
                return [dict(r) for r in cur.fetchall()]

    conn = _connect_sqlite(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, user_id, name, gender, dob_year, dob_month, dob_day,
                   birth_hour, birth_minute, birth_second, time_unknown,
                   place_name, lat, lon, tz_name, utc_offset_str, created_at, updated_at
            FROM kundalis
            WHERE user_id = ?
            ORDER BY updated_at DESC, id DESC
            """,
            (uid,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_kundali(record_id: int, user_id: str = DEFAULT_USER_ID, db_path: Path | None = None) -> dict[str, Any] | None:
    uid = str(user_id or DEFAULT_USER_ID)
    if is_postgres() and db_path is None:
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM kundalis WHERE id = %s AND user_id = %s",
                    (int(record_id), uid),
                )
                row = cur.fetchone()
                if not row:
                    return None
                d = dict(row)
                d["chart"] = json.loads(d["chart_json"])
                d["time_unknown"] = bool(d["time_unknown"])
                return d

    conn = _connect_sqlite(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM kundalis WHERE id = ? AND user_id = ?",
            (record_id, uid),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["chart"] = json.loads(d["chart_json"])
        d["time_unknown"] = bool(d["time_unknown"])
        return d
    finally:
        conn.close()


def delete_kundali(record_id: int, user_id: str = DEFAULT_USER_ID, db_path: Path | None = None) -> bool:
    uid = str(user_id or DEFAULT_USER_ID)
    if is_postgres() and db_path is None:
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM kundalis WHERE id = %s AND user_id = %s", (int(record_id), uid))
                deleted = cur.rowcount > 0
            conn.commit()
            return deleted

    conn = _connect_sqlite(db_path)
    try:
        cur = conn.execute("DELETE FROM kundalis WHERE id = ? AND user_id = ?", (record_id, uid))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def load_user_approvals(user_id: str = DEFAULT_USER_ID) -> dict[str, bool]:
    if is_postgres():
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT rule_key, approved FROM user_approvals WHERE user_id = %s",
                    (str(user_id or DEFAULT_USER_ID),),
                )
                return {str(r["rule_key"]): bool(r["approved"]) for r in cur.fetchall()}
    from app.engine.avakahada import load_approvals
    return load_approvals()


def set_user_approval(key: str, approved: bool, user_id: str = DEFAULT_USER_ID) -> dict[str, bool]:
    if is_postgres():
        uid = str(user_id or DEFAULT_USER_ID)
        with _connect_pg() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO user_approvals (user_id, rule_key, approved)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id, rule_key) DO UPDATE SET approved = EXCLUDED.approved
                    """,
                    (uid, str(key), bool(approved)),
                )
            conn.commit()
        return load_user_approvals(uid)
    from app.engine.knowledge import set_approval
    return set_approval(key, approved)
