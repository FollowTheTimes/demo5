@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  if exist "..\.venv\Scripts\python.exe" (
    set "PY=..\.venv\Scripts\python.exe"
  ) else (
    python -m venv .venv || goto fail
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
    set "PY=.venv\Scripts\python.exe"
  )
) else (
  set "PY=.venv\Scripts\python.exe"
)
if not exist "node_modules\.bin\vite.cmd" call npm ci --no-audit --no-fund || goto fail
call npm run build || goto fail
echo http://127.0.0.1:8765
"%PY%" run.py
exit /b %errorlevel%
:fail
echo Setup failed. Check Python, Node.js and network access.
pause
exit /b 1
