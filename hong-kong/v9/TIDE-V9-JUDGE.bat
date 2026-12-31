@echo off
setlocal
cd /d "%~dp0"
call "TIDE-V9.bat" --judge %*
exit /b %ERRORLEVEL%
