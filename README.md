# legel-skills — 标书招标法务审核技能

对用户文件夹内的招标文件与标书做法务审核，产出 Markdown 报告。Agent 执行技能时做**文档审核**，不做软件开发。

## 技能列表

| 技能 | 用途 | 输入 | 输出（工作区内） |
|------|------|------|------------------|
| `tender-review` | **推荐入口**：目录一键准备 + 串联三技能 + 法务综述 | 项目目录（含招标/标书 docx） | 全部 outputs（含 `review-summary.md`） |
| `tender-doc-audit` | 审核招标文件，识别需关注的审核要点 | 招标文件 `.doc`/`.docx` 或项目目录 | `outputs/tender-audit-report.md` |
| `tender-key-info-extract` | 提取招标关键信息 | 招标文件 `.doc`/`.docx` 或项目目录 | `outputs/key-info.md` |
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
0. audit_cli prepare       → 工作区 + 索引（自动处理 .doc 招标格式）
1. tender-doc-audit        → outputs/tender-audit-report.md
2. tender-key-info-extract → outputs/key-info.md
3. bid-audit               → outputs/bid-audit-report.md（分章）
4. audit_cli build-summary → outputs/review-summary.md（Agent 补充解读）
```

Agent 执行审核时**仅调用** `audit_cli.py` 完成文档处理与报告生成，**不要**编写测试脚本或修改仓库代码。

报告表格列：`目录位置`、`原文描述`（20–40 字摘录）；标书报告分「独立审核」「对照审核」两章，**无**「审核模式」列。

`bid-audit` 自动行为：
- 始终执行独立审核（standalone 规则）
- 若 `outputs/key-info.md` 存在，自动执行对照审核（cross 规则）
- 合并为单一报告，含责任方 / 应对措施 / 参考话术列

在 Cursor 中显式调用技能名即可，例如：

```
请使用 bid-audit 审核标书：/path/to/标书.docx
```

## 规则与政策维护

审核规则、售后政策、法务指南在**构建时**从 docx 一次性提取并固化到技能资源包：

| 源文件（构建输入） | 固化产物 |
|-------------------|----------|
| `标书审核梳理.docx` | `.cursor/skills/references/config/audit_rules.yaml` |
| `东方福利网售后政策.docx` | `.cursor/skills/references/after-sales-policy.yaml` |
| `【标书、销售相关】法务审核指南.docx` | `escalation-contacts.yaml`、`standard-scripts.yaml`、规则 `remediation` 字段（均在 `references/config/`） |

更新流程：

```bash
.venv/bin/python scripts/build/extract_audit_rules.py --input 标书审核梳理.docx
.venv/bin/python scripts/build/extract_after_sales_policy.py --input 东方福利网售后政策.docx
.venv/bin/python scripts/build/extract_legal_guide.py
.venv/bin/python scripts/build_rule_references.py   # 同步 rules/*.md
.venv/bin/python scripts/sync_skill_bundle.py       # 全量镜像 .cursor/skills → .qoder/skills
```

提交更新后的 `.cursor/skills/references/` 即可。仓库根目录 `config/` 已废弃。

**Agent 运行时**读取 `.cursor/skills/references/rules/` 与 `audit_cli.py`；**维护者**更新技能包内 config 后运行 `build_rule_references.py` 同步规则引用。

## 技能包分发

单独交付审核能力时，最小打包：

- `.cursor/skills/`（四个技能 + `references/`）
- `scripts/`（含 `audit_cli.py` 与依赖模块）
- Python 依赖（见项目 `requirements` / `.venv`）

详见 `.cursor/skills/references/BUNDLE.md`。

## 项目结构

```
.cursor/skills/                    # 4 个 Agent 技能 + references/（含 config、rules）
scripts/audit_cli.py               # Agent 唯一脚本入口
scripts/                           # 运行时 + 构建脚本（Agent 不读源码）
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
- 技能优化（CLI、综述、分章报告）：`docs/superpowers/specs/2026-06-23-tender-review-skills-optimization-design.md`
