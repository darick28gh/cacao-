@echo off
cd /d "%~dp0"
echo Backend en http://localhost:8800  (documentacion en /docs). Cierre esta ventana para apagarlo.
".venv\Scripts\python.exe" -m uvicorn app.main:app --port 8800
pause
