"""Resolve remediation fields for audit report rows."""

from __future__ import annotations

from pathlib import Path

import yaml


def load_scripts(scripts_path: Path) -> dict:
    data = yaml.safe_load(scripts_path.read_text(encoding="utf-8"))
    return data.get("scripts", {})


def resolve_script(rule: dict, scripts_path: Path) -> str:
    rem = rule.get("remediation") or {}
    if rem.get("script_ref"):
        scripts = load_scripts(scripts_path)
        entry = scripts.get(rem["script_ref"], {})
        return entry.get("text", "")
    return rem.get("script") or rule.get("output_fail", "")


def format_responsible(remediation: dict) -> str:
    base = remediation.get("responsible", "")
    escalate = remediation.get("escalate_to")
    if escalate:
        return f"{base} → {escalate}"
    return base


def remediation_columns(rule: dict, verdict: str, scripts_path: Path) -> dict[str, str]:
    if verdict == "pass":
        return {"responsible": "—", "action": "—", "script": rule.get("output_pass", "—")}
    rem = rule.get("remediation") or {}
    return {
        "responsible": format_responsible(rem),
        "action": rem.get("action", ""),
        "script": resolve_script(rule, scripts_path),
    }
