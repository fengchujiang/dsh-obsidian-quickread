@echo off
rem ============================================================
rem  Obsidian QuickRead - CLI Bridge launcher (SILENT, no pause)
rem
rem  Why this file still exists:
rem  从应用内部（后端）启动的桥受 DSH 进程隔离限制，访问不到 Obsidian
rem  的命名管道。双击本 bat 时由资源管理器派生，不在 DSH 树内，因此可用。
rem
rem  0.20.0 改动：移除全部 pause / 结果等待 —— 双击后自动静默完成，
rem  窗口不挂住、不需要任何按键确认。
rem ============================================================
setlocal
cd /d "%~dp0"
title Obsidian QuickRead - CLI Bridge

set "PORT=8795"
set "PYW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
set "BRIDGE=%~dp0scripts\bridge_cli.py"
set "LOG=%~dp0scripts\bridge_launch.log"

if not exist "%BRIDGE%" (
  echo [ERROR] bridge script not found: %BRIDGE% > "%LOG%"
  exit /b 1
)

if not exist "%PYW%" (
  if exist "%PY%" (
    set "PYW=%PY%"
  ) else (
    echo [ERROR] Python 3.12 not found > "%LOG%"
    exit /b 1
  )
)

rem --- kill stale listener on the port ---
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%PORT% .*LISTENING"') do (
  taskkill /F /PID %%P >nul 2>&1
)

rem --- make sure Obsidian is running ---
tasklist /FI "IMAGENAME eq Obsidian.exe" 2>nul | find /i "Obsidian.exe" >nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe" (
    start "" "%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe"
    ping -n 11 127.0.0.1 >nul
  )
)

rem --- launch bridge (hidden) ---
start "" /b "%PYW%" "%BRIDGE%" %PORT%

rem --- wait up to 25s, then verify CLI silently ---
set /a N=0
:WAIT
ping -n 2 127.0.0.1 >nul
set /a N+=1
netstat -ano | findstr /R /C:":%PORT% .*LISTENING" >nul
if not errorlevel 1 goto CHECK
if %N% GEQ 25 goto FAILED
goto WAIT

:CHECK
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{$b='{\"args\":[\"version\"]}';$r=Invoke-WebRequest -Uri 'http://127.0.0.1:%PORT%/exec' -Method POST -Body $b -ContentType 'application/json' -UseBasicParsing -TimeoutSec 25;$d=$r.Content|ConvertFrom-Json;if($d.ok){'OK ' + $d.stdout.Trim() | Out-File -Encoding utf8 '%LOG%';exit 0}else{'FAIL ' + $d.error | Out-File -Encoding utf8 '%LOG%';exit 1}}catch{'FAIL ' + $_.Exception.Message | Out-File -Encoding utf8 '%LOG%';exit 1}"

if errorlevel 1 goto VERIFYFAIL
echo [OK] CLI bridge ready on port %PORT% >> "%LOG%"
exit /b 0

:VERIFYFAIL
echo [FAIL] bridge listening but Obsidian CLI unavailable >> "%LOG%"
echo   1. Obsidian must be open
echo   2. Settings - General - Advanced - CLI enabled
echo   3. vault name must be "AI" >> "%LOG%"
exit /b 1

:FAILED
echo [FAIL] bridge not ready after 25s >> "%LOG%"
exit /b 1
