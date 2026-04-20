@echo off
cd /d "%~dp0"
start "" "C:\Users\1018z\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" web_app.py --host 0.0.0.0 --port 8080
timeout /t 2 /nobreak >nul
start "" http://localhost:8080/
