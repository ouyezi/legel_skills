---
name: tender-doc-audit
description: 审核招标文件，识别需关注的审核要点并生成招标文件审核报告。用户提供招标文件 docx 时使用。
disable-model-invocation: true
---

# 招标文件审核

从用户提交的招标文件中识别本次招标需关注的审核要点，并生成 Markdown 表格审核报告。

## 约束

- **不得**读取 `标书审核梳理.docx` 或任何原始规则 docx
- 审核规则只读 `config/audit_rules.yaml`
- 每次只处理一条规则及其检索片段，不要整篇读入招标文件
- 中间文件写入工作区，**禁止**使用 `/tmp/` 或项目根目录 `checkpoint/`

## 输入

- `{TENDER_DOCX}`：用户提供的招标文件路径
- `{PROJECT_DIR}`：可选；与招标/标书同目录时优先，自动发现文档并准备工作区
- `{WORKSPACE_DIR}`：可选；未指定则按招标文件名或项目目录查找已有工作区

## 输出

- `{WORKSPACE}/outputs/tender-audit-report.md`
- `{WORKSPACE}/checkpoint/tender-doc/{category}.json`

## 工作流

### 0. 准备工作区（三选一，按优先级）

**A. 项目目录（推荐）** — 招标与标书在同一文件夹：

```bash
RESULT=$(.venv/bin/python scripts/project_pipeline.py prepare --project-dir "{PROJECT_DIR}")
WS=$(echo "$RESULT" | .venv/bin/python -c "import sys,json; print(json.load(sys.stdin)['workspace'])")
```

**B. 已有工作区：**

```bash
WS=$(.venv/bin/python scripts/workspace.py find --workspace "{WORKSPACE_DIR}")
```

**C. 单文件：**

```bash
WS=$(.venv/bin/python scripts/workspace.py find --tender "{TENDER_DOCX}")
if [ -z "$WS" ]; then
  WS=$(.venv/bin/python scripts/workspace.py init --tender "{TENDER_DOCX}")
fi
```

```bash
PATHS=$(.venv/bin/python scripts/workspace.py resolve --workspace "$WS")
```

使用 `resolve` 输出的路径：`tender_parsed`、`tender_ocr`、`tender_index`、`tender_images`、`tender_ocr_checkpoint`、`checkpoint_tender_doc`、`output_tender_report`。

若 `project_pipeline prepare` 已执行且 `tender/index.json` 存在，**跳过第 2 步预处理**。

### 1. 确认 OCR 就绪

```bash
.venv/bin/python scripts/image_ocr.py --check
```

若 `ready` 不为 `true`，先运行 `bash scripts/setup_ocr.sh`，再重试。

### 2. 预处理

若 `tender/index.json` 已存在可跳过本步。

```bash
.venv/bin/python scripts/docx_parser.py --input "{TENDER_DOCX}" --output "$TENDER_PARSED" --image-dir "$TENDER_IMAGES"
.venv/bin/python scripts/image_ocr.py --parsed "$TENDER_PARSED" --output "$TENDER_OCR" --checkpoint-dir "$TENDER_OCR_CP" --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed "$TENDER_OCR" --output "$TENDER_INDEX"
```

若 OCR 步骤失败，停止并提示用户运行 `bash scripts/setup_ocr.sh`。

### 3. 加载规则

读取 `config/audit_rules.yaml`，筛选满足以下任一条件的规则：

- `skill: tender`
- `skill: cross` 且 `retrieval.tender_keywords` 非空

按 `category` 分组。

### 4. 断点检查

对每个 `category`，检查 `checkpoint/tender-doc/{category}.json` 是否存在。存在则跳过该类别。

### 5. 逐条审核

```bash
.venv/bin/python scripts/chunk_indexer.py search --index "$TENDER_INDEX" --rule {rule_id} --rules config/audit_rules.yaml --doc-type tender
```

根据检索片段填写 checkpoint 条目，**必填字段**：

- `identification`、`verdict`、`suggestion`
- `location`：chunk 的 `location`（目录位置，禁止写 p.N）
- `source_excerpt`：命中片段原文 20–40 字（可用 `scripts/audit_helpers.make_excerpt` 逻辑）

勿写 `pages`、`basis`。

### 6. 生成报告

```bash
.venv/bin/python scripts/report_builder.py \
  --checkpoint-dir "$CHECKPOINT_TENDER_DOC" \
  --output "$OUTPUT_TENDER_REPORT" \
  --title "招标文件审核报告"
```

### 7. 记录技能执行并呈现结果

```bash
.venv/bin/python -c "from pathlib import Path; from scripts.workspace import record_skill_run; record_skill_run(Path('$WS'), 'tender-doc-audit')"
```

将 `tender-audit-report.md` 展示给用户。
