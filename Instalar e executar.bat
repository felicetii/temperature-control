@echo off
setlocal
cd /d "%~dp0"
title Temperature Control - Instalacao

set "PYTHON=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
set "VENV=%LOCALAPPDATA%\TemperatureControl\venv"

if not exist "%PYTHON%" (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Python nao foi encontrado. Instale Python 3.14 ou superior.
        pause
        exit /b 1
    )
    set "PYTHON=python"
)

if not exist "%VENV%\Scripts\python.exe" (
    echo Criando ambiente virtual fora da pasta sincronizada...
    if not exist "%LOCALAPPDATA%\TemperatureControl" mkdir "%LOCALAPPDATA%\TemperatureControl"
    "%PYTHON%" -m venv "%VENV%"
    if errorlevel 1 goto erro
)

call "%VENV%\Scripts\activate.bat"
echo Instalando dependencias testadas...
if exist "requirements-lock.txt" (
    python -m pip install -r requirements-lock.txt
) else (
    python -m pip install -r requirements.txt
)
if errorlevel 1 goto erro

echo.
echo Abrindo Temperature Control em http://127.0.0.1:8501
python -m streamlit run app.py
goto fim

:erro
echo.
echo Ocorreu um erro durante a instalacao. Consulte a mensagem acima.
pause
exit /b 1

:fim
endlocal
