from scripts.checkpoint import save_checkpoint
from scripts.summary_builder import build_summary
from scripts.workspace import init_workspace, resolve_paths


def test_build_summary_counts(tmp_path):
    tender = tmp_path / "招标.docx"
    bid = tmp_path / "标书.docx"
    tender.write_text("x", encoding="utf-8")
    bid.write_text("y", encoding="utf-8")
    ws = init_workspace(tmp_path, tender_file=tender, bid_file=bid, date_str="20260623")
    paths = resolve_paths(ws)

    (ws / "outputs").mkdir(parents=True, exist_ok=True)
    (ws / "outputs" / "key-info.md").write_text(
        "---\nproject_name: 测试项目\nproject_number: TEST-001\nopening_date: 2026-01-01\n---\n",
        encoding="utf-8",
    )

    save_checkpoint(paths["checkpoint_tender_doc"], "一、程序与时效类风险", [{
        "rule_id": "validity_consistency",
        "risk_point": "有效期一致性",
        "identification": "90天",
        "verdict": "pass",
        "suggestion": "通过",
        "location": "投标函",
        "source_excerpt": "投标截止之日起90天",
    }])
    save_checkpoint(paths["checkpoint_bid_standalone"], "三、技术与服务承诺类风险", [{
        "rule_id": "absolute_price_comparison",
        "risk_point": "价格比价承诺绝对化",
        "identification": "买贵必赔",
        "verdict": "fail",
        "suggestion": "请修改",
        "location": "技术方案",
        "source_excerpt": "买贵必赔",
    }])
    save_checkpoint(paths["checkpoint_bid_cross"], "一、程序与时效类风险", [{
        "rule_id": "validity_consistency",
        "risk_point": "有效期一致性",
        "identification": "一致",
        "verdict": "manual",
        "suggestion": "请确认",
        "location": "投标函",
        "source_excerpt": "90天",
    }])

    md = build_summary(ws)
    assert "# 标书招标审核综述" in md
    assert "测试项目" in md
    assert "## 4. 不符合项解读" in md
    assert "买贵必赔" in md
    assert "待 Agent" not in md
    assert "INTERPRET" not in md
