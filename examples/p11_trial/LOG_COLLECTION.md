# P11 日志收集说明

## 需要收集

- `yuejian-agent --version` 输出
- `yuejian-agent doctor` 输出
- 每个任务的命令、开始/结束时间、退出码、stdout/stderr
- 输出目录中的 `run.json`、`metrics.json`、报告路径

## 禁止收集

- 密码、token、API key、SSH 私钥
- 模型权重文件和原始受限数据集
- 未脱敏的个人身份信息

## Windows 一键收集

```powershell
.\examples\p11_trial\collect_logs.ps1 -Out .\logs
```

脚本只复制文本日志和建议的 JSON 文件；发现扩展名 `.safetensors`、`.bin`、`.pth`、`.key` 会跳过。
