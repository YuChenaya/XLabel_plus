@echo off
setlocal
if not exist "%~dp0.venv\Scripts\python.exe" (
    echo Run install_windows.ps1 first.
    pause
    exit /b 1
)
pushd "%~dp0"
"%~dp0.venv\Scripts\python.exe" "%~dp0run.py" %*
set "xlabel_exit=%errorlevel%"
popd
exit /b %xlabel_exit%
