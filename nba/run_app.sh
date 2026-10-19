#!/bin/sh
# Starts the NBA model web app (http://localhost:8502). First run installs everything with uv.
cd "$(dirname "$0")" && exec uv run streamlit run app.py
