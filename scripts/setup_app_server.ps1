<#
.SYNOPSIS
  Dramzen app server - one-shot setup (Docker: Postgres, Redis, Django API, Celery worker, React UI).

.DESCRIPTION
  Run from anywhere (it finds the repo):
      powershell -ExecutionPolicy Bypass -File scripts\setup_app_server.ps1

  Steps: check Docker -> create/update .env -> verify the GPU server (health + API key) ->
         build and start all containers -> wait until the API reports the right mode -> print URLs.

  Safe to re-run. Existing .env values (including the GPU key) are reused unless you pass new ones.

.PARAMETER GpuUrl
  Base URL of the GPU server, e.g. http://31.13.216.156:62154 (printed by scripts/setup_gpu_box.sh).

.PARAMETER GpuApiKey
  Bearer key of the GPU server. If omitted, the existing .env value is used, else you are prompted
  (input hidden). The key is only written to .env (gitignored) and is never printed.

.PARAMETER Mock
  No GPU: run in Mock Mode with canned scripts and placeholder media.

.PARAMETER JobTimeout
  Seconds the worker waits for one GPU job (queueing + model swap + generation). Default 1800.

.PARAMETER NoBuild
  Skip image rebuild (just recreate containers).

.PARAMETER SkipGpuCheck
  Don't contact the GPU server before starting (e.g. it is still booting).
#>
[CmdletBinding()]
param(
    [string]$GpuUrl,
    [string]$GpuApiKey,
    [switch]$Mock,
    [int]$JobTimeout = 1800,
    [switch]$NoBuild,
    [switch]$SkipGpuCheck
)

# 'Continue' on purpose: Windows PowerShell 5.1 turns any native-command stderr text (e.g. Docker warnings)
# into a terminating error under 'Stop'. Native calls are checked via $LASTEXITCODE instead.
$ErrorActionPreference = 'Continue'
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

