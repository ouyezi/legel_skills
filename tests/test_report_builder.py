from pathlib import Path

from scripts.checkpoint import is_category_done, load_checkpoint, save_checkpoint
from scripts.report_builder import build_report, verdict_label


def test_checkpoint_roundtrip(tmp_path):
    cp_dir = tmp_path / "checkpoint" / "bid-standalone"
    results = [{"rule_id": "format_check", "verdict": "pass"}]
    save_checkpoint(cp_dir, "文件格式风险", results)
    loaded = load_checkpoint(cp_dir, "文件格式风险")
    assert loaded[0]["rule_id"] == "format_check"
    assert is_category_done(cp_dir, "文件格式风险")
    assert not is_category_done(cp_dir, "程序与时效类风险")


def test_verdict_label():
    assert "✅" in verdict_label("pass")
    assert "❌" in verdict_label("fail")


def test_build_report_markdown_table():
    results = [
        {
            "rule_id": "validity_consistency",
            "risk_point": "有效期一致性",
            "identification": "招标90天，标书120天",
            "verdict": "fail",
            "suggestion": "请退回销售同事修改",
            "pages": "招标p.5 / 标书p.12",
            "basis": "法务审核规则",
        }
    ]
    md = build_report(results, title="对照审核报告")
    assert "| 风险点 |" in md
    assert "有效期一致性" in md
    assert "❌" in md
