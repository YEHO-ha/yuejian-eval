$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Resolve-Path (Join-Path $here "..\..")
$wheel = Get-ChildItem (Join-Path $root "dist_p12") -Filter "yuejian_eval-1.0.0b1-*.whl" | Select-Object -First 1
if (-not $wheel) { throw "P12 wheel not found under dist_p12" }
python -m pip install "numpy>=1.23"
python -m pip install --force-reinstall --no-deps $wheel.FullName
Write-Host "Installed $($wheel.Name). Run: python examples\p12_trial\run_trial.py --out-dir trial_out"
