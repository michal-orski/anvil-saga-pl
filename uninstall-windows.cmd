@echo off
setlocal
chcp 65001 >nul 2>nul
if not exist "%~dp0scripts\windows\patcher.ps1" (
  echo BLAD: Brak scripts\windows\patcher.ps1.
  echo Pobierz i rozpakuj CALY projekt anvil-saga-pl.
  if "%~1"=="" pause
  exit /b 2
)
echo === ANVIL SAGA PL - ODINSTALOWANIE ===
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\patcher.ps1" -Action uninstall %*
set "RC=%ERRORLEVEL%"
echo.
if "%~1"=="" pause
exit /b %RC%
