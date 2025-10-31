@echo off
setlocal EnableExtensions

set "BASEDIR=%~dp0"
if "%BASEDIR:~-1%"=="\" set "BASEDIR=%BASEDIR:~0,-1%"
set "APP_DIR=%BASEDIR%\novelWriter"
set "VENV_DIR=%APP_DIR%\.venv"
set "PYW_EXE=%VENV_DIR%\Scripts\pythonw.exe"

if not exist "%PYW_EXE%" (
  echo [Robs Analytics] Creating virtual environment...
  py -3 -m venv "%VENV_DIR%" || goto :eof
)

echo [Robs Analytics] Installing dependencies (quiet)...
"%VENV_DIR%\Scripts\python.exe" -m pip install -r "%APP_DIR%\requirements.txt" 1>"%APP_DIR%\_deps_install.log" 2>&1

if not exist "%APP_DIR%\userdata" mkdir "%APP_DIR%\userdata" >nul 2>&1
echo [Robs Analytics] Launching...
pushd "%APP_DIR%" >nul
start "Robs Analytics" "%PYW_EXE%" "%APP_DIR%\novelWriter.py" --data "%APP_DIR%\userdata" --debug
popd >nul
echo [Robs Analytics] Launched.
endlocal

