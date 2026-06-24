---
name: tender-review
description: 审核项目文件夹内的招标文件与标书，产出法务审核报告与综述。用户提供含招标/标书文档的项目目录时使用。
disable-model-invocation: true
---

# 标书招标一体化审核

## 你的任务

对用户指定的**项目文件夹**（含招标文件 + 标书）完成法务审核，交付四份 Markdown 报告。这是**业务文档审核**，不是软件开发任务。

## 严禁

- 禁止编写、修改任何 Python/测试/脚本/配置
- 禁止新建 `run_*_audit.py` 等一次性脚本
- 禁止读取 `scripts/` 源码或排查实现细节
- 禁止因工具报错而去「调研代码、找替代方案」——把 `audit_cli` 的错误信息直接告诉用户即可
- **禁止手动编辑 `outputs/` 或 `checkpoint/` 下的结果文件**——所有产物必须通过 CLI 命令生成

## 用户输入

`{PROJECT_DIR}`：含招标、标书的文件夹（`.doc` / `.docx` 均可；同名时优先 `.docx`）

## 交付物（工作区 `outputs/`）

| 文件 | 内容 |
|------|------|
| `tender-audit-report.md` | 招标文件审核表 |
| `key-info.md` | 招标关键信息摘要 |
| `bid-audit-report.md` | 标书审核表（独立 + 对照两章） |
| `review-summary.md` | 法务综述 |

## 执行步骤

工具入口（全程只用这一条命令）：

```bash
CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }
```

命令细节见 [`references/tooling.md`](references/tooling.md)。

### 1. 准备文档

```bash
WS=$(CLI prepare --project-dir "{PROJECT_DIR}" --print-field workspace)
```

OCR 未就绪时：提示用户运行 `bash scripts/setup_ocr.sh` 后重试。

### 2. 审核招标文件

读规则：[`references/rules/tender-doc-audit.md`](references/rules/tender-doc-audit.md)

**必须逐条完成** `list-rules --skill tender` 中的全部规则：

```bash
CLI audit-plan --workspace "$WS" --skill tender    # 查看待办
CLI list-rules --skill tender
# 对每条 rule_id：
CLI search --workspace "$WS" --rule {rule_id} --doc tender
# 判定后 checkpoint append（见 tooling.md）
CLI check-coverage --workspace "$WS" --skill tender --strict   # 必须通过
CLI build-report --workspace "$WS" --type tender --strict
CLI record-run --workspace "$WS" --skill tender-doc-audit
```

### 3. 提取招标关键信息

从招标索引检索字段，写入 `tender/key-info-data.json` 与 `tender/key-info-excerpts.json`。

**必填字段**：`project_name`、`project_number`、`opening_date`、`bid_validity`、`bid_deposit`、`after_sales`、`tax_clause`、`contract_template`

```bash
CLI check-key-info --workspace "$WS" --strict   # 必须通过
CLI build-key-info --workspace "$WS"
CLI record-run --workspace "$WS" --skill tender-key-info-extract
```

### 4. 审核标书

读规则：[`references/rules/bid-standalone.md`](references/rules/bid-standalone.md)、[`references/rules/bid-cross.md`](references/rules/bid-cross.md)

#### 4a. 独立审核（不读招标文件）

**必须逐条完成** `list-rules --skill standalone`（共 21 条）：

```bash
CLI audit-plan --workspace "$WS" --skill standalone
# 每条：search --doc bid → 判定 → checkpoint append
CLI check-coverage --workspace "$WS" --skill standalone --strict
```

#### 4b. 对照审核（读 `key-info.md`）

**必须逐条完成** `list-rules --skill cross`（共 10 条）：

- 从 `key-info.md` 读取招标要求
- 用 `search --doc bid` 检索标书响应
- `source_excerpt` 必须来自标书原文
- 无响应时 `verdict: manual` 或 `fail`，说明标书未响应招标要求

```bash
CLI audit-plan --workspace "$WS" --skill cross
CLI check-coverage --workspace "$WS" --skill cross --strict
CLI build-report --workspace "$WS" --type bid --strict
CLI record-run --workspace "$WS" --skill bid-audit
```

### 5. 生成综述并呈现

```bash
CLI check-coverage --workspace "$WS" --skill all --strict
CLI build-summary --workspace "$WS" --strict
CLI record-run --workspace "$WS" --skill tender-review
```

将四份报告内容呈现给用户，突出不符合项与需人工确认项。

## 审核记录格式

每条须含：`rule_id`、`location`（目录位置）、`source_excerpt`（原文 20–40 字）、`identification`、`verdict`（pass/fail/manual）、`suggestion`。勿写页码 `p.N`。

检索无命中时仍须记录：`verdict: pass`，说明「未见相关表述」。
