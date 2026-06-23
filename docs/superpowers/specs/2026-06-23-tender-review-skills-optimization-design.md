# 标书招标审核技能优化设计

**日期**: 2026-06-23  
**状态**: 待实现  
**范围**: 报告格式、规则引用模块、CLI 封装、法务综述、技能文档强化  
**前置文档**: [2026-06-23-bid-audit-merge-workspace-design.md](./2026-06-23-bid-audit-merge-workspace-design.md)

---

## 1. 背景与动机

2026-06-23 对 `wuxi/` 项目执行 `tender-review` 全流程测试后，发现以下问题：

| 问题 | 影响 |
|------|------|
| 标书审核报告含「审核模式」列 | 表格过宽，独立/对照信息可用章节区分，列冗余 |
| Agent 执行前大量阅读 `scripts/*.py` | 技能未自洽，token 浪费，行为不可预测 |
| 规则集中在 `config/audit_rules.yaml`（约 900 行） | Agent 直接读 config 成本高，规则与技能文档割裂 |
| 仅有三份明细报告，无法律务视角综述 | 法务需自行汇总 fail/manual 项及对照结论 |

### 目标

1. 标书报告去除「审核模式」列，改为分章呈现
2. Agent 仅通过技能文档 + `audit_cli.py` 操作，**禁止**阅读 `scripts/` 源码
3. 规则以 `references/rules/` 引用模块维护，config 仍为源数据
4. 新增面向法务审核员的 `review-summary.md` 综述文件

### 已确认决策

| 决策项 | 选择 |
|--------|------|
| 综述受众 | **法务审核员**：统计、fail/manual 解读、依据、对照说明 |
| 规则组织 | **B**：`.cursor/skills/references/rules/`，config 为源 |
| 脚本用法 | **B+C**：各 SKILL 自包含命令 + `references/tooling.md` + `audit_cli.py` |
| 整体方案 | **方案 2**：文档 + CLI + 规则同步 + 综述生成 |

---

## 2. 标书报告格式改造

### 2.1 去除「审核模式」列

- `report_builder.py` extended 格式由 10 列改为 **9 列**
- 删除表头「审核模式」及对应单元格
- checkpoint JSON 可保留 `audit_mode` 字段供分章，**不写入表格**

### 2.2 分章结构

`bid-audit-report.md` 固定结构：

```markdown
# 标书审核报告

> （可选附注，如：未执行对照审核：缺少 key-info.md）

## 一、独立审核

| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 目录位置 | 原文描述 |

## 二、对照审核

| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 目录位置 | 原文描述 |
```

- 数据来源：`checkpoint/bid-standalone/` → 第一章；`checkpoint/bid-cross/` → 第二章
- 若未执行对照审核：第二章替换为说明文字，不渲染空表

### 2.3 招标报告

- 保持现有 6 列格式（无 remediation 扩展列）
- 不受本次分章改动影响

### 2.4 测试更新

- `tests/test_report_builder.py`：删除对「审核模式」的断言；增加分章标题断言
- `tests/integration/test_workspace_pipeline.py`：同步更新

---

## 3. 规则引用模块

### 3.1 目录结构

```
.cursor/skills/
├── references/
│   ├── tooling.md
│   └── rules/
│       ├── README.md
│       ├── tender-doc-audit.md
│       ├── bid-standalone.md
│       └── bid-cross.md
```

`.qoder/skills/` 保持与 `.cursor/skills/` 同步（双份部署时）。

### 3.2 源数据与生成

| 角色 | 可读路径 |
|------|----------|
| **维护者** | `config/audit_rules.yaml`、`config/rule_search_keywords.yaml`、`config/standard-scripts.yaml` |
| **Agent（审核执行）** | 仅 `references/rules/*.md`；通过 `audit_cli.py list-rules` 获取 rule_id 列表 |

生成命令（维护者执行，规则变更后运行）：

```bash
.venv/bin/python scripts/build_rule_references.py
```

每个规则引用文件包含：

- `rule_id`、`category`、`risk_point`
- 适用 `skill`（tender / standalone / cross）
- 判定要点（`identification.text` 摘要）
- `output_pass` / `output_fail`
- `remediation` 摘要（责任方、动作、话术）
- 关联 `script_ref`（若有）

### 3.3 技能约束（写入各 SKILL）

- ✅ 读 `references/rules/{skill}.md` 了解规则
- ✅ `audit_cli.py list-rules --skill {tender|standalone|cross}`
- ❌ 不得读 `config/audit_rules.yaml`
- ❌ 不得读 `scripts/*.py` 源码

---

## 4. 薄封装 CLI：`scripts/audit_cli.py`

Agent 唯一允许的脚本入口（`prepare` 等底层能力均通过此 CLI 暴露）。

| 子命令 | 参数要点 | 封装目标 |
|--------|----------|----------|
| `prepare` | `--project-dir` | `project_pipeline.py prepare` |
| `paths` | `--workspace` | `workspace.py resolve` → JSON |
| `ocr-check` | 无 | `image_ocr.py --check` |
| `list-rules` | `--skill tender\|standalone\|cross` | 读 config，输出 rule_id + category + risk_point |
| `search` | `--workspace --rule ID --doc tender\|bid` | `chunk_indexer.py search` |
| `checkpoint save` | `--dir --category --json` | `checkpoint.save_checkpoint` |
| `checkpoint list-done` | `--dir` | 已完成的 category 列表 |
| `build-report` | `--workspace --type tender\|bid` | `report_builder.py` |
| `build-summary` | `--workspace` | `summary_builder.py` |

### 4.1 `references/tooling.md`

