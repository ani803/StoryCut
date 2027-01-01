@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv || py -3 -m venv .venv || python -m venv .venv || goto error
:deps
".venv\Scripts\python.exe" -c "import av,numpy,PIL,tkinter" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto error
exit /b
:error
echo Setup or launch failed. Check the messages above. Use Python 3.12 64-bit with Tcl/Tk installed.
pause
