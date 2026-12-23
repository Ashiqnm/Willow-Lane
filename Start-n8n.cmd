@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  call Start.cmd check
  if errorlevel 1 goto fail
)
echo Local n8n must be active at http://localhost:5678
echo Use Willow_Lane_Docker.json for Docker Desktop or Willow_Lane_n8n.json for Windows npm.
echo Keep this window open. Press Ctrl+C to stop.
".venv\Scripts\python.exe" app.py --n8n --open
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check that port 51762 is free. See N8N.md.
pause
exit /b 1
