"""North Indian Ashtakoota (36-point) Kundali Matching / Gun Milan engine.

Uses textbook Muhurta Chintamani / Ashtakoota matrices (cross-checked against PyJHora;
fixes PyJHora's known Tara & Varna inversions so every score follows classical North Indian rules).
All interpretations are marked as traditional beliefs only.
"""
from __future__ import annotations

from typing import Any
from .constants import GANA_MR, NADI_MR, NAKSHATRAS, PLANET_NAMES, RASHIS, VARNA_MR, YONI_MR

# 0=Brahmin, 1=Kshatriya, 2=Vaishya, 3=Shudra (rows=Girl, cols=Boy)
# Classical rule: Boy's Varna >= Girl's Varna (smaller rank number = higher order) -> 1
_VARNA_RANK = {"Brahmin": 0, "Kshatriya": 1, "Vaishya": 2, "Shudra": 3}

# 0=Chatushpada, 1=Manava(Dwipada), 2=Jalachara, 3=Vanachara, 4=Keeta
_VASHYA_MR = {0: "चतुष्पाद", 1: "द्विपद (मानव)", 2: "जलचर", 3: "वनचर", 4: "कीटक"}
_VASHYA_EN = {0: "Chatushpada", 1: "Manava (Human)", 2: "Jalachara", 3: "Vanachara", 4: "Keeta"}
_VASHYA_MATRIX = [
    [2.0, 0.5, 1.0, 0.0, 2.0],
    [0.5, 2.0, 0.0, 0.0, 0.0],
    [1.0, 0.0, 2.0, 2.0, 2.0],
    [0.0, 0.0, 2.0, 2.0, 0.0],
    [1.0, 0.0, 1.0, 0.0, 2.0],
]

# 0=Horse, 1=Elephant, 2=Sheep, 3=Serpent, 4=Dog, 5=Cat, 6=Rat,
# 7=Cow, 8=Buffalo, 9=Tiger, 10=Deer, 11=Monkey, 12=Mongoose, 13=Lion
_YONI_INDEX = {
    "Horse": 0, "Elephant": 1, "Sheep": 2, "Serpent": 3, "Dog": 4, "Cat": 5, "Rat": 6,
    "Cow": 7, "Buffalo": 8, "Tiger": 9, "Deer": 10, "Monkey": 11, "Mongoose": 12, "Lion": 13,
}
_YONI_MATRIX = [
    [4, 2, 2, 3, 2, 2, 2, 1, 0, 1, 1, 3, 2, 1],
    [2, 4, 3, 3, 2, 2, 2, 2, 3, 1, 2, 3, 2, 0],
    [2, 3, 4, 2, 1, 2, 1, 3, 3, 1, 2, 0, 3, 1],
    [3, 3, 2, 4, 2, 1, 1, 1, 1, 2, 2, 2, 0, 2],
    [2, 2, 1, 2, 4, 2, 1, 2, 2, 1, 0, 2, 1, 1],
    [2, 2, 2, 1, 2, 4, 0, 2, 2, 1, 3, 3, 2, 1],
    [2, 2, 1, 1, 1, 0, 4, 2, 2, 2, 2, 2, 1, 2],
    [1, 2, 3, 1, 2, 2, 2, 4, 3, 0, 3, 2, 2, 1],
    [0, 3, 3, 1, 2, 2, 2, 3, 4, 1, 2, 2, 2, 1],
    [1, 1, 1, 2, 1, 1, 2, 0, 1, 4, 1, 1, 2, 1],
    [1, 2, 2, 2, 0, 3, 2, 3, 2, 1, 4, 2, 2, 1],
    [3, 3, 0, 2, 2, 3, 2, 2, 2, 1, 2, 4, 3, 2],
    [2, 2, 3, 0, 1, 2, 1, 2, 2, 2, 2, 3, 4, 2],
    [1, 0, 1, 2, 1, 1, 2, 1, 1, 1, 1, 2, 2, 4],
]

