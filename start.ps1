# Start everything for the demo
Write-Host "=== Behavioral Biometrics Engine Demo ===" -ForegroundColor Cyan

$DB_PORT = 5433
$REDIS_PORT = 6380
$API_PORT = 8081
$PROJECT = "d:\codes\Pack\behavioral-biometrics-engine"

# Check .venv exists
if (-not (Test-Path "$PROJECT\.venv\Scripts\uvicorn.exe")) {
    Write-Host "ERROR: .venv not found or uvicorn not installed." -ForegroundColor Red
    Write-Host "Run: python -m venv .venv && .venv\Scripts\pip install -e ." -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Kill anything on the API port
$proc = netstat -ano | Select-String ":${API_PORT}"
if ($proc) {
    $procId = ($proc -split '\s+')[-1]
    if ($procId -match '^\d+$') {
        Write-Host "Killing process on port $API_PORT (PID: $procId)" -ForegroundColor Yellow
        taskkill /F /PID $procId 2>$null | Out-Null
        Start-Sleep -Seconds 1
    }
}

# Check Docker is running
docker version >$null 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker is not running. Start Docker Desktop first." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

# Check containers - start if stopped, create if missing
$all = docker ps -a --format "{{.Names}}" 2>$null
if ($all -match "bb-db-2") {
    docker start bb-db-2 2>$null | Out-Null
    Write-Host "PostgreSQL started (was stopped)" -ForegroundColor Green
} else {
    Write-Host "Starting PostgreSQL on port $DB_PORT..." -ForegroundColor Yellow
    docker run -d --name bb-db-2 -e POSTGRES_PASSWORD=postgres -p "${DB_PORT}:5432" postgres:15-alpine
}

if ($all -match "bb-cache-2") {
    docker start bb-cache-2 2>$null | Out-Null
    Write-Host "Redis started (was stopped)" -ForegroundColor Green
} else {
    Write-Host "Starting Redis on port $REDIS_PORT..." -ForegroundColor Yellow
    docker run -d --name bb-cache-2 -p "${REDIS_PORT}:6379" redis:7-alpine
}

# Wait for DB
Start-Sleep -Seconds 5
$env:PGPASSWORD = "postgres"

# Create DB if needed (ignore errors like DB already exists)
docker exec -i bb-db-2 psql -U postgres -c "CREATE DATABASE biometrics;" 2>$null | Out-Null

# Apply schema (ignore NOTICE messages)
$schema = Get-Content "$PROJECT\server\storage\timescale\migrations\001_initial_schema.sql" -Raw
$null = $schema | docker exec -i bb-db-2 psql -U postgres -d biometrics 2>&1
Write-Host "Schema applied" -ForegroundColor Green

# Start API
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "API running at: http://localhost:${API_PORT}" -ForegroundColor Green
Write-Host "Demo page:      file:///D:/codes/Pack/behavioral-biometrics-engine/client/index.html" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host "========================================`n" -ForegroundColor Cyan

$env:DATABASE_URL = "postgresql://postgres:postgres@localhost:${DB_PORT}/biometrics"
$env:REDIS_URL = "redis://localhost:${REDIS_PORT}/0"
$env:PYTHONPATH = $PROJECT
& "$PROJECT\.venv\Scripts\uvicorn.exe" server.api.rest.app:app --host 0.0.0.0 --port $API_PORT --reload

Write-Host "`nServer stopped. Press Enter to close." -ForegroundColor Yellow
Read-Host
