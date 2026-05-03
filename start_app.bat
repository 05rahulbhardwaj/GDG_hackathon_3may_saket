@echo off
title BowlSense AI - Cricket Bowling Analyzer
color 0A

echo ============================================================
echo   BowlSense AI - Cricket Bowling Biomechanics Analyzer
echo ============================================================
echo.

REM Activate Python environment
call "%~dp0activate.bat"

REM Install Flask dependencies if needed
echo [1/4] Checking Python dependencies...
pip install flask flask-cors --quiet 2>nul
echo       Done.

REM Start Flask backend in background
echo [2/4] Starting backend server (port 5000)...
cd /d "%~dp0webapp\backend"
start "BowlSense-Backend" cmd /c "call "%~dp0activate.bat" && python app.py"
cd /d "%~dp0"

REM Wait for backend to start
timeout /t 3 /nobreak >nul

REM Install frontend deps if needed and start
echo [3/4] Starting frontend (port 5173)...
cd /d "%~dp0webapp\frontend"
if not exist node_modules (
    echo       Installing npm packages...
    call npm install
)
start "BowlSense-Frontend" cmd /c "npm run dev"
cd /d "%~dp0"

REM Wait for frontend
timeout /t 3 /nobreak >nul

echo [4/4] Opening browser...
start http://localhost:5173

echo.
echo ============================================================
echo   App is running!
echo   Frontend: http://localhost:5173
echo   Backend:  http://localhost:5000
echo.
echo   Close this window to stop the backend.
echo ============================================================
pause
