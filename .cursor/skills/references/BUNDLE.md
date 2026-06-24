# 技能资源包（自包含）

本目录为 **tender-review 技能运行时数据**，与 `scripts/audit_cli.py` 配套使用。单独分发技能时，需连同本目录一起打包。

## 目录

| 路径 | 用途 | 谁读 |
|------|------|------|
| `config/audit_rules.yaml` | 审核规则（结构化） | 脚本内部 |
| `config/rule_search_keywords.yaml` | 规则检索关键词 | 脚本内部 |
| `config/standard-scripts.yaml` | 标准话术 | 脚本内部 |
| `config/escalation-contacts.yaml` | 升级联系人 | 脚本内部 |
| `after-sales-policy.yaml` | 售后政策 | 脚本 / 对照审核 |
| `rules/*.md` | 规则可读版 | **Agent** |
| `tooling.md` | 命令速查 | **Agent** |

## 维护

1. 从法务 docx 提取后写入 `config/`（见仓库 README）
2. 运行 `build_rule_references.py` 生成 `rules/*.md`
3. 若使用 Qoder（`.qoder/skills/`）：运行 `sync_skill_bundle.py` 将 `.cursor/skills/` 全量镜像过去

仓库根目录 `config/` 已废弃，请勿再改。
