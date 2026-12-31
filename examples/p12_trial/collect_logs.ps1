param([string]$OutDir = "trial_logs")
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
python --version *> (Join-Path $OutDir "python_version.txt")
python -m pip show yuejian-eval *> (Join-Path $OutDir "pip_show.txt")
if (Test-Path "trial_out/trial_result.json") { Copy-Item "trial_out/trial_result.json" $OutDir }
Write-Host "Safe logs copied to $OutDir. Review before sharing; do not add credentials or private data."
