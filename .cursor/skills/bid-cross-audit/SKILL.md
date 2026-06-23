---
name: bid-cross-audit
description: 对照招标文件要求审核标书，需同时使用标书 docx 和 key-info.md。生成招标-标书对照审核报告。
disable-model-invocation: true
---

# 招标-标书对照审核

对照招标文件要求审核标书响应，生成 `bid-cross-report.md`。

## 约束

- **必须**读取 `key-info.md`（技能 2 产出）
- **不得**读取原始规则 docx 或售后政策 docx
- 规则读 `config/audit_rules.yaml`（`skill: cross`）
- 售后比对读 `references/after-sales-policy.yaml`

## 输入

- `{BID_DOCX}`：标书路径
- `{KEY_INFO_MD}`：`key-info.md` 路径

## 输出

- `bid-cross-report.md`
- `checkpoint/bid-cross/{category}.json`

## 工作流

### 1. 确认 OCR 就绪

```bash
.venv/bin/python scripts/image_ocr.py --check
```

### 2. 解析 key-info.md

读取 `{KEY_INFO_MD}` 的 YAML frontmatter，获取招标侧要求：

- `bid_validity_days`
- `entity_requirement`
- `deposit_required` / `deposit_amount`
- `after_sales_requirements`
- `tax_clauses`
- `contract_template_present`

### 3. 预处理标书

```bash
.venv/bin/python scripts/docx_parser.py --input "{BID_DOCX}" --output /tmp/bid-parsed.json --image-dir /tmp/bid-images
.venv/bin/python scripts/image_ocr.py --parsed /tmp/bid-parsed.json --output /tmp/bid-ocr.json --checkpoint-dir /tmp/bid-ocr-checkpoint --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed /tmp/bid-ocr.json --output /tmp/bid.index.json
```

### 4. 加载规则

读取 `config/audit_rules.yaml`，筛选 `skill: cross`，按 `category` 分组。

### 5. 断点检查

检查 `checkpoint/bid-cross/{category}.json`。

### 6. 逐条对照审核

```bash
.venv/bin/python scripts/chunk_indexer.py search --index /tmp/bid.index.json --rule {rule_id} --rules config/audit_rules.yaml --doc-type bid
```

对照逻辑示例：

| 规则 | 对照方式 |
|------|----------|
| 有效期一致性 | `key-info.md` 的 `bid_validity_days` vs 标书填写的有效期 |
| 投标保证金承诺 | `deposit_required` vs 标书是否含保证金承诺 |
| 应标主体资格 | `entity_requirement` vs 标书落款/盖章主体 |
| 售后政策 | 招标售后要求 vs `references/after-sales-policy.yaml` |
| 合同模板 | `contract_template_present` vs 标书是否逐条响应 |

不符合时输出规则 `output_fail` 话术；一致时输出 `output_pass`。

### 7. 生成报告

```bash
.venv/bin/python scripts/report_builder.py --checkpoint-dir checkpoint/bid-cross --output bid-cross-report.md --title "招标-标书对照审核报告"
```

### 8. 呈现结果

展示报告给用户。
