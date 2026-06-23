@echo off
cd /d "%~dp0"

set "NO_PAUSE="
if /I "%~1"=="--no-pause" set "NO_PAUSE=1"

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    set "PY=python"
)

%PY% -m pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    %PY% -m pip install pyinstaller
    if errorlevel 1 goto fail
)

if not exist "plane_cutout.png" (
    echo Missing plane_cutout.png.
    goto fail
)

%PY% -m PyInstaller --noconfirm --clean --noconsole --onefile --name OffWorkCountdown --add-data "plane_cutout.png;." off_work_countdown.py
if errorlevel 1 goto fail

copy /Y "dist\OffWorkCountdown.exe" "OffWorkCountdown.scr" >nul
if errorlevel 1 goto fail

echo Built OffWorkCountdown.scr
if not defined NO_PAUSE pause
exit /b 0

:fail
echo Failed to build screen saver.
if not defined NO_PAUSE pause
exit /b 1
