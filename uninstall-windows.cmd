@echo off
setlocal
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 "%~dp0tools\game_launcher.py" uninstall %*
) else (
    python "%~dp0tools\game_launcher.py" uninstall %*
)
set "RESULT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RESULT%
