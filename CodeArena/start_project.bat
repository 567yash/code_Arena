@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.11 or newer and add it to PATH.
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating the local Python environment...
  py -3 -m venv .venv || exit /b 1
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 exit /b 1
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
if not exist ".env" copy ".env.example" ".env" >nul
python setup_local.py ensure-env
if errorlevel 1 exit /b 1
where npm >nul 2>nul
if errorlevel 1 (
  echo Node.js/npm was not found. Install Node.js 20 or newer, then run this script again.
  exit /b 1
)
npm install
if errorlevel 1 exit /b 1
npm run build:css
if errorlevel 1 exit /b 1
echo.
echo Runtime and database checks:
python setup_local.py verify
echo.
echo If MySQL credentials in .env are ready, initializing the CodeArena schema...
python -m flask --app app init-db
if errorlevel 1 (
  echo Schema initialization needs a running MySQL server and valid .env database credentials.
  echo Update .env, start MySQL and run this script again.
  exit /b 1
)
echo Starting CodeArena at http://127.0.0.1:5000
python app.py
endlocal
