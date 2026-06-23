# 示例：关键信息提取

## 调用

```
请使用 tender-key-info-extract 技能从招标文件提取关键信息：/path/to/招标文件.docx
```

## 预期 key-info.md 片段

```markdown
---
tender_file: "某项目招标文件.docx"
opening_date: "2026-07-15"
bid_validity_days: 90
deposit_required: true
deposit_amount: "50000元"
---

## 招标关键要求摘要

- **bid_validity_days**（p.5）：投标有效期为90天
- **deposit_required**（p.12）：投标人须缴纳投标保证金人民币伍万元整
```
