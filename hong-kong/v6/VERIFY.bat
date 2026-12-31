@echo off
setlocal
cd /d "%~dp0"
if exist "GET-ASSETS.cmd" (
  call "%~dp0GET-ASSETS.cmd"
  if errorlevel 1 exit /b 1
)
title TIDE Hong Kong v6 - Local evidence checks
if not exist "runtime\python\python.exe" goto missing
if not exist "tools\verify.py" goto missing
if not exist "SHA256SUMS.txt" goto missing
if not exist ".run" mkdir ".run"
set "TMP=%CD%\.run"
set "TEMP=%TMP%"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
echo Running offline checks of the release files, reference and recorded trials.
echo The original reference check uses a temporary copy in .run.
echo Allow several minutes and space for that copy. Keep this window open.
"runtime\python\python.exe" -I -B -X utf8 -u tools\verify.py
if errorlevel 1 goto failed
echo PASS - local files and recorded trial scores agree.
echo This check does not establish real-world performance.
if /I not "%~1"=="--quiet" pause
exit /b 0

:missing
echo Extract the entire TIDE HK v6 ZIP into a short, writable local folder.
:failed
echo FAIL - release checks did not complete. See the first error above.
if /I not "%~1"=="--quiet" pause
exit /b 1
