@echo off
setlocal
cd /d "%~dp0"
if "%MARIO_SHOT_KEY%"=="" (
    echo MARIO_SHOT_KEY is not set in this shell.
    pause
    exit /b 1
)
if "%MARIO_SHOT_SERVER%"=="" set "MARIO_SHOT_SERVER=http://127.0.0.1:5000"
echo Session started. Capture is ON. P pauses, closing the window stops it.
echo Uploads go to %MARIO_SHOT_SERVER%
echo.
MarioScreenshot.exe
echo.
echo Game closed.
pause
