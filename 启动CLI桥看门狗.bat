@echo off
rem ============================================================
rem  Obsidian QuickRead - CLI Bridge Watchdog (SILENT, no pause)
rem
rem  0.20.0：默认**不再开机自启**（用户要求纯手动模式）。
rem  需要常驻保活时再手动双击本文件。
rem ============================================================
setlocal
cd /d "%~dp0"
set "PYW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
set "WATCHDOG=%~dp0scripts\bridge_watchdog.py"

if not exist "%WATCHDOG%" exit /b 1

if exist "%PYW%" (
  set "RUNNER=%PYW%"
) else if exist "%PY%" (
  set "RUNNER=%PY%"
) else (
  exit /b 1
)

start "" /b "%RUNNER%" "%WATCHDOG%"
exit /b 0
