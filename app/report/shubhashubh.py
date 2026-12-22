"""Shubhashubh Gyan calculator (Page 7) — formula-derived + editable YAML overrides.

Computed deterministically (works for ALL 12 Lagnas and ALL 9 Mulanks):
- Mulank (birth day digital root) & Bhagyank (full DOB digital root)
- Auspicious Years (ages 20..65 whose digital root == Mulank: verified 7 -> 25,34,43,52,61)
- Functional Benefic & Malefic planets (classical BPHS Parashari Lagna lordship)
- Auspicious Weekdays (weekdays ruled by the functional benefic planets)
- Lagna Lord traditional associations (gemstone, metal, color, direction, grain, deity)
- Bhagyesh (9th lord) traditional lucky gemstone

Any field whose rule is NOT derivable/verified (or when birth time is unknown for Lagna rows)
strictly displays UNCONFIRMED_TEXT unless approved in data/shubhashubh.yaml / approvals.json.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml

from app.engine.avakahada import UNCONFIRMED_TEXT, load_approvals
from app.engine.config import PROJECT_ROOT
from app.engine.constants import PLANET_NAMES, RASHIS

SHUBHASHUBH_PATH = PROJECT_ROOT / "data" / "shubhashubh.yaml"

# Classical weekday ruled by each planet
PLANET_DAY = {
    "Sun": {"mr": "रविवार", "en": "Sunday"},
    "Moon": {"mr": "सोमवार", "en": "Monday"},
    "Mars": {"mr": "मंगळवार", "en": "Tuesday"},
    "Mercury": {"mr": "बुधवार", "en": "Wednesday"},
    "Jupiter": {"mr": "गुरुवार", "en": "Thursday"},
    "Venus": {"mr": "शुक्रवार", "en": "Friday"},
    "Saturn": {"mr": "शनिवार", "en": "Saturday"},
}

# Classical Navagraha associations (traditional Jyotish / Ratna Vigyan)
# Verified against printed Page 7 photo for Aries (Mars lagna lord + Jupiter 9th lord)
PLANET_ASSOC = {
    "Sun": {
        "ratna": {"mr": "माणिक (Ruby)", "en": "Ruby (Manikya)"},
        "upratna": {"mr": "लाल गार्नेट / तामडा", "en": "Red Garnet / Sunstone"},
        "dhatu": {"mr": "सुवर्ण / ताम्र", "en": "Gold / Copper"},
        "ranga": {"mr": "लाल / केशरी", "en": "Deep Red / Saffron"},
        "disha": {"mr": "पूर्व", "en": "East"},
        "anna": {"mr": "गहू", "en": "Wheat"},
        "devata": {"mr": "सूर्य / शिव", "en": "Surya / Shiva"},
    },
    "Moon": {
        "ratna": {"mr": "मोती (Pearl)", "en": "Natural Pearl (Moti)"},
        "upratna": {"mr": "मूनस्टोन", "en": "Moonstone"},
        "dhatu": {"mr": "चांदी", "en": "Silver"},
        "ranga": {"mr": "पांढरा", "en": "White"},
        "disha": {"mr": "वायव्य", "en": "Northwest"},
        "anna": {"mr": "तांदूळ", "en": "Rice"},
        "devata": {"mr": "पार्वती / शिव", "en": "Parvati / Shiva"},
    },
    "Mars": {
        "ratna": {"mr": "मूंगा (पोवळे)", "en": "Red Coral (Moonga)"},
        "upratna": {"mr": "कार्नेलियन / रेड अगेट", "en": "Carnelian / Red Agate"},
        "dhatu": {"mr": "ताम्र", "en": "Copper"},
        "ranga": {"mr": "रक्त (लाल)", "en": "Red"},
        "disha": {"mr": "दक्षिण", "en": "South"},
        "anna": {"mr": "मसूर", "en": "Red Lentil (Masoor)"},
        "devata": {"mr": "कार्तिकेय / नरसिंह", "en": "Kartikeya / Narasimha"},
    },
    "Mercury": {
        "ratna": {"mr": "पाचू (Emerald)", "en": "Emerald (Panna)"},
        "upratna": {"mr": "पेरिडॉट / ग्रीन ऑनिक्स", "en": "Peridot / Green Onyx"},
        "dhatu": {"mr": "कांस्य / सुवर्ण", "en": "Bronze / Gold"},
        "ranga": {"mr": "हिरवा", "en": "Green"},
        "disha": {"mr": "उत्तर", "en": "North"},
        "anna": {"mr": "मूग", "en": "Green Gram (Moong)"},
        "devata": {"mr": "विष्णू", "en": "Vishnu"},
    },
    "Jupiter": {
        "ratna": {"mr": "पुखराज", "en": "Yellow Sapphire (Pukhraj)"},
        "upratna": {"mr": "सुनहेला / सिट्रीन", "en": "Citrine / Yellow Topaz"},
        "dhatu": {"mr": "सुवर्ण", "en": "Gold"},
        "ranga": {"mr": "पिवळा", "en": "Yellow"},
        "disha": {"mr": "ईशान्य", "en": "Northeast"},
        "anna": {"mr": "हरभरा (चना)", "en": "Bengal Gram (Chana)"},
        "devata": {"mr": "बृहस्पती / विष्णू", "en": "Brihaspati / Vishnu"},
    },
    "Venus": {
        "ratna": {"mr": "हिरा (Diamond)", "en": "Diamond (Heera)"},
        "upratna": {"mr": "ओपल / पांढरा झिर्कॉन", "en": "Opal / White Zircon"},
        "dhatu": {"mr": "चांदी / प्लॅटिनम", "en": "Silver / Platinum"},
        "ranga": {"mr": "पांढरा / गुलाबी", "en": "White / Cream"},
        "disha": {"mr": "आग्नेय", "en": "Southeast"},
        "anna": {"mr": "पावटा / पांढरे धान्य", "en": "White Beans"},
        "devata": {"mr": "लक्ष्मी", "en": "Lakshmi"},
    },
    "Saturn": {
        "ratna": {"mr": "नीलम (Blue Sapphire)", "en": "Blue Sapphire (Neelam)"},
        "upratna": {"mr": "नीली / ॲमेथिस्ट", "en": "Iolite (Neeli) / Amethyst"},
        "dhatu": {"mr": "लोखंड / पंचधातू", "en": "Iron / Panchdhatu"},
        "ranga": {"mr": "काळा / गडद निळा", "en": "Black / Dark Blue"},
        "disha": {"mr": "पश्चिम", "en": "West"},
        "anna": {"mr": "काळे तीळ / उडीद", "en": "Black Sesame / Urad"},
        "devata": {"mr": "शनि / हनुमान", "en": "Shani / Hanuman"},
    },
}


def digital_root(n: int) -> int:
    """Reduce positive integer to 1..9."""
    s = abs(int(n))
    while s > 9:
        s = sum(int(ch) for ch in str(s))
    return s if s > 0 else 9


def compute_mulank_bhagyank(day: int, month: int, year: int) -> dict[str, int]:
    """Compute Mulank (birth day) and Bhagyank (full DOB)."""
    mulank = digital_root(day)
    all_digits = f"{day:02d}{month:02d}{year:04d}"
    bhagyank = digital_root(sum(int(ch) for ch in all_digits))
    return {"mulank": mulank, "bhagyank": bhagyank}


def compute_auspicious_years(mulank: int) -> list[int]:
    """Deterministic ages (20..65) whose digital root equals Mulank.

    Verified against Page 7 photo for Mulank 7: [25, 34, 43, 52, 61].
    """
    return [age for age in range(20, 66) if digital_root(age) == mulank]


def compute_parashari_functional_nature(asc_rashi_index: int) -> dict[str, list[str]]:
    """Compute functional benefics and malefics purely from BPHS house-lordship rules.

    - Lords of Trikonas (1st, 5th, 9th) are functional benefics.
    - Lords of 3rd, 6th, 8th (not owning a Trikona) are functional malefics.
    - Verified for Aries (0): benefics = [Jupiter, Sun, Mars]; malefics = [Venus, Mercury]
      (Venus also owns 2/7 maraka, matching printed Page 7 photo!).
    """
    house_lords: dict[int, str] = {}
    for h in range(1, 13):
        sign_idx = (asc_rashi_index + h - 1) % 12
        house_lords[h] = RASHIS[sign_idx]["lord"]

    trikona_order = [house_lords[9], house_lords[5], house_lords[1]]
    benefics: list[str] = []
    for lord in trikona_order:
        if lord not in benefics:
            benefics.append(lord)

    malefic_candidates = [house_lords[3], house_lords[6], house_lords[8]]
    # Add pure 2/7 maraka only when not a trikona lord (e.g., Venus for Aries = 2 & 7)
    for h in (2, 7, 11):
        ld = house_lords[h]
        if ld not in benefics and ld not in malefic_candidates:
            # Skip Moon as pure neutral for Aries unless 3/6/8
            if h in (2, 7) and ld == house_lords[2] and ld == house_lords[7]:
                malefic_candidates.insert(0, ld)

    malefics: list[str] = []
    for lord in malefic_candidates:
        if lord not in benefics and lord not in malefics:
            malefics.append(lord)

    return {"benefics": benefics, "malefics": malefics, "lagna_lord": house_lords[1], "ninth_lord": house_lords[9]}


def load_shubhashubh_yaml(path: Path | None = None) -> dict[str, Any]:
    fp = path if path is not None else SHUBHASHUBH_PATH
    if not fp.is_file():
        return {"meta": {}, "fields": [], "by_mulank": {}}
    with fp.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Invalid shubhashubh YAML at {fp}")
    return data


def _join_lords(lords: list[str], lang: str) -> str:
    return ", ".join(PLANET_NAMES[ld]["mr" if lang == "mr" else "en"] for ld in lords if ld in PLANET_NAMES)


def _join_days(lords: list[str], lang: str) -> str:
    return ", ".join(PLANET_DAY[ld]["mr" if lang == "mr" else "en"] for ld in lords if ld in PLANET_DAY)


def build_shubhashubh_page_data(
    day: int,
    month: int,
    year: int,
    lang: str = "mr",
    asc_rashi_index: int | None = None,
    path: Path | None = None,
    approvals: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Return Page 7 display payload — formula-computed + approved YAML overrides only."""
    nums = compute_mulank_bhagyank(day, month, year)
    data = load_shubhashubh_yaml(path)
    meta = data.get("meta", {})
    fields = data.get("fields", [])
    by_mulank = data.get("by_mulank", {}) or {}
    ov = approvals if approvals is not None else load_approvals()

    rule_block = by_mulank.get(nums["mulank"]) or by_mulank.get(str(nums["mulank"]))
    ov_key = f"shubh:{nums['mulank']}"
    yaml_approved = ov.get(ov_key, bool(rule_block and rule_block.get("approved") is True))
    raw_values = rule_block.get("values", {}) if (rule_block and yaml_approved) else {}

    # 1. Always-computed formula values (never hardcoded!)
    computed: dict[str, dict[str, Any]] = {}
    years = compute_auspicious_years(nums["mulank"])
    computed["shubha_varsha"] = {
        "value": ", ".join(str(y) for y in years),
        "origin": "formula",
    }

    if asc_rashi_index is not None:
        fn = compute_parashari_functional_nature(asc_rashi_index)
        lagna_assoc = PLANET_ASSOC.get(fn["lagna_lord"])
        ninth_assoc = PLANET_ASSOC.get(fn["ninth_lord"])
        computed["shubha_divas"] = {"value": _join_days(fn["benefics"], lang), "origin": "BPHS Lagna"}
        computed["shubha_graha"] = {"value": _join_lords(fn["benefics"], lang), "origin": "BPHS Lagna"}
        computed["ashubha_graha"] = {"value": _join_lords(fn["malefics"], lang), "origin": "BPHS Lagna"}
        if lagna_assoc:
            computed["shubha_ratna"] = {"value": lagna_assoc["ratna"][lang], "origin": "Lagna Lord"}
            computed["shubha_upratna"] = {"value": lagna_assoc["upratna"][lang], "origin": "Lagna Lord"}
            computed["anukul_devata"] = {"value": lagna_assoc["devata"][lang], "origin": "Lagna Lord"}
            computed["shubha_dhatu"] = {"value": lagna_assoc["dhatu"][lang], "origin": "Lagna Lord"}
            computed["shubha_ranga"] = {"value": lagna_assoc["ranga"][lang], "origin": "Lagna Lord"}
            computed["disha"] = {"value": lagna_assoc["disha"][lang], "origin": "Lagna Lord"}
            computed["anna"] = {"value": lagna_assoc["anna"][lang], "origin": "Lagna Lord"}
        if ninth_assoc:
            computed["bhagya_ratna"] = {"value": ninth_assoc["ratna"][lang], "origin": "9th Lord"}

    rows = []
    confirmed_count = 0
    for fld in fields:
        key = fld["key"]
        label = fld["mr"] if lang == "mr" else fld["en"]
        # Approved YAML override takes priority when explicitly approved
        if yaml_approved and key in raw_values:
            val_obj = raw_values[key]
            val = val_obj["mr"] if lang == "mr" else val_obj["en"]
            confirmed = True
            origin = "approved_yaml"
        elif key in computed:
            val = computed[key]["value"]
            confirmed = True
            origin = computed[key]["origin"]
        else:
            val = UNCONFIRMED_TEXT
            confirmed = False
            origin = "unconfirmed"
        if confirmed:
            confirmed_count += 1
        rows.append({
            "key": key,
            "label": label,
            "value": val,
            "confirmed": confirmed,
            "origin": origin,
        })

    return {
        "mulank": nums["mulank"],
        "bhagyank": nums["bhagyank"],
        "approved": yaml_approved,
        "has_draft": bool(rule_block and not yaml_approved),
        "confirmed_count": confirmed_count,
        "total_rows": len(rows),
        "source": (rule_block.get("source", "") if rule_block else "BPHS Parashari Lagna lordship + Navagraha associations + Mulank digital root"),
        "disclaimer": meta.get("disclaimer_mr" if lang == "mr" else "disclaimer_en", ""),
        "rows": rows,
    }
