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
if not exist "data\autonomy\drain-attention.npz" goto incomplete
if not exist "data\autonomy\supply-attention.npz" goto incomplete
if not exist "data\autonomy\supply-stop.npz" goto incomplete
if not exist "data\autonomy\drain-stop.npz" goto incomplete
if not exist "data\autonomy\drain-test.npz" goto incomplete
if not exist "data\autonomy\drain-witness.npz" goto incomplete
title TIDE v6 Hong Kong - Blind Network Diagnosis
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
echo Incomplete local v6 installation. Please extract the entire TIDE HK v6 Windows package.
pause
exit /b 1
