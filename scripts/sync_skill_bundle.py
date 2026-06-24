#!/usr/bin/env python3
"""Sync skills from .cursor/skills to .qoder/skills (full mirror)."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def sync_skills(repo_root: Path) -> Path:
    """Mirror .cursor/skills -> .qoder/skills (SKILL.md, examples, references)."""
    src = repo_root / ".cursor" / "skills"
    dst = repo_root / ".qoder" / "skills"
    if not src.exists():
        raise FileNotFoundError(f"Missing skills source: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    print(f"Synced {src} -> {dst}")
    return dst


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Mirror .cursor/skills to .qoder/skills (skills + references)",
    )
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()
    sync_skills(Path(args.repo_root).resolve())


if __name__ == "__main__":
    main()
