"""Tests for audit_cli list-rules and related helpers."""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_list_rules_standalone():
    result = subprocess.run(
        [sys.executable, "scripts/audit_cli.py", "list-rules", "--skill", "standalone"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    )
    rules = json.loads(result.stdout)
    assert len(rules) > 0
    assert all("id" in r and "risk_point" in r for r in rules)
    ids = {r["id"] for r in rules}
    assert "entity_name_inconsistent" in ids


def test_list_rules_cross():
    result = subprocess.run(
        [sys.executable, "scripts/audit_cli.py", "list-rules", "--skill", "cross"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    )
    rules = json.loads(result.stdout)
    assert "validity_consistency" in {r["id"] for r in rules}


def test_check_coverage_incomplete(tmp_path):
    ws = tmp_path / "ws"
    (ws / "checkpoint" / "tender-doc").mkdir(parents=True)
    (ws / "checkpoint" / "bid-standalone").mkdir(parents=True)
    (ws / "checkpoint" / "bid-cross").mkdir(parents=True)
    (ws / "tender").mkdir()
    (ws / "bid").mkdir()
    (ws / "tender" / "index.json").write_text('{"chunks":[]}', encoding="utf-8")
    (ws / "bid" / "index.json").write_text('{"chunks":[]}', encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "scripts/audit_cli.py",
            "check-coverage",
            "--workspace",
            str(ws),
            "--skill",
            "standalone",
            "--strict",
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "missing" in result.stdout


def test_checkpoint_append_strict_validation(tmp_path):
    cp_dir = tmp_path / "cp"
    cp_dir.mkdir()
    bad = tmp_path / "bad.json"
    bad.write_text('[{"rule_id": "x"}]', encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "scripts/audit_cli.py",
            "checkpoint",
            "append",
            "--dir",
            str(cp_dir),
            "--category",
            "测试类",
            "--json",
            str(bad),
            "--strict",
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "missing" in result.stderr
