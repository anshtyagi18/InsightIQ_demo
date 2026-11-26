@echo off
echo Starting InsightIQ Analytics Platform (Backend + Frontend)...
start "InsightIQ Analytics Backend" cmd /k "start_backend.bat"
start "InsightIQ Analytics Frontend" cmd /k "start_frontend.bat"
echo Both servers initiated!
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:3000

