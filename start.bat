@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0backend\venv\Scripts\python.exe" (
    "%~dp0backend\venv\Scripts\python.exe" "%~dp0start.py"
) else (
    python "%~dp0start.py"
)
if errorlevel 1 pause
