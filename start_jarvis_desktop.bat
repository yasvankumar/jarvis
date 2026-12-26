@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo Jarvis is not set up yet. Running setup first...
  call install_jarvis.bat
)
start "" .venv\Scripts\pythonw.exe jarvis_desktop.py
