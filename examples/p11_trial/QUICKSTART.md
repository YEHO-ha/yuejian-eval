# P11 快速入门

## Windows PowerShell

```powershell
Set-Location <解压后的 yuejian-eval 目录>
.\examples\p11_trial\install.ps1
yuejian-agent --version
yuejian-agent doctor
```

## Linux/macOS

```bash
cd <解压后的 yuejian-eval 目录>
bash examples/p11_trial/install.sh
yuejian-agent --version
yuejian-agent doctor
```

如果 `doctor` 报告 `OPTIONAL_OPEN3D` 或 `OPTIONAL_TORCH` 为 false，这是正常的：只有对应任务需要时才安装可选依赖。
不要为了通过 doctor 安装不需要的包。

## 第一条命令

```powershell
yuejian-agent plugins validate
```

它验证内置插件契约，不访问网络、不调用模型。看到 `"ok": true` 即可继续。
