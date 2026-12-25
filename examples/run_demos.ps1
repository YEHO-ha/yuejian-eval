# Run all offline demos -> examples/_out/ (Windows PowerShell)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
& $py (Join-Path $here "run_demos.py")
