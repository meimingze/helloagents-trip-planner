param(
    [ValidateSet('All', 'Backend', 'Frontend')]
    [string]$Service = 'All',
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$backendDir = Join-Path $projectRoot 'backend'
$frontendDir = Join-Path $projectRoot 'frontend'
$pythonExe = Join-Path $backendDir 'venv\Scripts\python.exe'

function Test-LocalPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $pending = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        if (-not $pending.AsyncWaitHandle.WaitOne(300)) { return $false }
        $client.EndConnect($pending)
        return $true
    } catch { return $false } finally { $client.Dispose() }
}

function Start-ServiceConsole([string]$Name) {
    # EncodedCommand preserves spaces, Chinese characters and quotes in paths.
    $escapedScript = $PSCommandPath.Replace("'", "''")
    $command = "& '$escapedScript' -Service $Name"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
    Start-Process -FilePath 'powershell.exe' -WorkingDirectory $projectRoot `
        -ArgumentList @('-NoProfile', '-NoExit', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', $encoded) `
        -WindowStyle Normal | Out-Null
}

try {
    if ($Service -eq 'Backend') {
        $Host.UI.RawUI.WindowTitle = 'Trip Planner - Backend (close to stop)'
        Set-Location -LiteralPath $backendDir
        $env:PATH = "$(Join-Path $backendDir 'venv\Scripts');$(Join-Path $env:USERPROFILE '.local\bin');$env:PATH"
        & $pythonExe run.py
        if ($LASTEXITCODE -ne 0) { throw 'Backend exited with an error. See the traceback above.' }
        exit 0
    }

    if ($Service -eq 'Frontend') {
        $Host.UI.RawUI.WindowTitle = 'Trip Planner - Frontend (close to stop)'
        Set-Location -LiteralPath $frontendDir
        & npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
        if ($LASTEXITCODE -ne 0) { throw 'Frontend exited with an error. See the output above.' }
        exit 0
    }

    if (-not (Test-Path -LiteralPath $pythonExe)) {
        throw 'Missing backend virtual environment. Create backend\venv and install backend\requirements.txt first.'
    }
    if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        throw 'Node.js/npm was not found. Install Node.js, then reopen this launcher.'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $frontendDir 'node_modules\.bin\vite.cmd'))) {
        throw 'Frontend dependencies are missing. Run npm install in the frontend folder first.'
    }
    foreach ($directory in @($backendDir, $frontendDir)) {
        $envFile = Join-Path $directory '.env'
        if (-not (Test-Path -LiteralPath $envFile)) {
            Copy-Item -LiteralPath (Join-Path $directory '.env.example') -Destination $envFile
            throw "Created $envFile from the example. Fill in your API configuration, then launch again."
        }
    }

    Push-Location -LiteralPath $backendDir
    try {
        & $pythonExe -c 'import uvicorn; from app.config import get_settings; assert get_settings().port == 8000, "One-click launcher requires PORT=8000 in backend/.env"'
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependency/configuration check failed. See the output above.' }
    } finally { Pop-Location }

    if ($CheckOnly) {
        Write-Host 'Preflight passed: virtual environment, npm, frontend dependencies and configuration files are available.' -ForegroundColor Green
        exit 0
    }

    foreach ($port in @(8000, 5173)) {
        if (Test-LocalPort $port) {
            throw "Port $port is already in use. Close the previous server window before launching again. No existing processes were stopped."
        }
    }

    Start-ServiceConsole 'Backend'
    Start-ServiceConsole 'Frontend'
    Write-Host 'Starting backend and frontend. Keep the two service windows open.'
    $deadline = [DateTime]::UtcNow.AddSeconds(60)
    while ([DateTime]::UtcNow -lt $deadline) {
        if ((Test-LocalPort 8000) -and (Test-LocalPort 5173)) {
            try {
                $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2
                $page = Invoke-WebRequest -Uri 'http://127.0.0.1:5173' -UseBasicParsing -TimeoutSec 2
                if ($health.status -eq 'healthy' -and $page.StatusCode -eq 200) {
                    Start-Process 'http://127.0.0.1:5173'
                    Write-Host 'Ready: http://127.0.0.1:5173' -ForegroundColor Green
                    Write-Host 'To stop: press Ctrl+C in each service window, then close it.'
                    exit 0
                }
            } catch { }
        }
        Start-Sleep -Milliseconds 500
    }
    throw 'Startup did not finish within 60 seconds. Check the backend/frontend windows for errors. They have been left open.'
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
