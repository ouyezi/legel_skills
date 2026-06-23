---
name: bid-standalone-audit
description: 独立审核标书内容（不依赖招标文件对照），生成标书独立审核报告。用户提供标书 docx 时使用。
disable-model-invocation: true
---

# 标书独立审核

审核标书中不依赖招标文件对照即可判定的事项，生成 `bid-standalone-report.md`。

## 约束

- **不得**读取招标文件或 `key-info.md`
- **不得**读取 `标书审核梳理.docx` 或 `东方福利网售后政策.docx`
- 规则读 `config/audit_rules.yaml`（`skill: standalone`）
- 售后比对读 `references/after-sales-policy.yaml`

## 输入

- `{BID_DOCX}`：标书路径

## 输出

- `bid-standalone-report.md`
- `checkpoint/bid-standalone/{category}.json`

## 工作流

### 1. 确认 OCR 就绪

```bash
.venv/bin/python scripts/image_ocr.py --check
```

若未就绪，运行 `bash scripts/setup_ocr.sh` 后重试。

### 2. 预处理

```bash
.venv/bin/python scripts/docx_parser.py --input "{BID_DOCX}" --output /tmp/bid-parsed.json --image-dir /tmp/bid-images
.venv/bin/python scripts/image_ocr.py --parsed /tmp/bid-parsed.json --output /tmp/bid-ocr.json --checkpoint-dir /tmp/bid-ocr-checkpoint --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed /tmp/bid-ocr.json --output /tmp/bid.index.json
```

### 2. 加载规则

读取 `config/audit_rules.yaml`，筛选 `skill: standalone`，按 `category` 分组。

### 3. 断点检查

检查 `checkpoint/bid-standalone/{category}.json`，已完成类别跳过。

### 4. 逐条审核

```bash
.venv/bin/python scripts/chunk_indexer.py search --index /tmp/bid.index.json --rule {rule_id} --rules config/audit_rules.yaml --doc-type bid
```

判定逻辑：

| 规则类型 | 处理方式 |
|----------|----------|
| 售后政策（`after_sales_over_policy`） | 检索标书售后承诺，与 `references/after-sales-policy.yaml` 比对时效/赔付/运费 |
| 阈值规则（含 `thresholds` 字段） | 按阈值判定（90天、36月、微信/支付宝等） |
| 钉盘类（营业执照、资质等） | 检测到相关问题时直接输出 `output_fail` 话术，不做外部文件比对 |
| 格式类 | 检查空白页、目录页码、错别字等，不确定时标 `manual` |

OCR 是必需步骤；图片内容无法识别时标记 `pending` 并提示检查 OCR 配置。

每类完成后写入 checkpoint。

### 5. 生成报告

```bash
.venv/bin/python scripts/report_builder.py --checkpoint-dir checkpoint/bid-standalone --output bid-standalone-report.md --title "标书独立审核报告"
```

### 6. 呈现结果

展示报告给用户。
