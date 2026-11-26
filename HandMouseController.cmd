@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
set "LAUNCHER=%~dp0launcher.py"
if not exist "%PYTHON%" goto nopython
if not exist "%LAUNCHER%" goto nolauncher
start "Hand Mouse Listener" /min "%PYTHON%" "%LAUNCHER%"
exit /b 0

:nopython
echo [HandMouseController] Python virtual environment not found:
echo   %PYTHON%
echo Create it with:  py -3.11 -m venv .venv
echo Then run:         .venv\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1

:nolauncher
echo [HandMouseController] launcher.py is missing next to this file:
echo   %~dp0
pause
exit /b 1
