@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0..\scripts\environment.cmd"
if errorlevel 1 goto fail
echo Replaying independent calibration and 1,600 paired flood trials. Allow 10-20 minutes.
"%BBPY%" -I -B -X utf8 experiments\calibrate.py
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 experiments\flood.py
if errorlevel 1 goto fail
"%BBPY%" -I -B -X utf8 experiments\flood_boundary.py
if errorlevel 1 goto fail
echo PASS  Calibration, forecasts, interventions and observation checks match the reference files.
if not defined BB_NONINTERACTIVE pause
exit /b 0
:fail
echo BLACK BOX stopped. See the message above and README.md.
if not defined BB_NONINTERACTIVE pause
exit /b 1
