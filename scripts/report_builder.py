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

EXTENDED_HEADER = (
    "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 目录位置 | 原文描述 |"
)
EXTENDED_SEP = (
    "|--------|----------|----------|----------|--------|----------|----------|----------|----------|"
)
SIMPLE_HEADER = "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 目录位置 | 原文描述 |"
SIMPLE_SEP = "|--------|----------|----------|----------|----------|----------|"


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


def _format_extended_row(item: dict) -> str:
    return (
        "| {risk_point} | {identification} | {verdict} | {suggestion} | "
        "{responsible} | {action} | {script} | {location} | {source_excerpt} |".format(
            risk_point=item.get("risk_point", ""),
            identification=_esc(item.get("identification", "")),
            verdict=verdict_label(item.get("verdict", "pending")),
            suggestion=_esc(item.get("suggestion", "")),
            responsible=_esc(item.get("responsible", "—")),
            action=_esc(item.get("action", "—")),
            script=_esc(item.get("script", "—")),
            location=_row_location(item),
            source_excerpt=_row_excerpt(item),
        )
    )


def _format_simple_row(item: dict) -> str:
    return (
        "| {risk_point} | {identification} | {verdict} | {suggestion} | {location} | {source_excerpt} |".format(
            risk_point=item.get("risk_point", ""),
            identification=_esc(item.get("identification", "")),
            verdict=verdict_label(item.get("verdict", "pending")),
            suggestion=_esc(item.get("suggestion", "")),
            location=_row_location(item),
            source_excerpt=_row_excerpt(item),
        )
    )


def _render_table(results: list[dict], *, extended: bool) -> list[str]:
    if not results:
        return ["（本阶段无审核条目）", ""]
    header = EXTENDED_HEADER if extended else SIMPLE_HEADER
    sep = EXTENDED_SEP if extended else SIMPLE_SEP
    format_row = _format_extended_row if extended else _format_simple_row
    lines = [header, sep]
    lines.extend(format_row(item) for item in results)
    lines.append("")
    return lines


def build_report(results: list[dict], title: str, extended: bool = False, note: str | None = None) -> str:
    header = EXTENDED_HEADER if extended else SIMPLE_HEADER
    sep = EXTENDED_SEP if extended else SIMPLE_SEP
    format_row = _format_extended_row if extended else _format_simple_row

    lines = [f"# {title}", ""]
    if note:
        lines.extend([f"> {note}", ""])
    lines.extend([header, sep])

    for item in results:
        lines.append(format_row(item))
    return "\n".join(lines) + "\n"


def build_bid_report(
    standalone_results: list[dict],
    cross_results: list[dict],
    *,
    title: str = "标书审核报告",
    note: str | None = None,
    cross_skipped_reason: str | None = None,
) -> str:
    lines = [f"# {title}", ""]
    if note:
        lines.extend([f"> {note}", ""])

    lines.append("## 一、独立审核")
    lines.append("")
    lines.extend(_render_table(standalone_results, extended=True))

    lines.append("## 二、对照审核")
    lines.append("")
    if cross_skipped_reason:
        lines.extend([cross_skipped_reason, ""])
    else:
        lines.extend(_render_table(cross_results, extended=True))

    return "\n".join(lines)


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
    parser.add_argument("--standalone-dir", help="Bid standalone checkpoint directory (sectioned bid report)")
    parser.add_argument("--cross-dir", help="Bid cross checkpoint directory (sectioned bid report)")
    parser.add_argument("--cross-skipped-reason", help="Reason when cross audit section is skipped")
    parser.add_argument("--output", required=True)
    parser.add_argument("--title", default="审核报告")
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--sectioned-bid", action="store_true", help="Build bid report with standalone/cross sections")
    parser.add_argument("--note", help="Optional note shown below title")
    args = parser.parse_args()

    if args.sectioned_bid or (args.standalone_dir and args.cross_dir is not None):
        standalone_dir = Path(args.standalone_dir) if args.standalone_dir else None
        cross_dir = Path(args.cross_dir) if args.cross_dir else None
        if standalone_dir is None:
            parser.error("--standalone-dir is required for sectioned bid report")
        standalone = load_all_checkpoints(standalone_dir) if standalone_dir.exists() else []
        cross = load_all_checkpoints(cross_dir) if cross_dir and cross_dir.exists() else []
        report = build_bid_report(
            standalone,
            cross,
            title=args.title,
            note=args.note,
            cross_skipped_reason=args.cross_skipped_reason,
        )
    elif args.checkpoint_dirs:
        results = load_checkpoints_from_dirs([Path(d) for d in args.checkpoint_dirs])
        report = build_report(results, title=args.title, extended=args.extended, note=args.note)
    elif args.checkpoint_dir:
        results = load_all_checkpoints(Path(args.checkpoint_dir))
        report = build_report(results, title=args.title, extended=args.extended, note=args.note)
    else:
        parser.error("Provide --checkpoint-dir, --checkpoint-dirs, or --standalone-dir for sectioned bid report")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    row_count = report.count("\n| ")
    print(f"Wrote report to {output_path}")


if __name__ == "__main__":
    main()
