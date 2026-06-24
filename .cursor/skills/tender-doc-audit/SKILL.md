---
name: tender-doc-audit
description: 审核招标文件，识别需关注的审核要点并生成招标文件审核报告。
disable-model-invocation: true
---

# 招标文件审核

## 任务

阅读招标文件，按规则逐条审核，产出 `tender-audit-report.md`。**业务审核，不是写代码。**

## 严禁

禁止编写/修改脚本或测试；禁止读 `scripts/` 源码；禁止手动编辑 `outputs/` 或 `checkpoint/`。

## 执行

```bash
CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }
WS=$(CLI prepare --project-dir "{PROJECT_DIR}" --print-field workspace)
CP=$(CLI paths --workspace "$WS" --print-field checkpoint_tender_doc)
```

规则：[`references/rules/tender-doc-audit.md`](references/rules/tender-doc-audit.md)

### 逐条审核（必须完整）

```bash
CLI audit-plan --workspace "$WS" --skill tender
CLI list-rules --skill tender
# 对每条 rule_id：
CLI search --workspace "$WS" --rule {rule_id} --doc tender
# 判定 → checkpoint append --dir "$CP" --category "{category}" --json 记录.json --strict
```

未检索到相关内容时仍须写入断点（`verdict: pass`，说明未见相关表述）。

### 生成报告

```bash
CLI check-coverage --workspace "$WS" --skill tender --strict
CLI build-report --workspace "$WS" --type tender --strict
CLI record-run --workspace "$WS" --skill tender-doc-audit
```

每条记录含：`rule_id`、`location`、`source_excerpt`、`identification`、`verdict`、`suggestion`。

命令细节见 [`references/tooling.md`](references/tooling.md)。
