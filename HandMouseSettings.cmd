@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONW=%~dp0.venv\Scripts\pythonw.exe"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
set "UI=%~dp0settings_ui.py"
if not exist "%PYTHON%" goto nopython
if not exist "%UI%" goto noui
if exist "%PYTHONW%" (
    start "Hand Mouse Settings" "%PYTHONW%" "%UI%"
) else (
    start "Hand Mouse Settings" "%PYTHON%" "%UI%"
)
exit /b 0

:nopython
echo [HandMouseController] Python virtual environment not found:
echo   %PYTHON%
echo Create it with:  py -3.11 -m venv .venv
echo Then run:         .venv\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1

:noui
echo [HandMouseController] settings_ui.py is missing next to this file:
echo   %~dp0
pause
exit /b 1
