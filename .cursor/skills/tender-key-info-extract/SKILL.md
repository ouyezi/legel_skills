---
name: tender-key-info-extract
description: 从招标文件提取结构化关键信息，生成供标书对照审核使用的 key-info.md。用户提供招标文件 docx 时使用。
disable-model-invocation: true
---

# 招标关键信息提取

从招标文件提取结构化关键信息，输出 `key-info.md`（YAML frontmatter + Markdown 摘要），供 `bid-cross-audit` 技能使用。

## 约束

- **不得**读取 `标书审核梳理.docx`
- 每次只检索与目标字段相关的片段

## 输入

- `{TENDER_DOCX}`：招标文件路径
- `tender-audit-report.md`（可选，用于补充遗漏项）

## 输出

- `key-info.md`

## 工作流

### 1. 确认 OCR 就绪

```bash
.venv/bin/python scripts/image_ocr.py --check
```

若未就绪，运行 `bash scripts/setup_ocr.sh` 后重试。

### 2. 预处理（同 tender-doc-audit）

```bash
.venv/bin/python scripts/docx_parser.py --input "{TENDER_DOCX}" --output /tmp/tender-parsed.json --image-dir /tmp/tender-images
.venv/bin/python scripts/image_ocr.py --parsed /tmp/tender-parsed.json --output /tmp/tender-ocr.json --checkpoint-dir /tmp/tender-ocr-checkpoint --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed /tmp/tender-ocr.json --output /tmp/tender.index.json
```

### 2. 提取字段

检索并提取以下字段，每个字段附原文摘录和页码：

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

使用关键词检索，例如：

```bash
.venv/bin/python scripts/chunk_indexer.py search --index /tmp/tender.index.json --keywords 开标 投标有效期 保证金 售后 合同模板 税率 开票
```

### 3. 构建 key-info.md

将 frontmatter 数据和摘录写入临时 JSON，再调用：

```bash
.venv/bin/python scripts/key_info_builder.py --data /tmp/key-info-data.json --excerpts /tmp/key-info-excerpts.json --output key-info.md
```

### 4. 可选校验

若存在 `tender-audit-report.md`，对照检查是否有遗漏的关键要求，补充到 `key-info.md` 正文摘要中。

### 5. 呈现结果

将 `key-info.md` 展示给用户。
