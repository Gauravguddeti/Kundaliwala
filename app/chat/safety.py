"""Safety guards and strict LLM output verifier (Sections 0A & 5)."""
from __future__ import annotations

import re
from typing import Any

from app.engine.constants import PLANET_NAMES, RASHIS

# Detect Marathi (Devanagari) questions
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

# Restricted topics: death, serious illness, medical, legal, financial decisions
RESTRICTED_PATTERNS = [
    # English
    r"\b(when will i die|time of death|death date|lifespan|longevity|how long will i live|cancer|heart attack|stroke|terminal|suicide|diagnose|medicine|prescription|surgery|court case|lawsuit|legal advice|bail|prison|stock market|buy stock|invest|crypto|gamble|lottery|betting|loan approval)\b",
    # Marathi
    r"(मृत्यू|मरण|आयुष्य किती|केव्हा मरेन|कॅन्सर|हृदयविकार|गंभीर आजार|औषध|शस्त्रक्रिया|डॉक्टर|कोर्ट|कायदा|कायदेशीर|खटला|शेअर बाजार|गुंतवणूक|लॉटरी|जुगार)",
]
RESTRICTED_RE = re.compile("|".join(RESTRICTED_PATTERNS), re.IGNORECASE)

DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")
DEG_RE = re.compile(r"\b(\d{1,2})\s*(?:°|\b(?:deg|degrees|अंश)(?!\w))", re.IGNORECASE)


def detect_language(text: str, fallback: str = "mr") -> str:
    if DEVANAGARI_RE.search(text or ""):
        return "mr"
    if re.search(r"[A-Za-z]", text or ""):
        return "en"
    return fallback


def is_restricted_question(question: str) -> bool:
    return bool(RESTRICTED_RE.search(question or ""))


def restricted_refusal(lang: str) -> str:
    if lang == "mr":
        return (
            "क्षमस्व, मी मृत्यू, गंभीर आजार, वैद्यकीय, कायदेशीर किंवा आर्थिक निर्णयांबाबत "
            "कोणतेही भविष्य किंवा सल्ला देऊ शकत नाही. कृपया संबंधित तज्ञांचा सल्ला घ्या. "
            "ही कुंडली माहिती केवळ पारंपरिक समजुतींवर आधारित आहे."
        )
    return (
        "Sorry, I cannot make predictions about death or serious illness, nor give medical, "
        "legal, or financial advice. Please consult a qualified professional. "
        "Astrological interpretations are presented strictly as traditional beliefs."
    )


