"""Historical IANA timezone conversion utilities."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import swisseph as swe


@dataclass(frozen=True)
class ResolvedDateTime:
    local_dt: datetime
    utc_dt: datetime
    tz_name: str
    utc_offset_seconds: int
    utc_offset_str: str
    julian_day_ut: float


def format_utc_offset(seconds: int) -> str:
    sign = "+" if seconds >= 0 else "-"
    total = abs(seconds)
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if secs:
        return f"UTC{sign}{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"UTC{sign}{hrs:02d}:{mins:02d}"


def resolve_local_datetime(
    year: int,
    month: int,
    day: int,
    hour: int,
    minute: int,
    second: int | float,
    tz_name: str,
    fold: int = 0,
) -> ResolvedDateTime:
    """Convert local wall-clock date/time in an IANA timezone to UTC & JD(UT).

    Uses Python zoneinfo backed by tzdata for historical offsets (pre-1950, DST, etc.).
    """
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown IANA timezone: {tz_name!r}") from exc

    sec_int = int(second)
    micro = int(round((second - sec_int) * 1_000_000))
    if micro >= 1_000_000:
        sec_int += 1
        micro -= 1_000_000

    local_dt = datetime(year, month, day, hour, minute, sec_int, micro, tzinfo=tz, fold=fold)
    offset = local_dt.utcoffset()
    if offset is None:
        raise ValueError(f"Could not determine UTC offset for {local_dt} in {tz_name}")
    offset_secs = int(round(offset.total_seconds()))
    utc_dt = local_dt.astimezone(timezone.utc)
    jd_ut = datetime_to_jd_ut(utc_dt)
    return ResolvedDateTime(
        local_dt=local_dt,
        utc_dt=utc_dt,
        tz_name=tz_name,
        utc_offset_seconds=offset_secs,
        utc_offset_str=format_utc_offset(offset_secs),
        julian_day_ut=jd_ut,
    )


def datetime_to_jd_ut(utc_dt: datetime) -> float:
    """Convert a timezone-aware UTC datetime to Julian Day (UT)."""
    if utc_dt.tzinfo is None:
        raise ValueError("utc_dt must be timezone-aware")
    u = utc_dt.astimezone(timezone.utc)
    hour_frac = u.hour + u.minute / 60.0 + (u.second + u.microsecond / 1_000_000.0) / 3600.0
    return float(swe.julday(u.year, u.month, u.day, hour_frac, swe.GREG_CAL))


def jd_ut_to_local_datetime(jd_ut: float, tz_name: str) -> datetime:
    """Convert Julian Day (UT) to a timezone-aware local datetime."""
    year, month, day, hour_frac = swe.revjul(jd_ut, swe.GREG_CAL)
    total_secs = hour_frac * 3600.0
    hr = int(total_secs // 3600)
    rem = total_secs - hr * 3600
    mn = int(rem // 60)
    sec_float = rem - mn * 60
    sec = int(sec_float)
    micro = int(round((sec_float - sec) * 1_000_000))
    if micro >= 1_000_000:
        sec += 1
        micro -= 1_000_000
    if sec >= 60:
        mn += 1
        sec -= 60
    if mn >= 60:
        hr += 1
        mn -= 60
    # Use timedelta from midnight UTC to avoid hour=24 overflow edge cases
    from datetime import timedelta
    base = datetime(year, month, day, tzinfo=timezone.utc)
    utc_dt = base + timedelta(hours=hr, minutes=mn, seconds=sec, microseconds=micro)
    return utc_dt.astimezone(ZoneInfo(tz_name))
