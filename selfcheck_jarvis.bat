@echo off
cd /d "%~dp0"
echo Jarvis self-check: tests the 10 Dec fixes on this PC using test files only (D:\JARVIS_UAT\selfcheck).
echo It may install the free PDF previewer (pypdfium2) if it's missing. Nothing is sent anywhere.
echo.
.venv\Scripts\python.exe selfcheck_jarvis.py
echo.
pause
