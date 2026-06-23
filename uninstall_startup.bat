@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$shortcut=Join-Path ([Environment]::GetFolderPath('Startup')) 'Off Work Countdown.lnk'; if (Test-Path $shortcut) { Remove-Item $shortcut -Force }"
echo Removed startup shortcut if it existed.
pause
