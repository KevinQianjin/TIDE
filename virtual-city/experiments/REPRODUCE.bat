@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0..\scripts\environment.cmd"
if errorlevel 1 goto fail
cd /d "%BBROOT%\app"
echo Rebuilding the original full 1000-world evaluation in temporary storage.
echo This can take around 40 minutes. Keep this window open.
"%BBPY%" -I -B -X utf8 -m bbx.cli reproduce
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo BLACK BOX stopped. See the message above and README.md for details.
if not defined BB_NONINTERACTIVE pause
exit /b 1
