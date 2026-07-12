$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

function Read-PrivateValue([string]$Prompt) {
    $secure = Read-Host $Prompt -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
}

function Has-ConfiguredKey([string]$Path, [string]$Name) {
    if (-not (Test-Path $Path)) { return $false }
    $match = Select-String -Path $Path -Pattern "^$Name=(.{10,})$" -Quiet
    return [bool]$match
}

Write-Host ""
Write-Host "Terra Climate Action Tracker" -ForegroundColor Green
Write-Host "Setting up the application. Keys entered below are hidden; press Enter to skip optional features." -ForegroundColor DarkGray
Write-Host ""

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python was not found. Install Python 3.11 or newer from python.org and enable 'Add Python to PATH'."
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Host "Creating the private Python environment..."
    & py -3 -m venv .venv
}

Write-Host "Installing Terra and Composio support..."
& $Python -m pip install --disable-pip-version-check -e ".[test,composio]"

$EnvFile = Join-Path $Root ".env.local"
$NeedsOpenAI = -not (Has-ConfiguredKey $EnvFile "OPENAI_API_KEY")
$NeedsComposio = -not (Has-ConfiguredKey $EnvFile "COMPOSIO_API_KEY")

if ($NeedsOpenAI -or $NeedsComposio) {
    if ($NeedsOpenAI) {
        $OpenAIKey = Read-PrivateValue "OpenAI API key (optional AI planner)"
    }
    else {
        $OpenAIKey = ((Select-String -Path $EnvFile -Pattern '^OPENAI_API_KEY=(.+)$').Matches[0].Groups[1].Value)
    }

    if ($NeedsComposio) {
        $ComposioKey = Read-PrivateValue "Composio API key (optional Sheets and Slack)"
    }
    else {
        $ComposioKey = ((Select-String -Path $EnvFile -Pattern '^COMPOSIO_API_KEY=(.+)$').Matches[0].Groups[1].Value)
    }

    $ComposioEnabled = if ([string]::IsNullOrWhiteSpace($ComposioKey)) { "false" } else { "true" }

    @"
OPENAI_API_KEY=$OpenAIKey
OPENAI_MODEL=gpt-5.4-mini
COMPOSIO_API_KEY=$ComposioKey
COMPOSIO_ENABLED=$ComposioEnabled
COMPOSIO_TOOLKITS=GOOGLESHEETS,SLACK
COMPOSIO_CACHE_DIR=data/.composio
TRACKER_DB_FILE=data/terra.db
SESSION_COOKIE_SECURE=false
"@ | Set-Content -Path $EnvFile -Encoding utf8

    $OpenAIKey = $null
    $ComposioKey = $null
    Write-Host "Private settings saved locally." -ForegroundColor Green
}

Write-Host "Starting Terra..." -ForegroundColor Green
$SafeRoot = $Root.Replace("'", "''")
$SafePython = $Python.Replace("'", "''")
$ServerCommand = "Set-Location '$SafeRoot'; & '$SafePython' -m uvicorn app:app --host 127.0.0.1 --port 8000"
Start-Process powershell.exe -WorkingDirectory $Root -ArgumentList "-NoExit", "-NoProfile", "-Command", $ServerCommand
Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:8000"

Write-Host "Terra is open at http://127.0.0.1:8000" -ForegroundColor Green
