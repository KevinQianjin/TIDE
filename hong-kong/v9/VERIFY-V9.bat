@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
"runtime\python\python.exe" -I -B -X utf8 tools\nine_verify.py
if errorlevel 1 exit /b 1
"runtime\python\python.exe" -I -B -X utf8 tests\test_nine.py
exit /b %ERRORLEVEL%
