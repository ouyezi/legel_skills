# 示例：标书审核（bid-audit）

## 示例 1：仅独立审核（无招标文件）

```
请使用 bid-audit 技能审核标书：/path/to/标书.docx
```

工作区自动创建：`workspaces/tender-review/{hash}-{date}/`

预期：仅执行 Phase 1（standalone 规则），报告第二章显示「未执行对照审核：缺少 key-info.md」。

## 示例 2：完整审核（含对照）

先运行招标流程：

```
请使用 tender-doc-audit 审核招标文件：/path/to/招标文件.docx
请使用 tender-key-info-extract 提取关键信息：/path/to/招标文件.docx
```

再审核标书（同一工作区）：

```
请使用 bid-audit 技能审核标书：/path/to/标书.docx
```

预期：Phase 1 + Phase 2 均执行，报告分「一、独立审核」「二、对照审核」两章。

## 预期报告结构

```markdown
# 标书审核报告

## 一、独立审核

| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 目录位置 | 原文描述 |

## 二、对照审核

| 风险点 | 识别特征 | 审核结论 | 建议输出 | 责任方 | 应对措施 | 参考话术 | 目录位置 | 原文描述 |
```

（无「审核模式」列）
