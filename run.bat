@echo off
setlocal
cd /d "%~dp0"
set "HOME_DIR=%LOCALAPPDATA%\cctv-search"
if not defined CCTV_DATA_DIR set "CCTV_DATA_DIR=%HOME_DIR%\data"
if not exist "%HOME_DIR%\venv\Scripts\python.exe" (
    echo Run setup.bat first.
    pause
    exit /b 1
)
"%HOME_DIR%\venv\Scripts\python.exe" jarvis.py
if errorlevel 1 pause
