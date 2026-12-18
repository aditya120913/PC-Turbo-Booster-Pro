@echo off
setlocal
cd /d "%~dp0"
echo This builds a local Windows executable using PyInstaller from PyPI.
echo Run Setup_and_Run.cmd first and close the application.
if not exist ".venv\Scripts\python.exe" goto fail
choice /M "Download build dependencies and build EXE"
if errorlevel 2 exit /b 1
".venv\Scripts\python.exe" -m pip install -r requirements.txt "pyinstaller>=6,<7"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name PC-Turbo-Booster-Pro app.py
if errorlevel 1 goto fail
echo Built: dist\PC-Turbo-Booster-Pro.exe
pause
exit /b 0
:fail
echo Build failed. Check the output above and ensure setup completed.
pause
exit /b 1
