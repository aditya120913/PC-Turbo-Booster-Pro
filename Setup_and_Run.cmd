@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First-time setup creates a local Python environment and downloads psutil from PyPI.
  echo Python 3.10 or newer with Tkinter is required.
  choice /M "Continue with dependency installation"
  if errorlevel 2 exit /b 1
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -c "import psutil, tkinter; assert __import__('sys').version_info >= (3,10)" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or launch failed. Install Python 3.10+ with Tkinter, then retry.
pause
exit /b 1
