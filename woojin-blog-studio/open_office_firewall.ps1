param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host '============================================================' -ForegroundColor Cyan
Write-Host '  WOOJIN BLOG STUDIO - 사무실 내부망 + Tailscale 방화벽 설정' -ForegroundColor Cyan
Write-Host '============================================================' -ForegroundColor Cyan

if ($DryRun) {
    Write-Host '[DRYRUN OK]' -ForegroundColor Green
    exit 0
}

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host '[오류] 관리자 권한으로 실행되지 않았습니다.' -ForegroundColor Red
    Read-Host '엔터를 누르면 닫힙니다'
    exit 1
}

$allowedRanges = @('LocalSubnet', '192.168.0.0/16', '10.0.0.0/8', '172.16.0.0/12', '100.64.0.0/10')

# 1. 통합관리센터 v4.1 (8766) + 블로그 스튜디오 (8765) 포트 허용 (사무실 LAN + Tailscale 100.64.0.0/10)
Remove-NetFirewallRule -DisplayName 'Woojin Control Center 8766' -ErrorAction SilentlyContinue
New-NetFirewallRule `
    -DisplayName 'Woojin Control Center 8766' `
    -Direction Inbound `
    -Protocol TCP `
    -LocalPort 8766 `
    -RemoteAddress $allowedRanges `
    -Action Allow `
    -Profile Any | Out-Null

Remove-NetFirewallRule -DisplayName 'Woojin Blog Studio 8765' -ErrorAction SilentlyContinue
New-NetFirewallRule `
    -DisplayName 'Woojin Blog Studio 8765' `
    -Direction Inbound `
    -Protocol TCP `
    -LocalPort 8765 `
    -RemoteAddress $allowedRanges `
    -Action Allow `
    -Profile Any | Out-Null

# 2. Tailscale 대역 파일·프린터 공유(SMB 445) 허용
Remove-NetFirewallRule -DisplayName 'Woojin Tailscale SMB 445' -ErrorAction SilentlyContinue
New-NetFirewallRule `
    -DisplayName 'Woojin Tailscale SMB 445' `
    -Direction Inbound `
    -Protocol TCP `
    -LocalPort 445 `
    -RemoteAddress @('100.64.0.0/10', 'LocalSubnet') `
    -Action Allow `
    -Profile Any | Out-Null

# 3. 최종 확인
$rule = Get-NetFirewallRule -DisplayName 'Woojin Control Center 8766' -ErrorAction SilentlyContinue
if ($rule) {
    Write-Host ''
    Write-Host '[완료] 통합관리센터(8766) · 블로그 스튜디오(8765) + Tailscale 방화벽 허용 완료!' -ForegroundColor Green
    $rule | Format-Table DisplayName, Enabled, Direction, Action, Profile -AutoSize
} else {
    Write-Host '[오류] 방화벽 규칙 등록 실패' -ForegroundColor Red
}

Write-Host ''
Read-Host '확인이 끝나면 엔터(Enter) 키를 눌러 창을 닫아주세요'
