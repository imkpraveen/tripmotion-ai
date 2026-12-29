$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\backend")

if (-not $env:TRIPMOTION_ACCESS_TOKEN) {
    $bytes = New-Object byte[] 24
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $env:TRIPMOTION_ACCESS_TOKEN = [Convert]::ToBase64String($bytes) -replace '\+','-' -replace '/','_' -replace '=',''
}

Write-Host "============================================================" -ForegroundColor Amber
Write-Host " TripMotion AI - Personal Media Server (Zero-Cost Mode)"
Write-Host "============================================================"
Write-Host " Studio Access Key: $($env:TRIPMOTION_ACCESS_TOKEN)" -ForegroundColor Green
Write-Host " Keep this key private; enter it when opening from Android."
Write-Host "============================================================"

if (Test-Path ".venv\Scripts\Activate.ps1") {
    . .\.venv\Scripts\Activate.ps1
}

$uvicorn = Start-Process -FilePath "uvicorn" -ArgumentList "app.main:app --host 0.0.0.0 --port 8000" -PassThru -NoNewWindow
try {
    if (Get-Command "cloudflared" -ErrorAction SilentlyContinue) {
        Write-Host "Starting Cloudflare Quick Tunnel..."
        cloudflared tunnel --url http://localhost:8000
    } else {
        Write-Host "cloudflared not found. Backend running locally on http://localhost:8000"
        Wait-Process -Id $uvicorn.Id
    }
} finally {
    if (-not $uvicorn.HasExited) { Stop-Process -Id $uvicorn.Id -Force }
}
