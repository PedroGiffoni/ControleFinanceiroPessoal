@echo off
setlocal
set "PSModulePath="
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar.ps1" %*
set "resultado=%ERRORLEVEL%"
echo.
pause
exit /b %resultado%
