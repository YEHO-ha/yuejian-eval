# P11 installer (Windows PowerShell)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$wheel = Get-ChildItem (Join-Path $root "dist_p11") -Filter "yuejian_eval-0.8.0rc1-*.whl" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $wheel) { throw "未找到 dist_p11/yuejian_eval-0.8.0rc1-*.whl；请先在仓库根目录构建候选 wheel。" }
Write-Host "Installing $($wheel.FullName)"
python -m pip install --force-reinstall $wheel.FullName
Write-Host "Done. Run: yuejian-agent --version"