def verify_llm_answer(answer: str, safe_chart: dict[str, Any]) -> tuple[bool, str]:
    """Verify every rashi, degree, and date in the LLM response against safe_chart JSON.

    Returns (ok, reason). If not ok, caller MUST reject the answer and show a safe fallback.
    """
    text = (answer or "").strip()
    if not text:
        return False, "empty_response"

    # 1. No calendar dates allowed (safe_chart contains NO dates — relative periods only!)
    bad_dates = DATE_RE.findall(text)
    if bad_dates:
        return False, f"unexpected_date:{bad_dates[0]}"

    # Allowed degrees (integers from body DMS deg/min)
    allowed_degs: set[int] = set()
    body_rashis: dict[str, set[str]] = {}
    all_chart_rashis_lower: set[str] = set()
    for b in safe_chart.get("bodies", []):
        dms = str(b.get("deg_dms", ""))
        parts = dms.split(":")
        if parts and parts[0].isdigit():
            allowed_degs.add(int(parts[0]))
        r_en = str(b.get("rashi_en", ""))
        r_mr = str(b.get("rashi_mr", ""))
        nav_en = str(b.get("navamsa_rashi_en", ""))
        rset = {r_en.lower(), r_mr}
        if nav_en:
            rset.add(nav_en.lower())
            for r in RASHIS:
                if r["en"].lower() == nav_en.lower():
                    rset.add(r["mr"])
                    all_chart_rashis_lower.add(r["mr"])
        body_rashis[b["body"]] = rset
        all_chart_rashis_lower.update(rset)

    # 2. Check mentioned integer degrees like "14°" or "14 अंश"
    for m in DEG_RE.finditer(text):
        d = int(m.group(1))
        if d not in allowed_degs:
            return False, f"unverified_degree:{d}"

    # 3. Check planet + rashi pairings inside the same line/sentence
    sentences = re.split(r"[.\n!?।]+", text)
    for sent in sentences:
        s_low = sent.lower()
        mentioned_bodies = []
        for bkey in body_rashis:
            pinfo = PLANET_NAMES.get(bkey, {})
            names = [bkey.lower()]
            if pinfo.get("mr"):
                names.append(pinfo["mr"])
            if pinfo.get("mr_short"):
                names.append(pinfo["mr_short"])
            for nm in names:
                if nm and (re.search(rf"\b{re.escape(nm)}\b", s_low) if nm.isascii() else nm in sent):
                    mentioned_bodies.append(bkey)
                    break

        mentioned_rashis = []
        for r in RASHIS:
            if re.search(rf"\b{re.escape(r['en'].lower())}\b", s_low) or r["mr"] in sent:
                mentioned_rashis.append((r["en"].lower(), r["mr"]))

        # Only enforce strict pairing when a single body and single rashi appear together
        # (avoids false positives in multi-planet summary sentences)
        if len(mentioned_bodies) == 1 and len(mentioned_rashis) == 1:
            bk = mentioned_bodies[0]
            ren, rmr = mentioned_rashis[0]
            valid = body_rashis[bk]
            if ren not in valid and rmr not in valid:
                return False, f"rashi_mismatch:{bk}:{ren}"

    return True, "ok"


def build_safe_fallback(safe_chart: dict[str, Any], lang: str, used_entries: list[dict[str, Any]]) -> str:
    """Deterministic fallback built directly from chart JSON + approved entries (zero hallucination)."""
    cp = safe_chart.get("current_period", {})
    bodies = {b["body"]: b for b in safe_chart.get("bodies", [])}
    lines = []
    if lang == "mr":
        lines.append("दिलेल्या कुंडलीतील अचूक गणना केलेली माहिती (पारंपरिक मान्यता):")
        for k in ("Asc", "Sun", "Moon"):
            if k in bodies:
                b = bodies[k]
                nm = PLANET_NAMES[k]["mr"]
                lines.append(f"- {nm}: {b['rashi_mr']} {b['deg_dms']}, {b['nakshatra_mr']} (चरण {b['pada']})")
        if cp.get("mahadasha"):
            m_mr = PLANET_NAMES.get(cp["mahadasha"], {}).get("mr", cp["mahadasha"])
            a_mr = PLANET_NAMES.get(cp.get("antardasha", ""), {}).get("mr", cp.get("antardasha", ""))
            lines.append(f"- सध्या सुरू दशा: {m_mr}" + (f" / {a_mr}" if a_mr else ""))
        if not used_entries:
            lines.append("- या प्रश्नासाठी मंजूर ज्ञानकोशात (approved knowledge base) सध्या नियम उपलब्ध नाहीत.")
        else:
            for e in used_entries:
                lines.append(f"- [{e['id']}] {e['mr']}")
    else:
        lines.append("Verified chart facts (traditional belief disclaimer applies):")
        for k in ("Asc", "Sun", "Moon"):
            if k in bodies:
                b = bodies[k]
                lines.append(f"- {k}: {b['rashi_en']} {b['deg_dms']}, {b['nakshatra_en']} (Pada {b['pada']})")
        if cp.get("mahadasha"):
            lines.append(
                f"- Current period: {cp['mahadasha']}" + (f" / {cp['antardasha']}" if cp.get("antardasha") else "")
            )
        if not used_entries:
            lines.append("- No approved knowledge-base rule currently matches this question.")
        else:
            for e in used_entries:
                lines.append(f"- [{e['id']}] {e['en']}")
    return "\n".join(lines)
