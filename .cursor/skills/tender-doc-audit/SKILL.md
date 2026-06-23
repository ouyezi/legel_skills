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

## 输入

- `{TENDER_DOCX}`：用户提供的招标文件路径

## 输出

- `tender-audit-report.md`
- `checkpoint/tender-doc/{category}.json`（断点文件）

## 工作流

### 1. 确认 OCR 就绪

```bash
.venv/bin/python scripts/image_ocr.py --check
```

若 `ready` 不为 `true`，先运行 `bash scripts/setup_ocr.sh`，再重试。

### 2. 预处理

```bash
.venv/bin/python scripts/docx_parser.py --input "{TENDER_DOCX}" --output /tmp/tender-parsed.json --image-dir /tmp/tender-images
.venv/bin/python scripts/image_ocr.py --parsed /tmp/tender-parsed.json --output /tmp/tender-ocr.json --checkpoint-dir /tmp/tender-ocr-checkpoint --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed /tmp/tender-ocr.json --output /tmp/tender.index.json
```

若 OCR 步骤失败，停止并提示用户运行 `bash scripts/setup_ocr.sh`。

### 2. 加载规则

读取 `config/audit_rules.yaml`，筛选满足以下任一条件的规则：

- `skill: tender`
- `skill: cross` 且 `retrieval.tender_keywords` 非空

按 `category` 分组。

### 3. 断点检查

对每个 `category`，检查 `checkpoint/tender-doc/{category}.json` 是否存在。存在则跳过该类别。

### 4. 逐条审核

对每条规则：

```bash
.venv/bin/python scripts/chunk_indexer.py search --index /tmp/tender.index.json --rule {rule_id} --rules config/audit_rules.yaml --doc-type tender
```

根据检索片段：

- 识别招标文件中的相关要求
- 填写 `identification`（识别到的要求摘要）
- 填写 `pages`（如 `招标p.5`）
- 设置 `verdict`：`pass`（已识别要求）/ `manual`（需人工确认）/ `pending`（信息不足）
- 填写 `suggestion`：使用规则的 `output_fail` 或说明性文字

将本类别所有规则结果写入 `checkpoint/tender-doc/{category}.json`。

### 5. 生成报告

```bash
.venv/bin/python scripts/report_builder.py --checkpoint-dir checkpoint/tender-doc --output tender-audit-report.md --title "招标文件审核报告"
```

### 6. 呈现结果

将 `tender-audit-report.md` 内容展示给用户，并说明未完成项（如有）。
