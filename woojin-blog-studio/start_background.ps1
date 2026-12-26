$ErrorActionPreference = 'SilentlyContinue'
$port = if ($env:STUDIO_PORT) { [int]$env:STUDIO_PORT } else { 8766 }
$env:STUDIO_PORT = "$port"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($listening) { exit 0 }

$studioDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $studioDir '.venv\Scripts\python.exe'
if (Test-Path $py) {
    Start-Process -FilePath $py -ArgumentList "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "$port", "--workers", "1" -WorkingDirectory $studioDir -WindowStyle Hidden
}
