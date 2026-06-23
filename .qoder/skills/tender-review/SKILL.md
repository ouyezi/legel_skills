---
name: tender-review
description: 项目文件夹一键准备后，依次执行招标审核、关键信息提取、标书审核。用户提供含招标/标书 docx 的项目目录时使用。
disable-model-invocation: true
---

# 标书招标一体化审核（推荐入口）

当用户给出**同一文件夹**内的招标文件与标书时，先自动发现文档、创建工作区并完成解析/OCR/索引，再按序执行三个子技能。

## 输入

- `{PROJECT_DIR}`：含招标 docx、标书 docx 的项目目录（文件名含「招标」「标书/投标」即可自动识别）

## 一键准备（必须先执行）

```bash
.venv/bin/python scripts/project_pipeline.py prepare --project-dir "{PROJECT_DIR}"
```

输出 JSON 含 `workspace`、`tender_file`、`bid_file`、`paths`。后续步骤使用该 `workspace`。

若 OCR 未就绪：先 `bash scripts/setup_ocr.sh`，再重试 prepare。

## 审核顺序

1. **tender-doc-audit** — 使用 `{workspace}` 与 `tender_file`
2. **tender-key-info-extract** — 同上
3. **bid-audit** — 使用 `{workspace}` 与 `bid_file`

## 审核结果字段（checkpoint / 报告）

每条审核结果须包含：

| 字段 | 说明 |
|------|------|
| `location` | 目录位置（来自 chunk `location`，勿写 p.N） |
| `source_excerpt` | 原文摘录 20–40 字 |
| `identification` | 审核识别说明 |
| `verdict` | pass / fail / manual |
| `suggestion` | 建议输出 |

**不要**再写 `pages`、`basis` 字段。

检索规则时使用：

```bash
.venv/bin/python scripts/chunk_indexer.py search --index "$INDEX" --rule {rule_id} --rules config/audit_rules.yaml --doc-type tender|bid
```

关键词已固化在 `config/rule_search_keywords.yaml`，无需手工换词。

## 已知卡点（已修复）

- SVG 等不支持图片：OCR 自动跳过，不中断流水线
- 规则检索词过长：使用 `rule_search_keywords.yaml` 实用词
- 页码不准：改用 docx 目录层级 `location`
- 重复初始化工作区：优先 `init-from-folder` 复用已有工作区
