"""Chatbot orchestration: PII stripping, approved-KB matching, LLM fallback, output verification."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.engine.calculator import to_chat_json
from app.engine.knowledge import load_approved_entries
from .providers import ProviderError, get_configured_providers
from .safety import (
    build_safe_fallback,
    detect_language,
    is_restricted_question,
    restricted_refusal,
    verify_llm_answer,
)


def match_approved_entries(
    question: str,
    safe_chart: dict[str, Any],
    knowledge_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Return ONLY approved entries relevant to the question and/or chart."""
    approved = load_approved_entries(knowledge_dir)
    if not approved:
        return []
    q_low = (question or "").lower()
    matched = []
    for e in approved:
        eid = e["id"].lower()
        cat = e["category"].lower()
        text_blob = f"{e['mr']} {e['en']} {eid} {cat}".lower()
        # Simple keyword overlap on id/category/key terms
        tokens = [t for t in q_low.replace("?", " ").replace(",", " ").split() if len(t) >= 3]
        if any(tok in text_blob for tok in tokens):
            matched.append(e)
            continue
        # Match chart-specific flags
        if "vargottama" in eid and safe_chart.get("vargottama") and ("वर्गोत्तम" in q_low or "vargottama" in q_low):
            matched.append(e)
        elif "pushkar" in eid and ("पुष्कर" in q_low or "pushkar" in q_low):
            matched.append(e)
        elif "sade_sati" in eid and ("साडेसाती" in q_low or "sade" in q_low or "saturn" in q_low or "शनि" in q_low):
            matched.append(e)
    return matched


def ask_kundali_chat(
    question: str,
    chart: dict[str, Any],
    ui_lang: str = "mr",
    providers: list[Any] | None = None,
    knowledge_dir: Path | None = None,
) -> dict[str, Any]:
    """Answer a user question strictly from PII-stripped chart JSON + approved KB entries."""
    q = (question or "").strip()
    lang = detect_language(q, fallback=ui_lang)
    if not q:
        msg = "कृपया प्रश्न लिहा." if lang == "mr" else "Please enter a question."
        return {"answer": msg, "lang": lang, "provider": "none", "used_entries": [], "verified": True, "offline": False}

    # 1. Safety refusal before calling any LLM
    if is_restricted_question(q):
        return {
            "answer": restricted_refusal(lang),
            "lang": lang,
            "provider": "safety_guard",
            "used_entries": [],
            "verified": True,
            "offline": False,
            "refused": True,
        }

    # 2. Strip ALL PII (name, DOB, birth time, place, calendar dates)
    safe_chart = to_chat_json(chart)
    used_entries = match_approved_entries(q, safe_chart, knowledge_dir=knowledge_dir)
    used_entry_meta = [{"id": e["id"], "category": e["category"], "source": e["source"]} for e in used_entries]

    # 3. Build strict grounded prompt
    lang_name = "Marathi (Devanagari script)" if lang == "mr" else "English"
    kb_payload = [
        {"id": e["id"], "source": e["source"], "mr": e["mr"], "en": e["en"]}
        for e in used_entries
    ]
    system_prompt = (
        f"You are a factual Vedic astrology assistant. Reply strictly in {lang_name}.\n"
        "RULES:\n"
        "1. Use ONLY the provided CHART_JSON and APPROVED_RULES. Never invent planetary positions, signs, degrees, yogas, dates, or interpretations.\n"
        "2. Do NOT print any calendar dates (no DD/MM/YYYY or YYYY-MM-DD). Use relative terms like 'current mahadasha' or 'current antardasha'.\n"
        "3. Never predict death or serious illness, and never give medical, legal, or financial advice.\n"
        "4. Present any astrological interpretation explicitly as traditional belief.\n"
        "5. If APPROVED_RULES is empty and the user asks for an interpretation/rule, state clearly that no approved rule matches in the knowledge base, while still accurately stating factual chart positions from CHART_JSON if helpful.\n"
        "6. Keep the answer concise, clear, and respectful."
    )
    user_prompt = (
        f"CHART_JSON:\n{json.dumps(safe_chart, ensure_ascii=False)}\n\n"
        f"APPROVED_RULES:\n{json.dumps(kb_payload, ensure_ascii=False)}\n\n"
        f"QUESTION:\n{q}"
    )

    active_providers = providers if providers is not None else get_configured_providers()
    if not active_providers:
        fallback = build_safe_fallback(safe_chart, lang, used_entries)
        note = (
            "\n\n(टीप: AI चॅट सेवा सध्या ऑफलाइन आहे / API की नाही.)"
            if lang == "mr"
            else "\n\n(Note: AI chat provider is offline or not configured.)"
        )
        return {
            "answer": fallback + note,
            "lang": lang,
            "provider": "fallback_offline",
            "used_entries": used_entry_meta,
            "verified": True,
            "offline": True,
        }

    last_err = None
    for prov in active_providers:
        try:
            raw_answer = prov.generate(system_prompt, user_prompt)
            ok, reason = verify_llm_answer(raw_answer, safe_chart)
            if not ok:
                fallback = build_safe_fallback(safe_chart, lang, used_entries)
                return {
                    "answer": fallback,
                    "lang": lang,
                    "provider": f"{prov.name}_rejected",
                    "used_entries": used_entry_meta,
                    "verified": False,
                    "reject_reason": reason,
                    "offline": False,
                }
            return {
                "answer": raw_answer,
                "lang": lang,
                "provider": prov.name,
                "used_entries": used_entry_meta,
                "verified": True,
                "offline": False,
            }
        except ProviderError as exc:
            last_err = str(exc)
            continue

    fallback = build_safe_fallback(safe_chart, lang, used_entries)
    note = (
        "\n\n(टीप: AI सेवा सध्या उपलब्ध नाही किंवा मर्यादा पूर्ण झाली आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.)"
        if lang == "mr"
        else "\n\n(Note: AI service is temporarily unavailable or rate-limited. Please retry shortly.)"
    )
    return {
        "answer": fallback + note,
        "lang": lang,
        "provider": "fallback_error",
        "used_entries": used_entry_meta,
        "verified": True,
        "offline": True,
        "error": last_err,
    }
