@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.14 -m venv .venv
    if errorlevel 1 goto error
)
if not exist ".venv\fatcat-deps-0.6.1.ok" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto error
    type nul > ".venv\fatcat-deps-0.6.1.ok"
)
".venv\Scripts\python.exe" main.py
if errorlevel 1 goto error
exit /b 0
:error
echo No se pudo iniciar FatCat Library / Could not start FatCat Library.
pause
exit /b 1
