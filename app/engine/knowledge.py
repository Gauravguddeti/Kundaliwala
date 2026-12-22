"""Verified knowledge base loader, validator, 1-click approvals overlay, and checklist generator."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import yaml

from .avakahada import APPROVALS_PATH, load_approvals
from .config import PROJECT_ROOT

KNOWLEDGE_DIR = PROJECT_ROOT / "data" / "knowledge"
VALID_CATEGORIES = {"rashi", "graha", "bhava", "nakshatra", "dasha", "yoga", "dosha", "shubhashubh"}
REQUIRED_FIELDS = ("id", "category", "source", "approved", "mr", "en")


def set_approval(key: str, approved: bool, path: Path | None = None) -> dict[str, bool]:
    """Atomically save a 1-click user approval decision into data/approvals.json."""
    fp = path if path is not None else APPROVALS_PATH
    fp.parent.mkdir(parents=True, exist_ok=True)
    current = load_approvals(fp)
    current[str(key)] = bool(approved)
    tmp = fp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(current, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(fp)
    return current


def load_all_entries(
    knowledge_dir: Path | None = None,
    approvals_path: Path | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Load and validate all YAML knowledge entries. Returns (entries, errors)."""
    kdir = knowledge_dir if knowledge_dir is not None else KNOWLEDGE_DIR
    errors: list[str] = []
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if not kdir.exists():
        return [], [f"Knowledge directory does not exist: {kdir}"]

    approvals = load_approvals(approvals_path) if (knowledge_dir is None or approvals_path is not None) else {}

    files = sorted(kdir.glob("*.yaml")) + sorted(kdir.glob("*.yml"))
    for fp in files:
        try:
            with fp.open("r", encoding="utf-8") as f:
                raw = yaml.safe_load(f)
        except Exception as exc:
            errors.append(f"{fp.name}: failed to parse YAML: {exc}")
            continue
        if raw is None:
            continue
        if not isinstance(raw, list):
            errors.append(f"{fp.name}: root must be a YAML list of entries")
            continue
        for idx, item in enumerate(raw):
            prefix = f"{fp.name}[{idx}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: entry must be a mapping")
                continue
            missing = [k for k in REQUIRED_FIELDS if k not in item]
            if missing:
                errors.append(f"{prefix}: missing required fields {missing}")
                continue
            eid = str(item["id"]).strip()
            if not eid:
                errors.append(f"{prefix}: empty id")
                continue
            if eid in seen_ids:
                errors.append(f"{prefix}: duplicate id {eid!r}")
                continue
            seen_ids.add(eid)
            cat = str(item["category"]).strip().lower()
            if cat not in VALID_CATEGORIES:
                errors.append(f"{prefix}: invalid category {cat!r}")
            if not isinstance(item["approved"], bool):
                errors.append(f"{prefix}: 'approved' must be boolean true/false")
            if not str(item["source"]).strip():
                errors.append(f"{prefix}: 'source' must be non-empty")
            if not str(item["mr"]).strip() or not str(item["en"]).strip():
                errors.append(f"{prefix}: both 'mr' and 'en' text must be non-empty")
            entry = dict(item)
            ov_key = f"kb:{eid}"
            if ov_key in approvals:
                entry["approved"] = approvals[ov_key]
            entry["_file"] = fp.name
            entries.append(entry)

    return entries, errors


def load_approved_entries(
    knowledge_dir: Path | None = None,
    approvals_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return ONLY entries where approved is strictly True."""
    entries, errors = load_all_entries(knowledge_dir, approvals_path)
    if errors:
        raise ValueError(f"Knowledge base validation failed: {errors}")
    return [e for e in entries if e["approved"] is True]


def generate_review_markdown(knowledge_dir: Path | None = None) -> str:
    """Generate a simple Markdown review list so the user can approve draft entries."""
    entries, errors = load_all_entries(knowledge_dir)
    lines = [
        "# Knowledge Base Review List",
        "",
        "Only entries with `approved: true` are ever shown in reports or chatbot answers.",
        "",
    ]
    if errors:
        lines.append("## Validation Errors")
        for err in errors:
            lines.append(f"- {err}")
        lines.append("")
    if not entries:
        lines.append("_No entries yet._")
        return "\n".join(lines)

    for e in entries:
        status = "APPROVED" if e["approved"] else "DRAFT (hidden)"
        lines.append(f"- [{ 'x' if e['approved'] else ' ' }] `{e['id']}` ({e['category']}, {status}) — Source: {e['source']} (`{e['_file']}`)")
        lines.append(f"  - MR: {e['mr']}")
        lines.append(f"  - EN: {e['en']}")
    return "\n".join(lines)