# Graha Maitri: 0=Sun, 1=Moon, 2=Mars, 3=Mercury, 4=Jupiter, 5=Venus, 6=Saturn
_LORD_IDX = {"Sun": 0, "Moon": 1, "Mars": 2, "Mercury": 3, "Jupiter": 4, "Venus": 5, "Saturn": 6}
_MAITRI_MATRIX = [
    [5.0, 5.0, 5.0, 4.0, 5.0, 0.0, 0.0],
    [5.0, 5.0, 4.0, 1.0, 4.0, 0.5, 0.5],
    [5.0, 4.0, 5.0, 0.5, 5.0, 3.0, 0.5],
    [4.0, 1.0, 0.5, 5.0, 0.5, 5.0, 4.0],
    [5.0, 4.0, 5.0, 0.5, 5.0, 0.5, 3.0],
    [0.0, 0.5, 3.0, 5.0, 0.5, 5.0, 5.0],
    [0.0, 0.5, 0.5, 4.0, 3.0, 5.0, 5.0],
]

# Gana: 0=Deva, 1=Manushya, 2=Rakshasa (rows=Girl, cols=Boy)
_GANA_IDX = {"Deva": 0, "Manushya": 1, "Rakshasa": 2}
_GANA_MATRIX = [
    [6, 6, 0],
    [5, 6, 0],
    [1, 0, 6],
]

# Bhakoot: rows=Girl sign (0..11), cols=Boy sign (0..11) -> 7 or 0
_BHAKOOT_GOOD_DIFFS = {0, 2, 3, 6, 9, 10}  # 1/1, 3/11, 4/10, 7/7


