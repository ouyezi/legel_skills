# 标书审核四技能设计文档

**日期**: 2026-06-23  
**状态**: 已批准  
**范围**: 为招标文件与标书审核创建 4 个 Cursor Agent Skills

---

## 1. 背景与目标

基于法务标书审核规则，构建 4 个可复用的 Agent 技能，覆盖招标文件审核、关键信息提取、标书独立审核、招标-标书对照审核。

### 核心约束

| 约束 | 设计应对 |
|------|----------|
| 招标文件/标书体积大 | docx 解析脚本 + 索引检索，Agent 永不整篇读入 |
| 执行时间长 | 按风险类别 checkpoint，支持断点续跑 |
| 节约 token | 规则驱动片段检索，每次上下文 < 4K tokens |
| 图片信息 | 嵌入图片 OCR，结果写入 index |
| **规则不引用原始 docx** | 审核规则与售后政策在技能构建时从 docx **一次性提取并固化**，运行时只读技能内 YAML/MD |

### 重要原则：内容固化，不引用源 docx

项目中的 `标书审核梳理.docx` 和 `东方福利网售后政策.docx` 是**规则来源**，不是运行时依赖：

- 技能实现阶段：用脚本从 docx 提取内容 → 写入技能目录下的结构化文件
- 审核运行时：Agent 只读取技能内 `config/`、`references/` 下的固化文件
- 用户提交的招标/标书 docx 是审核对象，与规则源 docx 无关

```
[构建时]  标书审核梳理.docx  ──提取──▶  config/audit_rules.yaml
          东方福利网售后政策.docx ──提取──▶  references/after-sales-policy.yaml

[运行时]  用户招标/标书.docx  ──解析──▶  index.json  ──▶  Agent 审核  ──▶  报告
          技能内固化规则 YAML  ──────────────────────────────┘
```

---

## 2. 四个技能职责

### 技能 1：`tender-doc-audit`（招标文件审核）

| 项 | 说明 |
|----|------|
| **输入** | 用户提供的招标文件 `.docx` |
| **输出** | `tender-audit-report.md`（Markdown 表格） |
| **职责** | 从招标文件中识别本次招标需关注的审核要点：投标有效期要求、保证金、代理服务费、主体资格门槛、合同模板、售后/账期/税务等特殊要求 |
| **不做什么** | 不审核标书；不加载规则源 docx |

### 技能 2：`tender-key-info-extract`（关键信息提取）

| 项 | 说明 |
|----|------|
| **输入** | 用户招标文件 `.docx`；技能 1 报告（可选） |
| **输出** | `key-info.md`（YAML frontmatter + Markdown 正文） |
| **职责** | 提取结构化关键信息，供技能 4 对照审核引用 |
| **典型字段** | `bid_validity_days`、`opening_date`、`entity_requirement`、`deposit_required`、`payment_terms`、`tax_clauses`、`after_sales_requirements`、`contract_template_present` 等 |

### 技能 3：`bid-standalone-audit`（标书独立审核）

| 项 | 说明 |
|----|------|
| **输入** | 用户标书 `.docx` |
| **输出** | `bid-standalone-report.md` |
| **职责** | 不依赖招标文件即可完成的审核 |
| **规则来源** | `config/audit_rules.yaml`（`skill: standalone`）+ `references/after-sales-policy.yaml`（售后比对） |

**归属技能 3 的规则类别**（来自标书审核梳理）：

- 二、主体与资格：主体名称不一致、营业执照提示、法人身份证打码、资质/授权书过期、案例发票脱敏
- 三、技术与服务承诺：兜底条款缺失、绝对化价格/增值服务承诺、保险产品、星巴克、卡券 36 月、补差路径、客服超政策、售后超政策、剩余保质期、物流非常规
- 四、财务：空白报价单、账期/保证金/保函、税务条款（标书侧）
- 六、文件格式：空白页、错别字、目录页码
- 七、销售个人承诺：材料真实性、廉洁、保密

### 技能 4：`bid-cross-audit`（招标-标书对照审核）

| 项 | 说明 |
|----|------|
| **输入** | 用户标书 `.docx` + `key-info.md`（技能 2 产出） |
| **输出** | `bid-cross-report.md` |
| **职责** | 需对照招标文件要求的审核 |
| **规则来源** | `config/audit_rules.yaml`（`skill: cross`）+ `key-info.md` + `references/after-sales-policy.yaml` |

**归属技能 4 的规则类别**：

