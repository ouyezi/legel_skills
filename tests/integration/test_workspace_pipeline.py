from scripts.checkpoint import save_checkpoint
from scripts.report_builder import build_report, load_checkpoints_from_dirs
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
        "pages": "p.2",
        "basis": "法务审核规则",
        "audit_mode": "独立",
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
        "pages": "p.5",
        "basis": "法务审核规则",
        "audit_mode": "对照",
    }])

    rows = load_checkpoints_from_dirs([
        paths["checkpoint_bid_standalone"],
        paths["checkpoint_bid_cross"],
    ])
    md = build_report(rows, title="标书审核报告", extended=True)
    assert "独立" in md
    assert "对照" in md
    paths["output_bid_report"].write_text(md, encoding="utf-8")
    assert paths["output_bid_report"].exists()
