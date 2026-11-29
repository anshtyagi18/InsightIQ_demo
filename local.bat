@echo off
title InsightIQ Analytics - Localhost Launcher
color 0B

echo.
echo ================================================================================
echo              INSIGHTIQ ANALYTICS - LOCALHOST LAUNCHER
echo ================================================================================
echo.

cd /d "%~dp0"

echo [1/3] Cleaning up any old processes on ports 8000 / 3000...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":3000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1

echo [2/3] Starting Python Backend (FastAPI) on http://localhost:8000...
start "InsightIQ Backend (8000)" /min cmd /k "cd /d "%~dp0backend" && python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 3 /nobreak >nul

echo [3/3] Starting Vite Frontend on http://localhost:3000...
start "InsightIQ Frontend (3000)" /min cmd /k "cd /d "%~dp0" && npm.cmd run dev"

echo.
echo Waiting for servers to initialize...
timeout /t 6 /nobreak >nul

echo.
echo ================================================================================
echo   LOCALHOST IS READY!
echo   - Frontend : http://localhost:3000
echo   - Backend  : http://localhost:8000
echo   - Health   : http://localhost:8000/health
echo ================================================================================
echo.

start "" "http://localhost:3000"
echo Press any key to close this launcher window (servers will keep running)...
pause >nul