- 一、程序与时效：有效期一致性、超 90 天、有效期缺失、投标保证金承诺、招标代理服务费承诺
- 二、主体与资格：应标主体资格（招标要求独立法人 vs 标书分公司）
- 三、技术与服务：招标要求的售后/保质期 vs 标书承诺
- 四、财务：招标侧账期/税务要求 vs 标书响应
- 五、合同风险：招标文件含合同模板时的处理指引

---

## 3. 技能目录结构

```
legel_skills/
├── .cursor/skills/
│   ├── tender-doc-audit/
│   │   ├── SKILL.md
│   │   └── examples.md
│   ├── tender-key-info-extract/
│   │   ├── SKILL.md
│   │   └── examples.md
│   ├── bid-standalone-audit/
│   │   ├── SKILL.md
│   │   └── examples.md
│   └── bid-cross-audit/
│       ├── SKILL.md
│       └── examples.md
├── scripts/                          # 4 技能共用
│   ├── docx_parser.py                # 解析用户提交的 docx
│   ├── image_ocr.py                  # 嵌入图片 OCR
│   ├── chunk_indexer.py              # 生成/检索 index.json
│   └── report_builder.py             # 合并结果为 Markdown 表格
├── config/
│   └── audit_rules.yaml              # 从标书审核梳理.docx 提取固化
├── references/
│   └── after-sales-policy.yaml       # 从东方福利网售后政策.docx 提取固化
└── docs/superpowers/specs/
    └── 2026-06-23-tender-bid-audit-skills-design.md
```

### 构建时专用脚本（不进入审核运行时路径）

```
scripts/build/
├── extract_audit_rules.py            # docx → audit_rules.yaml
└── extract_after_sales_policy.py     # docx → after-sales-policy.yaml
```

当法务更新规则 docx 时，重新运行 build 脚本刷新 `config/` 和 `references/`，再提交版本更新。

---

## 4. 固化规则文件格式

### 4.1 `config/audit_rules.yaml`

每条规则结构：

```yaml
- id: validity_consistency
  category: 程序与时效类风险
  risk_point: 有效期一致性
  skill: cross                    # standalone | cross | tender
  identification:                 # 标书/招标文件识别特征
    keywords: [投标有效期, 报价有效期, 授权有效期]
    patterns: []
  output_pass: "与招标文件要求保持一致，无需审批。"
  output_fail: "..."              # 标准法务话术（原文）
  basis: 法务审核规则
  retrieval:                      # token 节约：片段检索配置
    tender_keywords: [投标有效期, 报价有效期]
    bid_keywords: [投标有效期, 响应有效期, 报价有效期]
```

### 4.2 `references/after-sales-policy.yaml`

从售后政策 docx 提取，按品类结构化：

```yaml
categories:
  - name: 家电百货
    scenarios:
      - issue: 性能问题
        windows:
          - period: "签收后7天内"
            remedy: 退换货，运费我司承担
          - period: "签收后15天内"
            remedy: 换货，运费我司承担
  - name: 食品生鲜水果
    scenarios: [...]
  - name: 蛋糕类商品
    scenarios: [...]
  - name: 年节礼包
    scenarios: [...]
```

### 4.3 内嵌公司政策常量（硬编码在 audit_rules.yaml）

无需外部文件的规则，直接在规则条目中定义阈值：

| 规则 | 阈值 |
|------|------|
| 有效期超 90 天 | `max_days: 90` |
| 卡券有效期 | `max_months: 36` |
| 补差路径 | `allowed: [微信, 支付宝]` |
| 客服响应 | `normal: 12h, vip: 24h, hours: 09:00-21:00` |
| 剩余保质期 | `domestic: 2/3, imported: 1/2` |

### 4.4 钉盘类提示（仅话术，不做自动比对）

营业执照、资质证书等规则只输出 `标书审核梳理.docx` 中的标准话术，不加载钉盘文件。

---

## 5. 运行时架构（方案 A）

```
用户 docx
    │
    ▼
docx_parser.py + image_ocr.py
    │
    ▼
index.json（段落、表格、页码、OCR 文本）
    │
    ▼
Agent 读取 audit_rules.yaml（按 category 分批）
    │
    ├── chunk_indexer 检索相关片段（每条规则 3-5 段）
    ├── 售后规则额外加载 after-sales-policy.yaml 摘要
    └── 对照规则额外加载 key-info.md（技能 4）
    │
    ▼
逐条判定 → checkpoint/{category}.json
    │
    ▼
report_builder.py → Markdown 表格报告
```

### Token 节约

