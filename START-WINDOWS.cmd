@echo off
cd /d "%~dp0"
where node >nul 2>nul || (echo Install Node.js 24 or newer first. & pause & exit /b 1)
echo Open http://127.0.0.1:4183/ in your browser. This is a local fictional fixture only.
node src/server.mjs
pause
