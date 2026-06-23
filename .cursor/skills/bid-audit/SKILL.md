---
name: bid-audit
description: 审核标书 docx：独立审核 + 有 key-info.md 时自动对照审核。生成 bid-audit-report.md。
disable-model-invocation: true
---

# 标书审核

审核标书中不依赖招标文件对照即可判定的事项（Phase 1），并在 `key-info.md` 存在时自动执行招标-标书对照审核（Phase 2），生成统一 `bid-audit-report.md`。

## 约束

- Phase 1 **不得**读取招标文件或 `key-info.md`
- Phase 2 **必须**读取 `key-info.md`；**不得**读取原始招标 docx
- 规则读 `config/audit_rules.yaml`；售后比对读 `references/after-sales-policy.yaml`
- 应对措施读 `config/audit_rules.yaml` 的 `remediation` + `config/standard-scripts.yaml`
- **不得**读取 `标书审核梳理.docx`、`东方福利网售后政策.docx`、`【标书、销售相关】法务审核指南.docx`
- 中间文件写入工作区，**禁止**使用 `/tmp/` 或项目根目录 `checkpoint/`

## 输入

- `{BID_DOCX}`：标书路径
- `{PROJECT_DIR}`：可选；与招标同目录时优先
- `{WORKSPACE_DIR}`：可选；未指定则按标书文件名或项目目录查找已有工作区
- `{KEY_INFO_MD}`：可选，默认 `{WORKSPACE}/outputs/key-info.md`

## 输出

- `{WORKSPACE}/outputs/bid-audit-report.md`
- `{WORKSPACE}/checkpoint/bid-standalone/{category}.json`
- `{WORKSPACE}/checkpoint/bid-cross/{category}.json`（Phase 2 执行时）

## 工作流

### 0. 定位或创建工作区

**优先** `project_pipeline prepare --project-dir "{PROJECT_DIR}"`（与 tender-doc-audit 共用同一 `workspace`）。

否则：

```bash
WS=$(.venv/bin/python scripts/workspace.py find --bid "{BID_DOCX}")
if [ -z "$WS" ]; then
  WS=$(.venv/bin/python scripts/workspace.py init --bid "{BID_DOCX}")
fi
PATHS=$(.venv/bin/python scripts/workspace.py resolve --workspace "$WS")
```

若 prepare 已完成且 `bid/index.json` 存在，**跳过第 2 步预处理**。

记录路径变量（从 `resolve` JSON 读取）：
- `bid_parsed`、`bid_ocr`、`bid_index`
- `bid_images`、`bid_ocr_checkpoint`
- `checkpoint_bid_standalone`、`checkpoint_bid_cross`
- `output_bid_report`、`output_key_info`

若工作区由招标技能创建且已有 `bid_file`，调用 `attach_bid_file` 更新 manifest（如需要）。

### 1. 确认 OCR 就绪

```bash
.venv/bin/python scripts/image_ocr.py --check
```

若未就绪，运行 `bash scripts/setup_ocr.sh` 后重试。

### 2. 标书预处理（仅一次，两阶段共用）

```bash
.venv/bin/python scripts/docx_parser.py --input "{BID_DOCX}" --output "$BID_PARSED" --image-dir "$BID_IMAGES"
.venv/bin/python scripts/image_ocr.py --parsed "$BID_PARSED" --output "$BID_OCR" --checkpoint-dir "$BID_OCR_CP" --workers 4
.venv/bin/python scripts/chunk_indexer.py build --parsed "$BID_OCR" --output "$BID_INDEX"
```

若 `bid/index.json` 已存在且比 docx 新，可跳过预处理。

### 3. Phase 1 — 独立审核

读取 `config/audit_rules.yaml`，筛选 `skill: standalone`，按 `category` 分组。

断点检查：`checkpoint/bid-standalone/{category}.json`

逐条审核：

```bash
.venv/bin/python scripts/chunk_indexer.py search --index "$BID_INDEX" --rule {rule_id} --rules config/audit_rules.yaml --doc-type bid
```

判定后写入 checkpoint，每条结果包含：
- `verdict`、`suggestion`、`location`、`source_excerpt`
- `responsible`、`action`、`script`（从规则 `remediation` 解析；`script_ref` 查 `config/standard-scripts.yaml`）
- `audit_mode`: `独立`

勿写 `pages`、`basis`。`location` 取 chunk 的 `location`；`source_excerpt` 为原文 20–40 字。

### 4. Phase 2 — 对照审核（条件执行）

若 `{KEY_INFO_MD}`（默认 `outputs/key-info.md`）**不存在**：
- 跳过本阶段
- 报告附注：`未执行对照审核：缺少 key-info.md`

若存在：
- 读取 `key-info.md` YAML frontmatter
- 筛选 `skill: cross` 规则
- 断点：`checkpoint/bid-cross/{category}.json`
- 对照逻辑同原 bid-cross-audit（有效期、保证金、主体资格、售后、合同模板等）
- `audit_mode`: `对照`
- fail/manual 项同样填充 `responsible`、`action`、`script`

### 5. 生成报告

```bash
NOTE=""
if [ ! -f "$KEY_INFO_MD" ]; then
  NOTE="未执行对照审核：缺少 key-info.md"
fi
.venv/bin/python scripts/report_builder.py \
  --checkpoint-dirs "$CHECKPOINT_STANDALONE" "$CHECKPOINT_CROSS" \
  --output "$OUTPUT_BID_REPORT" \
  --title "标书审核报告" \
  --extended \
  ${NOTE:+--note "$NOTE"}
```

### 6. 记录技能执行

```bash
.venv/bin/python -c "from pathlib import Path; from scripts.workspace import record_skill_run; record_skill_run(Path('$WS'), 'bid-audit')"
```

### 7. 呈现结果

展示 `bid-audit-report.md` 给用户。
