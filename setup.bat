@echo off
setlocal
cd /d "%~dp0"
rem The environment and the footage live outside OneDrive, which would try to upload several GB.
set "HOME_DIR=%LOCALAPPDATA%\cctv-search"
set "VENV=%HOME_DIR%\venv"

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY if exist "%USERPROFILE%\anaconda3\python.exe" set PY="%USERPROFILE%\anaconda3\python.exe"
if not defined PY if exist "%ProgramData%\anaconda3\python.exe" set PY="%ProgramData%\anaconda3\python.exe"
if not defined PY (
    echo Python was not found. Install Python 3.12 from https://www.python.org/downloads/ and run this again.
    goto :fail
)
%PY% -c "import sys; sys.exit(not (3,10) <= sys.version_info[:2] <= (3,14))"
if errorlevel 1 (
    echo This project needs Python 3.10 to 3.14. Install Python 3.12 from https://www.python.org/downloads/
    goto :fail
)

echo [1/4] Creating the environment
%PY% -m venv "%VENV%" || goto :fail
"%VENV%\Scripts\python.exe" -c "import sqlite3, ssl" || goto :fail
"%VENV%\Scripts\python.exe" -m pip install --upgrade pip || goto :fail

nvidia-smi >nul 2>&1
if errorlevel 1 (
    echo [2/4] No NVIDIA GPU found, installing PyTorch for CPU
    "%VENV%\Scripts\python.exe" -m pip install torch torchvision || goto :fail
) else (
    echo [2/4] NVIDIA GPU found, installing PyTorch with CUDA. This is a large download.
    "%VENV%\Scripts\python.exe" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 || goto :fail
)

echo [3/4] Installing the other packages
"%VENV%\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-dev.txt || goto :fail

echo [4/4] Running the tests
"%VENV%\Scripts\python.exe" -m pytest -q || goto :fail
"%VENV%\Scripts\python.exe" -c "import torch; print('GPU ready:', torch.cuda.is_available())"
echo.
echo Setup finished. Double-click run.bat to start the app.
pause
exit /b 0

:fail
echo.
echo Setup stopped. The message above says why.
pause
exit /b 1
