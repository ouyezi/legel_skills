"""Build key-info.md for cross-audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def build_key_info_md(data: dict, excerpts: list[dict]) -> str:
    frontmatter = yaml.dump(data, allow_unicode=True, sort_keys=False).strip()
    lines = ["---", frontmatter, "---", "", "## 招标关键要求摘要", ""]
    for excerpt in excerpts:
        field = excerpt.get("field", "unknown")
        text = excerpt.get("text", "")
        loc = excerpt.get("location") or excerpt.get("page", "")
        loc_label = f"（{loc}）" if loc else ""
        lines.append(f"- **{field}**{loc_label}：{text}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build key-info.md")
    parser.add_argument("--data", required=True, help="JSON file with frontmatter fields")
    parser.add_argument("--excerpts", required=True, help="JSON file with excerpt list")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    excerpts = json.loads(Path(args.excerpts).read_text(encoding="utf-8"))
    output = build_key_info_md(data, excerpts)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(output, encoding="utf-8")
    print(f"Wrote key info to {output_path}")


if __name__ == "__main__":
    main()
