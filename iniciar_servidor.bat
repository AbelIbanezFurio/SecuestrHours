@echo off
title SecuestrHours Server
echo ========================================================
echo  Iniciando SecuestrHours - Servidor Local (DAW)
echo ========================================================
echo.
echo  Abriendo aplicacion local en: http://127.0.0.1:8000/
echo  Accesible en red LAN en:     http://^<tu-IP-local^>:8000/
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    for /f "tokens=1" %%b in ("%%a") do echo   - http://%%b:8000/
)
echo  Para detener el servidor, pulsa Ctrl + C en esta ventana.
echo.
cd /d "%~dp0backend"
start http://127.0.0.1:8000/
python manage.py runserver 0.0.0.0:8000
pause
