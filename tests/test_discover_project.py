from pathlib import Path

import pytest

from scripts.workspace import discover_project_docs, init_workspace_from_folder


def test_discover_project_docs_wuxi():
    docs = discover_project_docs(Path("wuxi"))
    assert docs["tender_file"] is not None
    assert docs["bid_file"] is not None
    assert "招标" in docs["tender_file"].name
    assert "标书" in docs["bid_file"].name or "投标" in docs["bid_file"].name


def test_init_workspace_from_folder(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    tender = project / "某项目招标文件.docx"
    bid = project / "某学校标书.docx"
    tender.write_text("t", encoding="utf-8")
    bid.write_text("b", encoding="utf-8")

    ws, docs = init_workspace_from_folder(tmp_path, project, date_str="20260623")
    assert ws.exists()
    assert docs["tender_file"] == tender
    assert docs["bid_file"] == bid

    ws2, _ = init_workspace_from_folder(tmp_path, project, date_str="20260623")
    assert ws2 == ws


def test_discover_empty_dir_raises(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="未找到"):
        discover_project_docs(empty)
