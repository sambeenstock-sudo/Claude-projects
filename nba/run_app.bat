@echo off
rem Starts the NBA model web app (http://localhost:8502). First run installs everything with uv.
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
  echo uv is not installed. In PowerShell run:  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  pause
  exit /b 1
)
rem Keep the Python environment in a short folder: Windows' 260-character path limit breaks packages such as
rem scikit-learn when the project sits deep inside Downloads (KeyError: '__reduce_cython__').
set "UV_PROJECT_ENVIRONMENT=%LOCALAPPDATA%\nbabet\venv"
if /i "%~1"=="repair" (
  echo Reinstalling the Python packages...
  uv sync --reinstall
)
uv run streamlit run app.py
pause
