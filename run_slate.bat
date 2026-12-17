@echo off
cd /d "%~dp0"
python slate.py
if errorlevel 1 pause
