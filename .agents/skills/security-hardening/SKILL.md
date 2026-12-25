---
name: security-hardening
description: woojin-blog-studio 보안 하드닝 표준 — TrustedHost, 화이트리스트 CORS, 액세스 토큰, XSS 방지, 엑셀 ZIP Bomb 및 수식 인젝션 방어, SQLite WAL 무중단 백업 규칙.
---

# Security Hardening Skill (`woojin-blog-studio`)

## 1. 의존성 보안 기준
- `starlette>=1.0.1` 필수 유지 (CVE-2025-62727, CVE-2026-48710 패치 포함).
- `defusedxml>=0.7.1` 필수 설치 (`assert openpyxl.DEFUSEDXML is True` 테스트로 영구 보증).
- XML 파싱 시 표준 `xml.etree.ElementTree` 대신 `defusedxml.ElementTree` 사용.

## 2. 네트워크·인증·문서 노출 통제
- `TrustedHostMiddleware`: `.env`의 `STUDIO_ALLOWED_HOSTS` 화이트리스트 사용 (기본: `localhost`, `127.0.0.1`, 로컬 LAN IP, Tailscale IP; `*` 절대 금지).
- `CORSMiddleware`: `.env`의 `STUDIO_ALLOWED_ORIGINS` 화이트리스트 사용 (`allow_origins=["*"]` 금지).
- 상태 변경 요청(`POST`/`PUT`/`PATCH`/`DELETE`) 보호: `.env`에 `STUDIO_ACCESS_TOKEN`이 설정된 경우 `X-Studio-Token` 헤더 또는 `studio_token` 쿠키를 상수 시간 비교(`hmac.compare_digest`)로 검증한다. 미설정 시 로컬 개발 편의를 위해 경고 로그만 기록하고 통과한다.
- `STUDIO_ENV=production`일 때 `/docs`, `/redoc`, `/openapi.json`을 모두 비활성화한다.

## 3. 엑셀/CSV 업로드·다운로드 안전화
- **업로드 방어 (`validate_excel_upload`):**
  - 파일 크기 최대 **20 MB** 초과 차단
  - 확장자 `.xlsx` 검증 + 파일 선두 **ZIP 매직바이트(`PK\x03\x04`)** 검증
  - `zipfile.ZipFile` 메타데이터 합산으로 압축 해제 총량 **100 MB 초과(ZIP Bomb)** 및 경로 탈출(`..`) 차단
- **내보내기 수식 인젝션 방어 (`sanitize_spreadsheet_cell`):**
  - 셀 문자열이 `=`, `+`, `-`, `@`, `\t`, `\r`로 시작하면 앞에 `'`(작은따옴표)를 자동 접두한다.

## 4. 프론트엔드 XSS 방어
- 일반 텍스트 출력은 `textContent` 또는 DOM API를 사용한다.
- HTML 마크업 렌더링이 필요한 경우 모든 사용자/외부 입력 문자열을 반드시 `escapeHtml()`로 이스케이프한다.
- `javascript:` URL 스킴을 차단하고 안전한 `http://`·`https://`·상대경로만 링크에 허용한다.

## 5. SQLite 동시성 & 무중단 백업
- 모든 연결: `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON;`
- 다단계 쓰기는 `BEGIN IMMEDIATE` 트랜잭션 컨텍스트(`write_tx`) 사용.
- Uvicorn은 반드시 `--workers 1` 단일 워커로 실행해 SQLite 잠금 경합을 원천 차단한다.
- 백업은 파일 복사 대신 `sqlite3.Connection.backup()` API만 사용하며 `backups/db/`에 날짜별 저장(최근 14개 유지).
