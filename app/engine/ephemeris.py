"""Strict Swiss Ephemeris wrapper (requires .se1 files; no Moshier fallback)."""
from __future__ import annotations

from pathlib import Path
from typing import Any
import swisseph as swe

from .config import load_config, resolve_ephe_path


class EphemerisError(RuntimeError):
    """Raised when Swiss Ephemeris data files are missing or Moshier fallback occurs."""


AYANAMSA_MAP = {
    "LAHIRI": swe.SIDM_LAHIRI,
    "TRUE_CITRA": swe.SIDM_TRUE_CITRA,
    "LAHIRI_VP285": swe.SIDM_LAHIRI_VP285,
    "LAHIRI_1940": swe.SIDM_LAHIRI_1940,
    "LAHIRI_ICRC": swe.SIDM_LAHIRI_ICRC,
    "RAMAN": swe.SIDM_RAMAN,
    "KP": swe.SIDM_KRISHNAMURTI,
    "KP_VP291": swe.SIDM_KRISHNAMURTI_VP291,
}

BODY_MAP = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mars": swe.MARS,
    "Mercury": swe.MERCURY,
    "Jupiter": swe.JUPITER,
    "Venus": swe.VENUS,
    "Saturn": swe.SATURN,
    "Uranus": swe.URANUS,
    "Neptune": swe.NEPTUNE,
    "Pluto": swe.PLUTO,
}

HOUSE_SYSTEM_CODES = {
    "PLACIDUS": b"P",
    "PORPHYRY": b"O",
    "SRIPATI": b"O",  # Swiss Ephemeris Porphyry cusps = Sripati madhya; bhava arambha is midpoint
    "EQUAL": b"E",
    "WHOLE_SIGN": b"W",
    "KOCH": b"K",
}


