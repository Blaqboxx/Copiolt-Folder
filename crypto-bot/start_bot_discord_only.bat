@echo off
echo ================================================
echo    CRYPTO TRADING BOT - DISCORD ONLY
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

REM Run the bot in terminal mode with Discord-only notifications
echo Starting the bot (Discord-only notifications)...
echo.
py main.py --discord-only

pause
