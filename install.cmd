@echo off
rem Creates the Python environment and installs the dependencies.
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.10 or newer was not found.
    echo Install it with:  winget install Python.Python.3.12
    exit /b 1
)

python -m venv .venv || exit /b 1
".venv\Scripts\python.exe" -m pip install --upgrade pip || exit /b 1
".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1

echo.
echo Done. Start the app with hass-companion.cmd
echo Run hass-companion-debug.cmd instead to see its output in this window.
