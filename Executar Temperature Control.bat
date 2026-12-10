@echo off
setlocal
cd /d "%~dp0"
title Temperature Control
set "VENV=%LOCALAPPDATA%\TemperatureControl\venv"

if not exist "%VENV%\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado.
    echo Execute primeiro: Instalar e executar.bat
    pause
    exit /b 1
)

call "%VENV%\Scripts\activate.bat"
python -m streamlit run app.py
endlocal
