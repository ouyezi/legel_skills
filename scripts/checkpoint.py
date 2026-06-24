"""Checkpoint persistence for long-running audits."""

from __future__ import annotations

import json
import re
from pathlib import Path


def _safe_name(category: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff-]+", "_", category)


def checkpoint_path(cp_dir: Path, category: str) -> Path:
    cp_dir.mkdir(parents=True, exist_ok=True)
    return cp_dir / f"{_safe_name(category)}.json"


def _resolve_checkpoint_file(cp_dir: Path, category: str) -> Path | None:
    """Resolve checkpoint file by category label or on-disk stem."""
    direct = cp_dir / f"{category}.json"
    if direct.exists():
        return direct
    sanitized = checkpoint_path(cp_dir, category)
    if sanitized.exists():
        return sanitized
    return None


def save_checkpoint(cp_dir: Path, category: str, results: list[dict]) -> None:
    path = checkpoint_path(cp_dir, category)
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


def load_checkpoint(cp_dir: Path, category: str) -> list[dict]:
    path = _resolve_checkpoint_file(cp_dir, category)
    if path is None:
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def is_category_done(cp_dir: Path, category: str) -> bool:
    return _resolve_checkpoint_file(cp_dir, category) is not None


def list_done_categories(cp_dir: Path) -> list[str]:
    if not cp_dir.exists():
        return []
    return sorted(path.stem for path in cp_dir.glob("*.json"))
