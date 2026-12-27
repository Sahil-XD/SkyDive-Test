@echo off
rem Starts Ishara from its source code. The first time, this also sets it up.
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\pythonw.exe goto start

where py >nul 2>nul
if errorlevel 1 (
    echo Python is needed. Install Python 3.13 from https://www.python.org/downloads/
    echo During the installation, tick "Add python.exe to PATH". Then run this file again.
    pause
    exit /b 1
)
echo Setting up Ishara. This takes a few minutes, once.
py -3.13 -m venv .venv 2>nul || py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || py -3 -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python -m pip install --quiet --upgrade pip
.venv\Scripts\python -m pip install --quiet -e .
if errorlevel 1 goto failed

:start
start "" .venv\Scripts\pythonw -m ishara %*
exit /b 0

:failed
echo.
echo The setup did not work. The message above says why.
if exist .venv rmdir /s /q .venv
pause
exit /b 1