function Write-Step($n, $msg) { Write-Host ""; Write-Host "==> $n  $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "   OK   $msg" -ForegroundColor Green }
function Write-Warn2($msg){ Write-Host "   WARN $msg" -ForegroundColor Yellow }
function Stop-Setup($msg) { Write-Host ""; Write-Host "ERROR: $msg" -ForegroundColor Red; exit 1 }

# ---------------------------------------------------------------- .env helpers
$EnvPath     = Join-Path $RepoRoot '.env'
$EnvExample  = Join-Path $RepoRoot '.env.example'

function Read-EnvLines { if (Test-Path $EnvPath) { [System.IO.File]::ReadAllLines($EnvPath) } else { @() } }

function Get-EnvValue([string]$Name) {
    foreach ($line in (Read-EnvLines)) {
        if ($line -match "^\s*$([regex]::Escape($Name))=(.*)$") { return $Matches[1].Trim() }
    }
    return ''
}

function Set-EnvValue([string]$Name, [string]$Value) {
    $lines = [System.Collections.Generic.List[string]]::new()
    $found = $false
    foreach ($line in (Read-EnvLines)) {
        if ($line -match "^\s*$([regex]::Escape($Name))=") { $lines.Add("$Name=$Value"); $found = $true }
        else { $lines.Add($line) }
    }
    if (-not $found) { $lines.Add("$Name=$Value") }
    # UTF-8 without BOM, LF endings: what docker compose expects.
    [System.IO.File]::WriteAllText($EnvPath, (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
}

function New-RandomSecret([int]$Bytes = 36) {
    $buf = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($buf) } finally { $rng.Dispose() }
    return ([Convert]::ToBase64String($buf)).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function Get-HttpStatus([string]$Url, [hashtable]$Headers = @{}, [int]$TimeoutSec = 15) {
    # Returns @{ Code = <int>; Body = <string> }; Code 0 means no HTTP answer (network error).
    try {
        $r = Invoke-WebRequest -Uri $Url -Headers $Headers -UseBasicParsing -TimeoutSec $TimeoutSec
        return @{ Code = [int]$r.StatusCode; Body = $r.Content }
    } catch {
        $resp = $_.Exception.Response
        if ($resp) { return @{ Code = [int]$resp.StatusCode; Body = '' } }
        return @{ Code = 0; Body = $_.Exception.Message }
    }
}

# ---------------------------------------------------------------- 1. Docker
Write-Step '1/5' 'Checking Docker'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-Setup 'docker not found. Install Docker Desktop (https://www.docker.com/products/docker-desktop) and re-run.'
}
& docker info *> $null
if ($LASTEXITCODE -ne 0) { Stop-Setup 'Docker is installed but the daemon is not running. Start Docker Desktop, wait until it says "running", then re-run.' }
& docker compose version *> $null
if ($LASTEXITCODE -ne 0) { Stop-Setup "'docker compose' (v2) is not available. Update Docker Desktop." }
Write-Ok ((& docker --version) + ' / compose ready')

# ---------------------------------------------------------------- 2. .env
Write-Step '2/5' 'Configuring .env'
if (-not (Test-Path $EnvPath)) {
    if (-not (Test-Path $EnvExample)) { Stop-Setup '.env.example is missing; cannot create .env' }
    Copy-Item $EnvExample $EnvPath -ErrorAction Stop
    Set-EnvValue 'DJANGO_SECRET_KEY' (New-RandomSecret 50)
    Write-Ok 'created .env from .env.example (with a fresh Django secret key)'
} else {
    Write-Ok '.env already exists - keeping existing values'
}

if ($Mock) {
    Set-EnvValue 'GPU_SERVER_URL' ''
    Write-Ok 'Mock Mode: GPU_SERVER_URL cleared (no GPU needed)'
} else {
    if (-not $GpuUrl)    { $GpuUrl = Get-EnvValue 'GPU_SERVER_URL' }
    if (-not $GpuUrl)    { $GpuUrl = Read-Host 'GPU server URL (e.g. http://1.2.3.4:5678)' }
    if (-not $GpuUrl)    { Stop-Setup 'No GPU URL given. Pass -GpuUrl, or use -Mock to run without a GPU.' }
    $GpuUrl = $GpuUrl.Trim().TrimEnd('/')
    if ($GpuUrl -notmatch '^https?://') { Stop-Setup "GPU URL must start with http:// or https:// (got '$GpuUrl')" }

    if (-not $GpuApiKey) {
        $existing = Get-EnvValue 'GPU_API_KEY'
        if ($existing -and $existing -ne 'change-me-gpu-key') { $GpuApiKey = $existing }
    }
    if (-not $GpuApiKey) {
        $secure = Read-Host 'GPU API key (input hidden)' -AsSecureString
        $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try { $GpuApiKey = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    }
    if (-not $GpuApiKey) { Stop-Setup 'No GPU API key given.' }

    Set-EnvValue 'GPU_SERVER_URL'  $GpuUrl
    Set-EnvValue 'GPU_API_KEY'     $GpuApiKey
    Set-EnvValue 'GPU_JOB_TIMEOUT' "$JobTimeout"
    if (-not (Get-EnvValue 'GPU_POLL_INTERVAL')) { Set-EnvValue 'GPU_POLL_INTERVAL' '2.0' }
    Write-Ok "GPU_SERVER_URL=$GpuUrl, GPU_API_KEY=*** (hidden), GPU_JOB_TIMEOUT=$JobTimeout"
}

# ---------------------------------------------------------------- 3. GPU check
Write-Step '3/5' 'Checking the GPU server'
if ($Mock) {
    Write-Ok 'skipped (Mock Mode)'
} elseif ($SkipGpuCheck) {
    Write-Warn2 'skipped (-SkipGpuCheck)'
} else {
    $h = Get-HttpStatus "$GpuUrl/health"
    if ($h.Code -ne 200) {
        Stop-Setup "Cannot reach $GpuUrl/health (HTTP $($h.Code) $($h.Body)). Check the URL/port mapping and that the server is running, or re-run with -SkipGpuCheck."
    }
    try {
        $info = $h.Body | ConvertFrom-Json
        $vram = if ($info.total_vram_mb) { [math]::Round($info.total_vram_mb / 1024) } else { '?' }
        Write-Ok "reachable - cuda_available=$($info.cuda_available), VRAM ${vram} GB, loaded model: $($info.loaded_model)"
        if (-not $info.cuda_available) { Write-Warn2 'server reports CUDA is NOT available' }
        if ($info.configured_models) {
            $m = $info.configured_models
            Write-Ok "models: llm=$($m.llm), image=$($m.image), video=$($m.video)"
        }
    } catch { Write-Ok 'reachable' }

    # Unknown job id: 404 = key accepted, 401 = wrong/missing key.
    $a = Get-HttpStatus "$GpuUrl/jobs/setup-probe" @{ Authorization = "Bearer $GpuApiKey" }
    switch ($a.Code) {
        404     { Write-Ok 'API key accepted' }
        401     { Stop-Setup 'The GPU server rejected the API key (HTTP 401). Use the key printed by setup_gpu_box.sh.' }
        default { Write-Warn2 "unexpected auth-probe answer HTTP $($a.Code); continuing" }
    }
}

# ---------------------------------------------------------------- 4. containers
Write-Step '4/5' 'Building and starting containers (first build takes a few minutes)'
$composeArgs = @('compose', 'up', '-d', '--force-recreate', '--remove-orphans')
if (-not $NoBuild) { $composeArgs += '--build' }
& docker @composeArgs
if ($LASTEXITCODE -ne 0) { Stop-Setup "docker compose failed (exit $LASTEXITCODE). Run 'docker compose logs' to see why." }

# ---------------------------------------------------------------- 5. verify
Write-Step '5/5' 'Waiting for the API'
$expectMode = if ($Mock) { 'mock' } else { 'gpu' }
$deadline = (Get-Date).AddSeconds(180)
$health = $null
while ((Get-Date) -lt $deadline) {
    $r = Get-HttpStatus 'http://localhost:8000/api/health/' @{} 5
    if ($r.Code -eq 200) { try { $health = $r.Body | ConvertFrom-Json } catch {}; if ($health) { break } }
    Start-Sleep -Seconds 3
}
if (-not $health) { Stop-Setup "API did not come up in 180 s. Check: docker compose logs backend" }
if ($health.mode -ne $expectMode) { Stop-Setup "API is in '$($health.mode)' mode, expected '$expectMode'. Check .env and: docker compose logs backend worker" }
Write-Ok "API healthy - mode=$($health.mode), gpu_server_configured=$($health.gpu_server_configured)"

$ui = Get-HttpStatus 'http://localhost:3000/' @{} 10
if ($ui.Code -eq 200) { Write-Ok 'UI is serving' } else { Write-Warn2 "UI answered HTTP $($ui.Code) (it may still be starting)" }

$running = (& docker compose ps --status running --services) -join ', '
Write-Ok "running services: $running"

Write-Host ""
Write-Host "Dramzen is up." -ForegroundColor Green
Write-Host "   UI:        http://localhost:3000"
Write-Host "   API:       http://localhost:8000/api/health/"
Write-Host "   Mode:      $($health.mode)$(if ($expectMode -eq 'gpu') { "  ->  $GpuUrl" })"
Write-Host ""
Write-Host "Try it: open the UI, create a series, Generate next episode, approve the script."
Write-Host "Logs:    docker compose logs -f worker      Stop: docker compose down"
Write-Host "Note:    the first GPU request after a model switch is slow (weights swap in VRAM)."
