@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

call :find_python
if exist ".venv\Scripts\python.exe" (
  set "PYTHON=.venv\Scripts\python.exe"
)

if not defined PYTHON (
  echo.
  echo Python bulunamadi.
  echo Python 3.10+ kur ve kurulumda "Add python.exe to PATH" secenegini isaretle.
  echo Indirme sayfasi: https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  %PYTHON% -m venv .venv
  if errorlevel 1 (
    echo Python venv olusturulamadi. Python 3.10+ kurulu oldugundan emin ol.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
  echo pip guncellemesi basarisiz oldu.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 (
  echo CakeOsint kurulumu basarisiz oldu.
  pause
  exit /b 1
)
echo.
echo Kurulum tamamlandi. CakeOsint.bat ile baslatabilirsin.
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
