# 标书审核四技能 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 4 个标书审核 Cursor Agent Skills，含规则固化脚本、docx 解析/OCR/检索运行时脚本，以及从 docx 一次性提取的审核规则与售后政策配置。

**Architecture:** 构建时从 `标书审核梳理.docx` / `东方福利网售后政策.docx` 提取内容写入 `config/` 与 `references/`；运行时解析用户 docx 为 `index.json`，Agent 按 `audit_rules.yaml` 逐条检索片段审核，checkpoint 断点续跑，最终 `report_builder.py` 输出 Markdown 表格报告。

**Tech Stack:** Python 3.11+, python-docx, PyYAML, Pillow, pytesseract（OCR，可选）, pytest

---

## 文件结构总览


| 路径                                                | 职责                                                 |
| ------------------------------------------------- | -------------------------------------------------- |
| `pyproject.toml`                                  | 项目依赖与 pytest 配置                                    |
| `scripts/build/extract_audit_rules.py`            | 构建时：规则 docx → `config/audit_rules.yaml`            |
| `scripts/build/extract_after_sales_policy.py`     | 构建时：售后 docx → `references/after-sales-policy.yaml` |
| `scripts/docx_parser.py`                          | 运行时：用户 docx → 段落/表格/图片                             |
| `scripts/image_ocr.py`                            | 运行时：嵌入图片 OCR                                       |
| `scripts/chunk_indexer.py`                        | 运行时：构建/检索 `index.json`                             |
| `scripts/report_builder.py`                       | 运行时：checkpoint → Markdown 报告                       |
| `scripts/lib/models.py`                           | 共享数据类型（Chunk, Rule, AuditResult）                   |
| `config/audit_rules.yaml`                         | 固化审核规则（构建产物）                                       |
| `references/after-sales-policy.yaml`              | 固化售后政策（构建产物）                                       |
| `.cursor/skills/tender-doc-audit/SKILL.md`        | 技能 1                                               |
| `.cursor/skills/tender-key-info-extract/SKILL.md` | 技能 2                                               |
| `.cursor/skills/bid-standalone-audit/SKILL.md`    | 技能 3                                               |
| `.cursor/skills/bid-cross-audit/SKILL.md`         | 技能 4                                               |
| `tests/`                                          | 单元测试与 fixtures                                     |


---

### Task 1: 项目脚手架

**Files:**

- Create: `pyproject.toml`
- Create: `scripts/lib/__init__.py`
- Create: `scripts/lib/models.py`
- Create: `tests/conftest.py`
- Create: `.gitignore`

- [ ] **Step 1: 创建 pyproject.toml**

```toml
[project]
name = "legel-skills"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "python-docx>=1.1.0",
    "PyYAML>=6.0",
    "Pillow>=10.0.0",
]

[project.optional-dependencies]
ocr = ["pytesseract>=0.3.10"]
dev = ["pytest>=8.0"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 2: 创建共享数据模型**

`scripts/lib/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

SkillType = Literal["tender", "standalone", "cross"]
Verdict = Literal["pass", "fail", "manual", "pending"]


@dataclass
class Chunk:
    chunk_id: str
    text: str
    page: int
    source: Literal["paragraph", "table", "ocr"]
    section_hint: str = ""


@dataclass
class AuditRule:
    id: str
    category: str
    risk_point: str
    skill: SkillType
    identification_keywords: list[str]
    output_pass: str
    output_fail: str
    basis: str
    tender_keywords: list[str] = field(default_factory=list)
    bid_keywords: list[str] = field(default_factory=list)
    thresholds: dict = field(default_factory=dict)


@dataclass
class AuditResult:
    rule_id: str
    risk_point: str
    identification: str
    verdict: Verdict
    suggestion: str
    pages: str
    basis: str
```

- [ ] **Step 3: 创建 .gitignore**

```
.venv/
__pycache__/
*.pyc
.pytest_cache/
checkpoint/
*.index.json
/tmp/
```

- [ ] **Step 4: 安装依赖并验证**

Run:

```bash
cd /Users/tongqianni/xlab/legel_skills
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -c "from scripts.lib.models import Chunk; print(Chunk('1','t',1,'paragraph'))"
```

Expected: 打印 Chunk 对象，无 ImportError

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml scripts/lib/ tests/conftest.py .gitignore
git commit -m "chore: scaffold legel-skills project with shared models"
```

