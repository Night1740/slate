@echo off
cd /d "%~dp0"
rem One-time setup:  pip install pyinstaller
python -m PyInstaller --onefile --windowed --name Slate slate.py
echo.
echo Built: dist\Slate.exe
pause
