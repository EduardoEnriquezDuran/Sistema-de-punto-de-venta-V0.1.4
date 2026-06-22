@echo off
REM Crear_Ejecutable.bat
REM Ejecuta este archivo UNA SOLA VEZ para generar SistemaVentas.exe
REM Despues de esto ya no necesitas Python, ni este .bat, ni la terminal:
REM solo usaras el archivo .exe que se genera dentro de la carpeta "dist".

cd /d "%~dp0"
title Generando el ejecutable...

python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ============================================================
    echo  No se encontro Python instalado en esta computadora.
    echo  Descargalo de https://www.python.org/downloads/
    echo  Al instalarlo, marca la casilla "Add python.exe to PATH".
    echo  Luego vuelve a ejecutar este archivo.
    echo ============================================================
    echo.
    pause
    exit /b
)

echo Instalando los componentes necesarios (puede tardar unos minutos)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

echo.
echo Generando el archivo SistemaVentas.exe...
python -m PyInstaller --noconfirm --onefile --windowed --name "SistemaVentas" --icon "assets\icon.ico" --add-data "assets;assets" main.py

echo.
echo ============================================================
echo  Listo. Tu programa esta en:  dist\SistemaVentas.exe
echo  Copia ese archivo a donde quieras (por ejemplo tu Escritorio)
echo  y dale doble clic para abrir el sistema de ventas.
echo ============================================================
echo.
pause
