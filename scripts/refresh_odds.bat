@echo off
REM Scheduled odds refresh for Windows Task Scheduler.
REM Full refresh:      scripts\refresh_odds.bat
REM Closing lines:     scripts\refresh_odds.bat --pregame 100
REM Edit PYTHON if your python.exe isn't on PATH (e.g. the venv: %~dp0..\.venv\Scripts\python.exe).
set PYTHON=python
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" set PYTHON=.venv\Scripts\python.exe
%PYTHON% -m nfl_elo.scheduled %*
