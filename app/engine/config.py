"""Project root and calculation settings loader."""
from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "settings.yaml"


def load_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load the single calculation configuration YAML."""
    cfg_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    with cfg_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid config YAML at {cfg_path}")
    return data


def resolve_ephe_path(cfg: dict[str, Any]) -> Path:
    ephe_rel = cfg.get("ephemeris", {}).get("path", "data/ephe")
    p = Path(ephe_rel)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return p
