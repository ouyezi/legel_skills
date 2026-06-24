"""Shared helpers for tender/bid audit checkpoints and reports."""

from __future__ import annotations

import re
from pathlib import Path

import yaml


def make_excerpt(text: str, min_len: int = 20, max_len: int = 40) -> str:
    """Return a 20–40 character excerpt from source text for report tables."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return "—"
    if len(cleaned) <= max_len:
        return cleaned if len(cleaned) >= min_len else cleaned
    cut = cleaned[:max_len]
    if len(cleaned) > max_len:
        cut = cut.rstrip("，。；、,.; ") + "…"
    return cut


def format_location(chunk: dict | None, *, doc_label: str = "") -> str:
    """Format directory/section location from a parsed or index chunk."""
    if not chunk:
        return doc_label or "—"
    location = chunk.get("location") or chunk.get("section")
    if location:
        return f"{doc_label}{location}" if doc_label else location
    page = chunk.get("page")
    if page:
        legacy = f"p.{page}"
        return f"{doc_label}{legacy}" if doc_label else legacy
    return doc_label or "—"


def merge_locations(*parts: str) -> str:
    items = [p for p in parts if p and p != "—"]
    return " / ".join(items) if items else "—"


def load_rules_by_id(rules_path: Path) -> dict[str, dict]:
    rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    return {r["id"]: r for r in rules}


def format_responsible(remediation: dict | None) -> str:
    if not remediation:
        return "—"
    responsible = remediation.get("responsible") or "—"
    escalate = remediation.get("escalate_to")
    if escalate:
        return f"{responsible} → {escalate}"
    return responsible


def enrich_audit_rows(rows: list[dict], rules_by_id: dict[str, dict]) -> list[dict]:
    """Fill report fields from audit_rules.yaml when checkpoint only has rule_id."""
    enriched: list[dict] = []
    for row in rows:
        item = dict(row)
        rule = rules_by_id.get(item.get("rule_id", ""), {})
        if not rule:
            enriched.append(item)
            continue
        item.setdefault("risk_point", rule.get("risk_point", ""))
        remediation = rule.get("remediation") or {}
        item.setdefault("responsible", format_responsible(remediation))
        item.setdefault("action", remediation.get("action") or "—")
        item.setdefault("script", remediation.get("script") or "—")
        if not item.get("suggestion"):
            verdict = item.get("verdict", "pending")
            if verdict == "pass":
                item["suggestion"] = rule.get("output_pass", "")
            else:
                item["suggestion"] = rule.get("output_fail", "")
        enriched.append(item)
    return enriched


def checkpoint_rule_ids(cp_dir: Path) -> set[str]:
    from scripts.checkpoint import list_done_categories, load_checkpoint

    ids: set[str] = set()
    if not cp_dir.exists():
        return ids
    for category in list_done_categories(cp_dir):
        for row in load_checkpoint(cp_dir, category):
            rule_id = row.get("rule_id")
            if rule_id:
                ids.add(rule_id)
    return ids


def coverage_report(skill: str, expected_ids: set[str], recorded_ids: set[str]) -> dict:
    missing = sorted(expected_ids - recorded_ids)
    extra = sorted(recorded_ids - expected_ids)
    return {
        "skill": skill,
        "expected": len(expected_ids),
        "recorded": len(recorded_ids),
        "complete": not missing,
        "missing": missing,
        "extra": extra,
    }


REQUIRED_RECORD_FIELDS = (
    "rule_id",
    "location",
    "source_excerpt",
    "identification",
    "verdict",
    "suggestion",
)
VALID_VERDICTS = frozenset({"pass", "fail", "manual", "pending"})


def validate_audit_record(record: dict) -> list[str]:
    errors: list[str] = []
    for field in REQUIRED_RECORD_FIELDS:
        value = record.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"missing {field}")
    verdict = record.get("verdict")
    if verdict not in VALID_VERDICTS:
        errors.append(f"invalid verdict: {verdict!r}")
    excerpt = (record.get("source_excerpt") or "").strip()
    if excerpt and excerpt != "—" and len(excerpt) < 10:
        errors.append("source_excerpt too short (need ≥10 chars, or use — when not applicable)")
    return errors


def merge_checkpoint_rows(existing: list[dict], new_rows: list[dict]) -> list[dict]:
    by_id: dict[str, dict] = {}
    for row in existing:
        rule_id = row.get("rule_id")
        if rule_id:
            by_id[rule_id] = row
    for row in new_rows:
        rule_id = row.get("rule_id")
        if not rule_id:
            raise ValueError("each checkpoint row must include rule_id")
        by_id[rule_id] = row
    return list(by_id.values())


KEY_INFO_REQUIRED_FIELDS = (
    "project_name",
    "project_number",
    "opening_date",
    "bid_validity",
    "bid_deposit",
    "after_sales",
    "tax_clause",
    "contract_template",
)


def validate_key_info_data(data: dict) -> list[str]:
    errors: list[str] = []
    for field in KEY_INFO_REQUIRED_FIELDS:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"missing key-info field: {field}")
    return errors
