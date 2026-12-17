@echo off
rem Arazi-Rota: sunucuyu baslatir ve tarayicida acar. Kapatmak icin bu pencereyi kapatin.
cd /d "%~dp0backend"
rem Bolge secimi: baslat.bat samandag  (varsayilan antakya)
if not "%~1"=="" set REGION=%~1
call ..\.venv\Scripts\activate.bat
start "" http://localhost:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
