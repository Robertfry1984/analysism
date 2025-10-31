@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM Determine base directory (folder containing this script)
set "BASEDIR=%~dp0"
if "%BASEDIR:~-1%"=="\" set "BASEDIR=%BASEDIR:~0,-1%"

echo [Robs Analytics] Preparing to start...

REM Ensure venv exists for the clean clone
set "APP_DIR=%BASEDIR%\novelWriter"
set "VENV_DIR=%APP_DIR%\.venv"
set "PY_EXE=%VENV_DIR%\Scripts\python.exe"
set "PYW_EXE=%VENV_DIR%\Scripts\pythonw.exe"

if not exist "%PY_EXE%" (
  echo [Robs Analytics] Creating virtual environment...
  py -3 -m venv "%VENV_DIR%"
)

REM Ensure dependencies are installed
if exist "%PY_EXE%" (
  echo [Robs Analytics] Installing/updating Python dependencies...
  "%PY_EXE%" -m pip install --upgrade pip >nul 2>&1
  "%PY_EXE%" -m pip install -r "%APP_DIR%\requirements.txt" 1>"%APP_DIR%\_deps_install.log" 2>&1
)

REM Launch the application and capture PID
set "PID_FILE=%APP_DIR%\novelwriter.pid"
set "LOG_FILE=%APP_DIR%\novelwriter.log"
set "DATA_DIR=%APP_DIR%\userdata"

if exist "%PID_FILE%" del /f /q "%PID_FILE%" >nul 2>&1
if not exist "%DATA_DIR%" mkdir "%DATA_DIR%" >nul 2>&1
type nul > "%LOG_FILE%" 2>nul

echo [Robs Analytics] Launching application...
pushd "%APP_DIR%" >nul

if exist "%LOG_FILE%" del /f /q "%LOG_FILE%" >nul 2>&1
set "APP_PID="

REM Prefer console Python with logging so we can capture errors
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $exe='%PY_EXE%'; $wd='%APP_DIR%'; $script='%APP_DIR%\novelWriter.py'; $data='%DATA_DIR%'; $log='%LOG_FILE%'; $p=Start-Process -FilePath $exe -WorkingDirectory $wd -ArgumentList @($script,'--data',$data,'--debug') -PassThru -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError $log; Set-Content -NoNewline -Path '%PID_FILE%' -Value $p.Id" >nul 2>&1
if exist "%PID_FILE%" for /f %%I in ('type "%PID_FILE%"') do set "APP_PID=%%I"

REM Fallback to pythonw (no console) if console Python failed
if not defined APP_PID (
  powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $exe='%PYW_EXE%'; $wd='%APP_DIR%'; $script='%APP_DIR%\novelWriter.py'; $data='%DATA_DIR%'; $p=Start-Process -FilePath $exe -WorkingDirectory $wd -ArgumentList @($script,'--data',$data,'--debug') -PassThru; Set-Content -NoNewline -Path '%PID_FILE%' -Value $p.Id" >nul 2>&1
  if exist "%PID_FILE%" for /f %%I in ('type "%PID_FILE%"') do set "APP_PID=%%I"
)

popd >nul

if defined APP_PID goto :started
echo [Robs Analytics] Started (PID not captured). Check that Python/PowerShell is available.
goto :done

:started
echo [Robs Analytics] Started with PID !APP_PID! - PID file: "!PID_FILE!"

powershell -NoProfile -Command "Start-Sleep -Seconds 5; $p=Get-Process -Id %APP_PID% -ErrorAction SilentlyContinue; $alive = $null -ne $p; if (-not $alive) { Write-Host '[Robs Analytics] Process exited shortly after start. See log:'; if (Test-Path '%LOG_FILE%') { Get-Content -TotalCount 200 '%LOG_FILE%' } else { Write-Host '  (no log file found)' }; exit 2 } else { exit 0 }"

:done

echo [Robs Analytics] Done.
endlocal

