"""Resolve paths for the self-contained tender-review skill bundle."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

_SKILL_REFERENCE_CANDIDATES = (
    REPO_ROOT / ".cursor" / "skills" / "references",
    REPO_ROOT / ".qoder" / "skills" / "references",
)


@lru_cache(maxsize=1)
def references_root() -> Path:
    """Skill bundle root: config/, rules/, tooling.md live here."""
    override = os.environ.get("TENDER_REVIEW_BUNDLE")
    if override:
        root = Path(override).resolve()
        if not (root / "config" / "audit_rules.yaml").exists():
            raise FileNotFoundError(f"TENDER_REVIEW_BUNDLE 无效，缺少 config/audit_rules.yaml: {root}")
        return root
    for candidate in _SKILL_REFERENCE_CANDIDATES:
        if (candidate / "config" / "audit_rules.yaml").exists():
            return candidate
    raise FileNotFoundError(
        "未找到技能资源包。期望路径：.cursor/skills/references/config/audit_rules.yaml"
    )


def config_dir() -> Path:
    return references_root() / "config"


def audit_rules_path() -> Path:
    return config_dir() / "audit_rules.yaml"


def rule_search_keywords_path() -> Path:
    return config_dir() / "rule_search_keywords.yaml"


def standard_scripts_path() -> Path:
    return config_dir() / "standard-scripts.yaml"


def escalation_contacts_path() -> Path:
    return config_dir() / "escalation-contacts.yaml"


def after_sales_policy_path() -> Path:
    return references_root() / "after-sales-policy.yaml"


def rules_markdown_dir() -> Path:
    return references_root() / "rules"


def all_skill_reference_roots() -> list[Path]:
    """All skill reference roots present in repo (for maintainer sync)."""
    roots = [p for p in _SKILL_REFERENCE_CANDIDATES if p.parent.parent.exists()]
    return roots or [references_root()]
