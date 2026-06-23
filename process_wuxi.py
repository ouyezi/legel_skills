#!/usr/bin/env python3
"""Prepare wuxi project workspace via project_pipeline."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from scripts.project_pipeline import prepare_project

if __name__ == "__main__":
    repo = Path(__file__).parent
    result = prepare_project(repo, repo / "wuxi")
    print(json.dumps(result, ensure_ascii=False, indent=2))
