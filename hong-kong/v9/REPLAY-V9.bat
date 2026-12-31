@echo off
setlocal
if "%~1"=="" goto guide
set "FOLDER=%~f1"
set "RECEIPT=%~f2"
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
if not exist "%FOLDER%\Verification.json" goto guide
if "%~2"=="" goto plain
"runtime\python\python.exe" -I -B -X utf8 "tools\nine_reforecast.py" "%FOLDER%" --receipt "%RECEIPT%"
exit /b %ERRORLEVEL%
:plain
"runtime\python\python.exe" -I -B -X utf8 "tools\nine_reforecast.py" "%FOLDER%"
exit /b %ERRORLEVEL%
:guide
echo Drop a complete opened V9 challenge folder on this script, or run
echo REPLAY-V9.bat "challenge directory" ["independent judge receipt.json"]
pause
exit /b 1
