@echo off
echo ================================================
echo    CRYPTO TRADING BOT - STARTING
echo ================================================
echo.

REM Navigate to bot directory
cd /d "%~dp0"

REM Check if .env exists
if not exist .env (
    echo ERROR: .env file not found!
    echo Please copy .env.example to .env and add your API credentials
    pause
    exit /b 1
)

REM Run the bot
echo Starting the bot...
echo.
py main.py %*

pause
