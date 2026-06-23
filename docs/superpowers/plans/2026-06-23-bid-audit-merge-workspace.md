# 标书审核合并与工作区改造 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 合并 `bid-standalone-audit` 与 `bid-cross-audit` 为 `bid-audit`，引入四技能共享工作区，固化法务审核指南知识，报告新增责任方/应对措施/参考话术列。

**Architecture:** 新增 `scripts/workspace.py` 统一中间文件路径；构建时 `extract_legal_guide.py` 从指南 docx 生成 `escalation-contacts.yaml` 与 `standard-scripts.yaml` 并给 `audit_rules.yaml` 补充 `remediation`；`report_builder.py` 合并双 checkpoint 目录并渲染扩展表格；四个 SKILL.md 全部改为 workspace 路径。

**Tech Stack:** Python 3.11+, python-docx, PyYAML, pytest

**设计文档:** [2026-06-23-bid-audit-merge-workspace-design.md](../specs/2026-06-23-bid-audit-merge-workspace-design.md)

---

## 文件结构总览

| 路径 | 职责 |
|------|------|
| `scripts/workspace.py` | 工作区 init / find / resolve |
| `scripts/lib/remediation.py` | 从规则 + standard-scripts 解析应对措施字段 |
| `scripts/build/extract_legal_guide.py` | 构建时：指南 docx → YAML + remediation 映射 |
| `scripts/report_builder.py` | 扩展表格列；支持 `--checkpoint-dirs` 多目录合并 |
| `config/escalation-contacts.yaml` | 确认同事表（构建产物） |
| `config/standard-scripts.yaml` | 标准话术表（构建产物） |
| `config/audit_rules.yaml` | 每条规则新增 `remediation` 块 |
| `.cursor/skills/bid-audit/SKILL.md` | 合并后的标书审核技能 |
| `.cursor/skills/tender-doc-audit/SKILL.md` | 改用 workspace 路径 |
| `.cursor/skills/tender-key-info-extract/SKILL.md` | 改用 workspace 路径；复用 tender index |
| `tests/test_workspace.py` | 工作区单元测试 |
| `tests/test_remediation.py` | remediation 解析测试 |
| `tests/test_report_builder.py` | 扩展列与多目录合并测试 |
| `tests/extract/test_extract_legal_guide.py` | 指南提取测试 |
| `tests/integration/test_workspace_pipeline.py` | 端到端工作区 + 报告测试 |

**删除：**

- `.cursor/skills/bid-standalone-audit/`
- `.cursor/skills/bid-cross-audit/`
- `.qoder/skills/bid-standalone-audit/`
- `.qoder/skills/bid-cross-audit/`

---

### Task 1: 工作区脚本 `workspace.py`

**Files:**
- Create: `scripts/workspace.py`
- Create: `tests/test_workspace.py`
- Modify: `.gitignore`（追加 `workspaces/`）

- [ ] **Step 1: 写失败测试**

`tests/test_workspace.py`:

```python
from pathlib import Path

from scripts.workspace import (
    file_hash8,
    find_workspace,
    init_workspace,
    record_skill_run,
    resolve_paths,
    workspace_id,
)


def test_file_hash8_stable():
    assert file_hash8("某项目招标文件.docx") == file_hash8("某项目招标文件.docx")
    assert len(file_hash8("test.docx")) == 8


def test_init_workspace_creates_layout(tmp_path):
    tender = tmp_path / "某项目招标文件.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    assert ws.name == f"{file_hash8(tender.name)}-20260623"
    assert (ws / "manifest.json").exists()
    assert (ws / "tender" / "images").is_dir()
    assert (ws / "bid" / "images").is_dir()
    assert (ws / "outputs").is_dir()
    assert (ws / "checkpoint" / "tender-doc").is_dir()


def test_find_workspace_by_tender(tmp_path):
    tender = tmp_path / "招标.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    found = find_workspace(repo_root=tmp_path, tender_file=tender)
    assert found == ws


def test_resolve_paths(tmp_path):
    tender = tmp_path / "招标.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    paths = resolve_paths(ws)
    assert paths["tender_index"] == ws / "tender" / "index.json"
    assert paths["bid_checkpoint_standalone"] == ws / "checkpoint" / "bid-standalone"
    assert paths["output_key_info"] == ws / "outputs" / "key-info.md"


def test_record_skill_run(tmp_path):
    tender = tmp_path / "招标.docx"
    tender.write_text("fake", encoding="utf-8")
    ws = init_workspace(repo_root=tmp_path, tender_file=tender, date_str="20260623")
    record_skill_run(ws, "tender-doc-audit")
    import json
    manifest = json.loads((ws / "manifest.json").read_text(encoding="utf-8"))
    assert "tender-doc-audit" in manifest["skills_run"]
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /Users/tongqianni/xlab/legel_skills
.venv/bin/pytest tests/test_workspace.py -v
```

