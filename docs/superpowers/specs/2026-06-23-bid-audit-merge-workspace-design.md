# 标书审核技能合并与工作区改造设计

**日期**: 2026-06-23  
**状态**: 已实现  
**范围**: 合并标书审核技能、引入共享工作区、固化法务审核指南知识、扩展应对措施输出  
**前置文档**: [2026-06-23-tender-bid-audit-skills-design.md](./2026-06-23-tender-bid-audit-skills-design.md)

---

## 1. 背景与动机

当前实现存在以下问题：

| 问题 | 影响 |
|------|------|
| `bid-standalone-audit` 与 `bid-cross-audit` 工作流高度重复 | 维护成本高，标书 docx 可能被重复解析 |
| 中间文件散落在项目根目录 `checkpoint/` 与 `/tmp/` | 多技能串联时路径不一致，难以断点续跑 |
| `audit_rules.yaml` 仅有 `output_fail` 话术片段 | 缺少责任方、待办动作的结构化输出 |
| 法务审核指南中的确认同事表、标准话术未固化 | Agent 无法按指南给出完整应对措施 |

### 目标

1. 将两个标书审核技能合并为单一 `bid-audit` 技能
2. 全部 4 个技能共享统一工作区，中间产物集中管理
3. 从 `【标书、销售相关】法务审核指南.docx`「二、标书」部分提取知识并固化
4. 审核报告新增「责任方」「应对措施」「参考话术」列

### 已确认决策

| 决策项 | 选择 |
|--------|------|
| 合并触发方式 | 单一 `bid-audit`：有 `key-info.md` 时自动跑对照审核，否则仅独立审核 |
| 工作区范围 | 全部 4 技能（`tender-doc-audit`、`tender-key-info-extract`、`bid-audit`）共享 |
| 指南纳入范围 | 仅「二、标书」部分，不含「一、销售相关（单方盖章文件）」 |
| 应对措施呈现 | 在现有报告表格中新增列 |

---

## 2. 共享工作区

### 2.1 目录命名

```
workspaces/tender-review/{basename_hash8}-{YYYYMMDD}/
```

- `basename_hash8`：主输入文件名（无扩展名）SHA256 前 8 位
  - 有招标文件时：以招标文件名为基准
  - 仅标书无招标时：以标书文件名为基准
- `YYYYMMDD`：工作区创建日期（本地时区）

示例：`workspaces/tender-review/a3f2b1c8-20260623/`

### 2.2 目录结构

```
workspaces/tender-review/{id}/
├── manifest.json              # 输入元数据、已执行技能、路径索引
├── tender/                    # 招标侧中间文件（无招标时可不存在）
│   ├── parsed.json
│   ├── ocr.json
│   ├── index.json
│   ├── images/
│   └── ocr-checkpoint/
├── bid/                       # 标书侧中间文件
│   ├── parsed.json
│   ├── ocr.json
│   ├── index.json
│   ├── images/
│   └── ocr-checkpoint/
├── outputs/                   # 面向用户的产出
│   ├── tender-audit-report.md
│   ├── key-info.md
│   └── bid-audit-report.md
└── checkpoint/                # 断点文件
    ├── tender-doc/
    ├── key-info/              # 可选：关键信息提取断点
    ├── bid-standalone/
    └── bid-cross/
```

### 2.3 manifest.json

```json
{
  "workspace_id": "a3f2b1c8-20260623",
  "tender_file": "/abs/path/某项目招标文件.docx",
  "tender_file_hash": "a3f2b1c8",
  "bid_file": "/abs/path/某项目标书.docx",
  "bid_file_hash": "b7e4d2f1",
  "created_at": "2026-06-23T10:00:00+08:00",
  "skills_run": ["tender-doc-audit", "tender-key-info-extract", "bid-audit"]
}
```

### 2.4 工作区生命周期

1. **创建**：第一个运行的技能（或显式 `workspace init`）根据输入文件名创建目录并写入 `manifest.json`
2. **查找**：后续技能通过以下方式定位已有工作区（优先级从高到低）：
   - 用户显式指定 `{WORKSPACE_DIR}`
   - 根据输入文件 hash 匹配 `workspaces/tender-review/` 下最近 manifest
