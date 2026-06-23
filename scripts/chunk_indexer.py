"""Build and search document indexes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def build_index(parsed: dict, output: Path) -> None:
    index = {
        "source_file": parsed.get("source_file", ""),
        "chunks": parsed.get("chunks", []),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")


def _score_chunk(text: str, keywords: list[str]) -> int:
    score = 0
    lowered = text.lower()
    for keyword in keywords:
        token = keyword.strip()
        if not token:
            continue
        if token in text or token.lower() in lowered:
            score += 1
    return score


def search_index(index_path: Path, keywords: list[str], max_results: int = 5) -> list[dict]:
    index = json.loads(index_path.read_text(encoding="utf-8"))
    scored: list[tuple[int, dict]] = []
    for chunk in index.get("chunks", []):
        score = _score_chunk(chunk.get("text", ""), keywords)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: (-item[0], item[1].get("page", 0)))
    return [chunk for _, chunk in scored[:max_results]]


def search_for_rule(index_path: Path, rule: dict, doc_type: str = "bid") -> list[dict]:
    key = "tender_keywords" if doc_type == "tender" else "bid_keywords"
    keywords = rule.get("retrieval", {}).get(
        key, rule.get("identification", {}).get("keywords", [])
    )
    return search_index(index_path, keywords)


def _load_rule(rules_path: Path, rule_id: str) -> dict:
    rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    for rule in rules:
        if rule["id"] == rule_id:
            return rule
    raise KeyError(f"Rule not found: {rule_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or search chunk indexes")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build")
    build_parser.add_argument("--input")
    build_parser.add_argument("--parsed")
    build_parser.add_argument("--output", required=True)

    search_parser = subparsers.add_parser("search")
    search_parser.add_argument("--index", required=True)
    search_parser.add_argument("--keywords", nargs="*")
    search_parser.add_argument("--rule")
    search_parser.add_argument("--rules", default="config/audit_rules.yaml")
    search_parser.add_argument("--doc-type", default="bid", choices=["bid", "tender"])
    search_parser.add_argument("--max-results", type=int, default=5)

    args = parser.parse_args()

    if args.command == "build":
        if args.parsed:
            parsed = json.loads(Path(args.parsed).read_text(encoding="utf-8"))
        elif args.input:
            from scripts.docx_parser import parse_docx

            parsed = parse_docx(Path(args.input))
        else:
            raise SystemExit("build requires --input or --parsed")
        build_index(parsed, Path(args.output))
        print(f"Built index at {args.output}")
        return

    index_path = Path(args.index)
    if args.rule:
        rule = _load_rule(Path(args.rules), args.rule)
        hits = search_for_rule(index_path, rule, doc_type=args.doc_type)
    else:
        hits = search_index(index_path, args.keywords or [], max_results=args.max_results)
    print(json.dumps(hits, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
