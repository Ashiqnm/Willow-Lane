@echo off
setlocal
cd /d "%~dp0templates"
set "N8N_LISTEN_ADDRESS=127.0.0.1"
set "N8N_PORT=5678"
echo Opening the local Windows n8n editor at http://localhost:5678
echo Keep this window open. Press Ctrl+C to stop.
call n8n.cmd start --open
if errorlevel 1 pause
