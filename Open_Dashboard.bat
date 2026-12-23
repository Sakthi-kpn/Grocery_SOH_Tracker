@echo off
REM Opens the Grocery SOH Tracker from this folder (local server, so it can read the sheet).
REM Keep this window open while you use the dashboard. Close it to stop.
cd /d "%~dp0"
start "" http://localhost:8765/index.html
python -m http.server 8765