Expected: FAIL `ModuleNotFoundError: No module named 'scripts.workspace'`

- [ ] **Step 3: 实现 `scripts/workspace.py`**

```python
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

    args = parser.parse_args()
    repo = Path(args.repo_root).resolve()

    if args.command == "init":
        tender = Path(args.tender).resolve() if args.tender else None
        bid = Path(args.bid).resolve() if args.bid else None
        ws = init_workspace(repo, tender_file=tender, bid_file=bid, date_str=args.date)
        print(ws)
    elif args.command == "find":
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


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 更新 `.gitignore`**

追加一行：

```
workspaces/
```

- [ ] **Step 5: 运行测试**

```bash
.venv/bin/pytest tests/test_workspace.py -v
```

Expected: PASS (5 tests)

- [ ] **Step 6: Commit**

```bash
git add scripts/workspace.py tests/test_workspace.py .gitignore
git commit -m "feat: add shared tender-review workspace management"
```

---

### Task 2: 法务指南提取脚本

**Files:**
- Create: `scripts/build/extract_legal_guide.py`
- Create: `tests/extract/test_extract_legal_guide.py`
- Create: `config/escalation-contacts.yaml`（构建产物）
- Create: `config/standard-scripts.yaml`（构建产物）

- [ ] **Step 1: 写失败测试**

`tests/extract/test_extract_legal_guide.py`:

```python
from pathlib import Path

from scripts.build.extract_legal_guide import extract_contacts, extract_scripts

GUIDE = Path("【标书、销售相关】法务审核指南.docx")


def test_extract_contacts_count():
    if not GUIDE.exists():
        return  # skip in CI without fixture
    contacts = extract_contacts(GUIDE)
    assert len(contacts) >= 14
    keywords = {c["keyword"] for c in contacts}
    assert "售后政策" in keywords
    assert "账期" in keywords


def test_extract_scripts_count():
    if not GUIDE.exists():
        return
    scripts = extract_scripts(GUIDE)
    assert len(scripts) >= 10
    assert "bid_deposit" in scripts
    assert "entity_branch" in scripts
