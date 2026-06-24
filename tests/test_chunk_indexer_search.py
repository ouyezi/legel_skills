from pathlib import Path

import yaml

from scripts.bundle_paths import audit_rules_path
from scripts.chunk_indexer import effective_rule_keywords, search_for_rule


def test_effective_rule_keywords_uses_override():
    rules = yaml.safe_load(audit_rules_path().read_text(encoding="utf-8"))
    rule = next(r for r in rules if r["id"] == "bid_deposit_commitment")
    keywords = effective_rule_keywords(rule, doc_type="tender")
    assert "投标保证金" in keywords or "保证金" in keywords


def test_search_for_rule_finds_tender_validity(tmp_path):
    index = {
        "chunks": [
            {
                "chunk_id": "p-001",
                "text": "投标有效期：投标截止之日起90天。",
                "location": "投标人须知",
                "page": 1,
            }
        ]
    }
    index_path = tmp_path / "index.json"
    index_path.write_text(__import__("json").dumps(index, ensure_ascii=False), encoding="utf-8")

    rules = yaml.safe_load(audit_rules_path().read_text(encoding="utf-8"))
    rule = next(r for r in rules if r["id"] == "validity_consistency")
    hits = search_for_rule(index_path, rule, doc_type="tender")
    assert hits
    assert "90天" in hits[0]["text"]
