# Initialize the Python backend venv and install dependencies.
# Usage: powershell -File scripts\install.ps1 [-PythonPath <abs path to python.exe>]
#
# Sandbox note: inside the DeepSeek Harness pwsh sandbox, `python -m venv` fails
# at the ensurepip step (nested subprocess piped stdio -> EPERM, documented
# boundary). Fallback chain when venv pip is missing:
#   1. get-pip.py download (TLS12 forced; PS 5.1 defaults to legacy TLS)
#   2. system pip "--python <venv python>" cross-environment install (no download)
# ASCII-only on purpose (Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI).
#Requires -Version 5.1
param([string]$PythonPath = '')
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot 'python-backend'
$VenvDir = Join-Path $BackendDir '.venv'
$VenvPy = Join-Path $VenvDir 'Scripts\python.exe'

# Redirect pip temp/cache into the workspace: the sandbox denies writes to the
# platform temp area (pip failed with Errno 13 inside Temp\dsh-*), while the
# workspace is writable.
$PkwTmp = Join-Path $BackendDir '.tmp-pip'
New-Item -ItemType Directory -Force -Path $PkwTmp | Out-Null
$env:TMP = $PkwTmp
$env:TEMP = $PkwTmp
$env:TMPDIR = $PkwTmp
$env:PIP_CACHE_DIR = Join-Path $PkwTmp 'pip-cache'

function Resolve-Python {
  param([string]$Explicit)
  if ($Explicit -and (Test-Path $Explicit)) { return $Explicit }
  $candidates = @(
    (Get-Command python -ErrorAction SilentlyContinue).Source,
    (Get-Command py -ErrorAction SilentlyContinue).Source
  )
  # DSH_HOME only exists when the script is run from inside DSH. Outside it
  # (a normal terminal, which is how a fresh user runs this) the variable is
  # $null and Join-Path throws under $ErrorActionPreference = 'Stop' — that
  # aborted the whole install before Python was ever probed.
  if ($env:DSH_HOME) {
    $candidates += (Join-Path $env:DSH_HOME 'dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe')
  }
  foreach ($c in $candidates) {
    if ($c -and (Test-Path $c)) {
      $ver = & $c -c "import sys; print(sys.version_info[0])" 2>$null
      if ("$ver".Trim() -eq '3') { return $c }
    }
  }
  throw 'Python 3 not found (install Python 3.12 and put it on PATH, or pass -PythonPath explicitly)'
}

$py = Resolve-Python -Explicit $PythonPath
Write-Host "Python interpreter: $py"
& $py --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not (Test-Path $VenvPy)) {
  Write-Host '==> creating venv .venv'
  & $py -m venv $VenvDir
  if (-not (Test-Path $VenvPy)) { throw 'venv creation failed (Scripts\python.exe missing)' }
} else {
  Write-Host '==> venv exists'
}

if (-not (Test-Path (Join-Path $VenvDir 'Scripts\pip.exe'))) {
  Write-Host '==> pip missing in venv: recreate with --without-pip, then bootstrap'
  Remove-Item $VenvDir -Recurse -Force -ErrorAction SilentlyContinue
  & $py -m venv --without-pip $VenvDir
  if (-not (Test-Path $VenvPy)) { throw 'venv creation failed (Scripts\python.exe missing)' }

  $bootstrapped = $false

  # Path 1: get-pip.py (force TLS12 - PS 5.1 defaults to legacy TLS)
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $getPip = Join-Path $BackendDir '.get-pip.py'
    Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile $getPip -UseBasicParsing -TimeoutSec 60
    & $VenvPy $getPip --no-warn-script-location
    if ($LASTEXITCODE -eq 0 -and (Test-Path (Join-Path $VenvDir 'Scripts\pip.exe'))) { $bootstrapped = $true }
  } catch {
    Write-Host "get-pip.py path failed: $($_.Exception.Message)"
  }

  # Path 2: system pip --python <venv> cross-environment install (pip >= 22.3)
  if (-not $bootstrapped) {
    Write-Host '==> fallback: system pip --python cross-env install'
    $pipVer = (& $py -m pip --version 2>$null)
    Write-Host "system pip: $pipVer"
    & $py -m pip --python $VenvPy install pip --disable-pip-version-check
    if ($LASTEXITCODE -eq 0 -and (Test-Path (Join-Path $VenvDir 'Scripts\pip.exe'))) { $bootstrapped = $true }
  }

  if (-not $bootstrapped) { throw 'venv pip bootstrap failed (both paths)' }
}

Write-Host '==> upgrade pip'
& $VenvPy -m pip install --upgrade pip --quiet --disable-pip-version-check
Write-Host '==> install requirements.txt'
& $VenvPy -m pip install -r (Join-Path $BackendDir 'requirements.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host '==> verify imports'
& $VenvPy -c "import fastapi, uvicorn, pydantic, pytest, httpx; print('deps OK')"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'DONE: backend venv ready (python-backend\.venv).'
Remove-Item $PkwTmp -Recurse -Force -ErrorAction SilentlyContinue
