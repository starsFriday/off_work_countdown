@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$desktop='HKCU:\Control Panel\Desktop'; $ours=Join-Path $env:LOCALAPPDATA 'OffWorkCountdown\OffWorkCountdown.scr'; $props=Get-ItemProperty -Path $desktop -ErrorAction SilentlyContinue; if ($props.'SCRNSAVE.EXE' -ieq $ours) { Remove-ItemProperty -Path $desktop -Name 'SCRNSAVE.EXE' -ErrorAction SilentlyContinue; Set-ItemProperty -Path $desktop -Name ScreenSaveActive -Value '0' }"
RUNDLL32.EXE user32.dll,UpdatePerUserSystemParameters
echo Removed OffWorkCountdown as the active screen saver if it was installed.
pause
