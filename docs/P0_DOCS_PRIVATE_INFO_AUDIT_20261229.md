# P0 历史文档内部路径与私人信息审查（2026-12-29）

只读审查，不重写 Git 历史。

## 汇总

| 模式 | 命中数 |
|---|---:|
| `server_ip` | 2 |
| `server_path` | 41 |
| `windows_user_path` | 17 |
| `email` | 9 |
| `private_key_marker` | 1 |
| `token_like` | 13 |

命中文件 42 个；分类：`{"docs_historical": {"files": 35, "matches": 61}, "source_or_config": {"files": 5, "matches": 11}, "tests": {"files": 2, "matches": 11}}`。

## 结论与处理

- 历史 `docs/e2e_*`、`docs/REAL_RUN*`、`docs/BUILD_ENVIRONMENT.md` 等含旧服务器绝对路径/账户信息，属于私有研究记录，不能直接进入公开导出。
- 未改写历史，也未删除这些记录；公开导出前应迁移到私有仓或替换为占位符/本地配置。
- Agent 源码与配置另行检查；源码中不应硬编码服务器路径或私有模型配置。

完整文件清单与 SHA256 见同目录 `P0_DOCS_PRIVATE_INFO_AUDIT_20261229.json`。
