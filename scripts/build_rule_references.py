#!/usr/bin/env python3
"""Generate skill rule reference markdown from skills references config."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from scripts.bundle_paths import all_skill_reference_roots, audit_rules_path


def _load_rules(rules_path: Path) -> list[dict]:
    return yaml.safe_load(rules_path.read_text(encoding="utf-8"))


def _format_rule(rule: dict) -> str:
    ident = rule.get("identification") or {}
    ident_text = ident.get("text", "") if isinstance(ident, dict) else str(ident)
    rem = rule.get("remediation") or {}
    responsible = rem.get("responsible", "—")
    escalate = rem.get("escalate_to")
    if escalate:
        responsible = f"{responsible} → {escalate}"
    lines = [
        f"### `{rule['id']}` — {rule.get('risk_point', '')}",
        "",
        f"- **类别**: {rule.get('category', '')}",
        f"- **技能**: `{rule.get('skill', '')}`",
        f"- **判定要点**: {ident_text}",
        f"- **通过话术**: {rule.get('output_pass', '—')}",
        f"- **不通过话术**: {rule.get('output_fail', '—')}",
        f"- **责任方**: {responsible}",
        f"- **应对措施**: {rem.get('action', '—')}",
    ]
    if rem.get("script_ref"):
        lines.append(f"- **话术引用**: `{rem['script_ref']}`（见 standard-scripts）")
    elif rem.get("script"):
        lines.append(f"- **参考话术**: {rem['script']}")
    lines.append("")
    return "\n".join(lines)


def _rules_for_tender_doc(rules: list[dict]) -> list[dict]:
    selected = []
    for rule in rules:
        skill = rule.get("skill")
        if skill == "tender":
            selected.append(rule)
        elif skill == "cross":
            retrieval = rule.get("retrieval") or {}
            if retrieval.get("tender_keywords"):
                selected.append(rule)
    return selected


def _rules_for_skill(rules: list[dict], skill_name: str) -> list[dict]:
    if skill_name == "tender-doc-audit":
        return _rules_for_tender_doc(rules)
    if skill_name == "bid-standalone":
        return [r for r in rules if r.get("skill") == "standalone"]
    if skill_name == "bid-cross":
        return [r for r in rules if r.get("skill") == "cross"]
    raise ValueError(f"Unknown skill reference: {skill_name}")


def _build_skill_doc(title: str, intro: str, rules: list[dict]) -> str:
    by_category: dict[str, list[dict]] = {}
    for rule in rules:
        by_category.setdefault(rule.get("category", "未分类"), []).append(rule)

    lines = [f"# {title}", "", intro, "", f"共 **{len(rules)}** 条规则。", ""]
    for category in sorted(by_category.keys()):
        lines.append(f"## {category}")
        lines.append("")
        for rule in by_category[category]:
            lines.append(_format_rule(rule))
    return "\n".join(lines)


def build_all(repo_root: Path) -> None:
    rules_path = audit_rules_path()
    rules = _load_rules(rules_path)

    docs = {
        "tender-doc-audit.md": (
            "招标文件审核规则引用",
            "适用于 `tender-doc-audit`。结构化源数据见同包 `references/config/audit_rules.yaml`。",
            _rules_for_skill(rules, "tender-doc-audit"),
        ),
        "bid-standalone.md": (
            "标书独立审核规则引用",
            "适用于 `bid-audit` Phase 1（独立审核）。",
            _rules_for_skill(rules, "bid-standalone"),
        ),
        "bid-cross.md": (
            "标书对照审核规则引用",
            "适用于 `bid-audit` Phase 2（对照审核，需 `key-info.md`）。",
            _rules_for_skill(rules, "bid-cross"),
        ),
    }

    readme = """# 审核规则引用

Agent 执行审核时**只读**本目录下的 markdown，**不得**直接读取 `../config/` 下 YAML。

维护者更新 `references/config/audit_rules.yaml` 后运行：

```bash
.venv/bin/python scripts/build_rule_references.py
```

| 文件 | 适用技能 |
|------|----------|
| `tender-doc-audit.md` | 招标文件审核 |
| `bid-standalone.md` | 标书独立审核 |
| `bid-cross.md` | 标书对照审核 |
"""

    for ref_root in all_skill_reference_roots():
        rules_dir = ref_root / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        (rules_dir / "README.md").write_text(readme, encoding="utf-8")
        for filename, (title, intro, subset) in docs.items():
            content = _build_skill_doc(title, intro, subset)
            (rules_dir / filename).write_text(content, encoding="utf-8")
        print(f"Wrote rule references under {rules_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build skill rule reference markdown")
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()
    build_all(Path(args.repo_root).resolve())


if __name__ == "__main__":
    main()
