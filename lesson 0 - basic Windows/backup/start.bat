@echo off
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  start "" "http://localhost:8080/"
  python -m http.server 8080
  exit /b
)
where npx >nul 2>nul
if %errorlevel%==0 (
  start "" "http://localhost:8080/"
  npx --yes serve -p 8080
  exit /b
)
echo No local Python or Node runtime found. Host win11-sim on IIS, Nginx, or GitHub Pages.
pause