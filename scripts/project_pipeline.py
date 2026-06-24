#!/usr/bin/env python3
"""One-shot project folder → workspace → parse/OCR/index pipeline."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from scripts.doc_input import DocConversionError
from scripts.doc_input import ensure_docx
from scripts.image_ocr import ocr_available, ocr_status
from scripts.workspace import init_workspace_from_folder, record_skill_run, resolve_paths


def _run(cmd: list[str], *, cwd: Path) -> None:
    result = subprocess.run(cmd, cwd=cwd, check=False)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def _needs_preprocess(target: Path, source: Path | None) -> bool:
    if source is None or not source.exists():
        return False
    if not target.exists():
        return True
    return source.stat().st_mtime > target.stat().st_mtime


def preprocess_doc(
    repo_root: Path,
    *,
    docx: Path,
    parsed: Path,
    ocr: Path,
    index: Path,
    images: Path,
    ocr_checkpoint: Path,
    workers: int,
    skip_ocr: bool,
) -> None:
    parse_input = ensure_docx(docx, parsed.parent)
    if _needs_preprocess(parsed, docx):
        _run(
            [
                sys.executable,
                "scripts/docx_parser.py",
                "--input",
                str(parse_input),
                "--output",
                str(parsed),
                "--image-dir",
                str(images),
            ],
            cwd=repo_root,
        )

    if skip_ocr:
        if _needs_preprocess(index, parsed):
            _run(
                [
                    sys.executable,
                    "scripts/chunk_indexer.py",
                    "build",
                    "--parsed",
                    str(parsed),
                    "--output",
                    str(index),
                ],
                cwd=repo_root,
            )
        return

    if _needs_preprocess(ocr, parsed) or _needs_preprocess(index, ocr):
        _run(
            [
                sys.executable,
                "scripts/image_ocr.py",
                "--parsed",
                str(parsed),
                "--output",
                str(ocr),
                "--checkpoint-dir",
                str(ocr_checkpoint),
                "--workers",
                str(workers),
            ],
            cwd=repo_root,
        )
        _run(
            [
                sys.executable,
                "scripts/chunk_indexer.py",
                "build",
                "--parsed",
                str(ocr),
                "--output",
                str(index),
            ],
            cwd=repo_root,
        )


def prepare_project(
    repo_root: Path,
    project_dir: Path,
    *,
    date_str: str | None = None,
    workers: int = 4,
    skip_ocr: bool = False,
    require_ocr: bool = True,
) -> dict:
    if require_ocr and not skip_ocr:
        if not ocr_available():
            raise SystemExit(
                json.dumps(
                    {
                        "error": "OCR not ready. Run: bash scripts/setup_ocr.sh",
                        "code": "ocr_not_ready",
                        "ocr": ocr_status(),
                    },
                    ensure_ascii=False,
                )
            )

    try:
        ws, docs = init_workspace_from_folder(repo_root, project_dir, date_str=date_str)
    except (ValueError, FileNotFoundError) as exc:
        raise SystemExit(json.dumps({"error": str(exc), "code": "workspace_init_failed"}, ensure_ascii=False)) from exc

    paths = resolve_paths(ws)

    tender = docs.get("tender_file")
    bid = docs.get("bid_file")

    try:
        if tender:
            preprocess_doc(
                repo_root,
                docx=tender,
                parsed=paths["tender_parsed"],
                ocr=paths["tender_ocr"],
                index=paths["tender_index"],
                images=paths["tender_images"],
                ocr_checkpoint=paths["tender_ocr_checkpoint"],
                workers=workers,
                skip_ocr=skip_ocr,
            )

        if bid:
            preprocess_doc(
                repo_root,
                docx=bid,
                parsed=paths["bid_parsed"],
                ocr=paths["bid_ocr"],
                index=paths["bid_index"],
                images=paths["bid_images"],
                ocr_checkpoint=paths["bid_ocr_checkpoint"],
                workers=workers,
                skip_ocr=skip_ocr,
            )
    except DocConversionError as exc:
        raise SystemExit(
            json.dumps({"error": str(exc), "code": "doc_conversion_failed"}, ensure_ascii=False)
        ) from exc

    record_skill_run(ws, "project-pipeline-prepare")
    return {
        "workspace": str(ws),
        "project_dir": str(project_dir.resolve()),
        "tender_file": str(tender) if tender else None,
        "bid_file": str(bid) if bid else None,
        "paths": {k: str(v) for k, v in paths.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare tender/bid project workspace")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prepare = sub.add_parser("prepare", help="Discover docs, init workspace, parse/OCR/index")
    p_prepare.add_argument("--repo-root", default=".")
    p_prepare.add_argument("--project-dir", required=True, help="Folder containing tender/bid docx")
    p_prepare.add_argument("--date", help="YYYYMMDD workspace id override")
    p_prepare.add_argument("--workers", type=int, default=4)
    p_prepare.add_argument("--skip-ocr", action="store_true")
    p_prepare.add_argument(
        "--no-ocr-check",
        action="store_true",
        help="Skip OCR readiness check before preprocessing",
    )

    args = parser.parse_args()
    repo_root = Path(args.repo_root).resolve()

    if args.command == "prepare":
        result = prepare_project(
            repo_root,
            Path(args.project_dir).resolve(),
            date_str=args.date,
            workers=args.workers,
            skip_ocr=args.skip_ocr,
            require_ocr=not args.no_ocr_check,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
