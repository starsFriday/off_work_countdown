@echo off
cd /d "%~dp0"

set "TARGET=%~dp0run_background.bat"
set "WORKDIR=%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$startup=[Environment]::GetFolderPath('Startup'); $shortcut=Join-Path $startup 'Off Work Countdown.lnk'; $shell=New-Object -ComObject WScript.Shell; $link=$shell.CreateShortcut($shortcut); $link.TargetPath=$env:TARGET; $link.WorkingDirectory=$env:WORKDIR; $link.WindowStyle=7; $link.Description='Off Work Countdown'; $link.Save()"
if errorlevel 1 (
    echo Failed to install startup shortcut.
    pause
    exit /b 1
)

echo Installed startup shortcut.
echo It will run automatically after the next Windows login.
pause
