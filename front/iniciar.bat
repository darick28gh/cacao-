@echo off
cd /d "%~dp0"
echo Frontend en http://localhost:5800  Cierre esta ventana para apagarlo.
python -m http.server 5800 --bind 127.0.0.1
pause
