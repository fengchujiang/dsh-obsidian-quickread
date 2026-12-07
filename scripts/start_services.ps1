# Obsidian QuickRead - service launcher (PowerShell, called by backend)
# Starts Obsidian / CLI bridge / Douyin resolver detached from the DSH process tree.
# ASCII-only to avoid PS 5.1 encoding issues.

$ErrorActionPreference = 'SilentlyContinue'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Py   = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
$Pyw  = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\pythonw.exe'
if (-not (Test-Path $Py))  { $Py  = 'python' }
if (-not (Test-Path $Pyw)) { $Pyw = 'pythonw' }

function Test-Port([int]$Port) {
  $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
  return [bool]$c
}

# 1) Obsidian
$obs = Get-Process Obsidian -ErrorAction SilentlyContinue
if (-not $obs) {
  $obsExe = Join-Path $env:LOCALAPPDATA 'Programs\Obsidian\Obsidian.exe'
  if (Test-Path $obsExe) {
    Start-Process -FilePath $obsExe
    Start-Sleep -Seconds 8
  }
}

# 2) CLI bridge
if (-not (Test-Port 8795)) {
  Start-Process -FilePath $Py `
    -ArgumentList @((Join-Path $Root 'scripts\bridge_cli.py'), '8795') `
    -WorkingDirectory (Join-Path $Root 'scripts') `
    -WindowStyle Hidden
}

# 3) Douyin resolver
if (-not (Test-Port 5560)) {
  Start-Process -FilePath $Pyw `
    -ArgumentList @((Join-Path $Root 'scripts\douyin_server.py')) `
    -WorkingDirectory (Join-Path $Root 'scripts') `
    -WindowStyle Hidden
}

# wait for ports
$deadline = (Get-Date).AddSeconds(35)
while ((Get-Date) -lt $deadline) {
  if ((Test-Port 8795) -and (Test-Port 5560)) { break }
  Start-Sleep -Milliseconds 600
}

$result = [ordered]@{
  bridge = (Test-Port 8795)
  douyin = (Test-Port 5560)
}
$result | ConvertTo-Json -Compress
