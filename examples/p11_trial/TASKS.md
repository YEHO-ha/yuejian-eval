# P11 三个真实操作任务

> 任务必须在本机真实执行；记录命令、退出码、输出路径和时间。不要用 AI 代填结果。

## 任务 1：安装并自检

```powershell
yuejian-agent --version
yuejian-agent doctor
yuejian-agent plugins validate
```

验收：版本为 `0.8.0`，`doctor.ok` 为 true（可选依赖缺失不算失败），插件校验 `ok` 为 true。
日志：`logs/task1.txt`。

## 任务 2：加载一个第三方插件（不修改冻结引擎）

使用仓库内真实第三方插件 fixture（不是模拟模型）：

```powershell
$sha = (Get-FileHash examples\p11_plugins\example_metric_plugin.py -Algorithm SHA256).Hash.ToLower()
yuejian-agent plugins load --module examples\p11_plugins\example_metric_plugin.py --allowed-root examples\p11_plugins --sha256 $sha --kind metric
```

验收：输出 `loaded.id` 为 `p11_demo_exact_match`，`validation.ok` 为 true；
记录 SHA256，确认没有修改 `yuejian_eval.py`、`backends.py`、`span_backend.py`。
日志：`logs/task2.txt`。

## 任务 3：一次真实点云配准

先用官方 Open3D Demo 数据（真实 PCD，不是合成点云）：

```powershell
python scripts/fetch_pointcloud_data.py --what open3d
python scripts/build_open3d_demo_manifest.py --demo-dir data/p11_pointcloud/raw/open3d_demo --out data/p11_pointcloud/manifests/open3d_demo.jsonl
yuejian-agent pointcloud-run --manifest data/p11_pointcloud/manifests/open3d_demo.jsonl --out runs/p11_task3 --method icp --force
```

打开 `runs/p11_task3/visuals/index.html`，确认能看到配准前/后的真实点云投影。
验收：`status` 为 PASS；`inlier_ratio` 为数值（不是索引重合率）；报告注明 Open3D Demo 没有官方 ground truth，因此 `RRE/RTE` 为 N/A。
日志：`logs/task3.txt`；附 `run.json`、`metrics.json` 和视觉 HTML 的路径。