def _vashya_group(moon_lon_deg: float) -> int:
    lon = moon_lon_deg % 360.0
    r_idx = int(lon // 30.0) % 12
    deg = lon % 30.0
    if r_idx in (0, 1):
        return 0  # Aries, Taurus -> Chatushpada
    if r_idx in (2, 5, 6, 10):
        return 1  # Gemini, Virgo, Libra, Aquarius -> Manava
    if r_idx in (3, 11):
        return 2  # Cancer, Pisces -> Jalachara
    if r_idx == 4:
        return 3  # Leo -> Vanachara
    if r_idx == 7:
        return 4  # Scorpio -> Keeta
    if r_idx == 8:  # Sagittarius: 0-15 Manava, 15-30 Chatushpada
        return 1 if deg < 15.0 else 0
    # Capricorn (9): 0-15 Chatushpada, 15-30 Jalachara
    return 0 if deg < 15.0 else 2


def _tara_half_score(from_nak: int, to_nak: int) -> tuple[float, int]:
    """Count inclusively from `from_nak` to `to_nak`, mod 9 (1..9). Malefic: 3(Vipat), 5(Pratyari), 7(Vadha)."""
    dist = ((to_nak - from_nak) % 27) + 1
    tara = ((dist - 1) % 9) + 1
    return (0.0 if tara in (3, 5, 7) else 1.5), tara


def _manglik_check(chart: dict[str, Any]) -> dict[str, Any]:
    """Traditional Mars placement check in houses {1, 4, 7, 8, 12} from Lagna (and Moon)."""
    bmap = {b["key"]: b for b in chart.get("bodies", [])}
    mars = bmap.get("Mars")
    moon = bmap.get("Moon")
    if not mars:
        return {"known": False, "is_manglik": False, "houses": []}
    manglik_houses = {1, 4, 7, 8, 12}
    lagna_h = mars.get("lagna_house")
    moon_h = (((mars["rashi_index"] - moon["rashi_index"]) % 12) + 1) if moon else None
    from_lagna = (lagna_h in manglik_houses) if lagna_h else False
    from_moon = (moon_h in manglik_houses) if moon_h else False
    return {
        "known": lagna_h is not None,
        "lagna_house": lagna_h,
        "moon_house": moon_h,
        "from_lagna": from_lagna,
        "from_moon": from_moon,
        "is_manglik": from_lagna,
    }


def compute_gun_milan(bride_chart: dict[str, Any], groom_chart: dict[str, Any]) -> dict[str, Any]:
    """Compute full 36-point Ashtakoota Gun Milan between two calculated Kundali charts."""
    b_moon = next(b for b in bride_chart["bodies"] if b["key"] == "Moon")
    g_moon = next(b for b in groom_chart["bodies"] if b["key"] == "Moon")

    br_idx, gr_idx = int(b_moon["rashi_index"]), int(g_moon["rashi_index"])
    bn_idx, gn_idx = int(b_moon["nakshatra_index"]), int(g_moon["nakshatra_index"])

    br, gr = RASHIS[br_idx], RASHIS[gr_idx]
    bn, gn = NAKSHATRAS[bn_idx], NAKSHATRAS[gn_idx]

    # 1. Varna (max 1)
    bv_rank, gv_rank = _VARNA_RANK[br["varna"]], _VARNA_RANK[gr["varna"]]
    varna_pts = 1.0 if gv_rank <= bv_rank else 0.0

    # 2. Vashya (max 2) — exact Moon longitude (15° split for Dhanu/Makar)
    bv_grp, gv_grp = _vashya_group(b_moon["longitude"]), _vashya_group(g_moon["longitude"])
    vashya_pts = float(_VASHYA_MATRIX[bv_grp][gv_grp])

    # 3. Tara / Dina (max 3) — textbook rule (3=Vipat, 5=Pratyari, 7=Vadha get 0)
    t1_pts, t1_num = _tara_half_score(bn_idx, gn_idx)
    t2_pts, t2_num = _tara_half_score(gn_idx, bn_idx)
    tara_pts = t1_pts + t2_pts

    # 4. Yoni (max 4)
    yoni_pts = float(_YONI_MATRIX[_YONI_INDEX[bn["yoni"]]][_YONI_INDEX[gn["yoni"]]])

    # 5. Graha Maitri (max 5)
    maitri_pts = float(_MAITRI_MATRIX[_LORD_IDX[br["lord"]]][_LORD_IDX[gr["lord"]]])

    # 6. Gana (max 6)
    gana_pts = float(_GANA_MATRIX[_GANA_IDX[bn["gana"]]][_GANA_IDX[gn["gana"]]])

    # 7. Bhakoot (max 7)
    r_diff = (gr_idx - br_idx) % 12
    bhakoot_pts = 7.0 if r_diff in _BHAKOOT_GOOD_DIFFS else 0.0

    # 8. Nadi (max 8)
    nadi_pts = 0.0 if bn["nadi"] == gn["nadi"] else 8.0

    kootas = [
        {
            "key": "varna", "mr": "वर्ण", "en": "Varna", "max": 1, "score": varna_pts,
            "bride_mr": VARNA_MR[br["varna"]], "bride_en": br["varna"],
            "groom_mr": VARNA_MR[gr["varna"]], "groom_en": gr["varna"],
            "note_mr": "आध्यात्मिक व कार्यप्रवृत्तीचा मेळ", "note_en": "Temperament & outlook alignment",
        },
        {
            "key": "vashya", "mr": "वश्य", "en": "Vashya", "max": 2, "score": vashya_pts,
            "bride_mr": _VASHYA_MR[bv_grp], "bride_en": _VASHYA_EN[bv_grp],
            "groom_mr": _VASHYA_MR[gv_grp], "groom_en": _VASHYA_EN[gv_grp],
            "note_mr": "परस्पर आकर्षण व समजूतदारपणा", "note_en": "Mutual attraction & harmony",
        },
        {
            "key": "tara", "mr": "तारा", "en": "Tara", "max": 3, "score": tara_pts,
            "bride_mr": f"तारा {t1_num}", "bride_en": f"Tara {t1_num}",
            "groom_mr": f"तारा {t2_num}", "groom_en": f"Tara {t2_num}",
            "note_mr": "नक्षत्रावरून शुभ/अशुभ सुसंवाद (३, ५, ७ अशुभ मानले जातात)", "note_en": "Nakshatra harmony (3, 5, 7 traditionally unfavourable)",
        },
        {
            "key": "yoni", "mr": "योनि", "en": "Yoni", "max": 4, "score": yoni_pts,
            "bride_mr": YONI_MR[bn["yoni"]], "bride_en": bn["yoni"],
            "groom_mr": YONI_MR[gn["yoni"]], "groom_en": gn["yoni"],
            "note_mr": "स्वभाव व भावनिक/शारीरिक सुसंवाद", "note_en": "Instinctive & emotional compatibility",
        },
        {
            "key": "maitri", "mr": "ग्रह मैत्री", "en": "Graha Maitri", "max": 5, "score": maitri_pts,
            "bride_mr": PLANET_NAMES[br["lord"]]["mr"], "bride_en": br["lord"],
            "groom_mr": PLANET_NAMES[gr["lord"]]["mr"], "groom_en": gr["lord"],
            "note_mr": "राशी स्वामींमधील मैत्री व मानसिक जुळणी", "note_en": "Mental rapport via Moon sign lords",
        },
        {
            "key": "gana", "mr": "गण", "en": "Gana", "max": 6, "score": gana_pts,
            "bride_mr": GANA_MR[bn["gana"]], "bride_en": bn["gana"],
            "groom_mr": GANA_MR[gn["gana"]], "groom_en": gn["gana"],
            "note_mr": "स्वभाव प्रकृती (देव, मनुष्य, राक्षस)", "note_en": "Personality group (Deva, Manushya, Rakshasa)",
        },
        {
            "key": "bhakoot", "mr": "भकूट", "en": "Bhakoot", "max": 7, "score": bhakoot_pts,
            "bride_mr": br["mr"], "bride_en": br["en"],
            "groom_mr": gr["mr"], "groom_en": gr["en"],
            "note_mr": "चंद्र राशींमधील अंतर (२/१२, ५/९, ६/८ अशुभ मानले जातात)", "note_en": "Moon-sign distance (2/12, 5/9, 6/8 flagged as Bhakoot Dosha)",
        },
        {
            "key": "nadi", "mr": "नाडी", "en": "Nadi", "max": 8, "score": nadi_pts,
            "bride_mr": NADI_MR[bn["nadi"]], "bride_en": bn["nadi"],
            "groom_mr": NADI_MR[gn["nadi"]], "groom_en": gn["nadi"],
            "note_mr": "एकच नाडी असल्यास पारंपरिक नाडी दोष मानला जातो", "note_en": "Same Nadi traditionally triggers Nadi Dosha",
        },
    ]

    total = round(sum(k["score"] for k in kootas), 1)
    if total >= 28:
        verdict_mr, verdict_en, tier = "उत्तम जुळणी (पारंपरिक मान्यता)", "Excellent Match (Traditional)", "good"
    elif total >= 18:
        verdict_mr, verdict_en, tier = "योग्य / मध्यम जुळणी (पारंपरिक मान्यता)", "Acceptable / Average Match (Traditional)", "ok"
    else:
        verdict_mr, verdict_en, tier = "कमी गुण (१८ पेक्षा कमी — पारंपरिक मान्यता)", "Low Score (Below 18 — Traditional)", "low"

    doshas = []
    if nadi_pts == 0:
        doshas.append({"key": "nadi", "mr": "नाडी दोष (दोघांची नाडी एकच आहे)", "en": "Nadi Dosha (same Nadi)"})
    if bhakoot_pts == 0:
        doshas.append({"key": "bhakoot", "mr": "भकूट दोष (राशी अंतर अशुभ मानले जाते)", "en": "Bhakoot Dosha (2/12, 5/9, or 6/8 relation)"})
    if gana_pts == 0:
        doshas.append({"key": "gana", "mr": "गण दोष (गण भिन्नता)", "en": "Gana Dosha (0 points in Gana)"})

    return {
        "total": total,
        "max_total": 36,
        "tier": tier,
        "verdict_mr": verdict_mr,
        "verdict_en": verdict_en,
        "kootas": kootas,
        "doshas": doshas,
        "manglik": {
            "bride": _manglik_check(bride_chart),
            "groom": _manglik_check(groom_chart),
        },
        "bride_summary": {"rashi_mr": br["mr"], "rashi_en": br["en"], "nak_mr": bn["mr"], "nak_en": bn["en"], "pada": b_moon["pada"]},
        "groom_summary": {"rashi_mr": gr["mr"], "rashi_en": gr["en"], "nak_mr": gn["mr"], "nak_en": gn["en"], "pada": g_moon["pada"]},
    }
