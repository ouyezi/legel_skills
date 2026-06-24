# 审核规则引用

Agent 执行审核时**只读**本目录下的 markdown，**不得**直接读取 `../config/` 下 YAML。

维护者更新 `references/config/audit_rules.yaml` 后运行：

```bash
.venv/bin/python scripts/build_rule_references.py
```

| 文件 | 适用技能 |
|------|----------|
| `tender-doc-audit.md` | 招标文件审核 |
| `bid-standalone.md` | 标书独立审核 |
| `bid-cross.md` | 标书对照审核 |
