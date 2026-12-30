<#
.SYNOPSIS
  Woojin Total Housing Control Center (v5.0) — 1-Click Windows -> AWS Lightsail Seoul Deployer
.DESCRIPTION
  1) Auto-locates LightsailDefaultKey*.pem in Downloads (or uses -KeyPath) and fixes Windows NTFS ACLs.
  2) Installs Ubuntu 24.04 runtime, 2GB swap, systemd 24/7 service, cloudflared, and Drive DB backup cron via SSH.
  3) Securely transfers .env, secrets/, data/studio.db, and shorts-pipeline/youtube_token.json via SCP.
  4) Locks permissions (chmod 600), starts woojin-control-center, and verifies /health HTTP 200.
.EXAMPLE
  .\deploy\lightsail-seoul\deploy_from_windows.ps1 -ServerIp "13.125.xxx.xxx"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$ServerIp,

    [Parameter(Mandatory = $false)]
    [string]$KeyPath = "",

    [Parameter(Mandatory = $false)]
    [string]$RemoteUser = "ubuntu",

    [Parameter(Mandatory = $false)]
    [string]$CloudflareTunnelToken = ""
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$StudioDir = Join-Path $RepoRoot "woojin-blog-studio"
$ShortsDir = Join-Path $RepoRoot "shorts-pipeline"

if (-not $KeyPath) {
    $cand = Get-ChildItem -Path (Join-Path $env:USERPROFILE "Downloads") -Filter "*Lightsail*.pem" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $cand) {
        $cand = Get-ChildItem -Path (Join-Path $env:USERPROFILE "Downloads") -Filter "*.pem" -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
    }
    if (-not $cand) {
        throw "Downloads 폴더에서 .pem SSH 키를 찾지 못했습니다. -KeyPath 파라미터로 키 경로를 지정해 주세요."
    }
    $KeyPath = $cand.FullName
}

if (-not (Test-Path $KeyPath)) {
    throw "SSH 키 파일이 존재하지 않습니다: $KeyPath"
}

Write-Host "[1/5] SSH 키 권한 정리 (Windows OpenSSH 요구사항): $KeyPath"
icacls $KeyPath /inheritance:r | Out-Null
icacls $KeyPath /grant:r "$($env:USERNAME):(R)" | Out-Null

$SshOpts = @("-i", $KeyPath, "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=15")
$RemoteHost = "$RemoteUser@$ServerIp"

Write-Host "[2/5] 원격 서버 1줄 자동 설치 실행 ($RemoteHost)..."
$InstallCmd = "curl -fsSL https://raw.githubusercontent.com/woojin0141-c/woojin-total-housing/main/deploy/oracle-arm/install_woojin_oracle.sh | bash"
& ssh @SshOpts $RemoteHost $InstallCmd
if ($LASTEXITCODE -ne 0) { throw "원격 설치 스크립트 실행 실패 (exit $LASTEXITCODE)" }

Write-Host "[3/5] 비밀 설정(.env, secrets/, studio.db, youtube_token.json) 암호화 전송..."
& ssh @SshOpts $RemoteHost "mkdir -p ~/woojin-total-housing/woojin-blog-studio/data ~/woojin-total-housing/woojin-blog-studio/secrets ~/woojin-total-housing/shorts-pipeline"

$EnvFile = Join-Path $StudioDir ".env"
if (Test-Path $EnvFile) {
    & scp @SshOpts $EnvFile "${RemoteHost}:~/woojin-total-housing/woojin-blog-studio/.env"
}
$SecretsDir = Join-Path $StudioDir "secrets"
if (Test-Path $SecretsDir) {
    & scp @SshOpts -r $SecretsDir "${RemoteHost}:~/woojin-total-housing/woojin-blog-studio/"
}
$DbFile = Join-Path $StudioDir "data\studio.db"
if (Test-Path $DbFile) {
    & scp @SshOpts $DbFile "${RemoteHost}:~/woojin-total-housing/woojin-blog-studio/data/studio.db"
}
$YtTok = Join-Path $ShortsDir "youtube_token.json"
if (Test-Path $YtTok) {
    & scp @SshOpts $YtTok "${RemoteHost}:~/woojin-total-housing/shorts-pipeline/youtube_token.json"
}

Write-Host "[4/5] 권한 잠금(chmod 600) 및 24시간 서비스 기동..."
$StartCmd = "chmod 600 ~/woojin-total-housing/woojin-blog-studio/.env 2>/dev/null || true; chmod 700 ~/woojin-total-housing/woojin-blog-studio/secrets 2>/dev/null || true; sudo systemctl restart woojin-control-center; sleep 4; curl -fsS http://127.0.0.1:8766/health"
& ssh @SshOpts $RemoteHost $StartCmd
if ($LASTEXITCODE -ne 0) { throw "원격 서비스 기동/헬스체크 실패" }

if ($CloudflareTunnelToken) {
    Write-Host "[5/5] Cloudflare Tunnel 서비스 설치..."
    & ssh @SshOpts $RemoteHost "sudo cloudflared service install $CloudflareTunnelToken"
} else {
    Write-Host "[5/5] Cloudflare Tunnel 토큰 미지정 — 추후 'sudo cloudflared service install <TOKEN>'으로 HTTPS 연결 가능"
}

Write-Host ""
Write-Host "======================================================================"
Write-Host " [완료] 우진토탈하우징 24시간 서버 배포 및 헬스체크 통과!"
Write-Host " - 고정 IPv4 (네이버 커머스 API 화이트리스트용): $ServerIp"
Write-Host "======================================================================"
