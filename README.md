# legel-skills — 标书审核技能

为招标文件与标书审核提供 4 个 Cursor Agent Skills，支持大文件分块检索、断点续跑、图片 OCR、共享工作区与 token 节约。

## 技能列表

| 技能 | 用途 | 输入 | 输出（工作区内） |
|------|------|------|------------------|
| `tender-review` | **推荐入口**：目录一键准备 + 串联三技能 | 项目目录（含招标/标书 docx） | 全部 outputs |
| `tender-doc-audit` | 审核招标文件，识别需关注的审核要点 | 招标文件 `.docx` 或项目目录 | `outputs/tender-audit-report.md` |
| `tender-key-info-extract` | 提取招标关键信息 | 招标文件 `.docx` 或项目目录 | `outputs/key-info.md` |
| `bid-audit` | 标书审核（独立 + 自动对照） | 标书 `.docx` 或项目目录 | `outputs/bid-audit-report.md` |

## 项目目录一键准备（推荐）

招标与标书放在同一文件夹（文件名含「招标」「标书/投标」即可）：

```bash
.venv/bin/python scripts/project_pipeline.py prepare --project-dir wuxi
```

自动完成：文档发现 → 工作区创建/复用 → 解析 → OCR → 索引。

## 共享工作区

四个技能共享同一工作区，中间文件集中管理：

```
workspaces/tender-review/{hash}-{YYYYMMDD}/
├── manifest.json
├── tender/          # 招标解析、OCR、索引
├── bid/             # 标书解析、OCR、索引
├── outputs/         # 报告与 key-info.md
└── checkpoint/      # 断点文件
```

创建工作区：

```bash
.venv/bin/python scripts/workspace.py init --tender /path/to/招标文件.docx
# 或仅标书：
.venv/bin/python scripts/workspace.py init --bid /path/to/标书.docx
```

查找已有工作区：

```bash
.venv/bin/python scripts/workspace.py find --tender /path/to/招标文件.docx
```

## 安装

```bash
python3.11 -m venv .venv
.venv/bin/pip install -e ".[dev]"
bash scripts/setup_ocr.sh          # 安装 Tesseract chi_sim 语言包
.venv/bin/python scripts/image_ocr.py --check   # 验证 OCR 就绪
```

### OCR 依赖（必需）

标书审核需要识别证照、合同、发票等图片中的中文文字。

| 组件 | 安装方式 |
|------|----------|
| Tesseract | `brew install tesseract` |
| chi_sim 语言包 | `bash scripts/setup_ocr.sh` |
| pytesseract | 已包含在项目依赖中 |

验证 OCR 是否就绪：

```bash
.venv/bin/python scripts/image_ocr.py --check
```

### OCR 性能优化

标书图片多时每张 OCR 较慢，脚本支持**并行 + 断点续跑 + 分批**（路径以工作区 `bid/` 为例）：

```bash
WS=workspaces/tender-review/xxxxxxxx-20260623

# 推荐：4 线程并行，断点续跑
.venv/bin/python scripts/image_ocr.py \
  --parsed "$WS/bid/parsed.json" \
  --output "$WS/bid/ocr.json" \
  --checkpoint-dir "$WS/bid/ocr-checkpoint" \
  --workers 4
```

内置优化：大图缩放到 2000px 内、转灰度、跳过小于 80×80 的装饰性小图。

## 典型审核流程

```
0. project_pipeline prepare  → 工作区 + 索引（推荐）
1. tender-doc-audit          → outputs/tender-audit-report.md
2. tender-key-info-extract   → outputs/key-info.md
3. bid-audit                 → outputs/bid-audit-report.md
```

报告表格列：`目录位置`、`原文描述`（20–40 字摘录）；不再输出 `依据` 列。

`bid-audit` 自动行为：
- 始终执行独立审核（standalone 规则）
- 若 `outputs/key-info.md` 存在，自动执行对照审核（cross 规则）
- 合并为单一报告，含责任方 / 应对措施 / 参考话术列

在 Cursor 中显式调用技能名即可，例如：

```
请使用 bid-audit 审核标书：/path/to/标书.docx
```

## 规则与政策维护

审核规则、售后政策、法务指南在**构建时**从 docx 一次性提取并固化：

| 源文件（构建输入） | 固化产物 |
|-------------------|----------|
| `标书审核梳理.docx` | `config/audit_rules.yaml` |
| `东方福利网售后政策.docx` | `references/after-sales-policy.yaml` |
| `【标书、销售相关】法务审核指南.docx` | `config/escalation-contacts.yaml`、`config/standard-scripts.yaml`、规则 `remediation` 字段 |

更新流程：

```bash
.venv/bin/python scripts/build/extract_audit_rules.py --input 标书审核梳理.docx --output config/audit_rules.yaml
.venv/bin/python scripts/build/extract_after_sales_policy.py --input 东方福利网售后政策.docx --output references/after-sales-policy.yaml
.venv/bin/python scripts/build/extract_legal_guide.py
```

提交更新后的 `config/` 和 `references/` 即可。

**运行时不需要**上述源 docx 文件。Agent 只读取固化后的 YAML 文件。

## 项目结构

```
.cursor/skills/                    # 4 个 Agent 技能
config/audit_rules.yaml            # 固化审核规则（含 remediation）
config/escalation-contacts.yaml    # 确认同事表
config/standard-scripts.yaml       # 标准话术表
references/after-sales-policy.yaml # 固化售后政策
scripts/workspace.py               # 工作区管理
scripts/                           # 运行时 + 构建脚本
workspaces/                        # 运行时工作区（gitignore）
tests/                             # 单元测试与集成测试
```

## 测试

```bash
.venv/bin/pytest tests/ -v
```

## 设计文档

- 原始设计：`docs/superpowers/specs/2026-06-23-tender-bid-audit-skills-design.md`
- 合并与工作区改造：`docs/superpowers/specs/2026-06-23-bid-audit-merge-workspace-design.md`
- 实现计划：`docs/superpowers/plans/2026-06-23-bid-audit-merge-workspace.md`
