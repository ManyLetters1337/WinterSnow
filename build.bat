@echo off
rem Builds dist\WinterSnow.exe (needs Python 3.10+ from python.org, added to PATH)
cd /d "%~dp0"
if not exist .venv python -m venv .venv || goto :err
call .venv\Scripts\activate || goto :err
pip install -r requirements-build.txt || goto :err
python make_icon.py || goto :err
pyinstaller --noconsole --onefile --clean --name WinterSnow --icon icon.ico --exclude-module tkinter snow.py || goto :err
echo.
echo Done:  %~dp0dist\WinterSnow.exe
pause
exit /b 0
:err
echo BUILD FAILED
pause
exit /b 1
