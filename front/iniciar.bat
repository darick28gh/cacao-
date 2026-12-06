@echo off
cd /d "%~dp0"
echo Frontend en http://localhost:5800  Cierre esta ventana para apagarlo.
python servidor.py 5800
pause
