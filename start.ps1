# One-shot launcher for Windows PowerShell.
# If double-clicking does nothing, use start.bat instead (more reliable),
# or run:  powershell -ExecutionPolicy Bypass -File .\start.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Find-Python {
  foreach ($c in @("py -3.12", "py -3.11", "py -3.13", "py -3", "python")) {
    try {
      $parts = $c.Split(" ")
      & $parts[0] $parts[1..($parts.Length-1)] --version *> $null
      if ($LASTEXITCODE -eq 0) { return $c }
    } catch {}
  }
  return $null
}

$pycmd = Find-Python
if (-not $pycmd) {
  Write-Host "[ERROR] Python not found. Install Python 3.12 from https://www.python.org/downloads/ (tick 'Add to PATH')." -ForegroundColor Red
  Read-Host "Press Enter to exit"; exit 1
}
Write-Host "[setup] Using $pycmd"

# Self-heal a stale venv copied from another PC
if (Test-Path ".\.venv\Scripts\python.exe") {
  & ".\.venv\Scripts\python.exe" --version *> $null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "[setup] Broken .venv detected, recreating..."
    Remove-Item -Recurse -Force .\.venv
  }
}

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
  Write-Host "[setup] Creating virtual environment ..."
  $parts = $pycmd.Split(" ")
  & $parts[0] $parts[1..($parts.Length-1)] -m venv .venv
}

$py = ".\.venv\Scripts\python.exe"
Write-Host "[setup] Installing dependencies ..."
& $py -m pip install --upgrade pip
& $py -m pip install -r backend\requirements.txt

Write-Host "[run] Starting MediAssist on http://127.0.0.1:8000/ ..."
& $py run.py --open
