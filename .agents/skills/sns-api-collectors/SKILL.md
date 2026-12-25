---
name: sns-api-collectors
description: 네이버 검색광고 API·NAVER API HUB·블로그 RSS·공개 노출 수집기의 쿼터 관리, 2027-01-25 개편 대비 설정 분리, HTTP 429 지수 백오프 및 24시간 SQLite 캐시 표준.
---

# SNS & Naver API Collectors Skill (`woojin-blog-studio`)

## 1. 절대 안전 규칙
- 실제 네이버 블로그(`woojin0141`)의 어떤 게시글도 자동 수정·삭제·발행하지 않는다.
- 비로그인 실노출 체크는 건당 **8~15초 무작위 지연**, 1회 **최대 50건**, 캡차/429/로그인 리다이렉트 감지 시 **즉시 중단** 하드코딩을 절대 완화하지 않는다.
- 모든 API 키는 `.env`에서만 로드하며 코드·로그·Git에 노출하지 않는다.

## 2. 네이버 API 2027-01-25 개편 선제 대응 (`config/api_limits.json`)
- 한도·파라미터 상한을 코드에 하드코딩하지 않고 `woojin-blog-studio/config/api_limits.json`에서 읽는다:
  - `naver_search.display_max` (기본 100, 호출 시 clamp)
  - `naver_search.start_max` (기본 1000, 호출 시 clamp)
  - `naver_search.qps_max` (기본 8, 초당 최대 요청)
  - `naver_search.daily_limit` (기본 25000, 일일 상한)
  - `naver_search.cache_ttl_hours` (기본 24, SQLite 캐시 유효시간)

## 3. 원자적 쿼터 리미터 · 429 지수 백오프 · 24시간 캐시
- SQLite `api_quota_ledger` 테이블에서 `BEGIN IMMEDIATE` 트랜잭션으로 초당/일일 카운터를 원자적으로 증가시키고, 한도 초과 시 대기 또는 차단 응답을 반환한다.
- 외부 API 호출에서 HTTP `429` 또는 `5xx` 수신 시 지수 백오프(`base * 2^attempt + jitter`)로 제한된 횟수만 재시도한다.
- 키워드 검색량/블로그 문서수 응답은 `api_cache` 테이블에 **24시간(TTL)** 캐시해 동일 키워드 재조회 시 API 쿼터를 소비하지 않는다.

## 4. RSS 수집기 네트워크 표준
- `core/sync_service.py`는 `httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=15.0)`로 HTTP/1.1+를 명시해 네이버 공식 공개 RSS(`https://rss.blog.naver.com/woojin0141.xml`)를 수집한다.
- RSS XML 파싱은 반드시 `defusedxml.ElementTree`를 사용해 XXE/Billion Laughs 공격을 차단한다.