class Ephemeris:
    """Thin, strict Swiss Ephemeris adapter configured from settings.yaml."""

    def __init__(self, cfg: dict[str, Any] | None = None):
        self.cfg = cfg if cfg is not None else load_config()
        self.ephe_path: Path = resolve_ephe_path(self.cfg)
        self.require_swieph: bool = bool(self.cfg.get("ephemeris", {}).get("require_swieph", True))
        self.required_files: list[str] = list(
            self.cfg.get("ephemeris", {}).get("files_required", ["sepl_18.se1", "semo_18.se1"])
        )
        self.ayanamsa_name: str = str(self.cfg.get("zodiac", {}).get("ayanamsa", "LAHIRI")).upper()
        self.node_mode: str = str(self.cfg.get("nodes", {}).get("mode", "true")).lower()
        self._configure()

    def _configure(self) -> None:
        if self.require_swieph:
            if not self.ephe_path.is_dir():
                raise EphemerisError(f"Swiss Ephemeris directory missing: {self.ephe_path}")
            missing = [f for f in self.required_files if not (self.ephe_path / f).is_file()]
            if missing:
                raise EphemerisError(
                    f"Missing required Swiss Ephemeris data files in {self.ephe_path}: {missing}"
                )
        swe.set_ephe_path(str(self.ephe_path))
        if self.ayanamsa_name not in AYANAMSA_MAP:
            raise EphemerisError(f"Unsupported ayanamsa: {self.ayanamsa_name}")
        swe.set_sid_mode(AYANAMSA_MAP[self.ayanamsa_name], 0.0, 0.0)

    def _flags(self, sidereal: bool = True) -> int:
        flags = swe.FLG_SWIEPH | swe.FLG_SPEED
        if sidereal:
            flags |= swe.FLG_SIDEREAL
        return flags

    def _verify_swieph_flag(self, retflag: int, context: str) -> None:
        if self.require_swieph and not (retflag & swe.FLG_SWIEPH):
            raise EphemerisError(
                f"Swiss Ephemeris fell back (retflag={retflag}) during {context}; "
                f"check .se1 files in {self.ephe_path}"
            )

    def verify_available(self, jd_ut: float = 2451545.0) -> dict[str, Any]:
        """Smoke-test that Swiss Ephemeris .se1 files are actually being read."""
        xx, retflag = swe.calc_ut(jd_ut, swe.SUN, self._flags(sidereal=True))
        self._verify_swieph_flag(retflag, "Sun verification")
        xx_m, retflag_m = swe.calc_ut(jd_ut, swe.MOON, self._flags(sidereal=True))
        self._verify_swieph_flag(retflag_m, "Moon verification")
        return {
            "ok": True,
            "ephe_path": str(self.ephe_path),
            "ayanamsa": self.ayanamsa_name,
            "ayanamsa_deg": float(swe.get_ayanamsa_ut(jd_ut)),
            "node_mode": self.node_mode,
            "swisseph_version": swe.version,
            "used_swieph": bool((retflag & swe.FLG_SWIEPH) and (retflag_m & swe.FLG_SWIEPH)),
        }

    def get_ayanamsa(self, jd_ut: float) -> float:
        # Ensure sid_mode is set for this ephemeris instance
        swe.set_sid_mode(AYANAMSA_MAP[self.ayanamsa_name], 0.0, 0.0)
        return float(swe.get_ayanamsa_ut(jd_ut))

    def calc_body(self, jd_ut: float, name: str, sidereal: bool = True) -> tuple[float, float]:
        """Return (longitude_deg [0,360), speed_deg_per_day)."""
        swe.set_ephe_path(str(self.ephe_path))
        if sidereal:
            swe.set_sid_mode(AYANAMSA_MAP[self.ayanamsa_name], 0.0, 0.0)
        if name == "Rahu":
            body_id = swe.TRUE_NODE if self.node_mode == "true" else swe.MEAN_NODE
        elif name == "Ketu":
            rahu_lon, rahu_spd = self.calc_body(jd_ut, "Rahu", sidereal=sidereal)
            return ((rahu_lon + 180.0) % 360.0, rahu_spd)
        elif name in BODY_MAP:
            body_id = BODY_MAP[name]
        else:
            raise ValueError(f"Unknown body name: {name}")

        xx, retflag = swe.calc_ut(jd_ut, body_id, self._flags(sidereal=sidereal))
        self._verify_swieph_flag(retflag, f"calc_body({name})")
        return (float(xx[0]) % 360.0, float(xx[3]))

    def calc_houses(
        self,
        jd_ut: float,
        lat: float,
        lon: float,
        system: str = "PLACIDUS",
    ) -> dict[str, Any]:
        """Calculate sidereal house cusps, Ascendant, and MC."""
        swe.set_ephe_path(str(self.ephe_path))
        swe.set_sid_mode(AYANAMSA_MAP[self.ayanamsa_name], 0.0, 0.0)
        sys_key = system.upper()
        if sys_key not in HOUSE_SYSTEM_CODES:
            raise ValueError(f"Unsupported house system: {system}")
        hsys = HOUSE_SYSTEM_CODES[sys_key]
        cusps, ascmc = swe.houses_ex(jd_ut, lat, lon, hsys, swe.FLG_SIDEREAL)
        return {
            "system": sys_key,
            "cusps": [float(c) % 360.0 for c in cusps],  # 12 cusps, index 0 = house 1
            "asc": float(ascmc[0]) % 360.0,
            "mc": float(ascmc[1]) % 360.0,
            "armc": float(ascmc[2]) % 360.0,
            "vertex": float(ascmc[3]) % 360.0,
        }

    def calc_sunrise_sunset(
        self,
        jd_ut_search_start: float,
        lat: float,
        lon: float,
        mode: str = "disc_center_no_refraction",
        rise: bool = True,
        altitude: float = 0.0,
    ) -> float:
        """Compute sunrise or sunset JD(UT) after jd_ut_search_start."""
        swe.set_ephe_path(str(self.ephe_path))
        rsmi = swe.CALC_RISE if rise else swe.CALC_SET
        if mode == "disc_center_no_refraction":
            rsmi |= swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION
        elif mode == "disc_center_refraction":
            rsmi |= swe.BIT_DISC_CENTER
        elif mode == "upper_limb_refraction":
            pass  # Swiss Ephemeris default: upper limb + refraction
        else:
            raise ValueError(f"Unknown sunrise mode: {mode}")

        geopos = (float(lon), float(lat), float(altitude))
        res, tret = swe.rise_trans(jd_ut_search_start, swe.SUN, rsmi, geopos, 0.0, 0.0, swe.FLG_SWIEPH)
        if res != 0:
            raise EphemerisError(f"rise_trans failed (res={res}) for {'rise' if rise else 'set'}")
        return float(tret[0])
