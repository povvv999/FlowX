@echo off
REM FlowX for Windows: double-click to start the dashboard, then keep this window open.
cd /d "%~dp0"
start "" http://127.0.0.1:8765
.venv\Scripts\python.exe app.py
pause
