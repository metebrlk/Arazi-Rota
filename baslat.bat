@echo off
rem Arazi-Rota: sunucuyu baslatir ve tarayicida acar. Kapatmak icin bu pencereyi kapatin.
cd /d "%~dp0backend"
call ..\.venv\Scripts\activate.bat
start "" http://localhost:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
