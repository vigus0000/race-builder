@echo off
rem Quick start for racebuilder. Double click this file. See start.py.
rem ASCII only: the console code page differs from one machine to another.
cd /d "%~dp0"
set "PY=backend\.venv\Scripts\python.exe"
if exist "%PY%" goto run
set "PY=py -3"
where py >nul 2>nul && goto run
set "PY=python"
where python >nul 2>nul && goto run
echo Python 3.11 or newer was not found. Install it from https://www.python.org/
pause
exit /b 1
:run
%PY% start.py %*
if errorlevel 1 pause
