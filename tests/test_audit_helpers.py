"""Tests for audit_helpers validation and enrichment."""

from pathlib import Path

import yaml

from scripts.audit_helpers import (
    enrich_audit_rows,
    merge_checkpoint_rows,
    validate_audit_record,
    validate_key_info_data,
)


def test_validate_audit_record_ok():
    record = {
        "rule_id": "format_errors",
        "location": "—",
        "source_excerpt": "标书全文未见格式错误相关表述",
        "identification": "未见格式问题",
        "verdict": "pass",
        "suggestion": "与招标文件要求保持一致，无需审批。",
    }
    assert validate_audit_record(record) == []


def test_validate_audit_record_missing_fields():
    errors = validate_audit_record({"rule_id": "x", "verdict": "pass"})
    assert any("missing location" in e for e in errors)


def test_merge_checkpoint_rows_by_rule_id():
    existing = [{"rule_id": "a", "verdict": "pass", "identification": "old"}]
    new_rows = [{"rule_id": "a", "verdict": "manual", "identification": "new"}]
    merged = merge_checkpoint_rows(existing, new_rows)
    assert len(merged) == 1
    assert merged[0]["verdict"] == "manual"


def test_enrich_audit_rows_fills_risk_point(tmp_path):
    rules_path = tmp_path / "rules.yaml"
    rules_path.write_text(
        yaml.dump(
            [{
                "id": "validity_consistency",
                "risk_point": "有效期一致性",
                "output_pass": "通过话术",
                "output_fail": "不通过话术",
                "remediation": {
                    "responsible": "销售同事",
                    "action": "核对有效期",
                    "script": "参考话术",
                },
            }],
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    rules_by_id = {r["id"]: r for r in yaml.safe_load(rules_path.read_text(encoding="utf-8"))}
    rows = enrich_audit_rows(
        [{"rule_id": "validity_consistency", "verdict": "pass", "identification": "一致"}],
        rules_by_id,
    )
    assert rows[0]["risk_point"] == "有效期一致性"
    assert rows[0]["responsible"] == "销售同事"
    assert rows[0]["suggestion"] == "通过话术"


def test_validate_key_info_data():
    assert validate_key_info_data({"project_name": "测试"}) != []
    data = {
        "project_name": "测试",
        "project_number": "JS001",
        "opening_date": "2026-01-01",
        "bid_validity": "90天",
        "bid_deposit": "无需",
        "after_sales": "标准",
        "tax_clause": "普票",
        "contract_template": "有",
    }
    assert validate_key_info_data(data) == []
