@echo off
REM ---------------------------------------------------------------------------
REM  NSS - builds the Windows program (NSS.exe) with PyInstaller.
REM  Double-click this file. It asks where to save the program.
REM ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"
echo === NSS: building the Windows program ===
echo.

python --version >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or newer from python.org
  echo and tick "Add python.exe to PATH" during the installation.
  goto :error
)

if not exist venv\Scripts\activate.bat (
  python -m venv venv
  if errorlevel 1 goto :error
)
call venv\Scripts\activate.bat
echo Getting the parts NSS needs from the internet...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt pyinstaller
if errorlevel 1 goto :error

echo.
python build_app.py
if errorlevel 1 goto :error
pause
exit /b 0

:error
echo.
echo Something went wrong. Check the messages above.
pause
exit /b 1
