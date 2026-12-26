@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0scripts\environment.cmd"
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 -m harbour.server --open --lang en %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo BLACK BOX stopped. See the message above and README.md for details.
if not defined BB_NONINTERACTIVE pause
exit /b 1
