$ErrorActionPreference = 'SilentlyContinue'
$listening = Get-NetTCPConnection -LocalPort 8766 -State Listen -ErrorAction SilentlyContinue
if ($listening) { exit 0 }
$studioDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $studioDir '.venv\Scripts\python.exe'
if (Test-Path $py) {
    Start-Process -FilePath $py -ArgumentList @('-m','uvicorn','app:app','--host','0.0.0.0','--port','8766','--workers','1') -WorkingDirectory $studioDir -WindowStyle Hidden
}
