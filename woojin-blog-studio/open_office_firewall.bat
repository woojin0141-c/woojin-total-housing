@echo off
chcp 65001 >nul
echo ============================================================
echo   WOOJIN BLOG STUDIO - 사무실 내부망(8765) 방화벽 허용 설정
echo ============================================================
echo 같은 공유기(LocalSubnet) 내 사무실 PC에서만 8765 포트 접속을 허용합니다.
powershell -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -Command \"Remove-NetFirewallRule -DisplayName ''Woojin Blog Studio 8765'' -ErrorAction SilentlyContinue; New-NetFirewallRule -DisplayName ''Woojin Blog Studio 8765'' -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Action Allow -Profile Any; Write-Host ''완료! 사무실 다른 PC에서 접속 가능합니다.'' -ForegroundColor Green; Start-Sleep -Seconds 3\"'"
