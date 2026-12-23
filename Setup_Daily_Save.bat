@echo off
REM Run once. Creates a Windows task that saves yesterday (D-1) SOH data into this folder at 11:00 AM daily.
cd /d "%~dp0"
set PY=
for /f "delims=" %%P in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
if "%PY%"=="" (
  echo Python was not found. Install Python and tick "Add python.exe to PATH", then run this again.
  pause
  exit /b 1
)
echo Using %PY%
schtasks /Create /F /SC DAILY /ST 11:00 /TN "Grocery SOH Tracker - save D-1" /TR "\"%PY%\" \"%~dp0save_soh_day.py\""
echo.
echo Scheduled task created: "Grocery SOH Tracker - save D-1" at 11:00 AM daily.
echo Running it once now as a test...
"%PY%" "%~dp0save_soh_day.py"
echo.
pause
