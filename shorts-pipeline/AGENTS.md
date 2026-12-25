# Shorts Pipeline Directory Rules

이 디렉터리(`shorts-pipeline/`)의 모든 유튜브·인스타그램 자동 업로드 코드, 스케줄러, 메타데이터 생성기는 저장소 최우선 안전 규칙인 [sns-upload-safety.md](../.agents/rules/sns-upload-safety.md) (`SNS Automation Safety Rules v2026.12`)을 예외 없이 강제 준수해야 한다.

- 공식 API 전용 (`YouTube Data API v3` / `Instagram Graph API`) — Playwright/Selenium 등 브라우저 RPA 절대 금지.
- 빈도 상한·지터(±7~23분)·교차 시차(2~4시간)·새벽 금지(01:00~05:00)·사전 `private + publishAt`(6~24시간 뒤)·해시태그 3~5개·AI 고지·Circuit Breaker 미충족 코드는 배포/실행 금지.