3. **复用**：`tender-key-info-extract` 复用 `tender/` 下已有 index，不重复 OCR
4. **隔离**：不同招标/标书项目使用不同工作区，互不覆盖

### 2.5 新增脚本 `scripts/workspace.py`

| 子命令 | 用途 |
|--------|------|
| `init --tender PATH [--bid PATH]` | 创建工作区，返回绝对路径 |
| `find --tender PATH` 或 `find --bid PATH` | 查找已有工作区 |
| `resolve --workspace PATH` | 输出各子路径（tender/index、bid/index、outputs、checkpoint） |

所有 SKILL.md 和运行时脚本通过 `workspace.py resolve` 获取路径，**禁止**硬编码 `/tmp/` 或项目根目录 `checkpoint/`。

---

## 3. 技能合并：`bid-audit`

### 3.1 替代关系

| 旧技能 | 处置 |
|--------|------|
| `bid-standalone-audit` | 删除，由 `bid-audit` Phase 1 替代 |
| `bid-cross-audit` | 删除，由 `bid-audit` Phase 2 替代 |

同步更新 `.cursor/skills/`、`.qoder/skills/`、`README.md`。

### 3.2 技能定义

| 项 | 说明 |
|----|------|
| **名称** | `bid-audit` |
| **输入** | `{BID_DOCX}`；`{KEY_INFO_MD}` 可选，默认 `{WORKSPACE}/outputs/key-info.md` |
| **输出** | `{WORKSPACE}/outputs/bid-audit-report.md` |
| **断点** | `{WORKSPACE}/checkpoint/bid-standalone/` 与 `bid-cross/` |

### 3.3 执行流程

```
1. workspace resolve（创建或定位工作区）
2. OCR 就绪检查
3. 标书预处理（仅一次）→ bid/parsed.json → bid/ocr.json → bid/index.json
4. Phase 1 — 独立审核
   - 加载 audit_rules.yaml 中 skill: standalone 规则
   - 断点：checkpoint/bid-standalone/{category}.json
5. Phase 2 — 对照审核（条件执行）
   - 若 outputs/key-info.md 存在 → 加载 skill: cross 规则
   - 断点：checkpoint/bid-cross/{category}.json
   - 若不存在 → 跳过并在报告头部注明「未执行对照审核：缺少 key-info.md」
6. 合并两阶段 checkpoint → outputs/bid-audit-report.md
7. 呈现报告
```

### 3.4 预处理优化

标书 docx 只解析、OCR、建索引一次；Phase 1 与 Phase 2 共用 `bid/index.json`。

### 3.5 约束（继承并更新）

- Phase 1 **不得**读取招标文件或 `key-info.md`
- Phase 2 **必须**读取 `key-info.md`；**不得**读取原始招标 docx
- 规则读 `config/audit_rules.yaml`；售后比对读 `references/after-sales-policy.yaml`
- **不得**运行时读取 `标书审核梳理.docx`、`东方福利网售后政策.docx`、`【标书、销售相关】法务审核指南.docx`

---

## 4. 其他三技能工作区适配

### 4.1 `tender-doc-audit`

| 变更 | 说明 |
|------|------|
| 预处理输出 | `tender/parsed.json`、`tender/ocr.json`、`tender/index.json` |
| 断点 | `checkpoint/tender-doc/{category}.json` |
| 报告 | `outputs/tender-audit-report.md` |

### 4.2 `tender-key-info-extract`

| 变更 | 说明 |
|------|------|
| 预处理 | 复用 `tender/index.json`（已存在则跳过解析/OCR） |
| 输出 | `outputs/key-info.md` |
| 描述更新 | 供 `bid-audit` Phase 2 使用（原 `bid-cross-audit` 引用改为 `bid-audit`） |

### 4.3 典型流程

```
用户提交招标 docx
    │
    ▼ workspace init
    │
    ├─ tender-doc-audit ──────► outputs/tender-audit-report.md
    │
    ├─ tender-key-info-extract ► outputs/key-info.md
    │
    └─ bid-audit（标书 docx）
           ├─ Phase 1: standalone
           └─ Phase 2: cross（key-info 存在时）
                ──► outputs/bid-audit-report.md
```

