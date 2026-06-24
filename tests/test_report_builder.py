from pathlib import Path

from scripts.checkpoint import is_category_done, load_checkpoint, save_checkpoint
from scripts.report_builder import (
    build_bid_report,
    build_report,
    load_checkpoints_from_dirs,
    verdict_label,
)


def test_checkpoint_roundtrip(tmp_path):
    cp_dir = tmp_path / "checkpoint" / "bid-standalone"
    results = [{"rule_id": "format_check", "verdict": "pass"}]
    save_checkpoint(cp_dir, "文件格式风险", results)
    loaded = load_checkpoint(cp_dir, "文件格式风险")
    assert loaded[0]["rule_id"] == "format_check"
    assert is_category_done(cp_dir, "文件格式风险")
    assert not is_category_done(cp_dir, "程序与时效类风险")


def test_checkpoint_load_legacy_filename(tmp_path):
    cp_dir = tmp_path / "checkpoint" / "tender-doc"
    cp_dir.mkdir(parents=True)
    legacy = cp_dir / "一、程序与时效类风险.json"
    legacy.write_text('[{"rule_id": "validity_consistency", "verdict": "pass"}]', encoding="utf-8")
    loaded = load_checkpoint(cp_dir, "一、程序与时效类风险")
    assert loaded[0]["rule_id"] == "validity_consistency"
    assert is_category_done(cp_dir, "一、程序与时效类风险")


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
            "location": "第一部分 > 投标函",
            "source_excerpt": "本投标文件报价的有效期限为投标截止之日起120天",
        }
    ]
    md = build_report(results, title="对照审核报告")
    assert "| 风险点 |" in md
    assert "有效期一致性" in md
    assert "目录位置" in md
    assert "原文描述" in md
    assert "依据" not in md
    assert "❌" in md


def test_build_report_extended_columns():
    results = [{
        "risk_point": "有效期超过90天",
        "identification": "标书120天",
        "verdict": "fail",
        "suggestion": "请退回修改",
        "responsible": "销售同事 → VP",
        "action": "退回修改或提供VP审批",
        "script": "投标有效期超过90天",
        "location": "投标函",
        "source_excerpt": "投标截止之日起120天",
        "audit_mode": "对照",
    }]
    md = build_report(results, title="标书审核报告", extended=True)
    assert "责任方" in md
    assert "应对措施" in md
    assert "参考话术" in md
    assert "审核模式" not in md
    assert "目录位置" in md
    assert "原文描述" in md
    assert "销售同事 → VP" in md


def test_build_bid_report_sectioned():
    standalone = [{
        "risk_point": "格式检查",
        "identification": "无空白页",
        "verdict": "pass",
        "suggestion": "通过",
        "responsible": "—",
        "action": "—",
        "script": "—",
        "location": "标书p.2",
        "source_excerpt": "格式正确",
    }]
    cross = [{
        "risk_point": "有效期一致性",
        "identification": "一致",
        "verdict": "pass",
        "suggestion": "通过",
        "responsible": "—",
        "action": "—",
        "script": "—",
        "location": "投标函",
        "source_excerpt": "投标截止之日起90天",
    }]
    md = build_bid_report(standalone, cross, title="标书审核报告")
    assert "## 一、独立审核" in md
    assert "## 二、对照审核" in md
    assert "审核模式" not in md
    assert "格式检查" in md
    assert "有效期一致性" in md


def test_build_bid_report_cross_skipped():
    md = build_bid_report([], [], cross_skipped_reason="未执行对照审核：缺少 key-info.md")
    assert "## 二、对照审核" in md
    assert "未执行对照审核" in md
    assert "审核模式" not in md


def test_load_checkpoints_from_dirs(tmp_path):
    cp1 = tmp_path / "standalone"
    cp2 = tmp_path / "cross"
    cp1.mkdir()
    cp2.mkdir()
    (cp1 / "一.json").write_text('[{"rule_id":"a","risk_point":"A"}]', encoding="utf-8")
    (cp2 / "二.json").write_text('[{"rule_id":"b","risk_point":"B"}]', encoding="utf-8")
    rows = load_checkpoints_from_dirs([cp1, cp2])
    assert len(rows) == 2
