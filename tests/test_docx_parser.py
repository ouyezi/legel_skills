from pathlib import Path

from scripts.docx_parser import parse_docx

FIXTURE = Path("tests/fixtures/sample_tender.docx")


def test_parse_docx_returns_chunks():
    result = parse_docx(FIXTURE)
    assert "chunks" in result
    assert len(result["chunks"]) >= 1


def test_parse_docx_chunks_have_page():
    result = parse_docx(FIXTURE)
    for chunk in result["chunks"]:
        assert chunk["page"] >= 1
        assert chunk["text"].strip()
        assert "location" in chunk


def test_parse_docx_has_toc():
    result = parse_docx(FIXTURE)
    assert "toc" in result
    assert isinstance(result["toc"], list)


def test_parse_docx_extracts_images(tmp_path):
    result = parse_docx(FIXTURE, image_dir=tmp_path)
    assert "images" in result
    assert len(result["images"]) >= 1
