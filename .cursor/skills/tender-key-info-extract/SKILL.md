---
name: tender-key-info-extract
description: 从招标文件提取结构化关键信息，生成 key-info.md 供标书对照审核使用。
disable-model-invocation: true
---

# 招标关键信息提取

## 任务

从招标文件提取结构化关键信息，产出 `key-info.md`。**业务提取，不是写代码。**

## 严禁

禁止编写/修改脚本或测试；禁止读 `scripts/` 源码；禁止手动编辑 `outputs/` 或 `tender/key-info-*.json`。

## 执行

```bash
CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }
WS=$(CLI prepare --project-dir "{PROJECT_DIR}" --print-field workspace)
```

检索招标索引（`search --doc tender`），提取字段写入工作区：

- `tender/key-info-data.json` — 结构化字段
- `tender/key-info-excerpts.json` — 原文摘录（用 `location`，勿用页码）

### 必填字段（`key-info-data.json`）

| 字段 | 说明 |
|------|------|
| `project_name` | 项目名称 |
| `project_number` | 采购编号 |
| `opening_date` | 开标时间 |
| `bid_validity` | 投标有效期 |
| `bid_deposit` | 投标保证金要求 |
| `after_sales` | 售后服务要求 |
| `tax_clause` | 税务/发票条款 |
| `contract_template` | 是否有合同模板 |

可选：`budget`、`purchaser`、`agency_fee`、`shelf_life` 等。

```bash
CLI check-key-info --workspace "$WS" --strict   # 必须通过
CLI build-key-info --workspace "$WS"
CLI record-run --workspace "$WS" --skill tender-key-info-extract
```

对照 `tender-audit-report.md` 补遗漏。呈现 `outputs/key-info.md`。