1. Agent 每次只处理 1 条规则 + 检索到的片段
2. `after-sales-policy.yaml` 按品类按需加载，不全量注入
3. 技能 2 的 `key-info.md` 替代技能 4 重复解析招标文件

### 长时执行与断点

1. 按 7 大类顺序执行
2. 每类完成写入 `checkpoint/{skill}/{category}.json`
3. SKILL.md 指导 Agent 启动时检查 checkpoint，跳过已完成类
4. 未完成项标记 `⏳ 待人工复核`

### 图片处理

1. `docx_parser.py` 提取嵌入图片到临时目录
2. `image_ocr.py` 对证照、合同、发票扫描件 OCR
3. OCR 结果附页码写入 `index.json`
4. 规则检索时图片 OCR 文本与段落文本同等检索

---

## 6. 审核报告格式

所有技能输出统一 Markdown 表格：

```markdown
| 风险点 | 识别特征 | 审核结论 | 建议输出 | 页码 | 依据 |
|--------|----------|----------|----------|------|------|
| 有效期一致性 | 招标要求90天，标书填写120天 | ❌ 不符合 | 请退回销售同事修改... | 招标p.5 / 标书p.12 | 法务审核规则 |
| 格式检查 | 目录页码与正文一致 | ✅ 通过 | 与招标文件要求保持一致，无需审批。 | 标书p.2 | 法务审核规则 |
```

状态列：`✅ 通过` | `❌ 不符合` | `⚠️ 需人工确认` | `⏳ 待人工复核`

---

## 7. 技能 2 关键信息文件格式

`key-info.md` 示例：

```markdown
---
tender_file: "某项目招标文件.docx"
extracted_at: "2026-06-23T10:00:00"
opening_date: "2026-07-15"
bid_validity_days: 90
entity_requirement: "独立法人资格"
deposit_required: true
deposit_amount: "50000元"
after_sales_requirements: "7天无理由退换货，15天质量问题换货"
contract_template_present: true
tax_clauses: ["增值税专票6%", "开票类目：信息技术服务"]
---

## 招标关键要求摘要

（Markdown 正文：各要求的原文摘录 + 页码引用）
```

---

## 8. 售后政策审核逻辑

### 技能 3（标书侧）

1. 检索标书中售后/退换货/质保/赔付相关段落
2. 加载 `after-sales-policy.yaml` 对应品类标准
3. 比对维度：时效窗口、赔付比例/上限（福豆）、运费承担方、服务类型
4. 标书承诺严于公司政策 → 输出标准话术

### 技能 4（招标要求侧）

1. 从 `key-info.md` 读取招标售后要求
2. 与 `after-sales-policy.yaml` 比对
3. 招标要求超出公司政策 → 输出标准话术

---

## 9. 技能 SKILL.md 共同模式

每个 SKILL.md 遵循统一工作流：

1. **预处理**：运行 `docx_parser.py` + `image_ocr.py` + `chunk_indexer.py`
2. **检查断点**：读取 `checkpoint/` 跳过已完成类别
3. **逐类审核**：按 `audit_rules.yaml` 中 `skill` 字段过滤本技能规则
4. **片段检索**：`chunk_indexer search --rule <id>`
5. **判定输出**：写入 checkpoint
6. **生成报告**：`report_builder.py`

`disable-model-invocation: true`（显式调用才加载）

---

## 10. 不在范围内

- 不自动访问钉盘下载/比对营业执照、资质证书
- 不将 `标书审核梳理.docx` 或 `东方福利网售后政策.docx` 作为运行时输入
- 不做 VP/Andy 审批流程集成（仅输出需审批提示话术）
- 不做多格式输入（首期仅 `.docx`）

---

## 11. 测试计划

| 测试项 | 方法 |
|--------|------|
| 规则提取完整性 | build 脚本输出规则数 = docx 中风险点数 |
| 大文件解析 | 100+ 页 docx 生成 index 且页码正确 |
| 图片 OCR | 含证照扫描件的标书能检索到 OCR 文本 |
| Token 用量 | 单条规则审核上下文 < 4K tokens |
| 断点续跑 | 中断后重启跳过已完成类别 |
| 售后比对 | 标书承诺 30 天退换 vs 公司 15 天 → 正确告警 |
| 技能隔离 | 技能 3 不读取招标文件；技能 4 必须读取 key-info.md |

---

## 12. 后续步骤

1. ~~设计确认~~（已完成）
2. 用户审阅本 spec
3. 调用 `writing-plans` 技能生成实现计划
4. 实现：build 脚本提取规则 → 创建 4 技能 + 运行时脚本
