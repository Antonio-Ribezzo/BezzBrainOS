@echo off
setlocal
where python.exe >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 or newer is required. Install Python or run bezz.py using your existing environment.
  exit /b 1
)
python.exe -B "%~dp0bezz.py" %*
exit /b %errorlevel%
