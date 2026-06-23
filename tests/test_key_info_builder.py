from scripts.key_info_builder import build_key_info_md


def test_build_key_info_md_frontmatter():
    data = {
        "tender_file": "test.docx",
        "opening_date": "2026-07-15",
        "bid_validity_days": 90,
        "deposit_required": True,
    }
    excerpts = [{"field": "bid_validity_days", "text": "投标有效期90天", "page": 5}]
    md = build_key_info_md(data, excerpts)
    assert md.startswith("---\n")
    assert "bid_validity_days: 90" in md
    assert "## 招标关键要求摘要" in md
