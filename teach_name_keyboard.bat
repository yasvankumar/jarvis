@echo off
cd /d "%~dp0"
title Teach Jarvis your name (keyboard)
.venv\Scripts\python.exe teach_name.py --keyboard
pause
