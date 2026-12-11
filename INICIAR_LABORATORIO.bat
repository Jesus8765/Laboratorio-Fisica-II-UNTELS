@echo off
cd /d "%~dp0"
title Laboratorio de Fisica II - UNTELS
echo Verificando e instalando librerias necesarias...
py -m pip install -r requirements.txt
echo.
echo Abriendo interfaz principal...
py menu_principal.py
pause