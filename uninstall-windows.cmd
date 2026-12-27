@echo off
setlocal
chcp 65001 >nul 2>nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\patcher.ps1" -Action uninstall %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
