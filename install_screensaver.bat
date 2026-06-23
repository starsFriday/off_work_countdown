@echo off
cd /d "%~dp0"

call build_screensaver.bat --no-pause
if errorlevel 1 (
    echo Could not build OffWorkCountdown.scr.
    pause
    exit /b 1
)

set "INSTALL_DIR=%LOCALAPPDATA%\OffWorkCountdown"
mkdir "%INSTALL_DIR%" >nul 2>nul

copy /Y "OffWorkCountdown.scr" "%INSTALL_DIR%\OffWorkCountdown.scr" >nul
copy /Y "config.json" "%INSTALL_DIR%\config.json" >nul
if exist "plane_cutout.png" copy /Y "plane_cutout.png" "%INSTALL_DIR%\plane_cutout.png" >nul

reg add "HKCU\Control Panel\Desktop" /v SCRNSAVE.EXE /t REG_SZ /d "%INSTALL_DIR%\OffWorkCountdown.scr" /f >nul
reg add "HKCU\Control Panel\Desktop" /v ScreenSaveActive /t REG_SZ /d 1 /f >nul
reg add "HKCU\Control Panel\Desktop" /v ScreenSaveTimeOut /t REG_SZ /d 300 /f >nul
RUNDLL32.EXE user32.dll,UpdatePerUserSystemParameters

echo Installed as the current Windows screen saver.
echo Default wait time: 5 minutes.
echo You can change it in Windows screen saver settings.
control desk.cpl,,@screensaver
pause
