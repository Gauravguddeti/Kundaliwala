"""Avakahada Chakra (with deterministic Yunja & 108-pada Varga), Ghat Chakra, and Tarachakra."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import yaml

from .config import PROJECT_ROOT
from .constants import (
    ELEMENTS_MR,
    GANA_MR,
    NADI_MR,
    NAKSHATRAS,
    RASHIS,
    TARAS,
    VARNA_MR,
    YONI_MR,
)

UNCONFIRMED_TEXT = "नियम निश्चित नाही / Rule not confirmed"
GHAT_YAML_PATH = PROJECT_ROOT / "data" / "ghat_chakra.yaml"
APPROVALS_PATH = PROJECT_ROOT / "data" / "approvals.json"

# Classical Vashya by Moon sign (for Makar/Dhanu, split at 15°).
# Marathi sample prints "चतु/जल" for Makar 04:25:56 (marking both halves of Capricorn).
VASHYA_BY_SIGN = {
    0: {"mr": "चतुष्पाद", "en": "Chatushpada"},
    1: {"mr": "चतुष्पाद", "en": "Chatushpada"},
    2: {"mr": "द्विपद", "en": "Dwipada (Manava)"},
    3: {"mr": "जलचर", "en": "Jalachara"},
    4: {"mr": "वनचर", "en": "Vanachara"},
    5: {"mr": "द्विपद", "en": "Dwipada (Manava)"},
    6: {"mr": "द्विपद", "en": "Dwipada (Manava)"},
    7: {"mr": "कीटक", "en": "Keeta"},
    8: {"mr": "द्विपद/चतुष्पाद", "en": "Dwipada (0-15°) / Chatushpada (15-30°)"},
    9: {"mr": "चतु/जल", "en": "Chatushpada (0-15°) / Jalachara (15-30°)"},
    10: {"mr": "द्विपद", "en": "Dwipada (Manava)"},
    11: {"mr": "जलचर", "en": "Jalachara"},
}

# Standard 108-Pada Namakshara syllables (27 Nakshatras × 4 Padas)
# Source: Standard Vedic Avakahada Chakra / Muhurta Chintamani
NAKSHATRA_PADA_SYLLABLES: list[tuple[str, str, str, str]] = [
    ("चु", "चे", "चो", "ला"),    # 0 Ashwini
    ("ली", "लू", "ले", "लो"),    # 1 Bharani
    ("अ", "ई", "उ", "ए"),        # 2 Krittika
    ("ओ", "वा", "वी", "वु"),     # 3 Rohini
    ("वे", "वो", "का", "की"),    # 4 Mrigashira
    ("कु", "घ", "ङ", "छ"),       # 5 Ardra
    ("के", "को", "हा", "ही"),    # 6 Punarvasu
    ("हु", "हे", "हो", "डा"),    # 7 Pushya
    ("दी", "डू", "डे", "डो"),    # 8 Ashlesha
    ("मा", "मी", "मू", "मे"),    # 9 Magha
    ("मो", "टा", "टी", "टू"),    # 10 Purva Phalguni
    ("टे", "टो", "पा", "पी"),    # 11 Uttara Phalguni
    ("पू", "ष", "ण", "ठ"),       # 12 Hasta
    ("पे", "पो", "रा", "री"),    # 13 Chitra
    ("रू", "रे", "रो", "ता"),    # 14 Swati
    ("ती", "तू", "ते", "तो"),    # 15 Vishakha
    ("ना", "नी", "नू", "ने"),    # 16 Anuradha
    ("नो", "या", "यी", "यु"),    # 17 Jyeshtha
    ("ये", "यो", "भा", "भी"),    # 18 Mula
    ("भू", "धा", "फा", "ढा"),    # 19 Purva Ashadha
    ("भे", "भो", "जा", "जी"),    # 20 Uttara Ashadha
    ("खी", "खू", "खे", "खो"),    # 21 Shravana
    ("गा", "गी", "गु", "गे"),    # 22 Dhanishta
    ("गो", "सा", "सी", "सु"),    # 23 Shatabhisha
    ("से", "सो", "दा", "दी"),    # 24 Purva Bhadrapada
    ("दू", "थ", "झ", "ञ"),       # 25 Uttara Bhadrapada
    ("दे", "दो", "चा", "ची"),    # 26 Revati
]

# Classical 8 Akshara Vargas (from the initial consonant/vowel of the Namakshara)
# Verified against reference Page 2: Uttara Ashadha pada 3 = जा -> च-वर्ग -> सिंह
_VARGA_GROUPS = [
    (set("अआइईउऊऋएऐओऔ"), {"mr": "गरुड", "en": "Garuda"}),
    (set("कखगघङ"), {"mr": "मार्जार", "en": "Marjara (Cat)"}),
    (set("चछजझञ"), {"mr": "सिंह", "en": "Simha (Lion)"}),
    (set("टठडढण"), {"mr": "श्वान", "en": "Shwana (Dog)"}),
    (set("तथदधन"), {"mr": "सर्प", "en": "Sarpa (Serpent)"}),
    (set("पफबभम"), {"mr": "मूषक", "en": "Mushaka (Rat)"}),
    (set("यरलव"), {"mr": "मृग", "en": "Mriga (Deer)"}),
    (set("शषसह"), {"mr": "मेष", "en": "Mesha (Ram)"}),
]


def load_approvals(path: Path | None = None) -> dict[str, bool]:
    fp = path if path is not None else APPROVALS_PATH
    if not fp.is_file():
        return {}
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        return {str(k): bool(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except Exception:
        return {}


def compute_yunja(nakshatra_index: int) -> dict[str, str]:
    """Deterministic 3-part Yunja from Nakshatra index (0..26).

    0..8 (Ashwini-Ashlesha): Adi/Poorva
    9..17 (Magha-Jyeshtha): Madhya
    18..26 (Mula-Revati): Antya (matches printed reference Page 2: Uttara Ashadha = अंत्य)
    """
    idx = int(nakshatra_index) % 27
    if idx < 9:
        return {"mr": "आद्य", "en": "Adi (Poorva)"}
    if idx < 18:
        return {"mr": "मध्य", "en": "Madhya"}
    return {"mr": "अंत्य", "en": "Antya"}


def compute_varga(nakshatra_index: int, pada: int) -> dict[str, Any]:
    """Deterministic 8-class Varga from Nakshatra + Pada birth syllable (Namakshara)."""
    idx = int(nakshatra_index) % 27
    p = min(max(int(pada), 1), 4)
    syllable = NAKSHATRA_PADA_SYLLABLES[idx][p - 1]
    base_char = syllable[0]
    for chars, vinfo in _VARGA_GROUPS:
        if base_char in chars:
            return {"mr": vinfo["mr"], "en": vinfo["en"], "syllable": syllable, "confirmed": True}
    return {"mr": UNCONFIRMED_TEXT, "en": UNCONFIRMED_TEXT, "syllable": syllable, "confirmed": False}


def compute_avakahada(
    moon_rashi_index: int,
    moon_nakshatra_index: int,
    current_yoga_mr: str,
    current_yoga_en: str,
    current_karana_mr: str,
    current_karana_en: str,
    moon_pada: int | None = None,
) -> dict[str, Any]:
    r = RASHIS[moon_rashi_index]
    n = NAKSHATRAS[moon_nakshatra_index]
    vashya = VASHYA_BY_SIGN[moon_rashi_index]
    yunja = compute_yunja(moon_nakshatra_index)
    varga = (
        compute_varga(moon_nakshatra_index, moon_pada)
        if moon_pada is not None
        else {"mr": UNCONFIRMED_TEXT, "en": UNCONFIRMED_TEXT, "confirmed": False}
    )

    return {
        "yoga": {"mr": current_yoga_mr, "en": current_yoga_en, "confirmed": True},
        "karana": {"mr": current_karana_mr, "en": current_karana_en, "confirmed": True},
        "varna": {"mr": VARNA_MR[r["varna"]], "en": r["varna"], "confirmed": True},
        "tatva": {"mr": ELEMENTS_MR[r["element"]], "en": r["element"], "confirmed": True},
        "vashya": {"mr": vashya["mr"], "en": vashya["en"], "confirmed": True},
        "varga": {
            "mr": varga["mr"],
            "en": varga["en"],
            "syllable": varga.get("syllable", ""),
            "confirmed": bool(varga["confirmed"]),
        },
        "yoni": {"mr": YONI_MR[n["yoni"]], "en": n["yoni"], "confirmed": True},
        "gana": {"mr": GANA_MR[n["gana"]], "en": n["gana"], "confirmed": True},
        "yunja": {"mr": yunja["mr"], "en": yunja["en"], "confirmed": True},
        "nadi": {"mr": NADI_MR[n["nadi"]], "en": n["nadi"], "confirmed": True},
    }


def load_ghat_chakra_table(path: Path | None = None) -> dict[int, dict[str, Any]]:
    fp = path if path is not None else GHAT_YAML_PATH
    if not fp.is_file():
        return {}
    raw = yaml.safe_load(fp.read_text(encoding="utf-8")) or {}
    by_rashi = raw.get("by_rashi") or {}
    return {int(k): v for k, v in by_rashi.items()}


def compute_ghat_chakra(
    moon_rashi_index: int,
    lang: str = "mr",
    path: Path | None = None,
    approvals: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Load Ghat Chakra for Moon Rashi — shows values ONLY when approved (or user-approved)."""
    table = load_ghat_chakra_table(path)
    row = table.get(int(moon_rashi_index))
    ov = approvals if approvals is not None else load_approvals()
    ov_key = f"ghat:{int(moon_rashi_index)}"
    is_approved = ov.get(ov_key, bool(row and row.get("approved") is True))

    field_keys = ("masa", "tithi", "divas", "nakshatra", "yoga", "karana", "prahar", "chandra", "stree_chandra")
    if row and is_approved:
        fields_mr = {k: str(row[k]["mr"]) for k in field_keys}
        fields_en = {k: str(row[k]["en"]) for k in field_keys}
        return {
            "confirmed": True,
            "message": "",
            "source": str(row.get("source", "")),
            "moon_rashi_index": int(moon_rashi_index),
            "fields": fields_en if lang == "en" else fields_mr,
            "fields_mr": fields_mr,
            "fields_en": fields_en,
        }

    return {
        "confirmed": False,
        "has_draft": bool(row),
        "message": UNCONFIRMED_TEXT,
        "source": str(row.get("source", "")) if row else "",
        "moon_rashi_index": int(moon_rashi_index),
        "fields": {k: UNCONFIRMED_TEXT for k in field_keys},
        "fields_mr": {k: UNCONFIRMED_TEXT for k in field_keys},
        "fields_en": {k: UNCONFIRMED_TEXT for k in field_keys},
    }


def compute_tarachakra(moon_nakshatra_index: int) -> dict[str, Any]:
    """Compute the 3x9 Tarachakra starting from the birth nakshatra + Nakshatra lord row."""
    columns = []
    for col in range(9):
        rows = []
        for cycle in range(3):
            idx = (moon_nakshatra_index + col + cycle * 9) % 27
            nk = NAKSHATRAS[idx]
            rows.append({
                "index": idx,
                "mr": nk["mr"],
                "mr_short": nk["mr_short"],
                "en": nk["en"],
            })
        lord = NAKSHATRAS[(moon_nakshatra_index + col) % 27]["lord"]
        columns.append({
            "tara_mr": TARAS[col]["mr"],
            "tara_en": TARAS[col]["en"],
            "nakshatras": rows,
            "lord": lord,
        })
    return {"columns": columns}
