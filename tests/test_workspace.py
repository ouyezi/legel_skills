from pathlib import Path

import json

from scripts.workspace import (
    file_hash8,
    find_workspace,
    init_workspace,
    record_skill_run,
    resolve_paths,
)


def test_file_hash8_stable():
    assert file_hash8("某项目招标文件.docx") == file_hash8("某项目招标文件.docx")
    assert len(file_hash8("test.docx")) == 8


def test_init_workspace_creates_layout(tmp_path):
    tender = tmp_path / "某项目招标文件.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    assert ws.name == f"{file_hash8(tender.name)}-20260623"
    assert (ws / "manifest.json").exists()
    assert (ws / "tender" / "images").is_dir()
    assert (ws / "bid" / "images").is_dir()
    assert (ws / "outputs").is_dir()
    assert (ws / "checkpoint" / "tender-doc").is_dir()


def test_find_workspace_by_tender(tmp_path):
    tender = tmp_path / "招标.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    found = find_workspace(repo_root=tmp_path, tender_file=tender)
    assert found == ws


def test_resolve_paths(tmp_path):
    tender = tmp_path / "招标.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    paths = resolve_paths(ws)
    assert paths["tender_index"] == ws / "tender" / "index.json"
    assert paths["checkpoint_bid_standalone"] == ws / "checkpoint" / "bid-standalone"
    assert paths["output_key_info"] == ws / "outputs" / "key-info.md"


def test_record_skill_run(tmp_path):
    tender = tmp_path / "招标.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    record_skill_run(ws, "tender-doc-audit")
    manifest = json.loads((ws / "manifest.json").read_text(encoding="utf-8"))
    assert "tender-doc-audit" in manifest["skills_run"]
