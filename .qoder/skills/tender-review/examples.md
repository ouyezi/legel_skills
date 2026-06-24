# 示例：项目目录一体化审核

用户说：

```
请审核 wuxi 文件夹里的招标文件和标书
```

执行 `tender-review` 技能即可，无需编写任何脚本。

```bash
CLI() { .venv/bin/python scripts/audit_cli.py "$@"; }
WS=$(CLI prepare --project-dir wuxi --print-field workspace)
# 按技能步骤完成招标审核、关键信息、标书审核、综述
```

交付：`outputs/` 下四份 Markdown 报告。
