@echo off
cd /d "%~dp0"
echo Running Jarvis with a visible log window. Screenshot any errors for Claude.
.venv\Scripts\python.exe jarvis_desktop.py
pause
