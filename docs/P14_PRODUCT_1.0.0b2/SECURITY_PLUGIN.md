# P14 插件与导入安全边界

## 导入

- 数据集/预测只接受 `.jsonl`、`.json`、`.csv`；单文件上限 `200 MB`。
- 别名只允许字母、数字、`_ - .` 与中日韩统一表意文字；拒绝 `/`、`..` 和路径穿越。
- 导入文件复制到用户工作区（默认 `~/.yuejian_eval`，可用 `YJ_WORKSPACE` 指定）；源文件只读，不修改。
- 数据集/预测不改写原文件；运行产物写入独立 `runs/` 目录。
- 导入记录包含 SHA256、行数、字段与角色映射；不保存凭证。

## 外部插件

- 插件在独立子进程中运行；父进程给子进程的环境变量改为**白名单**：
  - 允许：`PATH`、`SYSTEMROOT`、`WINDIR`、`TEMP`、`TMP`、`TMPDIR`、`COMSPEC`、`PATHEXT`、`NUMBER_OF_PROCESSORS`、`PROCESSOR_ARCHITECTURE`、`LANG`、`LC_ALL`、`HOME`、`USERPROFILE`；以及 `PYTHONIOENCODING`、受控 `PYTHONPATH`、`YJ_PLUGIN_ALLOW_NETWORK`。
  - 不继承：代理变量、`*_TOKEN`、`*_KEY`、`*_SECRET`、密码、云凭证等父进程环境。
- 插件仍需显式安装、默认关闭；插件能力边界不是操作系统级完整沙箱，不能防御恶意本地代码。
- 插件调用带超时与内存参数；超时/失败返回错误，不伪造结果。

## 网络

- 核心工作台不发起外部网络请求；兼容 API 模式必须显式授权，否则 `BLOCKED`。
- 本 P14 演示与验收全部本地 `127.0.0.1`。
- 软件包内不包含模型权重、RAGTruth 完整数据、内部服务器地址、账号或凭证。

## 发布门

- 公开发布 `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
- 没有真实参与者时人工试用 `BLOCKED_NO_REAL_PARTICIPANT`。
