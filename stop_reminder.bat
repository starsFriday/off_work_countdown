@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'off_work_countdown.py' -or $_.CommandLine -match 'OffWorkCountdown' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo Stopped Off Work Countdown if it was running.
pause
