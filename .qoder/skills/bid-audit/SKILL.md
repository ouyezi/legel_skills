---
name: bid-audit
description: 审核标书：独立审核 + 对照招标关键信息，生成 bid-audit-report.md。
disable-model-invocation: true
---

# 标书审核

## 任务

审核标书并产出 `bid-audit-report.md`（含「独立审核」「对照审核」两章）。**业务审核，不是写代码。**

## 严禁

禁止编写/修改脚本或测试；禁止读 `scripts/` 源码；禁止手动编辑 `outputs/` 或 `checkpoint/`。

## 执行

```bash
CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }
WS=$(CLI prepare --project-dir "{PROJECT_DIR}" --print-field workspace)
CP_SA=$(CLI paths --workspace "$WS" --print-field checkpoint_bid_standalone)
CP_CR=$(CLI paths --workspace "$WS" --print-field checkpoint_bid_cross)
```

### 独立审核（不读招标文件）

规则：[`references/rules/bid-standalone.md`](references/rules/bid-standalone.md)（共 21 条）

```bash
CLI audit-plan --workspace "$WS" --skill standalone
# 每条：search --doc bid → 判定 → checkpoint append --dir "$CP_SA" --strict
CLI check-coverage --workspace "$WS" --skill standalone --strict
```

未检索到相关内容时仍须写入断点（`verdict: pass`，说明未见相关表述）。

### 对照审核（需 `outputs/key-info.md`）

规则：[`references/rules/bid-cross.md`](references/rules/bid-cross.md)（共 10 条）

1. 读取 `key-info.md` 的 YAML 头，了解招标要求
2. 对每条规则用 `search --doc bid` 检索标书响应
3. **`source_excerpt` 必须来自标书**，不得只引用招标原文
4. 标书未响应招标要求时，`verdict: manual` 或 `fail`

```bash
CLI audit-plan --workspace "$WS" --skill cross
CLI check-coverage --workspace "$WS" --skill cross --strict
CLI build-report --workspace "$WS" --type bid --strict
CLI record-run --workspace "$WS" --skill bid-audit
```

命令细节见 [`references/tooling.md`](references/tooling.md)。