```

- [ ] **Step 2: 运行测试确认失败**

```bash
.venv/bin/pytest tests/extract/test_extract_legal_guide.py -v
```

Expected: FAIL `ModuleNotFoundError`

- [ ] **Step 3: 实现 `scripts/build/extract_legal_guide.py`**

核心逻辑：

```python
"""Extract legal review guide tables into config YAML files."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml
from docx import Document

SCRIPT_KEY_MAP = {
    "独立主体": "entity_branch",
    "投标保证金/磋商保证金": "bid_deposit",
    "廉洁承诺": "integrity_commitment",
    "保密承诺": "confidentiality_commitment",
    "无采购合同": "no_contract_template",
    "有采购合同 可修改": "contract_template_negotiable",
    "有采购合同 无偏离": "contract_template_no_deviation",
    "销售自行确认": "material_authenticity",
    "案例合同、发票": "case_contract_invoice",
    "产品、门店、品牌列举": "channel_list_disclaimer",
    "细节提示": "format_detail_reminder",
}

RULE_REMEDIATION_MAP = {
    "validity_over_90_days": {
        "responsible": "销售同事",
        "escalate_to": "VP",
        "action": "退回销售同事修改有效期，或提供 VP 邮件审批截图",
        "script_ref": None,
    },
    "bid_deposit_commitment": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "在流程中提示销售补充履约话术",
        "script_ref": "bid_deposit",
    },
    "entity_qualification_mismatch": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "请销售与招标单位确认应标主体，必要时改用总公司或补授权书",
        "script_ref": "entity_branch",
    },
    "payment_terms_over_policy": {
        "responsible": "销售同事",
        "escalate_to": "韩之笑",
        "action": "征询财务同事确认账期/保证金/保函是否符合公司政策",
        "script_ref": None,
    },
    "tax_clauses": {
        "responsible": "销售同事",
        "escalate_to": "汪中漪",
        "action": "征询财务同事确认税务/开票条款",
        "script_ref": None,
    },
    "after_sales_over_policy": {
        "responsible": "销售同事",
        "escalate_to": "刘洋",
        "action": "征询业务部门确认售后承诺是否可实现",
        "script_ref": None,
    },
    # ... 为全部 31 条规则补全映射（构建脚本内 dict，运行时只读 YAML）
}


def extract_contacts(docx_path: Path) -> list[dict]:
    doc = Document(str(docx_path))
    table = doc.tables[0]
    contacts = []
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 2 or not cells[0]:
            continue
        contacts.append({
            "keyword": cells[0],
            "contact": cells[1],
            "notes": cells[2] if len(cells) > 2 else "",
        })
    return contacts


def extract_scripts(docx_path: Path) -> dict[str, dict]:
    doc = Document(str(docx_path))
    table = doc.tables[1]
    scripts: dict[str, dict] = {}
    for row in table.rows[1:]:
        scene, text = [c.text.strip() for c in row.cells[:2]]
        if not scene:
            continue
        key = SCRIPT_KEY_MAP.get(scene, re.sub(r"\W+", "_", scene))
        scripts[key] = {"scene": scene, "text": text}
    return scripts


def merge_remediation_into_rules(rules_path: Path) -> None:
    rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    for rule in rules:
        rid = rule["id"]
        if rid in RULE_REMEDIATION_MAP:
            rule["remediation"] = RULE_REMEDIATION_MAP[rid]
        else:
            rule["remediation"] = {
                "responsible": "销售同事",
                "escalate_to": None,
                "action": rule.get("output_fail", "请按法务审核规则处理"),
                "script_ref": None,
                "script": rule.get("output_fail"),
            }
    rules_path.write_text(
        yaml.dump(rules, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="【标书、销售相关】法务审核指南.docx")
    parser.add_argument("--contacts-out", default="config/escalation-contacts.yaml")
    parser.add_argument("--scripts-out", default="config/standard-scripts.yaml")
    parser.add_argument("--rules", default="config/audit_rules.yaml")
    args = parser.parse_args()

    src = Path(args.input)
    contacts = extract_contacts(src)
    scripts = extract_scripts(src)

    Path(args.contacts_out).write_text(
        yaml.dump({"contacts": contacts}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    Path(args.scripts_out).write_text(
        yaml.dump({"scripts": scripts}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    merge_remediation_into_rules(Path(args.rules))
    print(f"Wrote {len(contacts)} contacts, {len(scripts)} scripts, updated rules")


if __name__ == "__main__":
    main()
```

实现时**必须**在 `RULE_REMEDIATION_MAP` 中为 `config/audit_rules.yaml` 全部 31 条 `id` 提供显式映射（含 `escalate_to` 与 `script_ref` 的正确关联）。

- [ ] **Step 4: 运行提取脚本**

```bash
.venv/bin/python scripts/build/extract_legal_guide.py
.venv/bin/pytest tests/extract/test_extract_legal_guide.py -v
```

Expected: 生成两个 YAML；测试 PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/build/extract_legal_guide.py tests/extract/test_extract_legal_guide.py \
  config/escalation-contacts.yaml config/standard-scripts.yaml config/audit_rules.yaml
git commit -m "feat: extract legal guide contacts, scripts, and remediation rules"
```

---

### Task 3: remediation 解析辅助模块

**Files:**
- Create: `scripts/lib/remediation.py`
- Create: `tests/test_remediation.py`

- [ ] **Step 1: 写失败测试**

`tests/test_remediation.py`:

```python
from pathlib import Path

import yaml

from scripts.lib.remediation import format_responsible, resolve_script


def test_resolve_script_from_ref(tmp_path):
    scripts_file = tmp_path / "scripts.yaml"
    scripts_file.write_text(
        yaml.dump({"scripts": {"bid_deposit": {"text": "保证金话术"}}}, allow_unicode=True),
        encoding="utf-8",
    )
    rule = {"remediation": {"script_ref": "bid_deposit", "script": None}}
    assert resolve_script(rule, scripts_file) == "保证金话术"


def test_format_responsible_with_escalate():
    rem = {"responsible": "销售同事", "escalate_to": "韩之笑"}
    assert format_responsible(rem) == "销售同事 → 韩之笑"


def test_format_responsible_without_escalate():
    rem = {"responsible": "销售同事", "escalate_to": None}
    assert format_responsible(rem) == "销售同事"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
.venv/bin/pytest tests/test_remediation.py -v
```

- [ ] **Step 3: 实现 `scripts/lib/remediation.py`**

```python
"""Resolve remediation fields for audit report rows."""

from __future__ import annotations

from pathlib import Path

import yaml


def load_scripts(scripts_path: Path) -> dict:
    data = yaml.safe_load(scripts_path.read_text(encoding="utf-8"))
    return data.get("scripts", {})


def resolve_script(rule: dict, scripts_path: Path) -> str:
    rem = rule.get("remediation") or {}
    if rem.get("script_ref"):
        scripts = load_scripts(scripts_path)
        entry = scripts.get(rem["script_ref"], {})
        return entry.get("text", "")
    return rem.get("script") or rule.get("output_fail", "")


def format_responsible(remediation: dict) -> str:
    base = remediation.get("responsible", "")
    escalate = remediation.get("escalate_to")
    if escalate:
        return f"{base} → {escalate}"
    return base


def remediation_columns(rule: dict, verdict: str, scripts_path: Path) -> dict[str, str]:
    if verdict == "pass":
        return {"responsible": "—", "action": "—", "script": rule.get("output_pass", "—")}
    rem = rule.get("remediation") or {}
    return {
        "responsible": format_responsible(rem),
        "action": rem.get("action", ""),
        "script": resolve_script(rule, scripts_path),
    }
```

- [ ] **Step 4: 运行测试**

```bash
.venv/bin/pytest tests/test_remediation.py -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/lib/remediation.py tests/test_remediation.py
git commit -m "feat: add remediation field resolver for audit reports"
```

---

### Task 4: 扩展 `report_builder.py`

**Files:**
- Modify: `scripts/report_builder.py`
- Modify: `tests/test_report_builder.py`

- [ ] **Step 1: 写失败测试**

在 `tests/test_report_builder.py` 追加：

```python
from scripts.report_builder import build_report, load_checkpoints_from_dirs


def test_build_report_extended_columns():
    results = [{
        "risk_point": "有效期超过90天",
        "identification": "标书120天",
        "verdict": "fail",
        "suggestion": "请退回修改",
        "responsible": "销售同事 → VP",
        "action": "退回修改或提供VP审批",
        "script": "投标有效期超过90天",
        "pages": "标书p.12",
        "basis": "法务审核规则",
        "audit_mode": "对照",
    }]
    md = build_report(results, title="标书审核报告", extended=True)
    assert "责任方" in md
    assert "应对措施" in md
    assert "参考话术" in md
    assert "审核模式" in md
    assert "销售同事 → VP" in md


def test_load_checkpoints_from_dirs(tmp_path):
    cp1 = tmp_path / "standalone"
    cp2 = tmp_path / "cross"
    cp1.mkdir()
    cp2.mkdir()
    (cp1 / "一.json").write_text('[{"rule_id":"a","risk_point":"A"}]', encoding="utf-8")
    (cp2 / "二.json").write_text('[{"rule_id":"b","risk_point":"B"}]', encoding="utf-8")
    rows = load_checkpoints_from_dirs([cp1, cp2])
    assert len(rows) == 2
```

- [ ] **Step 2: 运行测试确认失败**

```bash
.venv/bin/pytest tests/test_report_builder.py::test_build_report_extended_columns -v
```

- [ ] **Step 3: 修改 `scripts/report_builder.py`**

关键变更：

```python
def build_report(results: list[dict], title: str, extended: bool = False) -> str:
    if extended:
        header = "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 页码 | 依据 | 审核模式 |"
        sep = "|--------|----------|----------|----------|--------|----------|----------|------|------|----------|"
    else:
        header = "| 风险点 | 识别特征 | 审核结论 | 建议输出 | 页码 | 依据 |"
        sep = "|--------|----------|----------|----------|------|------|"
    lines = [f"# {title}", "", header, sep]
    for item in results:
        if extended:
            lines.append(
                "| {risk_point} | {identification} | {verdict} | {suggestion} | "
                "{responsible} | {action} | {script} | {pages} | {basis} | {audit_mode} |".format(
                    risk_point=item.get("risk_point", ""),
                    identification=_esc(item.get("identification", "")),
                    verdict=verdict_label(item.get("verdict", "pending")),
                    suggestion=_esc(item.get("suggestion", "")),
                    responsible=_esc(item.get("responsible", "—")),
                    action=_esc(item.get("action", "—")),
                    script=_esc(item.get("script", "—")),
                    pages=item.get("pages", ""),
                    basis=item.get("basis", ""),
                    audit_mode=item.get("audit_mode", ""),
                )
            )
        else:
            # 保留原 6 列逻辑
            ...
    return "\n".join(lines) + "\n"


def _esc(text: str) -> str:
    return text.replace("|", "\\|")


def load_checkpoints_from_dirs(dirs: list[Path]) -> list[dict]:
    results: list[dict] = []
    for cp_dir in dirs:
        if cp_dir.exists():
            results.extend(load_all_checkpoints(cp_dir))
    return results
```

`main()` 新增参数：

```python
parser.add_argument("--checkpoint-dirs", nargs="+", help="多个 checkpoint 目录合并")
parser.add_argument("--extended", action="store_true")
parser.add_argument("--note", help="报告头部附注，如跳过对照审核说明")
```

当 `--checkpoint-dirs` 提供时，合并加载；`--extended` 启用 10 列格式。

- [ ] **Step 4: 运行全部 report 测试**

```bash
.venv/bin/pytest tests/test_report_builder.py -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/report_builder.py tests/test_report_builder.py
git commit -m "feat: extend audit report with remediation columns and multi-checkpoint merge"
```

---

### Task 5: 创建 `bid-audit` 技能，删除旧技能

**Files:**
- Create: `.cursor/skills/bid-audit/SKILL.md`
- Create: `.cursor/skills/bid-audit/examples.md`
- Delete: `.cursor/skills/bid-standalone-audit/`
- Delete: `.cursor/skills/bid-cross-audit/`
- Mirror to `.qoder/skills/`（同结构）

- [ ] **Step 1: 编写 `bid-audit/SKILL.md`**

核心工作流（替换所有 `/tmp/` 和根目录 checkpoint）：

```markdown
---
name: bid-audit
description: 审核标书 docx：独立审核 + 有 key-info.md 时自动对照审核。生成 bid-audit-report.md。
disable-model-invocation: true
---

# 标书审核

## 输入
- `{BID_DOCX}`：标书路径
- `{WORKSPACE_DIR}`：可选；未指定则 `workspace find --bid`
- `{KEY_INFO_MD}`：可选，默认 `{WORKSPACE}/outputs/key-info.md`

## 工作流

### 0. 定位工作区
\`\`\`bash
WS=$(.venv/bin/python scripts/workspace.py find --bid "{BID_DOCX}")
if [ -z "$WS" ]; then
  WS=$(.venv/bin/python scripts/workspace.py init --bid "{BID_DOCX}")
fi
PATHS=$(.venv/bin/python scripts/workspace.py resolve --workspace "$WS")
\`\`\`

### 1. OCR 检查 + 标书预处理（仅一次）
使用 `$PATHS` 中 `bid_parsed`、`bid_ocr`、`bid_index` 路径。

### 2. Phase 1 — 独立审核
- 规则：`skill: standalone`
- 断点：`checkpoint/bid-standalone/`
- 每条 fail 结果写入 `responsible`、`action`、`script`（读 `config/audit_rules.yaml` remediation + `config/standard-scripts.yaml`）
- `audit_mode`: `独立`

### 3. Phase 2 — 对照审核（条件）
- 若 `outputs/key-info.md` 存在 → `skill: cross`，断点 `checkpoint/bid-cross/`，`audit_mode`: `对照`
- 否则跳过，报告附注：「未执行对照审核：缺少 key-info.md」

### 4. 生成报告
\`\`\`bash
.venv/bin/python scripts/report_builder.py \
  --checkpoint-dirs "$WS/checkpoint/bid-standalone" "$WS/checkpoint/bid-cross" \
  --output "$WS/outputs/bid-audit-report.md" \
  --title "标书审核报告" \
  --extended \
  --note "（若无对照段则说明原因）"
\`\`\`

### 5. 记录技能执行
\`\`\`bash
.venv/bin/python -c "from pathlib import Path; from scripts.workspace import record_skill_run; record_skill_run(Path('$WS'), 'bid-audit')"
\`\`\`
```

- [ ] **Step 2: 从 `bid-standalone-audit/examples.md` 与 `bid-cross-audit/examples.md` 合并 examples**

保留两个典型调用示例，更新输出路径为 workspace。

- [ ] **Step 3: 删除旧技能目录**

```bash
rm -rf .cursor/skills/bid-standalone-audit .cursor/skills/bid-cross-audit
rm -rf .qoder/skills/bid-standalone-audit .qoder/skills/bid-cross-audit
cp -r .cursor/skills/bid-audit .qoder/skills/bid-audit
```

- [ ] **Step 4: Commit**

```bash
git add .cursor/skills/bid-audit .qoder/skills/bid-audit
git add -u .cursor/skills/bid-standalone-audit .cursor/skills/bid-cross-audit
git add -u .qoder/skills/bid-standalone-audit .qoder/skills/bid-cross-audit
git commit -m "feat: merge bid audit skills into bid-audit with workspace workflow"
```

---

### Task 6: 更新招标侧两个技能

**Files:**
- Modify: `.cursor/skills/tender-doc-audit/SKILL.md`
- Modify: `.cursor/skills/tender-key-info-extract/SKILL.md`
- Sync: `.qoder/skills/` 对应文件

- [ ] **Step 1: 更新 `tender-doc-audit/SKILL.md`**

变更要点：
- 步骤 0：`workspace init --tender` 或 `find --tender`
- 预处理输出到 `tender/parsed.json` 等（通过 `resolve` 获取）
- checkpoint → `checkpoint/tender-doc/`
- 报告 → `outputs/tender-audit-report.md`
- 报告生成仍用 6 列（招标审核暂不扩展 remediation 列，或可选 `--extended`）

- [ ] **Step 2: 更新 `tender-key-info-extract/SKILL.md`**

变更要点：
- 引用 `bid-audit` 替代 `bid-cross-audit`
- 若 `tender/index.json` 已存在则**跳过**步骤 2 预处理
- 输出 `outputs/key-info.md`
- 临时 JSON 放 `{workspace}/tender/key-info-data.json`（非 `/tmp/`）

- [ ] **Step 3: 同步 `.qoder/skills/`**

```bash
cp .cursor/skills/tender-doc-audit/SKILL.md .qoder/skills/tender-doc-audit/SKILL.md
cp .cursor/skills/tender-key-info-extract/SKILL.md .qoder/skills/tender-key-info-extract/SKILL.md
```

- [ ] **Step 4: Commit**

```bash
git add .cursor/skills/tender-doc-audit .cursor/skills/tender-key-info-extract .qoder/skills/
git commit -m "refactor: migrate tender skills to shared workspace paths"
```

---

### Task 7: 更新 README 与设计文档状态

**Files:**
- Modify: `README.md`
- Modify: `docs/superpowers/specs/2026-06-23-bid-audit-merge-workspace-design.md`（状态改为「已实现」）

- [ ] **Step 1: 更新 README 技能表与典型流程**

```markdown
| `bid-audit` | 标书审核（独立 + 自动对照） | 标书 `.docx`；可选 `key-info.md` | `outputs/bid-audit-report.md` |

典型流程：
1. tender-doc-audit
2. tender-key-info-extract
3. bid-audit

工作区：`workspaces/tender-review/{hash}-{date}/`
```

- [ ] **Step 2: 更新 OCR 示例中的路径**（改为 workspace 变量示意）

- [ ] **Step 3: Commit**

```bash
git add README.md docs/superpowers/specs/2026-06-23-bid-audit-merge-workspace-design.md
git commit -m "docs: update README and spec status for bid-audit merge"
```

---

### Task 8: 集成测试

**Files:**
- Create: `tests/integration/test_workspace_pipeline.py`

- [ ] **Step 1: 写集成测试**

```python
from pathlib import Path

from scripts.checkpoint import save_checkpoint
from scripts.report_builder import build_report, load_checkpoints_from_dirs
from scripts.workspace import init_workspace, resolve_paths


def test_bid_audit_report_merge(tmp_path):
    ws = init_workspace(repo_root=tmp_path, bid_file=tmp_path / "标书.docx", date_str="20260623")
    (tmp_path / "标书.docx").write_text("x", encoding="utf-8")
    paths = resolve_paths(ws)

    save_checkpoint(paths["checkpoint_bid_standalone"], "一、程序与时效类风险", [{
        "rule_id": "format_errors",
        "risk_point": "格式检查",
        "identification": "无空白页",
        "verdict": "pass",
        "suggestion": "通过",
        "responsible": "—",
        "action": "—",
        "script": "—",
        "pages": "p.2",
        "basis": "法务审核规则",
        "audit_mode": "独立",
    }])
    save_checkpoint(paths["checkpoint_bid_cross"], "一、程序与时效类风险", [{
        "rule_id": "validity_consistency",
        "risk_point": "有效期一致性",
        "identification": "一致",
        "verdict": "pass",
        "suggestion": "通过",
        "responsible": "—",
        "action": "—",
        "script": "—",
        "pages": "p.5",
        "basis": "法务审核规则",
        "audit_mode": "对照",
    }])

    rows = load_checkpoints_from_dirs([
        paths["checkpoint_bid_standalone"],
        paths["checkpoint_bid_cross"],
    ])
    md = build_report(rows, title="标书审核报告", extended=True)
    assert "独立" in md
    assert "对照" in md
    paths["output_bid_report"].write_text(md, encoding="utf-8")
    assert paths["output_bid_report"].exists()
```

- [ ] **Step 2: 运行全量测试**

```bash
.venv/bin/pytest tests/ -v
```

Expected: 全部 PASS

- [ ] **Step 3: Commit**

```bash
git add tests/integration/test_workspace_pipeline.py
git commit -m "test: add workspace pipeline integration test"
```

---

## Spec 覆盖自检

| Spec 章节 | 对应 Task |
|-----------|-----------|
| §2 共享工作区 | Task 1 |
| §3 bid-audit 合并 | Task 5 |
| §4 招标技能适配 | Task 6 |
| §5 指南知识固化 | Task 2, 3 |
| §6 报告扩展 | Task 4 |
| §9 测试计划 | Task 1–4, 8 测试 |
| §10 迁移说明 | Task 5–7 SKILL/README |

## 执行顺序

Task 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8（严格顺序，后续任务依赖前置产物）