---

## 5. 法务审核指南知识固化

### 5.1 原则

指南 `【标书、销售相关】法务审核指南.docx` 是**构建时规则来源**，不是运行时依赖。仅提取「二、标书」章节内容。

```
[构建时]  法务审核指南.docx（二、标书）
              ├── extract ──► config/escalation-contacts.yaml
              ├── extract ──► config/standard-scripts.yaml
              └── 映射合并 ──► config/audit_rules.yaml（remediation 字段）

[运行时]  Agent 只读 config/*.yaml，不读 docx
```

### 5.2 `config/escalation-contacts.yaml`

来源：指南 Table 0（关键词 → 确认同事 → 备注）

```yaml
contacts:
  - keyword: 售后政策
    contact: 刘洋
    notes: ""
  - keyword: 账期
    contact: 韩之笑
    notes: "常规账期：30日"
  - keyword: 税务条款
    contact: 汪中漪
    notes: ""
  # ... 共 14 项
```

### 5.3 `config/standard-scripts.yaml`

来源：指南 Table 1（场景 → 话术）

```yaml
scripts:
  bid_deposit:
    scene: 投标保证金/磋商保证金
    text: "请销售同事注意履约，并在流程中回复：..."
  entity_branch:
    scene: 独立主体
    text: "分公司不具备独立承担民事责任的能力，请销售同事与招标单位确认..."
  # ... 共 12 项
```

### 5.4 `audit_rules.yaml` 扩展字段

每条规则新增 `remediation` 块：

```yaml
- id: validity_over_90_days
  category: 一、程序与时效类风险
  risk_point: 有效期超过90天
  skill: cross
  # ... 现有字段保留 ...
  remediation:
    responsible: 销售同事
    escalate_to: VP
    action: 退回销售同事修改有效期，或提供 VP 邮件审批截图
    script_ref: null
    script: "投标有效期超过90天。请退回销售同事修改或要求其提供VP审批截图。"
```

字段说明：

| 字段 | 必填 | 说明 |
|------|------|------|
| `responsible` | 是 | 主责方：销售同事 / 财务同事 / 业务部门 / 法务 |
| `escalate_to` | 否 | 需征询的确认同事（来自 escalation-contacts） |
| `action` | 是 | 待办动作：退回修改 / 流程回复 / 发起合同预审 / 征询确认 等 |
| `script_ref` | 否 | 引用 `standard-scripts.yaml` 的 key |
| `script` | 否 | 内联话术；与 `script_ref` 二选一，优先 `script_ref` |

构建脚本 `scripts/build/extract_legal_guide.py` 负责：

1. 从指南 docx 提取两张表 → 两个 YAML
2. 将指南正文中的应对方案映射到 `audit_rules.yaml` 对应规则的 `remediation` 字段
3. 保留现有 `output_pass` / `output_fail` 以兼容，报告生成时优先使用 `remediation`

### 5.5 知识文件位置

按 Cursor Skill 最佳实践，知识放在项目级 `config/`，而非膨胀 SKILL.md：

```
legel_skills/
├── config/
│   ├── audit_rules.yaml           # 规则 + remediation
│   ├── escalation-contacts.yaml   # 确认同事表
│   └── standard-scripts.yaml      # 标准话术表
├── references/
│   └── after-sales-policy.yaml
└── .cursor/skills/bid-audit/
    ├── SKILL.md                   # 工作流指令（< 500 行）
    └── examples.md
```

SKILL.md 中通过 `script_ref` 按需加载话术，不全量注入。

---

## 6. 报告格式

### 6.1 表格列（扩展后）

```markdown
| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 页码 | 依据 | 审核模式 |
```

| 列 | 来源 |
|----|------|
| 风险点 ~ 依据 | 现有逻辑不变 |
| 责任方 | `remediation.responsible`；有 `escalate_to` 时显示为「销售同事 → 韩之笑」 |
| 应对措施 | `remediation.action` |
| 参考话术 | `remediation.script` 或 `standard-scripts.yaml[script_ref].text` |
| 审核模式 | `独立` 或 `对照` |

