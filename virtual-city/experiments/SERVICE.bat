@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0..\scripts\environment.cmd"
if errorlevel 1 goto fail
echo Comparing live policy workers across 128 pairs of hidden setups.
"%BBPY%" -I -B -X utf8 experiments\service_boundary.py --workers 2
if errorlevel 1 goto fail
echo Replaying 3584 synthetic supply and drainage cases. Keep this window open.
"%BBPY%" -I -B -X utf8 experiments\service.py --workers 4
if errorlevel 1 goto fail
echo PASS  Same pre-dispatch observations give the same decisions. All three result files match.
if not defined BB_NONINTERACTIVE pause
exit /b 0
:fail
echo Service checks stopped. See the message above and docs\VALIDATION.md.
if not defined BB_NONINTERACTIVE pause
exit /b 1
