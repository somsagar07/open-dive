@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m opendive serve %*
) else (
  python -m opendive serve %*
)
