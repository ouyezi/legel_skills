"""Tests for .doc → .docx conversion."""

import platform
from pathlib import Path

import pytest

from scripts.doc_input import DocConversionError, ensure_docx

WUXI_DOC = Path("wuxi/招标文件-在职教师2026年节日福利慰问品.doc")


@pytest.mark.skipif(platform.system() != "Darwin", reason="textutil only on macOS")
@pytest.mark.skipif(not WUXI_DOC.exists(), reason="wuxi fixture doc missing")
def test_ensure_docx_converts_legacy_doc(tmp_path):
    out = ensure_docx(WUXI_DOC, tmp_path)
    assert out.suffix == ".docx"
    assert out.exists()
    assert out.stat().st_size > 1000


def test_ensure_docx_passthrough_docx(tmp_path):
    docx = tmp_path / "sample.docx"
    docx.write_bytes(b"not a real docx but path check")
    assert ensure_docx(docx, tmp_path) == docx.resolve()


def test_ensure_docx_rejects_unknown(tmp_path):
    bad = tmp_path / "file.pdf"
    bad.write_text("x", encoding="utf-8")
    with pytest.raises(DocConversionError):
        ensure_docx(bad, tmp_path)
