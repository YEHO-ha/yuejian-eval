# P11 真人试用包（独立处理）

状态：`BLOCKED_NO_REAL_PARTICIPANT`。本目录只准备试用材料，不伪造任何参与者、问卷答案或日志。
只有真实参与者完成三个任务并提交带时间戳的日志/问卷后，才可把状态改为 `COMPLETED`。

## 目录

- `README.md`：本说明
- `QUICKSTART.md`：首次安装和第一条命令
- `TASKS.md`：三个真实操作任务
- `feedback_survey.md`：反馈问卷（参与者填写）
- `LOG_COLLECTION.md`：日志收集说明
- `install.ps1` / `install.sh`：安装候选 wheel
- `collect_logs.ps1`：收集本机日志（不收集密钥/模型权重/原始数据）
- `trial_packet.json`：三个可复核的文本案例（不是模型效果声明）

## 原则

1. 不使用 AI 模拟真人反馈。
2. 不把演示夹具结果写成真人试用结果。
3. 参与者可随时退出；日志和问卷只用于本试用。
4. 真实点云/模型文件不进入公共仓库或 wheel；试用时由参与者本地提供路径。
