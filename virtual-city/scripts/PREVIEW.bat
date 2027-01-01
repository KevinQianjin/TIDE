@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0environment.cmd"
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 "%BBROOT%\scripts\preview.py" --open --lang en %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Development preview stopped. See docs\RENDERER-STARTUP.md for build and launch instructions.
if not defined BB_NONINTERACTIVE pause
exit /b 1
