@echo off
cd /d "%~dp0"
py -3 -c "import sys,tkinter;sys.exit(sys.version_info<(3,9))" >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 app.py --demo
  exit /b
)
python -c "import sys,tkinter;sys.exit(sys.version_info<(3,9))" >nul 2>nul
if not errorlevel 1 (
  start "" pythonw app.py --demo
  exit /b
)
echo OneShift needs Python 3.9 or newer. Install it from https://www.python.org/downloads/
echo If the installer shows "Add python.exe to PATH", tick it. Then open this file again.
pause