---

### Task 2: 审核规则固化脚本

**Files:**

- Create: `scripts/build/extract_audit_rules.py`
- Create: `config/audit_rules.yaml`（构建产物）
- Test: `tests/build/test_extract_audit_rules.py`

规则来源：`/Users/tongqianni/xlab/legel_skills/标书审核梳理.docx`（构建输入，不进入技能运行时）

- [ ] **Step 1: 写失败测试**

`tests/build/test_extract_audit_rules.py`:

```python
from pathlib import Path

import yaml

from scripts.build.extract_audit_rules import extract_audit_rules

RULES_DOCX = Path("/Users/tongqianni/xlab/legel_skills/标书审核梳理.docx")


def test_extract_audit_rules_count():
    rules = extract_audit_rules(RULES_DOCX)
    assert len(rules) >= 25


def test_extract_audit_rules_has_required_fields():
    rules = extract_audit_rules(RULES_DOCX)
    first = rules[0]
    assert {"id", "category", "risk_point", "skill", "output_fail", "basis"} <= set(first.keys())


def test_extract_audit_rules_skill_values():
    rules = extract_audit_rules(RULES_DOCX)
    skills = {r["skill"] for r in rules}
    assert skills <= {"tender", "standalone", "cross"}


def test_write_audit_rules_yaml(tmp_path):
    out = tmp_path / "audit_rules.yaml"
    rules = extract_audit_rules(RULES_DOCX)
    out.write_text(yaml.dump(rules, allow_unicode=True, sort_keys=False), encoding="utf-8")
    loaded = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert loaded[0]["id"]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `.venv/bin/pytest tests/build/test_extract_audit_rules.py -v`
Expected: FAIL — `ModuleNotFoundError: scripts.build.extract_audit_rules`

- [ ] **Step 3: 实现 extract_audit_rules.py**

`scripts/build/extract_audit_rules.py` 核心逻辑：

1. 用 `python-docx` 读取 docx 表格（文档为 4 列表格：风险点 / 标书识别特征 / 法务输出 / 依据）
2. 按「一、二、三…」标题行识别 `category`
3. 为每行生成 `id`（拼音 slug 或英文 snake_case，如 `validity_consistency`）
4. 根据设计文档第 2 节映射表分配 `skill` 字段：

```python
CROSS_RULES = {
    "有效期一致性", "有效期超过90天", "有效期缺失",
    "投标保证金承诺", "招标代理服务费承诺", "应标主体资格不符合",
    "售后政策不符合公司政策", "剩余保质期要求过高",
    "账期超常规", "税务条款", "招标文件中有合同模板",
}
TENDER_RULES = {
    "投标保证金承诺", "招标代理服务费承诺", "应标主体资格不符合",
    "售后政策不符合公司政策", "剩余保质期要求过高",
    "账期超常规", "税务条款", "招标文件中有合同模板",
}
# 其余默认 standalone；同时在 TENDER_RULES 中的规则 skill=tender
# 在 CROSS_RULES 中的规则 skill=cross
# 其余 skill=standalone
```

1. 从「标书识别特征」列提取 `identification.keywords`（按标点拆分关键词）
2. 填充 `retrieval.tender_keywords` / `retrieval.bid_keywords`
3. 内嵌阈值（卡券 36 月、有效期 90 天等）写入 `thresholds`

CLI 入口：

```python
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="标书审核梳理.docx")
    parser.add_argument("--output", default="config/audit_rules.yaml")
    args = parser.parse_args()
    rules = extract_audit_rules(Path(args.input))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(yaml.dump(rules, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"Wrote {len(rules)} rules to {args.output}")
```

- [ ] **Step 4: 运行测试**

Run: `.venv/bin/pytest tests/build/test_extract_audit_rules.py -v`
Expected: PASS

- [ ] **Step 5: 生成 config/audit_rules.yaml**

Run:

```bash
.venv/bin/python scripts/build/extract_audit_rules.py \
  --input 标书审核梳理.docx \
  --output config/audit_rules.yaml
```

Expected: `Wrote N rules to config/audit_rules.yaml`，N >= 25

- [ ] **Step 6: Commit**

```bash
git add scripts/build/extract_audit_rules.py config/audit_rules.yaml tests/build/
git commit -m "feat: extract audit rules from docx into config/audit_rules.yaml"
```

---

### Task 3: 售后政策固化脚本

**Files:**

- Create: `scripts/build/extract_after_sales_policy.py`
- Create: `references/after-sales-policy.yaml`（构建产物）
- Test: `tests/build/test_extract_after_sales_policy.py`

- [ ] **Step 1: 写失败测试**

```python
from pathlib import Path
import yaml
from scripts.build.extract_after_sales_policy import extract_after_sales_policy

POLICY_DOCX = Path("/Users/tongqianni/xlab/legel_skills/东方福利网售后政策.docx")


def test_extract_after_sales_policy_categories():
    data = extract_after_sales_policy(POLICY_DOCX)
    names = {c["name"] for c in data["categories"]}
    assert "家电百货" in names
    assert "食品生鲜水果" in names
    assert "蛋糕类商品" in names
    assert "年节礼包" in names


def test_extract_after_sales_policy_has_scenarios():
    data = extract_after_sales_policy(POLICY_DOCX)
    appliance = next(c for c in data["categories"] if c["name"] == "家电百货")
    assert len(appliance["scenarios"]) >= 3
    assert "windows" in appliance["scenarios"][0]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `.venv/bin/pytest tests/build/test_extract_after_sales_policy.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 extract_after_sales_policy.py**

解析逻辑：

1. 读取 docx 段落列表
2. 识别品类标题（`家电百货`、`食品生鲜水果`、`蛋糕类商品`、`东方福利网年节礼包售后政策` → 规范为 `年节礼包`）
3. 识别问题类型行（如 `性能问题：`、`破损：`）作为 `issue`
4. 后续段落直到下一个 issue/品类标题，解析为 `windows` 列表，每条含 `period` 和 `remedy`
5. 输出结构见设计文档 4.2 节

- [ ] **Step 4: 运行测试**

Run: `.venv/bin/pytest tests/build/test_extract_after_sales_policy.py -v`
Expected: PASS

- [ ] **Step 5: 生成 references/after-sales-policy.yaml**

Run:

```bash
.venv/bin/python scripts/build/extract_after_sales_policy.py \
  --input 东方福利网售后政策.docx \
  --output references/after-sales-policy.yaml
```

- [ ] **Step 6: Commit**

```bash
git add scripts/build/extract_after_sales_policy.py references/ tests/build/test_extract_after_sales_policy.py
git commit -m "feat: extract after-sales policy into references/after-sales-policy.yaml"
```

---

### Task 4: docx 解析器

**Files:**

- Create: `scripts/docx_parser.py`
- Create: `tests/fixtures/sample_tender.docx`（测试用小 docx，可用脚本生成）
- Test: `tests/test_docx_parser.py`

- [ ] **Step 1: 写失败测试**

```python
from pathlib import Path
from scripts.docx_parser import parse_docx

FIXTURE = Path("tests/fixtures/sample_tender.docx")


def test_parse_docx_returns_chunks():
    result = parse_docx(FIXTURE)
    assert "chunks" in result
    assert len(result["chunks"]) >= 1


def test_parse_docx_chunks_have_page():
    result = parse_docx(FIXTURE)
    for chunk in result["chunks"]:
        assert chunk["page"] >= 1
        assert chunk["text"].strip()


def test_parse_docx_extracts_images(tmp_path):
    result = parse_docx(FIXTURE, image_dir=tmp_path)
    assert "images" in result
```

- [ ] **Step 2: 创建测试 fixture 生成脚本**

`tests/fixtures/create_sample_docx.py` — 用 python-docx 创建含 3 段文字 + 1 嵌入图片的 sample_tender.docx：

```python
from docx import Document
from docx.shared import Inches
from PIL import Image
from pathlib import Path

out = Path(__file__).parent / "sample_tender.docx"
img = Path(__file__).parent / "sample.png"
Image.new("RGB", (100, 50), color="white").save(img)

doc = Document()
doc.add_paragraph("投标有效期：90天")
doc.add_paragraph("投标保证金：50000元")
doc.add_paragraph("售后服务：签收后7天内可申请退换货")
doc.add_picture(str(img), width=Inches(1.5))
doc.save(out)
```

Run: `.venv/bin/python tests/fixtures/create_sample_docx.py`

- [ ] **Step 3: 运行测试确认失败**

Run: `.venv/bin/pytest tests/test_docx_parser.py -v`
Expected: FAIL

- [ ] **Step 4: 实现 docx_parser.py**

```python
def parse_docx(path: Path, image_dir: Path | None = None) -> dict:
    """返回 {"chunks": [...], "images": [...], "source_file": str}"""
```

实现要点：

- 遍历 `document.paragraphs`，每段生成一个 chunk，`page` 用累计字符数 / 估算每页 1800 字符（docx 无原生页码）
- 遍历 `document.tables`，每行拼接为 chunk，`source: "table"`
- 遍历内联图片 shape，保存到 `image_dir`，记录 `image_id`、`page`、文件路径
- chunk 格式：`{"chunk_id": "p-001", "text": "...", "page": 1, "source": "paragraph"}`

- [ ] **Step 5: 运行测试**

Run: `.venv/bin/pytest tests/test_docx_parser.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add scripts/docx_parser.py tests/test_docx_parser.py tests/fixtures/
git commit -m "feat: add docx parser with paragraph, table, and image extraction"
```

---

### Task 5: 图片 OCR

**Files:**

- Create: `scripts/image_ocr.py`
- Test: `tests/test_image_ocr.py`

- [ ] **Step 1: 写失败测试**

```python
from scripts.image_ocr import ocr_image, ocr_available

def test_ocr_available_is_bool():
    assert isinstance(ocr_available(), bool)

def test_ocr_image_returns_string(tmp_path):
    from PIL import Image
    img = tmp_path / "test.png"
    Image.new("RGB", (200, 80), "white").save(img)
    text = ocr_image(img)
    assert isinstance(text, str)
```

- [ ] **Step 2: 实现 image_ocr.py**

```python
def ocr_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False

def ocr_image(path: Path, lang: str = "chi_sim") -> str:
    if not ocr_available():
        return ""
    from PIL import Image
    import pytesseract
    return pytesseract.image_to_string(Image.open(path), lang=lang).strip()
```

未安装 tesseract 时返回空字符串，不阻断流程；SKILL.md 中提示 OCR 不可用则标记 `⏳ 待人工复核`。

- [ ] **Step 3: 运行测试**

Run: `.venv/bin/pytest tests/test_image_ocr.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add scripts/image_ocr.py tests/test_image_ocr.py
git commit -m "feat: add optional image OCR with graceful fallback"
```

---

### Task 6: 索引构建与检索

**Files:**

- Create: `scripts/chunk_indexer.py`
- Test: `tests/test_chunk_indexer.py`

- [ ] **Step 1: 写失败测试**

```python
from pathlib import Path
from scripts.chunk_indexer import build_index, search_index
from scripts.docx_parser import parse_docx

FIXTURE = Path("tests/fixtures/sample_tender.docx")


def test_build_index_writes_json(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)
    assert index_path.exists()


def test_search_index_by_keywords(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)
    hits = search_index(index_path, keywords=["投标有效期"])
    assert len(hits) >= 1
    assert "90" in hits[0]["text"]


def test_search_index_respects_max_results(tmp_path):
    parsed = parse_docx(FIXTURE)
    index_path = tmp_path / "index.json"
    build_index(parsed, index_path)
    hits = search_index(index_path, keywords=["投标"], max_results=2)
    assert len(hits) <= 2
```

- [ ] **Step 2: 实现 chunk_indexer.py**

```python
def build_index(parsed: dict, output: Path) -> None:
    """将 parsed chunks + OCR 结果写入 index.json"""

def search_index(index_path: Path, keywords: list[str], max_results: int = 5) -> list[dict]:
    """关键词命中计分：命中数越多排名越高，返回 top N chunks"""

def search_for_rule(index_path: Path, rule: dict, doc_type: str = "bid") -> list[dict]:
    """从 audit_rules.yaml 条目的 retrieval 字段取关键词检索"""
    key = "tender_keywords" if doc_type == "tender" else "bid_keywords"
    keywords = rule.get("retrieval", {}).get(key, rule.get("identification", {}).get("keywords", []))
    return search_index(index_path, keywords)
```

CLI：

```bash
python scripts/chunk_indexer.py build --input tender.docx --output tender.index.json
python scripts/chunk_indexer.py search --index tender.index.json --rule validity_consistency --rules config/audit_rules.yaml
```

- [ ] **Step 3: 运行测试**

Run: `.venv/bin/pytest tests/test_chunk_indexer.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add scripts/chunk_indexer.py tests/test_chunk_indexer.py
git commit -m "feat: add chunk index builder and keyword search"
```

---

### Task 7: 报告生成器与 checkpoint

**Files:**

- Create: `scripts/report_builder.py`
- Create: `scripts/checkpoint.py`
- Test: `tests/test_report_builder.py`
- Test: `tests/test_checkpoint.py`

- [ ] **Step 1: 写 checkpoint 失败测试**

```python
from pathlib import Path
from scripts.checkpoint import load_checkpoint, save_checkpoint, is_category_done

def test_checkpoint_roundtrip(tmp_path):
    cp_dir = tmp_path / "checkpoint" / "bid-standalone"
    results = [{"rule_id": "format_check", "verdict": "pass"}]
    save_checkpoint(cp_dir, "文件格式风险", results)
    loaded = load_checkpoint(cp_dir, "文件格式风险")
    assert loaded[0]["rule_id"] == "format_check"
    assert is_category_done(cp_dir, "文件格式风险")
    assert not is_category_done(cp_dir, "程序与时效类风险")
```

- [ ] **Step 2: 实现 checkpoint.py**

```python
def checkpoint_path(cp_dir: Path, category: str) -> Path:
    return cp_dir / f"{category}.json"

def save_checkpoint(cp_dir: Path, category: str, results: list[dict]) -> None: ...
def load_checkpoint(cp_dir: Path, category: str) -> list[dict]: ...
def is_category_done(cp_dir: Path, category: str) -> bool: ...
def list_done_categories(cp_dir: Path) -> list[str]: ...
```

- [ ] **Step 3: 写 report_builder 失败测试**

```python
from scripts.report_builder import build_report, verdict_label

def test_verdict_label():
    assert "✅" in verdict_label("pass")
    assert "❌" in verdict_label("fail")

def test_build_report_markdown_table():
    results = [{
        "rule_id": "validity_consistency",
        "risk_point": "有效期一致性",
        "identification": "招标90天，标书120天",
        "verdict": "fail",
        "suggestion": "请退回销售同事修改",
        "pages": "招标p.5 / 标书p.12",
        "basis": "法务审核规则",
    }]
    md = build_report(results, title="对照审核报告")
    assert "| 风险点 |" in md
    assert "有效期一致性" in md
    assert "❌" in md
```

- [ ] **Step 4: 实现 report_builder.py**

```python
VERDICT_MAP = {
    "pass": "✅ 通过",
    "fail": "❌ 不符合",
    "manual": "⚠️ 需人工确认",
    "pending": "⏳ 待人工复核",
}

def verdict_label(v: str) -> str: ...

def build_report(results: list[dict], title: str) -> str:
    """输出设计文档第 6 节定义的 Markdown 表格"""
```

CLI：

```bash
python scripts/report_builder.py --checkpoint-dir checkpoint/bid-cross --output bid-cross-report.md --title "招标-标书对照审核报告"
```

- [ ] **Step 5: 运行测试**

Run: `.venv/bin/pytest tests/test_checkpoint.py tests/test_report_builder.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add scripts/checkpoint.py scripts/report_builder.py tests/
git commit -m "feat: add checkpoint persistence and markdown report builder"
```

---

### Task 8: 技能 1 — tender-doc-audit

**Files:**

- Create: `.cursor/skills/tender-doc-audit/SKILL.md`
- Create: `.cursor/skills/tender-doc-audit/examples.md`

- [ ] **Step 1: 编写 SKILL.md**

Frontmatter:

```yaml
---
name: tender-doc-audit
description: 审核招标文件，识别需关注的审核要点并生成招标文件审核报告。用户提供招标文件 docx 时使用。
disable-model-invocation: true
---
```

工作流（写入 SKILL.md 正文）：

1. 确认用户提供的招标文件路径 `{TENDER_DOCX}`
2. 运行预处理：
  ```bash
   .venv/bin/python scripts/docx_parser.py --input "{TENDER_DOCX}" --output /tmp/tender-parsed.json --image-dir /tmp/tender-images
   .venv/bin/python scripts/image_ocr.py --parsed /tmp/tender-parsed.json --output /tmp/tender-ocr.json
   .venv/bin/python scripts/chunk_indexer.py build --parsed /tmp/tender-ocr.json --output /tmp/tender.index.json
  ```
3. 读取 `config/audit_rules.yaml`，筛选 `skill: tender` 的规则
4. 按 `category` 分批；每批开始前检查 `checkpoint/tender-doc/{category}.json`
5. 对每条规则：运行 `chunk_indexer search --index /tmp/tender.index.json --rule {id}`
6. 根据检索片段判定：识别招标要求 → 写入 checkpoint 条目（`verdict`, `identification`, `pages`）
7. 全部完成后：
  ```bash
   .venv/bin/python scripts/report_builder.py --checkpoint-dir checkpoint/tender-doc --output tender-audit-report.md --title "招标文件审核报告"
  ```
8. 将报告呈现给用户

**约束写入 SKILL.md：** 不得读取 `标书审核梳理.docx`；规则只读 `config/audit_rules.yaml`

- [ ] **Step 2: 编写 examples.md** — 含一个简短调用示例与预期报告片段

- [ ] **Step 3: Commit**

```bash
git add .cursor/skills/tender-doc-audit/
git commit -m "feat: add tender-doc-audit skill"
```

---

### Task 9: 技能 2 — tender-key-info-extract

**Files:**

- Create: `.cursor/skills/tender-key-info-extract/SKILL.md`
- Create: `.cursor/skills/tender-key-info-extract/examples.md`
- Create: `scripts/key_info_builder.py`
- Test: `tests/test_key_info_builder.py`

- [ ] **Step 1: 写 key_info_builder 失败测试**

```python
from scripts.key_info_builder import build_key_info_md

def test_build_key_info_md_frontmatter():
    data = {
        "tender_file": "test.docx",
        "opening_date": "2026-07-15",
        "bid_validity_days": 90,
        "deposit_required": True,
    }
    excerpts = [{"field": "bid_validity_days", "text": "投标有效期90天", "page": 5}]
    md = build_key_info_md(data, excerpts)
    assert md.startswith("---\n")
    assert "bid_validity_days: 90" in md
    assert "## 招标关键要求摘要" in md
```

- [ ] **Step 2: 实现 key_info_builder.py**

```python
def build_key_info_md(data: dict, excerpts: list[dict]) -> str:
    """生成设计文档第 7 节 key-info.md 格式"""
```

- [ ] **Step 3: 编写 SKILL.md**

工作流：

1. 预处理招标文件（同技能 1）
2. Agent 检索并提取关键字段：`opening_date`, `bid_validity_days`, `entity_requirement`, `deposit_required`, `deposit_amount`, `after_sales_requirements`, `contract_template_present`, `tax_clauses`
3. 每个字段附原文摘录 + 页码
4. 调用 `key_info_builder.py` 输出 `key-info.md`
5. 可选：参考 `tender-audit-report.md` 补充遗漏项

- [ ] **Step 4: 运行测试并 Commit**

Run: `.venv/bin/pytest tests/test_key_info_builder.py -v`

```bash
git add .cursor/skills/tender-key-info-extract/ scripts/key_info_builder.py tests/test_key_info_builder.py
git commit -m "feat: add tender-key-info-extract skill and key-info builder"
```

---

### Task 10: 技能 3 — bid-standalone-audit

**Files:**

- Create: `.cursor/skills/bid-standalone-audit/SKILL.md`
- Create: `.cursor/skills/bid-standalone-audit/examples.md`

- [ ] **Step 1: 编写 SKILL.md**

工作流：

1. 确认标书路径 `{BID_DOCX}`
2. 预处理标书 → `/tmp/bid.index.json`（含 OCR）
3. 读取 `config/audit_rules.yaml`，筛选 `skill: standalone`
4. checkpoint 目录：`checkpoint/bid-standalone/`
5. 逐条规则检索 + 判定：
  - 售后相关规则：加载 `references/after-sales-policy.yaml` 对应品类比对
  - 阈值规则：读取规则 `thresholds` 字段（90天、36月、微信/支付宝等）
  - 钉盘类规则：直接输出 `output_fail` 话术，不做外部比对
6. 生成 `bid-standalone-report.md`

**约束：** 不得读取招标文件或 `key-info.md`

- [ ] **Step 2: 编写 examples.md**

- [ ] **Step 3: Commit**

```bash
git add .cursor/skills/bid-standalone-audit/
git commit -m "feat: add bid-standalone-audit skill"
```

---

### Task 11: 技能 4 — bid-cross-audit

**Files:**

- Create: `.cursor/skills/bid-cross-audit/SKILL.md`
- Create: `.cursor/skills/bid-cross-audit/examples.md`

- [ ] **Step 1: 编写 SKILL.md**

工作流：

1. 确认输入：`{BID_DOCX}` + `{KEY_INFO_MD}`（技能 2 产出）
2. 预处理标书 → `/tmp/bid.index.json`
3. 解析 `key-info.md` frontmatter 获取招标要求
4. 读取 `config/audit_rules.yaml`，筛选 `skill: cross`
5. checkpoint 目录：`checkpoint/bid-cross/`
6. 逐条规则：
  - 从 `key-info.md` 取招标侧要求
  - 从 `bid.index.json` 检索标书侧内容
  - 售后/保质期规则比对 `references/after-sales-policy.yaml`
  - 有效期一致性：比较 `bid_validity_days` vs 标书填写值
7. 生成 `bid-cross-report.md`

- [ ] **Step 2: 编写 examples.md** — 含完整三文件输入示例

- [ ] **Step 3: Commit**

```bash
git add .cursor/skills/bid-cross-audit/
git commit -m "feat: add bid-cross-audit skill"
```

---

### Task 12: CLI 统一入口与集成测试

**Files:**

- Modify: `scripts/docx_parser.py`（添加 CLI）
- Modify: `scripts/image_ocr.py`（添加 CLI）
- Create: `tests/integration/test_full_pipeline.py`

- [ ] **Step 1: 为各脚本添加 argparse CLI 入口**

确保 SKILL.md 中引用的命令均可执行。

- [ ] **Step 2: 写集成测试**

```python
def test_full_standalone_pipeline(tmp_path):
    """sample_tender.docx → index → search → checkpoint → report"""
    # 用 fixtures/sample_tender.docx 跑通技能 3 核心脚本链
    assert (tmp_path / "report.md").exists()
```

- [ ] **Step 3: 运行全部测试**

Run: `.venv/bin/pytest tests/ -v`
Expected: 全部 PASS

- [ ] **Step 4: 更新设计文档状态**

Modify: `docs/superpowers/specs/2026-06-23-tender-bid-audit-skills-design.md`
将 `状态: 待审阅` 改为 `状态: 已批准`

- [ ] **Step 5: Commit**

```bash
git add scripts/ tests/integration/ docs/superpowers/specs/
git commit -m "feat: add CLI entrypoints and integration tests for audit pipeline"
```

---

### Task 13: README

**Files:**

- Create: `README.md`

- [ ] **Step 1: 编写 README**

内容包括：

- 项目用途与 4 技能说明
- 安装：`.venv/bin/pip install -e ".[dev,ocr]"`
- 规则更新流程：修改源 docx → 重跑 build 脚本 → 提交 config/references
- 典型审核流程：技能 1 → 技能 2 → 技能 3 + 技能 4
- 明确：**运行时不需要** `标书审核梳理.docx` 和 `东方福利网售后政策.docx`

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with usage and rule update workflow"
```

---

## Spec 覆盖自检


| Spec 要求          | 对应 Task                 |
| ---------------- | ----------------------- |
| 4 个技能职责          | Task 8–11               |
| docx 内容固化，不运行时引用 | Task 2–3, 各 SKILL.md 约束 |
| docx 解析 + 索引检索   | Task 4, 6               |
| 图片 OCR           | Task 5                  |
| checkpoint 断点续跑  | Task 7                  |
| Markdown 表格报告    | Task 7                  |
| key-info.md 格式   | Task 9                  |
| 售后政策比对           | Task 3, 10, 11          |
| 公司政策阈值硬编码        | Task 2                  |
| 钉盘类仅话术           | Task 2, 10              |
| 测试计划             | Task 2–7, 12            |


## 执行顺序依赖

```
Task 1 → Task 2 → Task 3 → Task 4 → Task 5 → Task 6 → Task 7
                                                      ↓
                              Task 8, 9, 10, 11（可并行）
                                                      ↓
                                            Task 12 → Task 13
```

