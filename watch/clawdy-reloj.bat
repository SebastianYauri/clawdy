@echo off
chcp 65001 >nul
title Clawdy en el reloj
cd /d "%~dp0.."

echo.
echo  === Clawdy en el reloj ===
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo  No encuentro Python. Instalalo desde https://www.python.org y vuelve a abrir este archivo.
  pause
  exit /b 1
)

rem El icono de la bandeja usa pystray; si falta, lo instala una vez.
python -c "import pystray" >nul 2>nul || python -m pip install --quiet --user pystray pillow

echo  1) Preparando los avisos y mandando uno de prueba...
echo.
python clawdy.py --watch-setup
echo.
echo  -----------------------------------------------------------------
echo   En el celular: abre ntfy, toca + y escribe el TEMA de arriba
echo   (el que empieza con clawdy-). En Mi Fitness, activa ntfy en
echo   Notificaciones de apps para que el reloj vibre.
echo  -----------------------------------------------------------------
echo.

echo  2) Abriendo Clawdy (cierro el Clawdy instalado, que no trae los avisos)...
python clawdy.py --quit >nul 2>nul
start "" pythonw clawdy.py

echo.
echo  Listo. Deja Clawdy abierto: cuando Claude termine, te pida permiso
echo  o se acerque a un limite, tu reloj va a vibrar.
echo.
pause
