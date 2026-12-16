@echo off
cd /d "%~dp0"
python -c "import sys;sys.exit(0 if sys.version_info>=(3,11) else 1)" || (echo Python 3.11 or newer is needed. & pause & exit /b 1)
if not exist .venv python -m venv .venv || goto :fail
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt || goto :fail
if not exist .env copy env.example .env >nul
start "ClinIQ API" cmd /k python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
echo Passwords: var\demo_logins.json  (created when the API window says startup complete)
python -m streamlit run ui\app.py --server.address localhost
goto :eof
:fail
echo Setup failed. Read the message above.
pause
