"""Build legal review summary from workspace checkpoints."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from scripts.audit_helpers import enrich_audit_rows, load_rules_by_id
from scripts.bundle_paths import audit_rules_path
from scripts.report_builder import load_all_checkpoints, verdict_label

VERDICT_ORDER = ("fail", "manual", "pass", "pending")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_key_info(path: Path) -> dict:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    return yaml.safe_load(parts[1]) or {}


def _count_verdicts(rows: list[dict]) -> dict[str, int]:
    counts = {v: 0 for v in VERDICT_ORDER}
    for row in rows:
        v = row.get("verdict", "pending")
        counts[v] = counts.get(v, 0) + 1
    return counts


def _format_counts_row(label: str, counts: dict[str, int]) -> str:
    return f"| {label} | {counts.get('pass', 0)} | {counts.get('fail', 0)} | {counts.get('manual', 0)} |"


def _item_block(row: dict, *, index: int) -> list[str]:
    rule_id = row.get("rule_id", "—")
    return [
        f"#### {index}. `{rule_id}` — {row.get('risk_point', '')}",
        "",
        f"- **识别说明**: {row.get('identification', '—')}",
        f"- **审核结论**: {verdict_label(row.get('verdict', 'pending'))}",
        f"- **建议输出**: {row.get('suggestion', '—')}",
        f"- **目录位置**: {row.get('location') or row.get('pages', '—')}",
        f"- **原文摘录**: {row.get('source_excerpt', '—')}",
        "",
    ]


def _cross_highlights(cross_rows: list[dict]) -> list[str]:
    if not cross_rows:
        return ["（未执行对照审核）", ""]
    notable = [r for r in cross_rows if r.get("verdict") in ("fail", "manual")]
    if not notable:
        return ["对照审核项均已通过，招标要求与标书响应未发现需关注的差异。", ""]
    lines: list[str] = []
    for row in notable:
        vp = verdict_label(row.get("verdict", "pending"))
        lines.append(
            f"- **{row.get('risk_point', '')}**（{vp}）：{row.get('identification', '—')}"
        )
    lines.append("")
    return lines


def build_summary(workspace: Path) -> str:
    ws = workspace.resolve()
    manifest = _load_json(ws / "manifest.json") if (ws / "manifest.json").exists() else {}
    key_info = _parse_key_info(ws / "outputs" / "key-info.md")
    rules_by_id = load_rules_by_id(audit_rules_path())

    tender_rows = enrich_audit_rows(
        load_all_checkpoints(ws / "checkpoint" / "tender-doc"),
        rules_by_id,
    )
    standalone_rows = enrich_audit_rows(
        load_all_checkpoints(ws / "checkpoint" / "bid-standalone"),
        rules_by_id,
    )
    cross_rows = enrich_audit_rows(
        load_all_checkpoints(ws / "checkpoint" / "bid-cross"),
        rules_by_id,
    )
    cross_executed = bool(cross_rows)

    fail_rows = [r for r in tender_rows + standalone_rows + cross_rows if r.get("verdict") == "fail"]
    manual_rows = [r for r in tender_rows + standalone_rows + cross_rows if r.get("verdict") == "manual"]

    lines = ["# 标书招标审核综述", ""]

    lines.extend(["## 1. 项目信息", ""])
    lines.append(f"- **项目名称**: {key_info.get('project_name', '—')}")
    lines.append(f"- **采购编号**: {key_info.get('project_number', '—')}")
    lines.append(f"- **开标时间**: {key_info.get('opening_date', '—')}")
    lines.append(f"- **招标文件**: {manifest.get('tender_file', '—')}")
    lines.append(f"- **标书文件**: {manifest.get('bid_file', '—')}")
    lines.append(f"- **工作区**: `{ws}`")
    lines.append("")

    lines.extend(["## 2. 审核范围", ""])
    lines.append(f"- 招标文件审核：{len(tender_rows)} 项")
    lines.append(f"- 标书独立审核：{len(standalone_rows)} 项")
    if cross_executed:
        lines.append(f"- 标书对照审核：{len(cross_rows)} 项")
    else:
        lines.append("- 标书对照审核：未执行（缺少 key-info.md 或未完成对照 checkpoint）")
    lines.append("")

    lines.extend(["## 3. 结论统计", ""])
    lines.extend([
        "| 报告 | 通过 | 不符合 | 需人工确认 |",
        "|------|------|--------|------------|",
        _format_counts_row("招标文件审核", _count_verdicts(tender_rows)),
        _format_counts_row("标书独立审核", _count_verdicts(standalone_rows)),
        _format_counts_row("标书对照审核", _count_verdicts(cross_rows) if cross_executed else {"pass": 0, "fail": 0, "manual": 0}),
        "",
    ])

    lines.extend(["## 4. 不符合项解读", ""])
    if fail_rows:
        for i, row in enumerate(fail_rows, 1):
            lines.extend(_item_block(row, index=i))
    else:
        lines.extend(["（无不符项）", ""])

    lines.extend(["## 5. 需人工确认项解读", ""])
    if manual_rows:
        for i, row in enumerate(manual_rows, 1):
            lines.extend(_item_block(row, index=i))
    else:
        lines.extend(["（无需人工确认项）", ""])

    lines.extend(["## 6. 对照审核要点", ""])
    lines.extend(_cross_highlights(cross_rows if cross_executed else []))

    lines.extend([
        "## 7. 详细报告索引",
        "",
        "- [招标文件审核报告](./tender-audit-report.md)",
        "- [招标关键信息](./key-info.md)",
        "- [标书审核报告](./bid-audit-report.md)",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Build review-summary.md")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--output", help="Defaults to {workspace}/outputs/review-summary.md")
    args = parser.parse_args()

    ws = Path(args.workspace).resolve()
    output = Path(args.output) if args.output else ws / "outputs" / "review-summary.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_summary(ws), encoding="utf-8")
    print(f"Wrote summary to {output}")


if __name__ == "__main__":
    main()
