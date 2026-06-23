---
name: tender-key-info-extract
description: 从招标文件提取结构化关键信息，生成供标书对照审核使用的 key-info.md。用户提供招标文件 docx 时使用。
disable-model-invocation: true
---

# 招标关键信息提取

从招标文件提取结构化关键信息，输出 `key-info.md`（YAML frontmatter + Markdown 摘要），供 `bid-audit` Phase 2 对照审核使用。

## 约束

- **不得**读取 `标书审核梳理.docx`
- 每次只检索与目标字段相关的片段
- 复用工作区 `tender/index.json`（若 `tender-doc-audit` 已预处理则跳过 OCR）
- 中间文件写入工作区，**禁止**使用 `/tmp/`

## 输入

- `{TENDER_DOCX}`：招标文件路径
- `{PROJECT_DIR}`：可选；与标书同目录时优先
- `{WORKSPACE_DIR}`：可选；未指定则按招标文件名或项目目录查找已有工作区
- `{WORKSPACE}/outputs/tender-audit-report.md`（可选，用于补充遗漏项）

## 输出

- `{WORKSPACE}/outputs/key-info.md`

## 工作流

### 0. 定位工作区

与 `tender-doc-audit` 相同：优先 `project_pipeline prepare --project-dir`，否则 `find` / `init`。

```bash
PATHS=$(.venv/bin/python scripts/workspace.py resolve --workspace "$WS")
```

若 `tender/index.json` **已存在**（prepare 已完成），跳过预处理。

```bash
.venv/bin/python scripts/image_ocr.py --check
```

若未就绪，运行 `bash scripts/setup_ocr.sh` 后重试。

### 2. 预处理（可跳过）

若 `tender/index.json` **已存在**，跳过本步，直接进入字段提取。

否则：

```bash
.venv/bin/python scripts/docx_parser.py --input "{TENDER_DOCX}" --output "$TENDER_PARSED" --image-dir "$TENDER_IMAGES"
.venv/bin/python scripts/image_ocr.py --parsed "$TENDER_PARSED" --output "$TENDER_OCR" --checkpoint-dir "$TENDER_OCR_CP" --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed "$TENDER_OCR" --output "$TENDER_INDEX"
```

### 3. 提取字段

| 字段 | 说明 |
|------|------|
| `opening_date` | 开标日期 |
| `bid_validity_days` | 投标有效期（天数） |
| `entity_requirement` | 主体资格要求 |
| `deposit_required` | 是否要求投标保证金 |
| `deposit_amount` | 保证金金额 |
| `after_sales_requirements` | 售后要求摘要 |
| `contract_template_present` | 是否含合同模板 |
| `tax_clauses` | 税务/开票条款（列表） |

```bash
.venv/bin/python scripts/chunk_indexer.py search --index "$TENDER_INDEX" --keywords 开标 投标有效期 保证金 售后 合同模板 税率 开票
```

摘录写入 `tender/key-info-excerpts.json` 时使用 `location`（目录位置），勿用 `page`。

### 4. 构建 key-info.md

临时 JSON 写入工作区 `tender/` 目录：

```bash
.venv/bin/python scripts/key_info_builder.py \
  --data "$WS/tender/key-info-data.json" \
  --excerpts "$WS/tender/key-info-excerpts.json" \
  --output "$OUTPUT_KEY_INFO"
```

### 5. 可选校验

若存在 `outputs/tender-audit-report.md`，对照检查遗漏项并补充到 `key-info.md`。

### 6. 记录技能执行并呈现结果

```bash
.venv/bin/python -c "from pathlib import Path; from scripts.workspace import record_skill_run; record_skill_run(Path('$WS'), 'tender-key-info-extract')"
```

将 `key-info.md` 展示给用户。
