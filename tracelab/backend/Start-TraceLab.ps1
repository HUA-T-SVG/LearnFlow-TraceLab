# Windows only. Store the key for this Windows user on this PC; never write it to the repo.
[CmdletBinding()]
param(
    [switch]$SaveKey,
    [switch]$CheckOnly,
    [ValidateSet('off','ocr','ocr_flash')][string]$Mode = 'off',
    [switch]$AutoRecognize,
    [switch]$EnableASR,
    [ValidateRange(1,1440)][int]$AudioMinutes = 120,
    [ValidateRange(1,9999)][int]$Limit = 20
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows DPAPI is required.' }
Import-Module (Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Security\Microsoft.PowerShell.Security.psd1')
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Install the backend virtual environment first.' }
$folder = Join-Path $env:LOCALAPPDATA 'TraceLab'
$file = Join-Path $folder 'deepseek.dpapi'
$names = @('TRACELAB_AI_API_KEY','TRACELAB_AI_BASE_URL','TRACELAB_AI_PROVIDER','TRACELAB_AI_MODEL_NAME',
           'TRACELAB_VISION_MODE','TRACELAB_VISION_AUTO','TRACELAB_VISION_LIMIT',
           'TRACELAB_ASR_ENABLED','TRACELAB_ASR_MINUTES')
$original = @{}
$secret = $null
$saved = $null
foreach ($name in $names) { $original[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($SaveKey) {
        if ([string]::IsNullOrWhiteSpace($env:TRACELAB_AI_API_KEY)) {
            $secret = Read-Host 'Enter DeepSeek API key (hidden)' -AsSecureString
        } else {
            $secret = ConvertTo-SecureString $env:TRACELAB_AI_API_KEY -AsPlainText -Force
        }
        if ($secret.Length -eq 0) { throw 'Empty API key.' }
        [void](New-Item -Path $folder -ItemType Directory -Force)
        ConvertFrom-SecureString $secret | Set-Content -LiteralPath $file -Encoding ascii
        Write-Host 'Saved encrypted key for this Windows account.'
    }
    if ($SaveKey -or ([string]::IsNullOrWhiteSpace($env:TRACELAB_AI_API_KEY) -and (Test-Path -LiteralPath $file))) {
        $saved = ConvertTo-SecureString (Get-Content -LiteralPath $file -Raw).Trim()
        $env:TRACELAB_AI_API_KEY = [System.Net.NetworkCredential]::new('', $saved).Password
    }
    $env:TRACELAB_AI_PROVIDER = 'deepseek'
    $env:TRACELAB_AI_MODEL_NAME = 'deepseek-flash'
    $env:TRACELAB_AI_BASE_URL = 'https://api.deepseek.com/v1'
    $env:TRACELAB_VISION_MODE = $Mode
    $env:TRACELAB_VISION_AUTO = if ($AutoRecognize) { '1' } else { '0' }
    $env:TRACELAB_VISION_LIMIT = "$Limit"
    $env:TRACELAB_ASR_ENABLED = if ($EnableASR) { '1' } else { '0' }
    $env:TRACELAB_ASR_MINUTES = "$AudioMinutes"
    if ($EnableASR) {
        & $python -B -c "from app.services.asr import settings; import av; print('ASR enabled:', settings().enabled, 'Project minutes:', settings().minutes)"
        if ($LASTEXITCODE -ne 0) { throw 'Check audio dependencies.' }
    }
    & $python -B -c "from app.services.vision import settings; from app.services.ai.config import AIConfig; print('Configured:', AIConfig.from_env().available, 'Vision:', settings().mode, 'Auto:', settings().auto, 'Project limit:', settings().limit)"
    if ($LASTEXITCODE -ne 0) { throw 'Check backend requirements.' }
    if (-not $CheckOnly) {
        & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
        if ($LASTEXITCODE -ne 0) { throw 'Backend exited with an error.' }
    }
} finally {
    Pop-Location
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $original[$name], 'Process') }
    if ($secret) { $secret.Dispose() }
    if ($saved) { $saved.Dispose() }
}
