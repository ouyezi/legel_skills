#!/usr/bin/env python3
"""Thin CLI wrapper for tender/bid audit skills. Agents should use this only."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

from scripts.audit_helpers import (
    checkpoint_rule_ids,
    coverage_report,
    enrich_audit_rows,
    load_rules_by_id,
    merge_checkpoint_rows,
    validate_audit_record,
    validate_key_info_data,
)
from scripts.bundle_paths import audit_rules_path
from scripts.checkpoint import list_done_categories, load_checkpoint, save_checkpoint
from scripts.project_pipeline import prepare_project
from scripts.report_builder import build_bid_report, build_report, load_all_checkpoints
from scripts.summary_builder import build_summary
from scripts.workspace import record_skill_run, resolve_paths

REPO_ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = audit_rules_path()


def _run_script(script: str, args: list[str]) -> int:
    cmd = [sys.executable, str(REPO_ROOT / "scripts" / script), *args]
    result = subprocess.run(cmd, cwd=REPO_ROOT)
    return result.returncode


def _load_rules() -> list[dict]:
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def _filter_rules(skill: str) -> list[dict]:
    rules = _load_rules()
    if skill == "tender":
        return [
            r
            for r in rules
            if r.get("skill") == "tender"
            or (r.get("skill") == "cross" and (r.get("retrieval") or {}).get("tender_keywords"))
        ]
    if skill == "standalone":
        return [r for r in rules if r.get("skill") == "standalone"]
    if skill == "cross":
        return [r for r in rules if r.get("skill") == "cross"]
    raise ValueError(f"Unknown skill filter: {skill}")


def _print_result(data: dict, print_field: str | None) -> None:
    if print_field:
        value = data.get(print_field)
        if value is not None:
            print(value)
        return
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_prepare(args: argparse.Namespace) -> int:
    result = prepare_project(
        REPO_ROOT,
        Path(args.project_dir).resolve(),
        date_str=args.date,
        workers=args.workers,
        skip_ocr=args.skip_ocr,
        require_ocr=not args.no_ocr_check,
    )
    _print_result(result, args.print_field)
    return 0


def cmd_paths(args: argparse.Namespace) -> int:
    paths = {k: str(v) for k, v in resolve_paths(Path(args.workspace).resolve()).items()}
    _print_result(paths, args.print_field)
    return 0


def cmd_ocr_check(_: argparse.Namespace) -> int:
    return _run_script("image_ocr.py", ["--check"])


def cmd_list_rules(args: argparse.Namespace) -> int:
    rules = _filter_rules(args.skill)
    payload = [
        {
            "id": r["id"],
            "category": r.get("category"),
            "risk_point": r.get("risk_point"),
            "skill": r.get("skill"),
        }
        for r in rules
    ]
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.count_only:
        print(f"# total: {len(payload)}", file=sys.stderr)
    return 0


def _validate_checkpoint_rows(rows: list[dict], *, strict: bool) -> list[str]:
    errors: list[str] = []
    for index, row in enumerate(rows):
        row_errors = validate_audit_record(row)
        for err in row_errors:
            errors.append(f"row {index} ({row.get('rule_id', '?')}): {err}")
    if strict and errors:
        for err in errors:
            print(f"Error: {err}", file=sys.stderr)
    return errors


def cmd_checkpoint_save(args: argparse.Namespace) -> int:
    cp_dir = Path(args.dir).resolve()
    data = json.loads(Path(args.json).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        print("Error: checkpoint JSON must be a list of result objects", file=sys.stderr)
        return 1
    if _validate_checkpoint_rows(data, strict=args.strict):
        return 1 if args.strict else 0
    save_checkpoint(cp_dir, args.category, data)
    print(f"Saved checkpoint {args.category} ({len(data)} items)")
    return 0


def cmd_checkpoint_append(args: argparse.Namespace) -> int:
    cp_dir = Path(args.dir).resolve()
    new_rows = json.loads(Path(args.json).read_text(encoding="utf-8"))
    if not isinstance(new_rows, list):
        print("Error: checkpoint JSON must be a list of result objects", file=sys.stderr)
        return 1
    if _validate_checkpoint_rows(new_rows, strict=args.strict):
        return 1 if args.strict else 0
    existing = load_checkpoint(cp_dir, args.category)
    merged = merge_checkpoint_rows(existing, new_rows)
    save_checkpoint(cp_dir, args.category, merged)
    print(f"Appended {len(new_rows)} row(s) to {args.category} (total {len(merged)})")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    paths = resolve_paths(ws)
    index = paths["tender_index"] if args.doc == "tender" else paths["bid_index"]
    return _run_script(
        "chunk_indexer.py",
        [
            "search",
            "--index",
            str(index),
            "--rule",
            args.rule,
            "--rules",
            str(RULES_PATH),
            "--doc-type",
            args.doc,
        ],
    )


def cmd_checkpoint_list_done(args: argparse.Namespace) -> int:
    cp_dir = Path(args.dir).resolve()
    print(json.dumps(list_done_categories(cp_dir), ensure_ascii=False, indent=2))
    return 0


def cmd_checkpoint_load(args: argparse.Namespace) -> int:
    cp_dir = Path(args.dir).resolve()
    rows = load_checkpoint(cp_dir, args.category)
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0


def _checkpoint_dir_for_skill(paths: dict, skill: str) -> Path:
    if skill == "tender":
        return paths["checkpoint_tender_doc"]
    if skill == "standalone":
        return paths["checkpoint_bid_standalone"]
    if skill == "cross":
        return paths["checkpoint_bid_cross"]
    raise ValueError(f"Unknown skill: {skill}")


def _coverage_for_skill(paths: dict, skill: str) -> dict:
    expected = {r["id"] for r in _filter_rules(skill)}
    recorded = checkpoint_rule_ids(_checkpoint_dir_for_skill(paths, skill))
    return coverage_report(skill, expected, recorded)


def cmd_check_coverage(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    paths = resolve_paths(ws)
    skills = ["tender", "standalone", "cross"] if args.skill == "all" else [args.skill]
    reports = [_coverage_for_skill(paths, skill) for skill in skills]
    payload = reports[0] if len(reports) == 1 else reports
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.strict and (
        (isinstance(payload, list) and any(not r["complete"] for r in payload))
        or (isinstance(payload, dict) and not payload["complete"])
    ):
        return 1
    return 0


def cmd_audit_plan(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    paths = resolve_paths(ws)
    skill = args.skill
    rules = _filter_rules(skill)
    recorded = checkpoint_rule_ids(_checkpoint_dir_for_skill(paths, skill))
    cp_dir = _checkpoint_dir_for_skill(paths, skill)
    plan = [
        {
            "id": r["id"],
            "category": r.get("category"),
            "risk_point": r.get("risk_point"),
            "recorded": r["id"] in recorded,
            "checkpoint_dir": str(cp_dir),
        }
        for r in rules
    ]
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    pending = [p["id"] for p in plan if not p["recorded"]]
    print(f"# {len(plan) - len(pending)}/{len(plan)} done, pending: {', '.join(pending) or 'none'}", file=sys.stderr)
    if args.strict and pending:
        return 1
    return 0


def cmd_check_key_info(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    data_path = ws / "tender" / "key-info-data.json"
    if not data_path.exists():
        print("Error: tender/key-info-data.json not found", file=sys.stderr)
        return 1
    data = json.loads(data_path.read_text(encoding="utf-8"))
    errors = validate_key_info_data(data)
    payload = {"complete": not errors, "errors": errors, "fields": list(data.keys())}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.strict and errors:
        return 1
    return 0


def cmd_build_report(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    paths = resolve_paths(ws)
    output = paths["output_tender_report"] if args.type == "tender" else paths["output_bid_report"]
    rules_by_id = load_rules_by_id(RULES_PATH)

    if args.strict:
        skills = ["tender"] if args.type == "tender" else ["standalone", "cross"]
        for skill in skills:
            report = _coverage_for_skill(paths, skill)
            if not report["complete"]:
                print(
                    f"Error: incomplete {skill} coverage, missing: {', '.join(report['missing'])}",
                    file=sys.stderr,
                )
                return 1

    if args.type == "tender":
        rows = enrich_audit_rows(load_all_checkpoints(paths["checkpoint_tender_doc"]), rules_by_id)
        report = build_report(rows, title="招标文件审核报告", note=args.note)
    else:
        key_info = paths["output_key_info"]
        cross_skipped = None
        if not key_info.exists():
            cross_skipped = "未执行对照审核：缺少 key-info.md"
        standalone = enrich_audit_rows(
            load_all_checkpoints(paths["checkpoint_bid_standalone"]),
            rules_by_id,
        )
        cross = (
            enrich_audit_rows(load_all_checkpoints(paths["checkpoint_bid_cross"]), rules_by_id)
            if cross_skipped is None
            else []
        )
        report = build_bid_report(
            standalone,
            cross,
            title="标书审核报告",
            note=args.note,
            cross_skipped_reason=cross_skipped,
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"Wrote {output}")
    return 0


def cmd_build_summary(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    if args.strict:
        paths = resolve_paths(ws)
        for skill in ("tender", "standalone", "cross"):
            report = _coverage_for_skill(paths, skill)
            if not report["complete"]:
                print(
                    f"Error: incomplete {skill} coverage, missing: {', '.join(report['missing'])}",
                    file=sys.stderr,
                )
                return 1
        data_path = ws / "tender" / "key-info-data.json"
        if data_path.exists():
            errors = validate_key_info_data(json.loads(data_path.read_text(encoding="utf-8")))
            if errors:
                print(f"Error: incomplete key-info: {', '.join(errors)}", file=sys.stderr)
                return 1
    output = ws / "outputs" / "review-summary.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_summary(ws), encoding="utf-8")
    if (ws / "manifest.json").exists():
        record_skill_run(ws, "tender-review-summary")
    print(f"Wrote {output}")
    return 0


def cmd_record_run(args: argparse.Namespace) -> int:
    record_skill_run(Path(args.workspace).resolve(), args.skill)
    print(f"Recorded skill run: {args.skill}")
    return 0


def cmd_build_key_info(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    from scripts.key_info_builder import build_key_info_md

    data = json.loads((ws / "tender" / "key-info-data.json").read_text(encoding="utf-8"))
    excerpts = json.loads((ws / "tender" / "key-info-excerpts.json").read_text(encoding="utf-8"))
    out = ws / "outputs" / "key-info.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_key_info_md(data, excerpts), encoding="utf-8")
    print(f"Wrote {out}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tender/bid audit CLI (agents: use this instead of reading scripts/*.py)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prepare = sub.add_parser("prepare", help="Prepare project workspace")
    p_prepare.add_argument("--project-dir", required=True)
    p_prepare.add_argument("--date")
    p_prepare.add_argument("--workers", type=int, default=4)
    p_prepare.add_argument("--skip-ocr", action="store_true")
    p_prepare.add_argument("--no-ocr-check", action="store_true")
    p_prepare.add_argument("--print-field", help="仅打印结果中的某一字段，如 workspace")
    p_prepare.set_defaults(func=cmd_prepare)

    p_paths = sub.add_parser("paths", help="Resolve workspace paths as JSON")
    p_paths.add_argument("--workspace", required=True)
    p_paths.add_argument("--print-field", help="仅打印 paths 中的某一键")
    p_paths.set_defaults(func=cmd_paths)

    p_ocr = sub.add_parser("ocr-check", help="Check OCR readiness")
    p_ocr.set_defaults(func=cmd_ocr_check)

    p_rules = sub.add_parser("list-rules", help="List rule ids for a skill phase")
    p_rules.add_argument("--skill", required=True, choices=["tender", "standalone", "cross"])
    p_rules.add_argument("--count-only", action="store_true", help="Print total count to stderr")
    p_rules.set_defaults(func=cmd_list_rules)

    p_search = sub.add_parser("search", help="Search indexed doc for a rule")
    p_search.add_argument("--workspace", required=True)
    p_search.add_argument("--rule", required=True)
    p_search.add_argument("--doc", required=True, choices=["tender", "bid"])
    p_search.set_defaults(func=cmd_search)

    p_cp = sub.add_parser("checkpoint", help="Checkpoint operations")
    cp_sub = p_cp.add_subparsers(dest="checkpoint_cmd", required=True)

    p_cp_save = cp_sub.add_parser("save")
    p_cp_save.add_argument("--dir", required=True)
    p_cp_save.add_argument("--category", required=True)
    p_cp_save.add_argument("--json", required=True, help="Path to JSON file with result list")
    p_cp_save.add_argument("--strict", action="store_true", help="Validate record fields before save")
    p_cp_save.set_defaults(func=cmd_checkpoint_save)

    p_cp_append = cp_sub.add_parser("append", help="Merge rows into a category checkpoint by rule_id")
    p_cp_append.add_argument("--dir", required=True)
    p_cp_append.add_argument("--category", required=True)
    p_cp_append.add_argument("--json", required=True, help="Path to JSON file with one or more rows")
    p_cp_append.add_argument("--strict", action="store_true", help="Validate record fields before append")
    p_cp_append.set_defaults(func=cmd_checkpoint_append)

    p_cp_list = cp_sub.add_parser("list-done")
    p_cp_list.add_argument("--dir", required=True)
    p_cp_list.set_defaults(func=cmd_checkpoint_list_done)

    p_cp_load = cp_sub.add_parser("load")
    p_cp_load.add_argument("--dir", required=True)
    p_cp_load.add_argument("--category", required=True)
    p_cp_load.set_defaults(func=cmd_checkpoint_load)

    p_coverage = sub.add_parser("check-coverage", help="Check checkpoint coverage against list-rules")
    p_coverage.add_argument("--workspace", required=True)
    p_coverage.add_argument("--skill", default="all", choices=["all", "tender", "standalone", "cross"])
    p_coverage.add_argument("--strict", action="store_true", help="Exit 1 when any rule is missing")
    p_coverage.set_defaults(func=cmd_check_coverage)

    p_plan = sub.add_parser("audit-plan", help="List rules with recorded/pending status")
    p_plan.add_argument("--workspace", required=True)
    p_plan.add_argument("--skill", required=True, choices=["tender", "standalone", "cross"])
    p_plan.add_argument("--strict", action="store_true", help="Exit 1 when any rule is pending")
    p_plan.set_defaults(func=cmd_audit_plan)

    p_key_check = sub.add_parser("check-key-info", help="Validate tender/key-info-data.json fields")
    p_key_check.add_argument("--workspace", required=True)
    p_key_check.add_argument("--strict", action="store_true", help="Exit 1 when required fields missing")
    p_key_check.set_defaults(func=cmd_check_key_info)

    p_report = sub.add_parser("build-report", help="Build tender or bid audit report")
    p_report.add_argument("--workspace", required=True)
    p_report.add_argument("--type", required=True, choices=["tender", "bid"])
    p_report.add_argument("--note")
    p_report.add_argument("--strict", action="store_true", help="Fail if checkpoint coverage is incomplete")
    p_report.set_defaults(func=cmd_build_report)

    p_summary = sub.add_parser("build-summary", help="Build review-summary.md")
    p_summary.add_argument("--workspace", required=True)
    p_summary.add_argument("--strict", action="store_true", help="Fail if coverage or key-info incomplete")
    p_summary.set_defaults(func=cmd_build_summary)

    p_record = sub.add_parser("record-run", help="Record skill execution in manifest")
    p_record.add_argument("--workspace", required=True)
    p_record.add_argument("--skill", required=True)
    p_record.set_defaults(func=cmd_record_run)

    p_key_info = sub.add_parser("build-key-info", help="Build key-info.md from workspace JSON")
    p_key_info.add_argument("--workspace", required=True)
    p_key_info.set_defaults(func=cmd_build_key_info)

    args = parser.parse_args()
    if args.command == "checkpoint":
        return args.func(args)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
