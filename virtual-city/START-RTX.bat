@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0scripts\environment.cmd"
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 "%BBROOT%\scripts\gpu_window.py" --open %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo GPU window unavailable. START.bat can use your normal browser instead.
if not defined BB_NONINTERACTIVE pause
exit /b 1
