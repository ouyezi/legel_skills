"""Ensure .cursor/skills and .qoder/skills stay aligned."""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CURSOR = REPO / ".cursor" / "skills"
QODER = REPO / ".qoder" / "skills"

SKILL_NAMES = (
    "tender-review",
    "tender-doc-audit",
    "tender-key-info-extract",
    "bid-audit",
)

# Marker from CLI() function fix — must exist in both trees after sync.
CLI_MARKER = 'CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }'


def _skill_files(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}


def test_sync_skill_bundle_copies_all_files():
    subprocess.run(
        [sys.executable, "scripts/sync_skill_bundle.py"],
        cwd=REPO,
        check=True,
    )
    assert _skill_files(CURSOR) == _skill_files(QODER)


def test_qoder_skills_have_cli_function_pattern():
    for name in SKILL_NAMES:
        skill_md = QODER / name / "SKILL.md"
        assert skill_md.exists(), f"missing {skill_md}"
        assert CLI_MARKER in skill_md.read_text(encoding="utf-8")


def test_qoder_tooling_has_cli_function_pattern():
    tooling = QODER / "references" / "tooling.md"
    assert tooling.exists()
    text = tooling.read_text(encoding="utf-8")
    assert CLI_MARKER in text
    assert "勿写成 `CLI=.venv/bin/python" in text
