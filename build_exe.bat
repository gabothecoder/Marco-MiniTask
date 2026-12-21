@echo off
REM Builds MiniTask.exe (with the mouse icon). Put this file in the same folder as MiniTask.py,
REM then double-click it. Requires Python 3 (https://python.org) on PATH.
REM (Most people should use "Install MiniTask.bat" instead - it also installs Python and adds shortcuts.)

echo Installing dependencies...
python -m pip install --upgrade pip pynput pyinstaller pillow
if errorlevel 1 goto :fail

echo Creating icon...
python MiniTask.py --make-icon MiniTask.ico

echo Building MiniTask.exe...
python -m PyInstaller --onefile --windowed --noconfirm --name MiniTask --icon MiniTask.ico --collect-submodules pynput MiniTask.py
if errorlevel 1 goto :fail

echo.
echo Done! Your program is at: dist\MiniTask.exe
pause
exit /b 0

:fail
echo.
echo Build failed. Make sure Python is installed and added to PATH.
pause
exit /b 1
