$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$dest = Join-Path $env:USERPROFILE ".yuejian\plugins\yuejian-specialty"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Recurse -Force (Join-Path $here "*") $dest
Write-Host "Installed optional YueJian plugin to $dest"
Write-Host "Set YJ_YUEJIAN_MODEL_PATH and YJ_YUEJIAN_DATA_CONTRACT explicitly before enabling."
