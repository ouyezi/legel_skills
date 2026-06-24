"""Build and search document indexes."""

from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path

import yaml

from scripts.bundle_paths import audit_rules_path, rule_search_keywords_path


@lru_cache(maxsize=1)
def _load_rule_search_keywords(path: str | None = None) -> dict[str, list[str]]:
    p = Path(path) if path else rule_search_keywords_path()
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {str(k): list(v) for k, v in data.items()}


def build_index(parsed: dict, output: Path) -> None:
    index = {
        "source_file": parsed.get("source_file", ""),
        "toc": parsed.get("toc", []),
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


def effective_rule_keywords(rule: dict, doc_type: str = "bid") -> list[str]:
    retrieval = rule.get("retrieval") or {}
    search_key = f"{doc_type}_search_keywords"
    if retrieval.get("search_keywords"):
        return list(retrieval["search_keywords"])
    if retrieval.get(search_key):
        return list(retrieval[search_key])

    rule_id = rule.get("id", "")
    overrides = _load_rule_search_keywords()
    if rule_id in overrides:
        return overrides[rule_id]

    legacy_key = "tender_keywords" if doc_type == "tender" else "bid_keywords"
    legacy = retrieval.get(legacy_key) or rule.get("identification", {}).get("keywords", [])
    risk = rule.get("risk_point", "")
    if risk and len(risk) <= 20:
        return [risk] + [k for k in legacy if len(k) <= 30][:3]
    return legacy


def search_for_rule(
    index_path: Path,
    rule: dict,
    doc_type: str = "bid",
    *,
    max_results: int = 5,
) -> list[dict]:
    keywords = effective_rule_keywords(rule, doc_type=doc_type)
    hits = search_index(index_path, keywords, max_results=max_results)
    if hits:
        return hits
    # Last resort: risk_point only
    risk = (rule.get("risk_point") or "").strip()
    if risk:
        return search_index(index_path, [risk], max_results=max_results)
    return []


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
    search_parser.add_argument("--rules", default=str(audit_rules_path()))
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
        hits = search_for_rule(index_path, rule, doc_type=args.doc_type, max_results=args.max_results)
    else:
        hits = search_index(index_path, args.keywords or [], max_results=args.max_results)
    print(json.dumps(hits, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
