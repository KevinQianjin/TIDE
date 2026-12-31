@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0..\scripts\environment.cmd"
if errorlevel 1 goto fail
echo Replaying 2,304 multi-site trials with fixed public weather and sealed faults.
"%BBPY%" -I -B -X utf8 experiments\map_cases.py --workers 3
if errorlevel 1 goto fail
echo Replaying 256 multi-centre storms with the highest and lowest rates swapped.
"%BBPY%" -I -B -X utf8 experiments\rain_cells.py --workers 3
if errorlevel 1 goto fail
echo PASS  Map trials and results match the frozen reference files.
if not defined BB_NONINTERACTIVE pause
exit /b 0
:fail
echo BLACK BOX stopped. See the message above and README.md.
if not defined BB_NONINTERACTIVE pause
exit /b 1
