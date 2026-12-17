@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" run_suite.py serve
) else (
  python run_suite.py serve
)
