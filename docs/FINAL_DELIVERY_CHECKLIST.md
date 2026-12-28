# 最终交付清单（FINAL_DELIVERY_CHECKLIST）

- 版本：`yuejian-eval 0.6.0rc1`
- 性质：RC7 质量审计 R2.1 内部试用候选；**不是正式公开 Release**
- 本地私有目录：`C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\_mvp_outside\rc7_release_final_r21`（独立目录，不覆盖 R2）
- 私有交付仓库：`https://github.com/YEHO-ha/yuejian-rc7-r21-delivery`（R2.1 独立 private 仓库，需成员权限；R2 的 `yuejian-rc7-r2-delivery` 保留不动）

## 一、发布溯源

| 环节 | 标识 |
|---|---|
| 源码仓库 | `https://github.com/YEHO-ha/yuejian-eval`（private 源码仓库） |
| 产品源码提交 | `eeb9f9b644c6f803a7a7a7e54852f14cafbe60be` |
| R2 源码 Tag（不移动） | `rc7-quality-audit-r2` |
| R2.1 审计 Tag | `rc7-quality-audit-r2.1` |
| R2 审计报告提交 | `950a2e544a9194096decf7419f3acb35788d4b94` |
| R2 发布门禁提交 | `49247a73d44994e44c88d46154768ee9737c9365` |
| R2.1 审计/门禁提交 | 见 R2.1 tag `rc7-quality-audit-r2.1` 指向的提交 |
| SHA 清单提交 | 本清单与 `RELEASE_SHA256.txt` 所在 R2.1 最终提交（tag `rc7-quality-audit-r2.1`） |
| Release Tag | `rc7-quality-audit-r2.1`（R2 tag 保持不动） |

## 二、交付内容

| 类别 | 内容 | 数量 |
|---|---|---:|
| 安装包 | `yuejian_eval-0.6.0rc1-py3-none-any.whl`（949,020 B，SHA256 `bf54350f...`） | 1 |
| 源码包 | `yuejian-eval-0.6.0rc1-source.zip` | 1 |
| 审计/交付文档 | `docs/*.md`（12 份核心 + 5 份 R2 + BUILD_ENVIRONMENT + 本清单 + SHA 报告） | 20 |
| 真实截图 | `screenshots/final_*.png` | 21 |
| `.gitattributes` | 固定 `* -text`，保证跨平台 LF/SHA 可复核 | 1 |
| SHA 清单 | `RELEASE_SHA256.txt`（自身不参与自身哈希） | 1 |

> 实际交付目录共 **45 个文件**；`RELEASE_SHA256.txt` 含 **44 条**清单条目，不包含自身。

## 三、独立校验方法

```bash
# 在交付目录内
sha256sum -c RELEASE_SHA256.txt
# 或 Windows PowerShell
Get-Content RELEASE_SHA256.txt | ForEach-Object {
  $h,$p = $_ -split '  ',2
  if ((Get-FileHash $p -Algorithm SHA256).Hash.ToLower() -ne $h) { Write-Error $p }
}
```

## 四、安装与运行

- Windows：`python -m venv .venv` → `.venv\Scripts\pip install yuejian_eval-0.6.0rc1-py3-none-any.whl --no-deps` → `.venv\Scripts\yuejian --version`
- Linux 严格隔离：`python3 -m venv --without-pip venv`，离线 bootstrap pip 后 `pip install --no-index --no-deps`；详见 `INSTALL_RECHECK_R2.md`
- Studio：`yuejian-studio` 或安装包内 `python -m yuejian_tools.studio_server --port 8820`
- 真实本地模型：设置 `YJ_MODEL_PYTHON` 指向含 torch 的 Python；本地三分类模型仍 BLOCKED。

## 五、不可宣称事项（保持 BLOCKED）

1. 本地三分类真实精度达标（无 checkpoint）。
2. OpenAI 兼容真实端点已验收（无 endpoint/key）。
3. 3 名真实人工试用（G3）已完成。
4. 粤语三态正式合格（仍未达标）。
5. 正式公开 Release / 公开发布 PASS（未获授权）。
