"""Build markdown audit reports from checkpoint results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.audit_helpers import make_excerpt
from scripts.checkpoint import list_done_categories

VERDICT_MAP = {
    "pass": "✅ 通过",
    "fail": "❌ 不符合",
    "manual": "⚠️ 需人工确认",
    "pending": "⏳ 待人工复核",
}


def verdict_label(verdict: str) -> str:
    return VERDICT_MAP.get(verdict, verdict)


def _esc(text: str) -> str:
    return text.replace("|", "\\|")


def _row_excerpt(item: dict) -> str:
    if item.get("source_excerpt"):
        return _esc(item["source_excerpt"])
    return _esc(make_excerpt(item.get("identification", "")))


def _row_location(item: dict) -> str:
    return _esc(item.get("location") or item.get("pages", "—"))


def build_report(results: list[dict], title: str, extended: bool = False, note: str | None = None) -> str:
    if extended:
        header = (
            "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 目录位置 | 原文描述 | 审核模式 |"
        )
        sep = "|--------|----------|----------|----------|--------|----------|----------|----------|----------|----------|"
    else:
        header = "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 目录位置 | 原文描述 |"
        sep = "|--------|----------|----------|----------|----------|----------|"

    lines = [f"# {title}", ""]
    if note:
        lines.extend([f"> {note}", ""])
    lines.extend([header, sep])

    for item in results:
        if extended:
            lines.append(
                "| {risk_point} | {identification} | {verdict} | {suggestion} | "
                "{responsible} | {action} | {script} | {location} | {source_excerpt} | {audit_mode} |".format(
                    risk_point=item.get("risk_point", ""),
                    identification=_esc(item.get("identification", "")),
                    verdict=verdict_label(item.get("verdict", "pending")),
                    suggestion=_esc(item.get("suggestion", "")),
                    responsible=_esc(item.get("responsible", "—")),
                    action=_esc(item.get("action", "—")),
                    script=_esc(item.get("script", "—")),
                    location=_row_location(item),
                    source_excerpt=_row_excerpt(item),
                    audit_mode=item.get("audit_mode", ""),
                )
            )
        else:
            lines.append(
                "| {risk_point} | {identification} | {verdict} | {suggestion} | {location} | {source_excerpt} |".format(
                    risk_point=item.get("risk_point", ""),
                    identification=_esc(item.get("identification", "")),
                    verdict=verdict_label(item.get("verdict", "pending")),
                    suggestion=_esc(item.get("suggestion", "")),
                    location=_row_location(item),
                    source_excerpt=_row_excerpt(item),
                )
            )
    return "\n".join(lines) + "\n"


def load_all_checkpoints(cp_dir: Path) -> list[dict]:
    results: list[dict] = []
    for category in list_done_categories(cp_dir):
        path = cp_dir / f"{category}.json"
        results.extend(json.loads(path.read_text(encoding="utf-8")))
    return results


def load_checkpoints_from_dirs(dirs: list[Path]) -> list[dict]:
    results: list[dict] = []
    for cp_dir in dirs:
        if cp_dir.exists():
            results.extend(load_all_checkpoints(cp_dir))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Build markdown report from checkpoints")
    parser.add_argument("--checkpoint-dir", help="Single checkpoint directory")
    parser.add_argument("--checkpoint-dirs", nargs="+", help="Multiple checkpoint directories to merge")
    parser.add_argument("--output", required=True)
    parser.add_argument("--title", default="审核报告")
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--note", help="Optional note shown below title")
    args = parser.parse_args()

    if args.checkpoint_dirs:
        results = load_checkpoints_from_dirs([Path(d) for d in args.checkpoint_dirs])
    elif args.checkpoint_dir:
        results = load_all_checkpoints(Path(args.checkpoint_dir))
    else:
        parser.error("Provide --checkpoint-dir or --checkpoint-dirs")

    report = build_report(results, title=args.title, extended=args.extended, note=args.note)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    print(f"Wrote report with {len(results)} rows to {output_path}")


if __name__ == "__main__":
    main()
