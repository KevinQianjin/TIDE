@echo off
setlocal
cd /d "%~dp0"
if exist "GET-ASSETS.cmd" (
  call "%~dp0GET-ASSETS.cmd"
  if errorlevel 1 exit /b 1
)
if not exist "runtime\python\python.exe" goto incomplete
if not exist "web\hk-scene.bin" goto incomplete
if not exist "data\adaptive\drain-transfer.npz" goto incomplete
title TIDE Hong Kong - Autonomous Model Selection
if not exist ".run" mkdir ".run"
set "TEMP=%~dp0.run"
set "TMP=%TEMP%"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
"runtime\python\python.exe" -I -B -X utf8 -m metropolis %*
if errorlevel 1 (
  pause
  exit /b 1
)
endlocal
exit /b 0

:incomplete
echo Incomplete TIDE Hong Kong installation. Extract the entire Windows package from
echo https://github.com/KevinQianjin/TIDE/releases/tag/autonomous-2026.12
pause
exit /b 1
