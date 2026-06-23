@echo off
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 off_work_countdown.py --fireworks
) else (
    python off_work_countdown.py --fireworks
)
