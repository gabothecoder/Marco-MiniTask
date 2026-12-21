@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title MiniTask installer

echo ==============================================
echo   MiniTask installer
echo ==============================================
echo.

if not exist "MiniTask.py" (
    echo MiniTask.py was not found next to this installer.
    echo Put both files in the same folder and run this again.
    goto :fail
)

REM ---- 1. Find a working Python (or install one) ---------------------------
echo Checking for Python...
call :findpython
if defined PY goto :havepython

echo Python was not found. Installing Python 3.12 with winget...
where winget >nul 2>&1
if errorlevel 1 (
    echo winget is not available on this PC.
    echo Please install Python from https://www.python.org/downloads/
    echo ^(tick "Add python.exe to PATH"^) and run this installer again.
    goto :fail
)
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
call :findpython
if not defined PY (
    for %%P in ("%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%LOCALAPPDATA%\Programs\Python\Python313\python.exe") do (
        if exist %%P set "PY=%%~P"
    )
)
if not defined PY (
    echo Python installed, but this window can't see it yet.
    echo Close this window and run the installer one more time.
    goto :fail
)

:havepython
echo Using Python: %PY%
echo.

REM ---- 2. Install build tools ---------------------------------------------
echo Installing components ^(this takes a minute^)...
"%PY%" -m pip install --quiet --upgrade pip pynput pyinstaller pillow
if errorlevel 1 (
    echo Could not download components. Check your internet connection.
    goto :fail
)

REM ---- 3. Build the exe ---------------------------------------------------
echo Building MiniTask.exe...
del "%TEMP%\MiniTask.ico" >nul 2>&1
"%PY%" MiniTask.py --make-icon "%TEMP%\MiniTask.ico" >nul 2>&1
set "ICONARG="
if exist "%TEMP%\MiniTask.ico" set "ICONARG=--icon="%TEMP%\MiniTask.ico""
"%PY%" -m PyInstaller --onefile --windowed --noconfirm --name MiniTask %ICONARG% --collect-submodules pynput --distpath "%~dp0dist" --workpath "%TEMP%\minitask_build" --specpath "%TEMP%\minitask_build" MiniTask.py >"%TEMP%\minitask_build.log" 2>&1
if errorlevel 1 (
    echo Build failed. Details are in: %TEMP%\minitask_build.log
    goto :fail
)

REM ---- 4. Install: copy to a permanent home, add shortcuts ------------------
set "DEST=%LOCALAPPDATA%\MiniTask"
if not exist "%DEST%" mkdir "%DEST%"
copy /y "%~dp0dist\MiniTask.exe" "%DEST%\MiniTask.exe" >nul
if errorlevel 1 (
    echo Could not copy MiniTask.exe. Close MiniTask if it is running and try again.
    goto :fail
)

powershell -NoProfile -Command ^
  "$s=New-Object -ComObject WScript.Shell;" ^
  "foreach($d in @([Environment]::GetFolderPath('Desktop'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'))){" ^
  "$l=$s.CreateShortcut((Join-Path $d 'MiniTask.lnk'));$l.TargetPath='%DEST%\MiniTask.exe';$l.WorkingDirectory='%DEST%';$l.Save()}"

rmdir /s /q "%~dp0dist" >nul 2>&1
rmdir /s /q "%TEMP%\minitask_build" >nul 2>&1

echo.
echo ==============================================
echo   Done! MiniTask is installed.
echo   Look for the MiniTask icon on your Desktop
echo   and in the Start menu.
echo ==============================================
start "" "%DEST%\MiniTask.exe"
pause
exit /b 0

:findpython
set "PY="
where py >nul 2>&1
if not errorlevel 1 (
    for /f "delims=" %%E in ('py -3 -c "import sys, tkinter; print(sys.executable)" 2^>nul ^<nul') do set "PY=%%E"
)
if defined PY exit /b 0
REM Skip the Microsoft Store "python" shortcut in WindowsApps - it is not a real Python.
for /f "delims=" %%W in ('where python 2^>nul') do (
    echo %%W| find /i "WindowsApps" >nul || (
        if not defined PY for /f "delims=" %%E in ('"%%W" -c "import sys, tkinter; print(sys.executable)" 2^>nul ^<nul') do set "PY=%%E"
    )
)
exit /b 0

:fail
echo.
pause
exit /b 1
