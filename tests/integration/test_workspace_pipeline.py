from scripts.checkpoint import save_checkpoint
from scripts.report_builder import build_bid_report, load_all_checkpoints
from scripts.workspace import init_workspace, resolve_paths


def test_bid_audit_report_merge(tmp_path):
    bid_file = tmp_path / "标书.docx"
    bid_file.write_text("x", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, bid_file=bid_file, date_str="20260623")
    paths = resolve_paths(ws)

    save_checkpoint(paths["checkpoint_bid_standalone"], "一、程序与时效类风险", [{
        "rule_id": "format_errors",
        "risk_point": "格式检查",
        "identification": "无空白页",
        "verdict": "pass",
        "suggestion": "通过",
        "responsible": "—",
        "action": "—",
        "script": "—",
        "location": "标书p.2",
        "source_excerpt": "格式正确",
    }])
    save_checkpoint(paths["checkpoint_bid_cross"], "一、程序与时效类风险", [{
        "rule_id": "validity_consistency",
        "risk_point": "有效期一致性",
        "identification": "一致",
        "verdict": "pass",
        "suggestion": "通过",
        "responsible": "—",
        "action": "—",
        "script": "—",
        "location": "投标函",
        "source_excerpt": "投标截止之日起90天",
    }])

    standalone = load_all_checkpoints(paths["checkpoint_bid_standalone"])
    cross = load_all_checkpoints(paths["checkpoint_bid_cross"])
    md = build_bid_report(standalone, cross, title="标书审核报告")
    assert "## 一、独立审核" in md
    assert "## 二、对照审核" in md
    assert "审核模式" not in md
    paths["output_bid_report"].write_text(md, encoding="utf-8")
    assert paths["output_bid_report"].exists()
