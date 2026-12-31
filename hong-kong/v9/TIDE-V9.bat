@echo off
setlocal
cd /d "%~dp0"
title TIDE Hong Kong V9 - Local blind diagnosis
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
"runtime\python\python.exe" -I -B -X utf8 -m nine_desktop %*
if not errorlevel 1 exit /b 0
echo TIDE Hong Kong V9 could not start. Use VERIFY-V9.bat to check this copy.
pause
exit /b 1
