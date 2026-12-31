# P16 可选专项插件教程

适用版本：`1.0.0b4`
定位：可选专项插件，默认关闭、独立安装、无内部路径依赖；不是三核心工作台的必需组件。

## 1. 原则

- 插件不随主包强制启用；主包 `yuejian_eval` 不依赖插件目录。
- 插件必须走 allow-list 子环境，不继承完整父进程环境变量。
- 插件执行需显式授权，不是“装了就自动跑”。
- 插件不能把内部服务器路径、凭证、真实数据写进包内。

## 2. 安装/启用

1. 独立目录安装插件包（示例 `examples/yuejian_plugin`）。
2. 在 Studio 「插件」页查看状态；默认关闭。
3. 需要执行时在本地 trust-store 或配置中显式 `approved: true` / `allow_execution=True`。
4. 插件 worker 独立进程运行，带超时与 POSIX 资源限制；失败会显示为插件错误，不冒充主流程成功。

## 3. 开发最小接口

- 插件入口声明名称、版本、输入/输出 schema。
- 只使用 allow-list 环境变量；不得读取主进程全部 env。
- 不硬编码 `C:\Users\...`、`/data/audio/...`、内部 IP。
- 不把 SHA256 当沙箱；哈希只证明文件身份。

## 4. 测试

```powershell
python -m unittest -q test_p14_plugin test_p15_yuejian_plugin
```

真实插件验收需在授权环境独立安装，不把示例运行写成真实第三方插件已安全隔离的证明。
