@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto ready
echo Preparing a local Python environment...
if exist "%USERPROFILE%\miniconda3\python.exe" (
  "%USERPROFILE%\miniconda3\python.exe" -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto failed
:ready
"%PY%" -c "import flask" >nul 2>&1
if not errorlevel 1 goto mode
"%PY%" -m pip install "Flask>=3.1,<4"
if errorlevel 1 goto failed
:mode
if /i "%~1"=="check" goto check
if /i "%~1"=="live" goto live
echo Keep this window open while practising. Press Ctrl+C to stop.
"%PY%" app.py --practice --open --port 0
if errorlevel 1 goto failed
exit /b 0
:check
"%PY%" -m unittest -q
if errorlevel 1 goto failed
"%PY%" eval.py --practice
exit /b %errorlevel%
:live
if not exist ".env" copy /y ".env.example" ".env" >nul
if exist "%USERPROFILE%\miniconda3\python.exe" (
  "%USERPROFILE%\miniconda3\python.exe" -m pip --python .venv install -r requirements.txt
) else (
  "%PY%" -m pip install -r requirements.txt
)
if errorlevel 1 goto failed
"%PY%" private_setup.py
if errorlevel 1 goto failed
if /i "%~2"=="n8n" (
  call Start-n8n.cmd
  exit /b
)
"%PY%" eval.py
if errorlevel 1 goto failed
echo Live checks passed. Press Ctrl+C to stop the demo.
"%PY%" app.py --open --port 0
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup or checks did not complete. See README.md for help.
pause
exit /b 1
