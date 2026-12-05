@echo off
rem Start Case Studio on Windows. First run sets up a private Python environment (needs internet once).
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo First run: setting up, this takes a few minutes...
  python -m venv venv || (echo Python was not found. Install Python 3.12 from python.org and tick "Add python.exe to PATH". & pause & exit /b 1)
  venv\Scripts\python -m pip install --upgrade pip
  venv\Scripts\python -m pip install -r requirements.txt
)
venv\Scripts\python app.py %*
pause
