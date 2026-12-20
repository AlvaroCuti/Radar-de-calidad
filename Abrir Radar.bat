@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Preparando el entorno la primera vez...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
start "" cmd /c "timeout /t 3 >nul & start http://localhost:5057"
.venv\Scripts\python app.py %*
pause
