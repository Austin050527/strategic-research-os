@echo off
cd /d "%~dp0"
echo Starting Strategic Research OS v4.0 on http://127.0.0.1:8799/ ...
start "" http://127.0.0.1:8799/
python backend\app.py
pause
