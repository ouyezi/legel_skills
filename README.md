# legel-skills — 标书审核技能

为招标文件与标书审核提供 4 个 Cursor Agent Skills，支持大文件分块检索、断点续跑、图片 OCR 和 token 节约。

## 技能列表

| 技能 | 用途 | 输入 | 输出 |
|------|------|------|------|
| `tender-doc-audit` | 审核招标文件，识别需关注的审核要点 | 招标文件 `.docx` | `tender-audit-report.md` |
| `tender-key-info-extract` | 提取招标关键信息 | 招标文件 `.docx` | `key-info.md` |
| `bid-standalone-audit` | 标书独立审核（无需对照招标） | 标书 `.docx` | `bid-standalone-report.md` |
| `bid-cross-audit` | 招标-标书对照审核 | 标书 `.docx` + `key-info.md` | `bid-cross-report.md` |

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

标书图片多时每张 OCR 较慢，脚本支持**并行 + 断点续跑 + 分批**：

```bash
# 推荐：4 线程并行，断点续跑（中断后重跑同一命令即可继续）
.venv/bin/python scripts/image_ocr.py \
  --parsed /tmp/bid-parsed.json \
  --output /tmp/bid-ocr.json \
  --checkpoint-dir /tmp/bid-ocr-checkpoint \
  --workers 4

# 手动分批：先处理前 20 张图
.venv/bin/python scripts/image_ocr.py \
  --parsed /tmp/bid-parsed.json \
  --output /tmp/bid-ocr.json \
  --checkpoint-dir /tmp/bid-ocr-checkpoint \
  --offset 0 --limit 20 --workers 4

# 再处理下一批
.venv/bin/python scripts/image_ocr.py \
  --parsed /tmp/bid-parsed.json \
  --output /tmp/bid-ocr.json \
  --checkpoint-dir /tmp/bid-ocr-checkpoint \
  --offset 20 --limit 20 --workers 4
```

内置优化：大图缩放到 2000px 内、转灰度、跳过小于 80×80 的装饰性小图。

## 典型审核流程

```
1. tender-doc-audit      → 招标文件审核报告
2. tender-key-info-extract → key-info.md
3. bid-standalone-audit   → 标书独立审核报告
4. bid-cross-audit        → 对照审核报告（需 key-info.md）
```

在 Cursor 中显式调用技能名即可，例如：

```
请使用 bid-standalone-audit 审核标书：/path/to/标书.docx
```

## 规则与政策维护

审核规则和售后政策在**构建时**从 docx 一次性提取并固化到技能目录：

| 源文件（构建输入） | 固化产物 |
|-------------------|----------|
| `标书审核梳理.docx` | `config/audit_rules.yaml` |
| `东方福利网售后政策.docx` | `references/after-sales-policy.yaml` |

更新流程：

```bash
.venv/bin/python scripts/build/extract_audit_rules.py --input 标书审核梳理.docx --output config/audit_rules.yaml
.venv/bin/python scripts/build/extract_after_sales_policy.py --input 东方福利网售后政策.docx --output references/after-sales-policy.yaml
```

提交更新后的 `config/` 和 `references/` 即可。

**运行时不需要** `标书审核梳理.docx` 和 `东方福利网售后政策.docx`。Agent 只读取固化后的 YAML 文件。

## 项目结构

```
.cursor/skills/          # 4 个 Agent 技能
config/audit_rules.yaml  # 固化审核规则（31 条）
references/              # 固化售后政策
scripts/                 # 运行时 + 构建脚本
tests/                   # 单元测试与集成测试
```

## 测试

```bash
.venv/bin/pytest tests/ -v
```

## 设计文档

- 设计规格：`docs/superpowers/specs/2026-06-23-tender-bid-audit-skills-design.md`
- 实现计划：`docs/superpowers/plans/2026-06-23-tender-bid-audit-skills.md`
