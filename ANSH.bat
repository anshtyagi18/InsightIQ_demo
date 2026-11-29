@echo off
title InsightIQ Analytics - Full Stack Launcher
color 0A

echo.
echo ================================================================================
echo              INSIGHTIQ ANALYTICS - SECURE LAUNCH SYSTEM
echo ================================================================================
echo.

:: Navigate to project root
cd /d "%~dp0"

echo [1/4] Starting Python Backend (FastAPI) on port 8000...
start "InsightIQ Backend" /min cmd /c "cd /d "%~dp0backend" && python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload 2>&1 | tee "%~dp0backend\backend.log""

timeout /t 3 /nobreak >nul

echo [2/4] Starting Vite Frontend Dev Server on port 3000...
start "InsightIQ Frontend" /min cmd /c "cd /d "%~dp0" && npm.cmd run dev 2>&1 | tee "%~dp0frontend.log""

echo [3/4] Waiting for servers to initialize (8 seconds)...
timeout /t 8 /nobreak >nul

echo [4/4] Launching Cloudflare Secure Tunnel...
start "InsightIQ Tunnel" powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tunnel\run_tunnel.ps1"

echo.
echo ================================================================================
echo   Both servers started! Cloudflare tunnel window will show the LIVE PUBLIC URL.
echo   - Backend logs : %~dp0backend\backend.log
echo   - Frontend logs: %~dp0frontend.log
echo   - Tunnel logs  : %~dp0tunnel\tunnel.log
echo.
echo   Press any key to open local dashboard (http://localhost:3000)
echo ================================================================================
pause >nul

start "" "http://localhost:3000"
