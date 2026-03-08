@echo off
echo ============================================================
echo   CRYPTO TRADING BOT - LAPTOP SETUP
echo ============================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed!
    echo.
    echo Please install Python 3.8 or higher from:
    echo https://www.python.org/downloads/
    echo.
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

echo [OK] Python found:
python --version
echo.

REM Check if pip is available
pip --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pip is not available!
    echo.
    echo Please reinstall Python with pip enabled
    pause
    exit /b 1
)

echo [OK] pip found:
pip --version
echo.

REM Install dependencies
echo ============================================================
echo Installing dependencies...
echo ============================================================
echo.

pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo [ERROR] Failed to install dependencies!
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   SETUP COMPLETE!
echo ============================================================
echo.
echo The bot is ready to run on your laptop.
echo.
echo To start the bot:
echo   1. Double-click start_bot.bat
echo   OR
echo   2. Run: python main.py
echo.
echo To start the web dashboard:
echo   - Double-click start_web.bat
echo   - Open browser to http://localhost:5000
echo.
echo Your configuration (.env) is already set up with:
echo   - Coinbase API credentials
echo   - CoinMarketCap API key
echo   - Email notifications
echo   - Trading limits: $20/trade, $100/day
echo.
pause
