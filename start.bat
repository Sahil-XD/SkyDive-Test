@echo off
rem Starts Ishara from its source code. The first time, this also sets it up.
setlocal
cd /d "%~dp0"
if exist .ishara-python\ready goto start

echo Setting up Ishara. This takes a few minutes, once.
if exist .ishara-python rmdir /s /q .ishara-python
rem Speech recognition needs an ordinary 64-bit Python, version 3.11 or newer.
set "SUITABLE=import sys, sysconfig; sys.exit(sys.version_info < (3, 11) or sysconfig.get_platform() != 'win-amd64')"
for %%P in ("py -3.13" "py -3.12" "py -3.11" "py -3.14" "py -3" "python") do (
    if not exist .ishara-python\Scripts\pythonw.exe (
        %%~P -c "%SUITABLE%" >nul 2>nul && %%~P -m venv .ishara-python
    )
)
if not exist .ishara-python\Scripts\pythonw.exe (
    echo.
    echo Python is needed. Install Python 3.13, 64-bit, from https://www.python.org/downloads/
    echo During the installation, tick "Add python.exe to PATH". Then run this file again.
    goto stop
)
rem Fixed versions with checksums, so that this is what was tested.
.ishara-python\Scripts\python -m pip install --quiet --disable-pip-version-check --require-hashes -r packaging\requirements.txt
if errorlevel 1 (
    echo.
    echo The setup did not work. The message above says why. Are you connected to the internet?
    goto stop
)
echo ready> .ishara-python\ready

:start
start "" .ishara-python\Scripts\pythonw -m ishara %*
exit /b 0

:stop
if not defined CI pause
exit /b 1
