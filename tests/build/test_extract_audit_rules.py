from pathlib import Path

import yaml

from scripts.build.extract_audit_rules import extract_audit_rules

RULES_DOCX = Path("/Users/tongqianni/xlab/legel_skills/标书审核梳理.docx")


def test_extract_audit_rules_count():
    rules = extract_audit_rules(RULES_DOCX)
    assert len(rules) >= 25


def test_extract_audit_rules_has_required_fields():
    rules = extract_audit_rules(RULES_DOCX)
    first = rules[0]
    assert {"id", "category", "risk_point", "skill", "output_fail", "basis"} <= set(first.keys())


def test_extract_audit_rules_skill_values():
    rules = extract_audit_rules(RULES_DOCX)
    skills = {r["skill"] for r in rules}
    assert skills <= {"tender", "standalone", "cross"}


def test_write_audit_rules_yaml(tmp_path):
    out = tmp_path / "audit_rules.yaml"
    rules = extract_audit_rules(RULES_DOCX)
    out.write_text(yaml.dump(rules, allow_unicode=True, sort_keys=False), encoding="utf-8")
    loaded = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert loaded[0]["id"]
