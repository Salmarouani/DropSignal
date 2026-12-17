@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo.
echo Open http://127.0.0.1:8000 in your browser.
echo Keep this window open while using DropSignal.
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto fail
goto end
:fail
echo Installation or startup failed. Review the error above and README.md.
pause
:end
