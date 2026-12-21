@echo off
REM ---------------------------------------------------------------------------
REM  NSS - builds a standalone Windows program (NSS.exe) with PyInstaller.
REM  Double-click this file. The result is the folder dist\NSS\ - zip it to share.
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
python -m pip install --upgrade pip >nul
pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error

python -m PyInstaller --noconfirm --onedir --windowed --name "NSS" --icon assets\icon.ico --add-data "assets;assets" --collect-all customtkinter --hidden-import PIL._tkinter_finder --clean main.py
if errorlevel 1 goto :error

echo.
echo Done. The program is in: dist\NSS\
echo Run "NSS.exe". To share it, zip that whole folder.
pause
exit /b 0

:error
echo.
echo Something went wrong. Check the messages above.
pause
exit /b 1
