<#
.SYNOPSIS
Launch local whisper-server.exe bound strictly to 127.0.0.1:8765 with VAD and non-speech suppression.
#>
param(
    [string]$ModelPath = "models\ggml-small.en-q5_1.bin",
    [string]$VadModelPath = "models\ggml-silero-v5.1.2.bin",
    [int]$Port = 8765,
    [switch]$NoVad
)

$ErrorActionPreference = "Stop"

$candidates = @(
    "bin\whisper\Release\whisper-server.exe",
    "bin\whisper\whisper-server.exe"
)
$serverExe = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $serverExe) {
    Write-Error "whisper-server.exe not found under bin\whisper\. See docs\whisper-server-setup.md."
    exit 1
}

if (-not (Test-Path $ModelPath)) {
    Write-Error "Model file not found at '$ModelPath'. See docs\whisper-server-setup.md."
    exit 1
}

$argsList = @(
    "-m", $ModelPath,
    "--host", "127.0.0.1",
    "--port", "$Port",
    "--suppress-nst"
)

if (-not $NoVad) {
    if (Test-Path $VadModelPath) {
        $argsList += @("--vad", "-vm", $VadModelPath)
    }
    else {
        Write-Warning "VAD model not found at '$VadModelPath'. Starting without --vad. Download it with:"
        Write-Warning "  Invoke-WebRequest -Uri 'https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin' -OutFile '$VadModelPath'"
    }
}

Write-Host "Starting $serverExe on http://127.0.0.1:$Port ..."
& $serverExe @argsList
