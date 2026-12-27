@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
set "LOG=%~dp0yj_studio_start.log"
echo.>>"%LOG%"
echo ===== %DATE% %TIME% start_studio.bat =====>>"%LOG%"

set "PY="
python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY ( py -3 -c "import sys" >nul 2>nul && set "PY=py" )
if not defined PY (
  echo [X] Python not found. Install Python 3.10+ and enable "Add to PATH".
  echo [X] ERROR: no python>>"%LOG%"
  pause
  exit /b 1
)
echo [i] interpreter: %PY%
%PY% -c "import sys;print(sys.version)">>"%LOG%" 2>&1

%PY% -c "import yuejian_tools.studio_server">>"%LOG%" 2>&1
if errorlevel 1 (
  echo [X] yuejian_tools not installed for this Python. Run:
  echo     %PY% -m pip install yuejian_eval-0.5.98-py3-none-any.whl
  echo [X] ERROR: import yuejian_tools.studio_server failed>>"%LOG%"
  pause
  exit /b 1
)

echo [i] Starting YueJian Studio... browser opens when ready (http://127.0.0.1:8765/)
echo [i] log: "%LOG%"   (close this window or press Ctrl+C to stop)
%PY% -m yuejian_tools.studio_server --port 8765 2>>"%LOG%"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo [X] Studio failed, exit code %RC%. See log: "%LOG%"
  echo [X] ERROR: exit code %RC%>>"%LOG%"
  pause
) else (
  echo [i] Studio exited normally.
)
endlocal
