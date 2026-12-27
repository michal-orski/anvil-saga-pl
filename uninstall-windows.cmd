@echo off
setlocal
chcp 65001 >nul 2>nul
set "PROGRAM=%~dp0bin\anvil-saga-pl.exe"
if not exist "%PROGRAM%" (
  echo BLAD: Brak programu bin\anvil-saga-pl.exe
  echo Pobierz kompletne wydanie Windows z GitHub Releases.
  if "%~1"=="" pause
  exit /b 2
)
"%PROGRAM%" uninstall %*
set "RESULT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RESULT%
