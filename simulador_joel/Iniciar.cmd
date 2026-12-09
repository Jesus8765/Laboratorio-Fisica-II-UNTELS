@echo off
setlocal
cd /d "%~dp0"
title Simulador de elasticidad
if not exist "iniciar.py" goto not_extracted
if not exist "app.py" goto not_extracted
if not exist "elasticidad\ui.py" goto not_extracted
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -B iniciar.py
    goto finished
)
py -3.12 -c "print('PYTHON_OK')" 2>nul | findstr /x "PYTHON_OK" >nul
if not errorlevel 1 (
    py -3.12 -B iniciar.py
    goto finished
)
py -3 -c "import sys; print('PYTHON_OK' if sys.version_info >= (3,12) else 'NO')" 2>nul | findstr /x "PYTHON_OK" >nul
if not errorlevel 1 (
    py -3 -B iniciar.py
    goto finished
)
python -c "import sys; print('PYTHON_OK' if sys.version_info >= (3,12) else 'NO')" 2>nul | findstr /x "PYTHON_OK" >nul
if not errorlevel 1 (
    python -B iniciar.py
    goto finished
)
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
    "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -B iniciar.py
    goto finished
)
echo No se encontro una instalacion utilizable de Python.
echo Instala Python 3.12 o posterior desde https://www.python.org/downloads/windows/
echo Luego vuelve a abrir Iniciar.cmd.
pause
exit /b 1
:not_extracted
echo Faltan archivos del simulador en esta carpeta.
echo Primero haz clic derecho en el ZIP y selecciona Extraer todo.
echo Abre la carpeta extraida y ejecuta Iniciar.cmd desde alli.
pause
exit /b 1
:finished
echo.
echo El simulador se ha detenido. Si no llego a abrirse, revisa el mensaje anterior.
echo Los errores de Python se guardan en inicio.log.
pause
endlocal
