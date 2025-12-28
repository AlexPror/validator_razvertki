@echo off
set VENV_PYTHON=c:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\.venv\Scripts\python.exe
set SCRIPT=src\main_gui.py

if not exist "%VENV_PYTHON%" (
    echo Error: Virtual environment python not found at %VENV_PYTHON%
    pause
    exit /b 1
)

if not exist "%SCRIPT%" (
    echo Error: Script not found at %SCRIPT%
    pause
    exit /b 1
)

echo Starting Drawing Validator...
"%VENV_PYTHON%" "%SCRIPT%"
if %errorlevel% neq 0 (
    echo Application exited with error.
    pause
)
