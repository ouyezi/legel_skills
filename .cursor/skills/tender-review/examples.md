# 示例：项目目录一体化审核

## 用户说法

```
请审核 wuxi 文件夹里的招标文件和标书
```

## Agent 执行

```bash
# 1. 一键准备
.venv/bin/python scripts/project_pipeline.py prepare --project-dir wuxi

# 2. 从输出读取 workspace，依次调用 tender-doc-audit、tender-key-info-extract、bid-audit
```

## 输出

- `workspaces/tender-review/{hash}-{date}/outputs/tender-audit-report.md`
- `workspaces/tender-review/{hash}-{date}/outputs/key-info.md`
- `workspaces/tender-review/{hash}-{date}/outputs/bid-audit-report.md`

报告列：`目录位置`、`原文描述`（无 `依据` 列）。
