@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Follow README.md to install Python dependencies first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -E -s -X utf8 Turbo-V3\launch.pyw
if errorlevel 1 pause