### 6.2 各结论状态的列填充

| verdict | 责任方 / 应对措施 / 参考话术 |
|---------|------------------------------|
| `pass` | 填 `—` 或 `output_pass` 简写 |
| `fail` | 填完整 remediation |
| `manual` | 填 remediation + 标注需人工确认 |
| `pending` | 填「待 OCR/信息不足」 |

### 6.3 checkpoint JSON 扩展

每条结果新增字段：

```json
{
  "rule_id": "validity_over_90_days",
  "risk_point": "有效期超过90天",
  "verdict": "fail",
  "suggestion": "...",
  "responsible": "销售同事",
  "escalate_to": "VP",
  "action": "退回销售同事修改有效期，或提供 VP 邮件审批截图",
  "script": "投标有效期超过90天。请退回...",
  "audit_mode": "cross"
}
```

### 6.4 `report_builder.py` 变更

- 接受 `--workspace` 参数，默认输出到 `outputs/`
- 支持合并多个 checkpoint 目录（`bid-standalone` + `bid-cross`）生成单一报告
- 渲染新增三列 + `审核模式` 列

---

## 7. 构建时脚本

| 脚本 | 输入 | 输出 |
|------|------|------|
| `scripts/build/extract_legal_guide.py` | `【标书、销售相关】法务审核指南.docx` | `escalation-contacts.yaml`、`standard-scripts.yaml`、更新 `audit_rules.yaml` remediation |
| `scripts/build/extract_audit_rules.py` | `标书审核梳理.docx` | `audit_rules.yaml`（基础规则，与 legal guide 合并） |
| `scripts/build/extract_after_sales_policy.py` | `东方福利网售后政策.docx` | `after-sales-policy.yaml` |

法务更新任一源 docx 后，重跑对应 build 脚本并提交。

---

## 8. 不在范围内

- 指南「一、销售相关（单方盖章文件）」及未来销售用印技能
- VP / Andy 审批流程系统集成（仅输出话术与审批提示）
- 钉盘自动下载/比对营业执照、资质证书
- 多格式输入（首期仍仅 `.docx`）

---

## 9. 测试计划

| 测试项 | 方法 |
|--------|------|
| 工作区创建与查找 | `workspace init` + `workspace find` 同文件返回同目录 |
| 招标 index 复用 | `tender-doc-audit` 后 `tender-key-info-extract` 不重复 OCR |
| bid-audit 仅独立 | 无 key-info 时只写 bid-standalone checkpoint，报告注明跳过对照 |
| bid-audit 完整 | 有 key-info 时两阶段均执行，单一报告含两种审核模式 |
| remediation 完整性 | 每条 fail 规则均有 responsible + action + script |
| 指南提取 | escalation-contacts 14 项、standard-scripts 12 项与 docx 一致 |
| 报告新列 | 表格 10 列渲染正确，pass 项不污染行动列 |
| 断点续跑 | 中断后重启跳过已完成 category |
| 旧技能清理 | README 与技能目录无 bid-standalone/cross 残留引用 |

---

## 10. 迁移说明

| 旧路径 | 新路径 |
|--------|--------|
| `/tmp/bid-parsed.json` | `{workspace}/bid/parsed.json` |
| `/tmp/bid.index.json` | `{workspace}/bid/index.json` |
| `checkpoint/bid-standalone/` | `{workspace}/checkpoint/bid-standalone/` |
| `checkpoint/bid-cross/` | `{workspace}/checkpoint/bid-cross/` |
| `bid-standalone-report.md` | `{workspace}/outputs/bid-audit-report.md`（合并） |
| `bid-cross-report.md` | 同上（合并为单一报告） |
| 项目根目录 `key-info.md` | `{workspace}/outputs/key-info.md` |

根目录下现有测试产物（`checkpoint/`、`bid-*-report.md`、`key-info.md`）不自动迁移；新流程从开始使用工作区。

---

## 11. 后续步骤

1. 用户审阅本 spec
2. 调用 `writing-plans` 生成实现计划
3. 实现：workspace 脚本 → 知识提取 → 合并技能 → 报告扩展 → 测试
