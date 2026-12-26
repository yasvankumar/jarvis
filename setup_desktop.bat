@echo off
cd /d "%~dp0"
echo.
echo  ===  J.A.R.V.I.S. Desktop - one-time setup (5-10 minutes)  ===
echo.
py -V:3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Installing Python 3.12 for Jarvis ^(its voice libraries need this version^)...
  py install 3.12
  if errorlevel 1 goto fail
)
if not exist .venv (
  echo Creating Jarvis's own Python environment...
  py -V:3.12 -m venv .venv
  if errorlevel 1 goto fail
)
echo Installing voice, wake-word and interface libraries...
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements-desktop.txt
if errorlevel 1 goto fail
echo Downloading the "Hey Jarvis" wake-word model...
.venv\Scripts\python -c "from openwakeword.utils import download_models; download_models(model_names=['hey_jarvis'])"
if errorlevel 1 goto fail
echo.
echo  Setup complete!
echo  1. Make sure your API key is in the .env file
echo  2. Double-click start_jarvis_desktop.bat
echo.
pause
exit /b 0
:fail
echo.
echo  Setup hit an error. Take a screenshot of this window and send it to Claude.
pause
exit /b 1
