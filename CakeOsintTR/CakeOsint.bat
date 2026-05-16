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
    echo Python bulunamadi.
    echo Once Python 3.10+ kur, sonra bu klasorde install.bat dosyasini calistir.
    echo Indirme sayfasi: https://www.python.org/downloads/
    echo Kurarken "Add python.exe to PATH" secenegini isaretle.
    echo.
    pause
    exit /b 1
  )
  echo Sanal ortam bulunamadi. Once install.bat calistirilmali.
  echo Simdi install.bat baslatiliyor...
  call "%CAKEOS_CORE%\install.bat"
  if errorlevel 1 exit /b 1
  if exist "%CAKEOS_CORE%\.venv\Scripts\python.exe" (
    set "PYTHON=%CAKEOS_CORE%\.venv\Scripts\python.exe"
  )
)

call :check_deps
if errorlevel 1 (
  echo.
  echo Eksik Python paketleri bulundu. Kurulum tekrar calistiriliyor...
  call "%CAKEOS_CORE%\install.bat"
  if errorlevel 1 exit /b 1
  set "PYTHON=%CAKEOS_CORE%\.venv\Scripts\python.exe"
  call :check_deps
  if errorlevel 1 (
    echo.
    echo Gerekli Python paketleri hala eksik. install.bat ciktisini kontrol et.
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
