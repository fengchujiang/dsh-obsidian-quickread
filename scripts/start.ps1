# Start the backend manually (dev convenience; production lifecycle is owned by
# the Cordis plugin host half). ASCII-only on purpose.
#Requires -Version 5.1
param([int]$Port = 8790)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot 'python-backend'
$Pythonw = Join-Path $BackendDir '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $Pythonw)) { throw 'venv missing: run scripts\install.ps1 first' }

$existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($existing) {
  Write-Host ("Port " + $Port + " already served by PID " + $existing.OwningProcess + " - backend likely running, skip.")
  exit 0
}
Start-Process -FilePath $Pythonw `
  -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$Port") `
  -WorkingDirectory $BackendDir -WindowStyle Hidden
Write-Host ("Backend started: http://127.0.0.1:" + $Port + " (log: python-backend\data\logs\backend.log)")
