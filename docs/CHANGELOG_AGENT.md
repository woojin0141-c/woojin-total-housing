# Agent Changelog — `woojin-blog-studio` v2.0 → v3.0

- **1단계 (보안·하드닝 `3b6f931`):** `AGENTS.md`·`.agents/skills/` 영구 규칙 구축, `starlette>=1.0.1`·`defusedxml` 업그레이드, SQLite WAL/`BEGIN IMMEDIATE`/무중단 백업, `Kiwi` 싱글톤·16어 자재사전, `TrustedHost`/화이트리스트 CORS/토큰 인증/ZIP Bomb·수식 인젝션 방어, 네이버 API 2027 개편 대비 리미터·24h 캐시 적용 (`pytest` 12/12 통과).
- **2단계 (SNS 백엔드 `12e8201`):** `config/sns_metrics_config.json` 및 SQLite SNS 5개 테이블·자사 시드(`@인실반`, `@insil_van`) 추가, YouTube(`search.list` 차단·3분 쇼츠 판별·PT 쿼터·Studio CSV) & Instagram(`v26.0`·폐지 메트릭 11종 차단·8대 방어·Meta CSV) 수집기, `W-YT`/`W-IG`/`kiwipiepy` 문의 댓글 엔진, APScheduler, `/api/sns/*` 라우터 구축 (`pytest` 20/20 통과).
- **3단계 (3채널 UI & 현장 ROI v3.0):** `services/project_sync.py`로 공식 홈페이지 시공 사례(39건+, 하드코딩 없음) 동적 연동·SNS 자동/수동 매핑·Excel/NotebookLM Markdown 내보내기 추가, 탭 6(유튜브 지수)·탭 7(인스타 지수·5태그 캡션 진단기)·탭 8(3채널 통합 ROI) 및 순수 SVG 레이더·추세선 차트·빈 데이터 샘플/CSV UX 완성 (`textContent`/`escapeHtml` XSS 준수).
