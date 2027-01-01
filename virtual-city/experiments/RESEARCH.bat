@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0..\scripts\environment.cmd" replay
if errorlevel 1 goto fail
echo Running 18,612 simulated surveys. Keep this console open for a few minutes.
"%BBPY%" -I -B -X utf8 experiments\district.py --workers 4
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 scripts\verify_research.py
if errorlevel 1 goto fail
if not defined BB_NONINTERACTIVE pause
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo BLACK BOX stopped. See the message above and README.md for details.
if not defined BB_NONINTERACTIVE pause
exit /b 1
