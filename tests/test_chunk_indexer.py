from pathlib import Path

from scripts.chunk_indexer import build_index, search_index
from scripts.docx_parser import parse_docx

FIXTURE = Path("tests/fixtures/sample_tender.docx")


def test_build_index_writes_json(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)
    assert index_path.exists()


def test_search_index_by_keywords(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)
    hits = search_index(index_path, keywords=["投标有效期"])
    assert len(hits) >= 1
    assert "90" in hits[0]["text"]


def test_search_index_respects_max_results(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)
    hits = search_index(index_path, keywords=["投标"], max_results=2)
    assert len(hits) <= 2
