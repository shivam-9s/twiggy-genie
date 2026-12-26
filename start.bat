@echo off
setlocal
cd /d "%~dp0"
title Twiggy Genie - Animated Home
echo Starting Twiggy Genie - Animated Home
echo Project folder is %CD%
if not exist "launch.py" goto missing
if exist ".venv\Scripts\python.exe" goto install
echo Creating a private Python environment for this copy...
py -3.10 -m venv .venv
if errorlevel 1 py -3.12 -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto failed
exit /b 0
:missing
echo Please extract the complete ZIP and open start.bat in the extracted folder.
goto end
:failed
echo Setup or startup failed. Check the message above and your Python installation.
:end
pause
exit /b 1
