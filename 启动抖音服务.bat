@echo off
rem ============================================================
rem  Obsidian QuickRead - Douyin resolver launcher (SILENT, no pause)
rem
rem  0.20.0：移除 pause —— 双击后直接后台运行，窗口不挂住。
rem  注意：正常情况下不需要运行本文件。工作台顶栏「手动启动」按钮
rem  会直接静默拉起抖音服务（后端 spawn pythonw）。
rem ============================================================
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
if not exist "%PY%" set PY=pythonw
start "" /b "%PY%" "%~dp0scripts\douyin_server.py"
exit /b 0
