# Collect P11 trial logs without secrets, weights or raw datasets.
param([string]$Out = ".\logs")
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force $Out | Out-Null
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
try { yuejian-agent --version 2>&1 | Out-File -Encoding utf8 (Join-Path $Out "version.txt") } catch { $_ | Out-File -Encoding utf8 (Join-Path $Out "version.log") }
try { yuejian-agent doctor 2>&1 | Out-File -Encoding utf8 (Join-Path $Out "doctor.txt") } catch { $_ | Out-File -Encoding utf8 (Join-Path $Out "doctor.log") }
foreach ($name in @("run.json", "metrics.json", "report.md")) {
  Get-ChildItem -Path (Join-Path $root "runs") -Recurse -Filter $name -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch '\.safetensors|\.bin|\.pth|\.key' } |
    ForEach-Object { Copy-Item $_.FullName (Join-Path $Out ($_.Directory.Name + "_" + $_.Name)) -Force }
}
Write-Host "Collected text logs into $Out. Review before sharing; never include credentials."