- 各子命令完整签名、示例、输出 JSON 字段说明
- checkpoint 条目必填字段：`location`、`source_excerpt`、`identification`、`verdict`、`suggestion`
- 标书 fail/manual 额外字段：`responsible`、`action`、`script`（由 CLI 或技能说明如何从规则引用获取）

### 4.2 各 SKILL 自包含（B）

每个 SKILL.md 在对应步骤内写出**该技能所需的** `audit_cli` 命令块（允许与 tooling.md 重复），确保单独执行子技能时不依赖读其他文件。

### 4.3 Agent 硬约束

> 执行审核时禁止读取 `scripts/` 下 Python 源码。仅调用 `audit_cli.py` 及 `references/` 内文档。CLI 报错时将输出原文反馈用户，不通过读源码排错。

---

## 5. 法务综述：`outputs/review-summary.md`

### 5.1 定位

面向**法务审核员**的一体化解读报告，可独立阅读，并链接三份明细报告。

### 5.2 文档结构

```markdown
# 标书招标审核综述

## 1. 项目信息
## 2. 审核范围
## 3. 结论统计
## 4. 不符合项解读
## 5. 需人工确认项解读
## 6. 对照审核要点
## 7. 详细报告索引
```

### 5.3 各节内容

| 节 | 生成方式 | 内容 |
|----|----------|------|
| §1 项目信息 | 脚本 | `key-info.md` frontmatter + `manifest.json`（项目名、编号、开标日、文件路径） |
| §2 审核范围 | 脚本 | 三阶段是否执行、各阶段规则条数 |
| §3 结论统计 | 脚本 | 招标/标书独立/标书对照的 pass、fail、manual 计数表 |
| §4 不符合项解读 | 脚本骨架 + **Agent 撰写** | 每项含 rule_id、风险点、识别说明、规则依据、建议、location、source_excerpt；Agent 补充法务解读段落 |
| §5 需人工确认项解读 | 脚本骨架 + **Agent 撰写** | 同上，强调证照、扫描件、口径矛盾等待核实项 |
| §6 对照审核要点 | **Agent 撰写** | 招标要求 vs 标书响应的关键差异摘要 |
| §7 详细报告索引 | 脚本 | 相对路径链接三份明细报告 |

### 5.4 生成流程（`tender-review` 最后一步）

1. 三份子技能完成且 checkpoint 就绪
2. `audit_cli.py build-summary --workspace "$WS"` → 写入 §1–§3、§7 及 §4–§5 结构化清单
3. Agent 按 SKILL 要求补充 §4–§6 解读段落后保存
4. `record_skill_run(ws, 'tender-review-summary')` 或纳入 `tender-review` 技能记录

### 5.5 新模块 `scripts/summary_builder.py`

- 输入：`workspace` 路径
- 读取：`checkpoint/tender-doc/`、`bid-standalone/`、`bid-cross/`、`outputs/key-info.md`、`manifest.json`
- 输出：`outputs/review-summary.md`（含待 Agent 填写的 `<!-- INTERPRET: ... -->` 占位或明确「待补充」小节标题）

---

## 6. 技能文件改动清单

| 文件 | 改动 |
|------|------|
| `tender-review/SKILL.md` | 增加 tooling 引用、综述步骤、禁止读源码、输出加 `review-summary.md` |
| `tender-doc-audit/SKILL.md` | `audit_cli` 命令；规则读 `references/rules/tender-doc-audit.md` |
| `tender-key-info-extract/SKILL.md` | `audit_cli` 命令 |
| `bid-audit/SKILL.md` | 分章报告说明；去掉 audit_mode 列；`audit_cli` 命令 |
| `references/tooling.md` | 新建 |
| `references/rules/*` | 由 `build_rule_references.py` 生成 |
| `report_builder.py` | 分章渲染 bid 报告；extended 9 列 |
| `summary_builder.py` | 新建 |
| `audit_cli.py` | 新建 |
| `build_rule_references.py` | 新建 |
| `README.md` | 更新输出列表与维护说明 |
| examples.md（各技能） | 同步示例报告格式 |

### 6.1 废弃/降级

- `scripts/run_wuxi_audit.py`：标为开发参考，不作为技能工作流；技能不得调用
- Agent 不得依赖 README 中的底层 `scripts/*.py` 直接调用（用户/维护者仍可手动使用）

---

## 7. 工作区 outputs 目录（更新后）

```
outputs/
├── tender-audit-report.md
├── key-info.md
├── bid-audit-report.md      # 分章，无「审核模式」列
└── review-summary.md        # 新增：法务综述
```

---

## 8. 不在本次范围

- OCR / docx 解析内核改造
- 将 Agent 判定逻辑硬编码进批量脚本
- 修改 `audit_rules.yaml` 字段 schema
- 可视化 UI 或 Canvas 报告

---

## 9. 验收标准

1. 执行 `tender-review` 后，`bid-audit-report.md` 含「一、独立审核」「二、对照审核」两章，**无**「审核模式」列
2. 仅按 SKILL 文档操作即可完成审核，全程**未**读取 `scripts/*.py`
3. `references/rules/` 与 `config/audit_rules.yaml` 经 `build_rule_references.py` 同步一致
4. `outputs/review-summary.md` 存在，含统计表、fail/manual 清单及 Agent 撰写的解读段落
5. `pytest` 全部通过

---

## 10. 实现顺序建议

1. `report_builder.py` 分章 + 去列 + 测试
2. `build_rule_references.py` + 首次生成 `references/rules/`
3. `audit_cli.py` + `references/tooling.md`
4. 更新四个 SKILL.md（及 `.qoder` 镜像）
5. `summary_builder.py` + `build-summary` 子命令
6. `tender-review` 增加综述步骤
7. README 与 examples 同步
