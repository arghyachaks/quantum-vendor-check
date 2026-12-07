@echo off
REM Quantum Vendor Check - start on Windows with Docker Desktop.
REM The agent uses your local Ollama (default model gemma4:e4b-it-qat). Without it, built-in rules are used.
cd /d "%~dp0"

docker --version >nul 2>&1
if not %errorlevel%==0 (
  echo Docker Desktop is required: https://www.docker.com/products/docker-desktop/
  pause
  goto :eof
)

docker info >nul 2>&1
if %errorlevel%==0 goto :dockerup
echo Starting Docker Desktop...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
set /a tries=0
:waitdocker
timeout /t 5 >nul
docker info >nul 2>&1
if %errorlevel%==0 goto :dockerup
set /a tries+=1
if %tries% lss 36 goto :waitdocker
echo Docker Desktop did not start within 3 minutes. Open it manually, then run start.bat again.
pause
goto :eof

:dockerup
where ollama >nul 2>&1
if %errorlevel%==0 (
  echo Checking the local model...
  ollama list | findstr /i "gemma4:e4b-it-qat" >nul || echo The model is not pulled yet. Run:  ollama pull gemma4:e4b-it-qat
)
echo Building and starting Quantum Vendor Check (first run takes a few minutes)...
docker compose up -d --build
if not %errorlevel%==0 (
  echo Docker failed to start the app. See the messages above.
  pause
  goto :eof
)
echo.
echo Quantum Vendor Check is running at http://localhost:8090
echo To stop it later: docker compose down
start "" http://localhost:8090
timeout /t 10 >nul
