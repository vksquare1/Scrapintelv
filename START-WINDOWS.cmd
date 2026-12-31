@echo off
cd /d "%~dp0"
where node >nul 2>nul || (echo Install Node.js 24 or newer first. & pause & exit /b 1)
where py >nul 2>nul || (echo Install Python 3.14 or newer first. & pause & exit /b 1)
if not exist node_modules\react-router-dom call npm ci || (pause & exit /b 1)
echo Open http://127.0.0.1:4183/ in your browser. Press Ctrl+C to stop.
call npm start
pause
