<#
.SYNOPSIS
    Starts Resonate on this computer: backend, frontend, and a browser window.
.EXAMPLE
    .\run.ps1
.EXAMPLE
    .\run.ps1 -Demo     # simulated AI replies, no API key needed
.EXAMPLE
    .\run.ps1 -Test     # runs the backend tests and frontend checks instead
.NOTES
    Frontend changes show up at once. After a backend change, stop with Ctrl+C
    and run this again. (Uvicorn's auto-reload sends Ctrl+C to every program in
    the same window on Windows, which would stop the frontend as well.)
#>
param(
    [switch]$Demo,
    [switch]$Test,
    [switch]$NoBrowser,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$envFile = Join-Path $backend '.env'

function Write-Step([string]$text) { Write-Host "> $text" -ForegroundColor Cyan }

function Assert-Command([string]$name, [string]$hint) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name was not found. $hint" }
}

function Invoke-Checked([scriptblock]$command, [string]$what) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
}

function New-RandomText([int]$length) {
    # No look-alike characters, so it can be read out or typed.
    $letters = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    $bytes = New-Object byte[] $length
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    $random.GetBytes($bytes)
    $random.Dispose()
    -join ($bytes | ForEach-Object { $letters[$_ % $letters.Length] })
}

# Installs only when the list of packages has changed since last time.
function Update-Packages([string]$source, [string]$stamp, [scriptblock]$install, [string]$what) {
    $hash = (Get-FileHash $source).Hash
    if ((Test-Path $stamp) -and ((Get-Content $stamp -Raw).Trim() -eq $hash)) { return }
    Write-Step "Installing $what (first run or packages changed)"
    Invoke-Checked $install "Installing $what"
    Set-Content -Path $stamp -Value $hash -Encoding ascii
}

function Find-FreePort([int]$port) {
    $used = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $_.LocalPort })
    foreach ($candidate in $port..($port + 50)) {
        if ($used -notcontains $candidate) {
            if ($candidate -ne $port) { Write-Host "  Port $port is in use, so $candidate is used instead." -ForegroundColor Yellow }
            return $candidate
        }
    }
    throw "No free port was found between $port and $($port + 50)."
}

function Stop-Tree($process) {
    if ($process -and -not $process.HasExited) {
        # Both servers start child processes; /T ends those too.
        & taskkill.exe /PID $process.Id /T /F *> $null
    }
}

# --- requirements ---------------------------------------------------------------
Assert-Command python 'Install Python 3.11 or newer from https://www.python.org/downloads/'
Assert-Command node 'Install Node.js 22 or newer from https://nodejs.org/'
& python -c 'import sys; sys.exit(sys.version_info < (3, 11))'
if ($LASTEXITCODE -ne 0) { throw 'Resonate needs Python 3.11 or newer.' }

if (-not (Test-Path $python)) {
    Write-Step 'Creating the Python environment'
    Invoke-Checked { & python -m venv (Join-Path $backend '.venv') } 'Creating the Python environment'
}
Update-Packages (Join-Path $backend 'requirements.txt') (Join-Path $backend '.venv\installed.txt') {
    & $python -m pip install --quiet --disable-pip-version-check -r (Join-Path $backend 'requirements-dev.txt')
} 'backend packages'
Update-Packages (Join-Path $frontend 'package-lock.json') (Join-Path $frontend 'node_modules\.installed') {
    & npm.cmd ci --prefix $frontend --no-fund --no-audit --loglevel=error
} 'frontend packages'

if ($Test) {
    Push-Location $backend
    try { Invoke-Checked { & $python -m pytest -q } 'Backend tests' } finally { Pop-Location }
    Push-Location $frontend
    try {
        Invoke-Checked { & npm.cmd run lint } 'Frontend lint'
        Invoke-Checked { & npm.cmd run build } 'Frontend build'
    } finally { Pop-Location }
    Write-Host 'All checks passed.' -ForegroundColor Green
    return
}

# --- first-run settings -----------------------------------------------------------
if (-not (Test-Path $envFile)) {
    Write-Step 'Creating backend\.env with random secrets'
    $text = Get-Content (Join-Path $backend '.env.example') -Raw
    $text = $text -replace '(?m)^APP_SECRET=\r?$', "APP_SECRET=$(New-RandomText 48)"
    $text = $text -replace '(?m)^SIGNUP_SECRET_KEY=\r?$', "SIGNUP_SECRET_KEY=$(New-RandomText 12)"
    $text = $text -replace '(?m)^EXPERIMENTER_USERNAME=\r?$', 'EXPERIMENTER_USERNAME=experimenter'
    $text = $text -replace '(?m)^EXPERIMENTER_PASSWORD=\r?$', "EXPERIMENTER_PASSWORD=$(New-RandomText 16)"
    [IO.File]::WriteAllText($envFile, $text)
}

$BackendPort = Find-FreePort $BackendPort
$FrontendPort = Find-FreePort $FrontendPort

# --- start -------------------------------------------------------------------------
$savedDemo = $env:DEMO_MODE
$savedUrl = $env:BACKEND_URL
$api = $null
$web = $null
try {
    if ($Demo) { $env:DEMO_MODE = 'true' }
    $env:BACKEND_URL = "http://127.0.0.1:$BackendPort"

    Write-Step 'Starting the backend'
    $api = Start-Process $python -WorkingDirectory $backend -NoNewWindow -PassThru -ArgumentList @(
        '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', $BackendPort)
    $status = $null
    foreach ($attempt in 1..60) {
        if ($api.HasExited) { throw 'The backend stopped. See the message above.' }
        try { $status = Invoke-RestMethod "$env:BACKEND_URL/api/status" -TimeoutSec 2; break } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $status) { throw 'The backend did not start within 30 seconds.' }

    Write-Step 'Starting the frontend'
    $web = Start-Process node -WorkingDirectory $frontend -NoNewWindow -PassThru -ArgumentList @(
        'node_modules/next/dist/bin/next', 'dev', '--port', $FrontendPort)
    $site = "http://localhost:$FrontendPort"
    foreach ($attempt in 1..120) {
        if ($web.HasExited) { throw 'The frontend stopped. See the message above.' }
        try { $null = Invoke-WebRequest $site -UseBasicParsing -TimeoutSec 30; break } catch { Start-Sleep -Milliseconds 500 }
    }

    Write-Host ''
    Write-Host '  Resonate is running' -ForegroundColor Green
    Write-Host "  App           $site"
    Write-Host "  Experimenter  $site/experimenter"
    Write-Host '  Your sign-up key and console login are in backend\.env'
    if ($status.demo) {
        Write-Host '  Demo mode: AI replies are simulated.' -ForegroundColor Yellow
    } elseif (-not $status.ai_ready) {
        Write-Host '  No AI key yet. Add one to backend\.env and restart, or add it in the console,' -ForegroundColor Yellow
        Write-Host '  or stop this and run: .\run.ps1 -Demo' -ForegroundColor Yellow
    }
    Write-Host '  Press Ctrl+C to stop.'
    Write-Host ''
    if (-not $NoBrowser) { Start-Process $site }

    while (-not $api.HasExited -and -not $web.HasExited) { Start-Sleep -Seconds 1 }
    Write-Host 'One of the servers stopped, so the other is being stopped too.' -ForegroundColor Yellow
} finally {
    Stop-Tree $web
    Stop-Tree $api
    $env:DEMO_MODE = $savedDemo
    $env:BACKEND_URL = $savedUrl
}
