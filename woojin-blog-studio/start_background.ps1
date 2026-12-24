$ErrorActionPreference = 'SilentlyContinue'
$listening = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
if ($listening) { exit 0 }
$studioDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $studioDir '.venv\Scripts\python.exe'
$app = Join-Path $studioDir 'app.py'
if ((Test-Path $py) -and (Test-Path $app)) {
    Start-Process -FilePath $py -ArgumentList $app -WorkingDirectory $studioDir -WindowStyle Hidden
}
