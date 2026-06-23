from pathlib import Path

from scripts.checkpoint import save_checkpoint
from scripts.chunk_indexer import build_index, search_index
from scripts.docx_parser import parse_docx
from scripts.report_builder import build_report

FIXTURE = Path("tests/fixtures/sample_tender.docx")


def test_full_standalone_pipeline(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)

    hits = search_index(index_path, keywords=["投标有效期"])
    assert hits

    cp_dir = tmp_path / "checkpoint" / "bid-standalone"
    save_checkpoint(
        cp_dir,
        "程序与时效类风险",
        [
            {
                "rule_id": "validity_over_90_days",
                "risk_point": "有效期超过90天",
                "identification": hits[0]["text"],
                "verdict": "pass",
                "suggestion": "与招标文件要求保持一致，无需审批。",
                "pages": f"标书p.{hits[0]['page']}",
                "basis": "法务审核规则",
            }
        ],
    )

    from scripts.report_builder import load_all_checkpoints

    results = load_all_checkpoints(cp_dir)
    report = build_report(results, title="标书独立审核报告")
    report_path = tmp_path / "report.md"
    report_path.write_text(report, encoding="utf-8")
    assert report_path.exists()
    assert "投标有效期" in report_path.read_text(encoding="utf-8")
