@echo off
rem Obsidian QuickRead - service launcher (called by backend "manual start" button)
rem Runs OUTSIDE the DSH process tree via explorer, so Obsidian CLI is reachable.
setlocal
set ROOT=%~dp0
set PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe
set PYW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe
if not exist "%PY%" set PY=python
if not exist "%PYW%" set PYW=pythonw

rem 1) Obsidian (CLI host)
tasklist /FI "IMAGENAME eq Obsidian.exe" 2>nul | find /I "Obsidian.exe" >nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe" (
    start "" "%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe"
  )
)

rem 2) CLI bridge (8795)
netstat -ano | find ":8795" | find "LISTENING" >nul
if errorlevel 1 (
  start "ObsidianQuickRead-CLI-Bridge" /min "%PY%" "%ROOT%scripts\bridge_cli.py" 8795
)

rem 3) Douyin resolver (5560)
netstat -ano | find ":5560" | find "LISTENING" >nul
if errorlevel 1 (
  start "ObsidianQuickRead-Douyin-Service" /min "%PYW%" "%ROOT%scripts\douyin_server.py"
)

echo Services launched.
