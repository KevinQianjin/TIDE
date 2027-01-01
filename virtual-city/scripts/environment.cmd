@echo off
cd /d "%~dp0.."
set "BBROOT=%CD%"
set "BBPY=%BBROOT%\runtime\python\python.exe"
set "TEMP=%BBROOT%\.work\temp"
set "TMP=%TEMP%"
set "TMPDIR=%TEMP%"
set "HOME=%BBROOT%\.work\home"
set "XDG_CACHE_HOME=%BBROOT%\.work\cache"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_CACHE_DIR=%XDG_CACHE_HOME%\pip"
set "PYTHONPATH="
set "PYTHONHOME="
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
if /i "%~1"=="replay" set "OPENBLAS_CORETYPE="
if not exist "%TEMP%" mkdir "%TEMP%"
if not exist "%HOME%" mkdir "%HOME%"
if not exist "%XDG_CACHE_HOME%" mkdir "%XDG_CACHE_HOME%"
if not exist "%BBPY%" goto setup
if not exist "runtime\python\python314._pth" goto setup
if not exist "runtime\lib\numpy\__init__.py" goto setup
if not exist "runtime\lib\fastapi\__init__.py" goto setup
if exist "runtime\.ready-3146-v1" goto ready

:setup
echo TIDE - Preparing the local Windows runtime. No download is required.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $bundle=[IO.Path]::Combine($env:BBROOT,'runtime\python-3.14.6-embed-amd64.zip'); $sha=[System.Security.Cryptography.SHA256]::Create(); $hex=[BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($bundle))).Replace('-',''); if($hex -ne 'df901e84a896ff1ee720ad03377e0c8d8c2244fda79808aeeaff6316df1cb75c'){throw 'Invalid CPython package'}"
if errorlevel 1 exit /b 2
if not exist "runtime\python" mkdir "runtime\python"
"%SystemRoot%\System32\tar.exe" -xf "runtime\python-3.14.6-embed-amd64.zip" -C "runtime\python"
if errorlevel 1 exit /b 2
"%BBPY%" -I -B -X utf8 scripts\install_local.py --stage-python
if errorlevel 1 exit /b 2
"%BBPY%" -I -B -X utf8 -c "from harbour.server import create_app; import numpy,websockets"
if errorlevel 1 exit /b 2
echo OK>runtime\.ready-3146-v1

:ready
if /i not "%~1"=="replay" exit /b 0
rem Probe in a separate process. OpenBLAS selects its kernels on first import.
"%BBPY%" -I -B -X utf8 -m harbour.replay_runtime
rem Exit 3 requests native dispatch. Other probe errors stop the replay.
if "%errorlevel%"=="3" exit /b 0
if errorlevel 1 exit /b 2
set "OPENBLAS_CORETYPE=Haswell"
exit /b 0
