@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0scripts\environment.cmd" replay
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 scripts\bootstrap.py --verify
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 -m pytest -q -p no:cacheprovider --disable-warnings app\tests tests
if errorlevel 1 goto fail
cd /d "%BBROOT%\app"
"%BBPY%" -I -B -X utf8 -m bbx.cli verify
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 -m bbx.cli report-check
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo BLACK BOX stopped. See the message above and README.md for details.
if not defined BB_NONINTERACTIVE pause
exit /b 1
