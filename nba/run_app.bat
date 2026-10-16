@echo off
rem Starts the NBA model web app (http://localhost:8502). First run installs everything with uv.
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
  echo uv is not installed. In PowerShell run:  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  pause
  exit /b 1
)
uv run streamlit run app.py
pause
