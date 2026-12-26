@echo off
setlocal
cd /d "%~dp0"
echo.
echo  ===  J.A.R.V.I.S. Desktop - one-time setup (5-10 minutes)  ===
echo.

if exist .venv\Scripts\python.exe goto deps

rem --- make sure Python 3.12 is really there (checks actual output, not exit codes)
py -V:3.12 -c "print('PY312_OK')" 2>nul | find "PY312_OK" >nul
if errorlevel 1 (
  echo Installing Python 3.12 for Jarvis ^(its voice libraries need this version^)...
  echo If it asks you anything, answer Y.
  py install 3.12
)
py -V:3.12 -c "print('PY312_OK')" 2>nul | find "PY312_OK" >nul
if errorlevel 1 goto nopy

echo Creating Jarvis's own Python environment...
if exist .venv rmdir /s /q .venv
py -V:3.12 -m venv .venv
if not exist .venv\Scripts\python.exe goto fail

:deps
echo Installing voice, wake-word and interface libraries (this is the slow part)...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
if errorlevel 1 goto fail
echo Downloading the "Hey Jarvis" wake-word model...
.venv\Scripts\python.exe -c "from openwakeword.utils import download_models; download_models(model_names=['hey_jarvis'])"
if errorlevel 1 goto fail
echo.
echo  Setup complete!
echo  1. Make sure your API key is in the .env file
echo  2. Double-click start_jarvis_desktop.bat
echo.
pause
exit /b 0

:nopy
echo.
echo  Python 3.12 couldn't be installed automatically.
echo  Open the Start menu, type cmd, press Enter, and run:   py install 3.12
echo  Then double-click this setup file again.
pause
exit /b 1

:fail
echo.
echo  Setup hit an error. Take a screenshot of this window and send it to Claude.
pause
exit /b 1
