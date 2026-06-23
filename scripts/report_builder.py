"""Build markdown audit reports from checkpoint results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.checkpoint import list_done_categories

VERDICT_MAP = {
    "pass": "✅ 通过",
    "fail": "❌ 不符合",
    "manual": "⚠️ 需人工确认",
    "pending": "⏳ 待人工复核",
}


def verdict_label(verdict: str) -> str:
    return VERDICT_MAP.get(verdict, verdict)


def build_report(results: list[dict], title: str) -> str:
    lines = [f"# {title}", "", "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 页码 | 依据 |", "|--------|----------|----------|----------|------|------|"]
    for item in results:
        lines.append(
            "| {risk_point} | {identification} | {verdict} | {suggestion} | {pages} | {basis} |".format(
                risk_point=item.get("risk_point", ""),
                identification=item.get("identification", "").replace("|", "\\|"),
                verdict=verdict_label(item.get("verdict", "pending")),
                suggestion=item.get("suggestion", "").replace("|", "\\|"),
                pages=item.get("pages", ""),
                basis=item.get("basis", ""),
            )
        )
    return "\n".join(lines) + "\n"


def load_all_checkpoints(cp_dir: Path) -> list[dict]:
    results: list[dict] = []
    for category in list_done_categories(cp_dir):
        path = cp_dir / f"{category}.json"
        results.extend(json.loads(path.read_text(encoding="utf-8")))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Build markdown report from checkpoints")
    parser.add_argument("--checkpoint-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--title", default="审核报告")
    args = parser.parse_args()

    results = load_all_checkpoints(Path(args.checkpoint_dir))
    report = build_report(results, title=args.title)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    print(f"Wrote report with {len(results)} rows to {output_path}")


if __name__ == "__main__":
    main()
