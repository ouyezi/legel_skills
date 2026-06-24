# 命令速查

审核任务**只用** `audit_cli.py`，不要读或改 `scripts/` 里的代码。

```bash
CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }
WS=$(CLI prepare --project-dir 目录 --print-field workspace)
CP_TENDER=$(CLI paths --workspace "$WS" --print-field checkpoint_tender_doc)
CP_STANDALONE=$(CLI paths --workspace "$WS" --print-field checkpoint_bid_standalone)
CP_CROSS=$(CLI paths --workspace "$WS" --print-field checkpoint_bid_cross)
```

> 勿写成 `CLI=.venv/bin/python scripts/audit_cli.py`——含空格的赋值会被 shell 拆成两条命令。

## 核心流程

| 步骤 | 命令 |
|------|------|
| 准备 | `CLI prepare --project-dir 目录 --print-field workspace` |
| 列规则 | `CLI list-rules --skill tender\|standalone\|cross` |
| 审核进度 | `CLI audit-plan --workspace "$WS" --skill standalone` |
| 覆盖率检查 | `CLI check-coverage --workspace "$WS" --skill all --strict` |
| 检索原文 | `CLI search --workspace "$WS" --rule 规则ID --doc tender\|bid` |
| 写入断点 | `CLI checkpoint append --dir "$CP_STANDALONE" --category "类别名" --json 记录.json --strict` |
| 关键信息校验 | `CLI check-key-info --workspace "$WS" --strict` |
| 招标报告 | `CLI build-report --workspace "$WS" --type tender --strict` |
| 关键信息 | `CLI build-key-info --workspace "$WS"` |
| 标书报告 | `CLI build-report --workspace "$WS" --type bid --strict` |
| 综述 | `CLI build-summary --workspace "$WS" --strict` |
| 记完成 | `CLI record-run --workspace "$WS" --skill 技能名` |

## 完备性要求（必须遵守）

1. **逐条审核**：`list-rules` 列出的每条规则都必须有 checkpoint 记录，不得跳过。
2. **未命中也要记录**：检索无结果时仍须写入断点，`verdict: pass`，`location`/`source_excerpt` 说明「未见相关表述」。
3. **生成报告前必须通过校验**：
   - `check-coverage --strict`（对应阶段）
   - `build-report --strict` / `build-summary --strict`
4. **对照审核**：`source_excerpt` 必须来自**标书**（`--doc bid`）；招标要求从 `key-info.md` 读取后写入 `identification`。

## 审核记录字段

每条 checkpoint 须含：

| 字段 | 说明 |
|------|------|
| `rule_id` | 与 `list-rules` 的 `id` 一致 |
| `location` | 目录位置，不用页码 `p.N` |
| `source_excerpt` | 原文 20–40 字；无相关内容时写「未见…表述」 |
| `identification` | 识别说明 |
| `verdict` | `pass` / `fail` / `manual` |
| `suggestion` | 建议输出（见规则话术） |

写入示例：

```bash
CLI checkpoint append --dir "$CP_STANDALONE" --category "三、技术与服务承诺类风险" \
  --json /tmp/record.json --strict
```

`record.json` 为含一条或多条记录的 JSON 数组。`append` 按 `rule_id` 合并，可逐条追加。

规则全文见 `references/rules/`。
