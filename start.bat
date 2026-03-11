@echo off
echo ========================================
echo   聯寶電子專案管理系統
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Python not found! Please install Python 3.8+
    pause
    exit /b 1
)

REM Install dependencies if needed
echo Checking dependencies...
pip show fastapi >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
)

REM Kill any existing process on port 8000
echo.
echo Starting server...
echo Please open http://127.0.0.1:8000 in your browser
echo.
python -m app.main
