@echo off
cd /d "%~dp0"
start "" "http://localhost:8080/"
where py >nul 2>nul
if %errorlevel%==0 (py server.py --serve 8080) else (python server.py --serve 8080)
pause
