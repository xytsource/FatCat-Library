@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv-build\Scripts\python.exe" (
    py -3.14 -m venv .venv-build
    if errorlevel 1 goto error
)
set "PY=.venv-build\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt pyinstaller==6.22.3 pip-audit || goto error
"%PY%" -m pip check || goto error
"%PY%" -m pip_audit -r requirements.txt || goto error
"%PY%" -m unittest discover -s tests -v || goto error
"%PY%" build_portable.py || goto error
exit /b 0
:error
echo Error de compilacion / Build failed
pause
exit /b 1
