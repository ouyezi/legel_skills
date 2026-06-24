"""Shared workspace management for tender/bid audit skills."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

WORKSPACES_DIR = "workspaces/tender-review"


def file_hash8(filename: str) -> str:
    stem = Path(filename).stem
    return hashlib.sha256(stem.encode("utf-8")).hexdigest()[:8]


def workspace_id(filename: str, date_str: str | None = None) -> str:
    d = date_str or date.today().strftime("%Y%m%d")
    return f"{file_hash8(filename)}-{d}"


def workspaces_root(repo_root: Path) -> Path:
    return repo_root / WORKSPACES_DIR


def _ensure_layout(ws: Path) -> None:
    for sub in [
        "tender/images",
        "tender/ocr-checkpoint",
        "bid/images",
        "bid/ocr-checkpoint",
        "outputs",
        "checkpoint/tender-doc",
        "checkpoint/key-info",
        "checkpoint/bid-standalone",
        "checkpoint/bid-cross",
    ]:
        (ws / sub).mkdir(parents=True, exist_ok=True)


def init_workspace(
    repo_root: Path,
    tender_file: Path | None = None,
    bid_file: Path | None = None,
    date_str: str | None = None,
) -> Path:
    if tender_file is None and bid_file is None:
        raise ValueError("至少需要 tender_file 或 bid_file 之一")
    primary = tender_file or bid_file
    assert primary is not None
    ws_id = workspace_id(primary.name, date_str=date_str)
    ws = workspaces_root(repo_root) / ws_id
    _ensure_layout(ws)
    manifest = {
        "workspace_id": ws_id,
        "tender_file": str(tender_file.resolve()) if tender_file else None,
        "tender_file_hash": file_hash8(tender_file.name) if tender_file else None,
        "bid_file": str(bid_file.resolve()) if bid_file else None,
        "bid_file_hash": file_hash8(bid_file.name) if bid_file else None,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "skills_run": [],
    }
    (ws / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return ws


def _load_manifest(ws: Path) -> dict:
    return json.loads((ws / "manifest.json").read_text(encoding="utf-8"))


def _update_manifest(ws: Path, manifest: dict) -> None:
    (ws / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def record_skill_run(ws: Path, skill_name: str) -> None:
    manifest = _load_manifest(ws)
    runs: list[str] = manifest.setdefault("skills_run", [])
    if skill_name not in runs:
        runs.append(skill_name)
    _update_manifest(ws, manifest)


def attach_bid_file(ws: Path, bid_file: Path) -> None:
    manifest = _load_manifest(ws)
    manifest["bid_file"] = str(bid_file.resolve())
    manifest["bid_file_hash"] = file_hash8(bid_file.name)
    _update_manifest(ws, manifest)


def attach_project_dir(ws: Path, project_dir: Path) -> None:
    manifest = _load_manifest(ws)
    manifest["project_dir"] = str(project_dir.resolve())
    _update_manifest(ws, manifest)


def discover_project_docs(project_dir: Path) -> dict[str, Path | None]:
    """Discover tender and bid docx files in a project folder by filename heuristics."""
    project_dir = project_dir.resolve()
    if not project_dir.is_dir():
        raise FileNotFoundError(f"项目目录不存在: {project_dir}")

    candidates: list[Path] = []
    for pattern in ("*.docx", "*.doc"):
        candidates.extend(project_dir.glob(pattern))

    # Prefer .docx when both .doc and .docx exist for the same basename
    by_stem: dict[str, Path] = {}
    for path in candidates:
        stem = path.stem
        existing = by_stem.get(stem)
        if existing is None or path.suffix.lower() == ".docx":
            by_stem[stem] = path
    candidates = list(by_stem.values())

    if not candidates:
        raise ValueError(f"目录中未找到招标文件或标书 docx: {project_dir}")

    tender: Path | None = None
    bid: Path | None = None
    for path in sorted(candidates, key=lambda p: p.name):
        name = path.name
        if "招标" in name and tender is None:
            tender = path
        elif any(token in name for token in ("标书", "投标", "投标文件")) and bid is None:
            bid = path

    if tender is None or bid is None:
        remaining = [p for p in candidates if p != tender and p != bid]
        if tender is None and remaining:
            for p in remaining:
                if "招标" in p.name:
                    tender = p
                    break
        if bid is None and remaining:
            for p in remaining:
                if p != tender and any(t in p.name for t in ("标书", "投标", "投标")):
                    bid = p
                    break

    # Fallback: two docx files — shorter name often tender, longer often bid
    unresolved = [p for p in candidates if p not in {tender, bid}]
    if len(candidates) == 2:
        a, b = sorted(candidates, key=lambda p: len(p.name))
        tender = tender or a
        bid = bid or b
    elif tender is None and len(unresolved) == 1:
        tender = unresolved[0]
    elif bid is None and len(unresolved) == 1 and unresolved[0] != tender:
        bid = unresolved[0]

    return {"project_dir": project_dir, "tender_file": tender, "bid_file": bid}


def init_workspace_from_folder(
    repo_root: Path,
    project_dir: Path,
    date_str: str | None = None,
) -> tuple[Path, dict[str, Path | None]]:
    docs = discover_project_docs(project_dir)
    tender = docs.get("tender_file")
    bid = docs.get("bid_file")
    if tender is None and bid is None:
        raise ValueError(f"目录中未找到招标文件或标书 docx: {project_dir}")

    existing = find_workspace(repo_root, tender_file=tender, bid_file=bid)
    if existing:
        ws = existing
        if tender and not _load_manifest(ws).get("tender_file"):
            manifest = _load_manifest(ws)
            manifest["tender_file"] = str(tender.resolve())
            manifest["tender_file_hash"] = file_hash8(tender.name)
            _update_manifest(ws, manifest)
        if bid:
            attach_bid_file(ws, bid)
    else:
        ws = init_workspace(repo_root, tender_file=tender, bid_file=bid, date_str=date_str)

    attach_project_dir(ws, project_dir)
    return ws, docs


def find_workspace(
    repo_root: Path,
    tender_file: Path | None = None,
    bid_file: Path | None = None,
    workspace_dir: Path | None = None,
) -> Path | None:
    if workspace_dir is not None:
        ws = workspace_dir.resolve()
        return ws if (ws / "manifest.json").exists() else None
    root = workspaces_root(repo_root)
    if not root.exists():
        return None
    candidates: list[Path] = []
    for ws in root.iterdir():
        if not (ws / "manifest.json").exists():
            continue
        manifest = _load_manifest(ws)
        if tender_file and manifest.get("tender_file_hash") == file_hash8(tender_file.name):
            candidates.append(ws)
        elif bid_file and manifest.get("bid_file_hash") == file_hash8(bid_file.name):
            candidates.append(ws)
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def resolve_paths(ws: Path) -> dict[str, Path]:
    return {
        "workspace": ws,
        "manifest": ws / "manifest.json",
        "tender_parsed": ws / "tender" / "parsed.json",
        "tender_ocr": ws / "tender" / "ocr.json",
        "tender_index": ws / "tender" / "index.json",
        "tender_images": ws / "tender" / "images",
        "tender_ocr_checkpoint": ws / "tender" / "ocr-checkpoint",
        "bid_parsed": ws / "bid" / "parsed.json",
        "bid_ocr": ws / "bid" / "ocr.json",
        "bid_index": ws / "bid" / "index.json",
        "bid_images": ws / "bid" / "images",
        "bid_ocr_checkpoint": ws / "bid" / "ocr-checkpoint",
        "output_tender_report": ws / "outputs" / "tender-audit-report.md",
        "output_key_info": ws / "outputs" / "key-info.md",
        "output_bid_report": ws / "outputs" / "bid-audit-report.md",
        "output_review_summary": ws / "outputs" / "review-summary.md",
        "checkpoint_tender_doc": ws / "checkpoint" / "tender-doc",
        "checkpoint_key_info": ws / "checkpoint" / "key-info",
        "checkpoint_bid_standalone": ws / "checkpoint" / "bid-standalone",
        "checkpoint_bid_cross": ws / "checkpoint" / "bid-cross",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Tender review workspace management")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--repo-root", default=".")
    p_init.add_argument("--tender")
    p_init.add_argument("--bid")
    p_init.add_argument("--date", help="YYYYMMDD override for tests")

    p_find = sub.add_parser("find")
    p_find.add_argument("--repo-root", default=".")
    p_find.add_argument("--tender")
    p_find.add_argument("--bid")
    p_find.add_argument("--workspace")

    p_resolve = sub.add_parser("resolve")
    p_resolve.add_argument("--workspace", required=True)

    p_discover = sub.add_parser("discover")
    p_discover.add_argument("--project-dir", required=True)

    p_init_folder = sub.add_parser("init-from-folder")
    p_init_folder.add_argument("--repo-root", default=".")
    p_init_folder.add_argument("--project-dir", required=True)
    p_init_folder.add_argument("--date", help="YYYYMMDD override for tests")

    args = parser.parse_args()

    if args.command == "init":
        repo = Path(args.repo_root).resolve()
        tender = Path(args.tender).resolve() if args.tender else None
        bid = Path(args.bid).resolve() if args.bid else None
        ws = init_workspace(repo, tender_file=tender, bid_file=bid, date_str=args.date)
        print(ws)
    elif args.command == "find":
        repo = Path(args.repo_root).resolve()
        ws = find_workspace(
            repo,
            tender_file=Path(args.tender).resolve() if args.tender else None,
            bid_file=Path(args.bid).resolve() if args.bid else None,
            workspace_dir=Path(args.workspace).resolve() if args.workspace else None,
        )
        print(ws or "")
    elif args.command == "resolve":
        paths = resolve_paths(Path(args.workspace).resolve())
        print(json.dumps({k: str(v) for k, v in paths.items()}, ensure_ascii=False, indent=2))
    elif args.command == "discover":
        docs = discover_project_docs(Path(args.project_dir).resolve())
        print(
            json.dumps(
                {k: str(v) if v else None for k, v in docs.items()},
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "init-from-folder":
        ws, docs = init_workspace_from_folder(
            Path(args.repo_root).resolve(),
            Path(args.project_dir).resolve(),
            date_str=args.date,
        )
        print(
            json.dumps(
                {
                    "workspace": str(ws),
                    "tender_file": str(docs["tender_file"]) if docs.get("tender_file") else None,
                    "bid_file": str(docs["bid_file"]) if docs.get("bid_file") else None,
                },
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
