@echo off
setlocal

REM Build standalone Windows EXE for the dashboard GUI
REM Prereqs:
REM   py -m pip install -r requirements.txt

cd /d %~dp0

REM Ensure default icon exists
py .\tools\write_default_icon.py

py -m PyInstaller --clean --noconfirm --log-level=WARN --noconsole --onefile --name CryptoBotGUI ^
  --add-data "templates;templates" ^
  --add-data "assets\app.ico;assets" ^
  --icon "assets\app.ico" ^
  --hidden-import jaraco.text ^
  --hidden-import jaraco.functools ^
  --hidden-import jaraco.context ^
  gui_app.py

REM Debug build (with console) to troubleshoot startup issues
py -m PyInstaller --clean --noconfirm --log-level=WARN --onefile --name CryptoBotGUI_debug ^
  --add-data "templates;templates" ^
  --add-data "assets\app.ico;assets" ^
  --icon "assets\app.ico" ^
  --hidden-import jaraco.text ^
  --hidden-import jaraco.functools ^
  --hidden-import jaraco.context ^
  gui_app.py

echo.
echo Built EXEs are in:
echo   dist\CryptoBotGUI.exe
echo   dist\CryptoBotGUI_debug.exe
echo.
endlocal
