@echo off
REM Iniciar_Programa.bat
REM Doble clic en este archivo para abrir el Sistema de Punto de Venta.
REM Requiere tener Python instalado (https://www.python.org/downloads/).

cd /d "%~dp0"
title Sistema de Punto de Venta

python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ============================================================
    echo  No se encontro Python instalado en esta computadora.
    echo  Descargalo de https://www.python.org/downloads/
    echo  Al instalarlo, marca la casilla "Add python.exe to PATH".
    echo ============================================================
    echo.
    pause
    exit /b
)

python -m pip show reportlab >nul 2>&1
if errorlevel 1 (
    echo Instalando componentes necesarios, esto solo pasa la primera vez...
    python -m pip install -r requirements.txt
)

python main.py

if errorlevel 1 (
    echo.
    echo El programa se cerro con un error. Revisa el mensaje de arriba.
    pause
)
