@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "CAKEOS_CORE=%~dp0"
set "PYTHONPATH=%CAKEOS_CORE%"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"

if exist "%CAKEOS_CORE%\.venv\Scripts\python.exe" (
  set "PYTHON=%CAKEOS_CORE%\.venv\Scripts\python.exe"
) else (
  call :find_python
  if not defined PYTHON (
    echo.
    echo Python was not found.
    echo Install Python 3.10+ first, then run install.bat in this folder.
    echo Download page: https://www.python.org/downloads/
    echo During setup, enable "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
  )
  echo Virtual environment was not found. install.bat must run first.
  echo Starting install.bat now...
  call "%CAKEOS_CORE%\install.bat"
  if errorlevel 1 exit /b 1
  if exist "%CAKEOS_CORE%\.venv\Scripts\python.exe" (
    set "PYTHON=%CAKEOS_CORE%\.venv\Scripts\python.exe"
  )
)

call :check_deps
if errorlevel 1 (
  echo.
  echo Missing Python packages were found. Running setup again...
  call "%CAKEOS_CORE%\install.bat"
  if errorlevel 1 exit /b 1
  set "PYTHON=%CAKEOS_CORE%\.venv\Scripts\python.exe"
  call :check_deps
  if errorlevel 1 (
    echo.
    echo Required Python packages are still missing. Check the install.bat output.
    pause
    exit /b 1
  )
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%CAKEOS_CORE%\cakeos_splash.ps1" -WaitForKey
"%PYTHON%" "%CAKEOS_CORE%\cakeos.py"
if exist "CakeOsint.html" start "" "CakeOsint.html"
echo.
pause
exit /b 0

:find_python
if exist "%~dp0..\..\CakeOsCore\.venv\Scripts\python.exe" (
  set "PYTHON=%~dp0..\..\CakeOsCore\.venv\Scripts\python.exe"
  exit /b 0
)
where py >nul 2>nul
if not errorlevel 1 (
  set "PYTHON=py -3"
  exit /b 0
)
where python >nul 2>nul
if not errorlevel 1 (
  set "PYTHON=python"
  exit /b 0
)
exit /b 0

:check_deps
"%PYTHON%" -c "import aiodns, aiohttp, aiohttp_socks, requests, bs4, colorama" >nul 2>nul
exit /b %ERRORLEVEL%
