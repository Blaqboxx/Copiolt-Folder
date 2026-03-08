@echo off
echo ================================================
echo    CRYPTO TRADING BOT - WEB INTERFACE
echo ================================================
echo.
echo Starting mobile-friendly web interface...
echo Access from your phone at: http://YOUR_IP:5000
echo.

REM Navigate to bot directory
cd /d "%~dp0"

REM Run web interface
C:\Users\Blaqq\AppData\Local\Programs\Python\Python312\python.exe web_interface.py

pause
