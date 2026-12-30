@echo off
rem Install a global "WL" command on Windows (case-insensitive, so "wl" also works)
setlocal
set "PROJECT_DIR=%~dp0"
set "TARGET_DIR=%LOCALAPPDATA%\Microsoft\WindowsApps"

if not exist "%TARGET_DIR%" mkdir "%TARGET_DIR%"

> "%TARGET_DIR%\WL.cmd" echo @echo off
>> "%TARGET_DIR%\WL.cmd" echo call "%PROJECT_DIR%run.bat"

echo Installed: WL / wl -^> "%PROJECT_DIR%run.bat"
echo Open a NEW terminal window and type: WL
endlocal
pause
