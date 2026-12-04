@echo off
rem Bennett Design Studio project dashboard. Double-click, or run:  dashboard.bat show
rem Change PROJECTS if the job folders move.
set PROJECTS=C:\Users\tonyb\Dropbox\01.Projects
cd /d "%~dp0"
set CMD=%1
if "%CMD%"=="" set CMD=show
if "%CMD%"=="show" python -m bds_dashboard import --root "%PROJECTS%"
python -m bds_dashboard %CMD% --root "%PROJECTS%"
if "%1"=="" pause
