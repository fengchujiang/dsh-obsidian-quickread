# Environment doctor: python / venv / deps / services / vault / Obsidian CLI.
# ASCII-only on purpose.
#Requires -Version 5.1
$ErrorActionPreference = 'Continue'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot 'python-backend'
$VenvPy = Join-Path $BackendDir '.venv\Scripts\python.exe'
$results = @()

function Add-Check($Name, $Ok, $Detail) {
    $script:results += [pscustomobject]@{ Check = $Name; Result = $(if ($Ok) { 'PASS' } else { 'FAIL' }); Detail = $Detail }
}

# 1. Python
$py = $null
foreach ($c in @((Get-Command python -ErrorAction SilentlyContinue).Source)) {
  if ($c -and (Test-Path $c)) { $py = $c; break }
}
if ($py) {
  $ver = (& $py --version 2>$null)
  Add-Check 'Python 3 available' $true ("$py ($ver)")
} else { Add-Check 'Python 3 available' $false 'python.exe not found' }

# 2. venv
$venvOk = Test-Path $VenvPy
Add-Check 'Backend venv' $venvOk $(if ($venvOk) { $VenvPy } else { 'missing - run scripts\install.ps1' })

# 3. Core deps
if ($venvOk) {
  $depOut = & $VenvPy -c "import fastapi, uvicorn, pydantic; print('ok')" 2>$null
  $depOk = "$depOut".Trim() -eq 'ok'
  Add-Check 'Backend core deps' $depOk $(if ($depOk) { 'fastapi/uvicorn/pydantic' } else { 'rerun install.ps1' })
}

# 4. Heavy deps (Phase 4b)
if ($venvOk) {
  $hOut = & $VenvPy -c "import playwright, rapidocr_onnxruntime, faster_whisper, av, PIL; print(av.__version__ if False else 'ok')" 2>$null
  $hOk = "$hOut".Trim() -eq 'ok'
  Add-Check 'Heavy deps (pw/ocr/asr)' $hOk $(if ($hOk) { 'playwright/rapidocr/faster-whisper/av/pillow' } else { 'run pip install -r requirements.txt' })
  $avOut = & $VenvPy -c "import av; print(av.__version__)" 2>$null
  Add-Check 'av pinned 15.1.0' ("$avOut".Trim() -eq '15.1.0') "av=$("$avOut".Trim())"
}

# 5. Services: backend 8790 / CLI bridge 8795 / douyin 5560
foreach ($svc in @(@{P=8790;N='Backend 8790'}, @{P=8795;N='CLI bridge 8795'}, @{P=5560;N='Douyin API 5560'})) {
  $c = Get-NetTCPConnection -LocalPort $svc.P -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  Add-Check $svc.N ($null -ne $c) $(if ($c) { "served by PID $($c.OwningProcess)" } else { 'not running (see .bat launchers / autostart)' })
}

# 6. Autostart shortcuts
$startup = [Environment]::GetFolderPath('Startup')
$autoOk = (Get-ChildItem $startup -Filter '*.lnk' -ErrorAction SilentlyContinue | Measure-Object).Count -ge 2
Add-Check 'Autostart shortcuts' $autoOk $(if ($autoOk) { "$startup (*.lnk x2)" } else { 'run scripts\enable_autostart.ps1' })

# 7. Vault
$vault = 'D:\Temp\New Obsidian\AI'
Add-Check 'Default vault exists' (Test-Path $vault) $vault

# 8. Obsidian CLI
$obs = @(
  (Get-Command obsidian -ErrorAction SilentlyContinue).Source,
  "$env:LOCALAPPDATA\Programs\Obsidian\Obsidian.com",
  'C:\Program Files\Obsidian\Obsidian.com'
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
Add-Check 'Obsidian CLI located' ($null -ne $obs) $(if ($obs) { $obs } else { 'not in usual locations' })

# 9. Vendor
$vendor = Join-Path $BackendDir 'vendor\TikTokDownloader\src'
Add-Check 'Douyin vendor cloned' (Test-Path $vendor) $vendor

$results | Format-Table -AutoSize | Out-String -Width 200
