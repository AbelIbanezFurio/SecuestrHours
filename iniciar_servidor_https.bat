@echo off
title SecuestrHours HTTPS Server
echo ========================================================
echo  Iniciando SecuestrHours - Servidor HTTPS Seguro
echo ========================================================
echo.
cd /d "%~dp0backend"
start https://127.0.0.1:8443/
python run_https.py
pause
