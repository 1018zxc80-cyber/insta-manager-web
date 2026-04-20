@echo off
cd /d "%~dp0"
start "" "C:\Users\1018z\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" web_app.py
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8080/
