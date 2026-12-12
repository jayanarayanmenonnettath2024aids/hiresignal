@echo off
setlocal

REM Launches the full HireSignal stack via Docker Compose.
cd /d "%~dp0"

set "ENABLE_BUILD=0"
set "SHOW_LOGS=0"
set "AUTO_OPEN=1"

if /I "%~1"=="rebuild" set "ENABLE_BUILD=1"
if /I "%~1"=="logs" set "SHOW_LOGS=1"
if /I "%~2"=="rebuild" set "ENABLE_BUILD=1"
if /I "%~2"=="logs" set "SHOW_LOGS=1"
if /I "%~1"=="noopen" set "AUTO_OPEN=0"
if /I "%~2"=="noopen" set "AUTO_OPEN=0"

echo [1/5] Checking Docker availability...
docker --version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Docker is not installed or not in PATH.
  exit /b 1
)

docker compose version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Docker Compose v2 is required ^(docker compose^).
  exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
  echo ERROR: Docker engine is not running.
  echo.
  echo Please start Docker Desktop and wait until it shows "Engine running",
  echo then run this script again.
  exit /b 1
)

echo [2/5] Starting all services (postgres, redis, backend, worker, frontend, nginx)...
if "%ENABLE_BUILD%"=="1" (
  echo Build mode enabled ^(this can be noisy and slower^).
  docker compose up -d --build
) else (
  docker compose up -d
)
if errorlevel 1 (
  echo ERROR: Failed to start Docker Compose services.
  exit /b 1
)

echo [3/5] Waiting for backend health endpoint...
set /a retries=0
set /a max_retries=45
:wait_backend
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r=Invoke-WebRequest -Uri 'http://localhost:8000/health' -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto backend_ready
set /a retries+=1
if %retries% geq %max_retries% (
  echo WARNING: Backend did not report healthy in time. Continuing anyway.
  goto seed_step
)
timeout /t 2 /nobreak >nul
goto wait_backend

:backend_ready
echo Backend is healthy.

:seed_step
echo [4/5] Seeding demo data (safe to run multiple times depending on script behavior)...
docker compose exec -T -w /app backend sh -lc "PYTHONPATH=/app python scripts/seed_db.py"
if errorlevel 1 (
  echo WARNING: Seed script failed or data may already exist. Continuing.
)

echo [5/5] Stack is up.
echo.
echo ================================================
echo Frontend:   http://localhost
echo Frontend dev: http://localhost:5173
echo API Docs:   http://localhost:8000/docs
echo Health:     http://localhost:8000/health
echo ================================================
echo.
echo Useful commands:
echo   docker compose ps
echo   docker compose logs -f
echo   docker compose down

if "%AUTO_OPEN%"=="1" (
  start "" "http://localhost"
)

if "%SHOW_LOGS%"=="1" (
  echo Opening live logs. Press Ctrl+C to stop log tailing.
  docker compose logs -f
)

endlocal
exit /b 0
