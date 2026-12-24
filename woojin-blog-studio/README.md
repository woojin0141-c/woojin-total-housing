# WOOJIN BLOG STUDIO v1 (`woojin0141` 전용)

우진토탈하우징 네이버 블로그(`https://blog.naver.com/woojin0141`) 전용 자체 로컬 진단·관리·발행 전 원고 검수 웹 프로그램입니다.
100% 오픈소스(`FastAPI`, `SQLite`, `kiwipiepy`, `openpyxl`) 및 네이버 공식 API 기반으로 제작되었으며, 실제 네이버 블로그 게시글을 자동으로 수정·삭제·발행하지 않는 **100% 안전한 로컬 분석 도구**입니다.

---

## 1. 원클릭 실행 방법 (사무실 PC 최초 설치 포함)

### 사무실 PC에서 처음 설치할 때 (1분)
```powershell
cd woojin-total-housing
git pull origin main
cd woojin-blog-studio
.\start_studio.bat
```
- `start_studio.bat`가 자동으로 `.venv` 가상환경을 만들고 필수 패키지(`FastAPI`, `kiwipiepy`, `openpyxl` 등)를 설치한 뒤 `http://localhost:8765`를 엽니다.
- 사무실 다른 직원 PC에서도 함께 쓰려면 최초 1회 `open_office_firewall.bat`을 더블클릭한 뒤, 화면 우측 상단에 표시되는 `http://192.168.x.x:8765` 주소로 접속하면 됩니다.

### Windows 일상 실행
1. `woojin-blog-studio\start_studio.bat` 파일을 더블클릭합니다.
2. 자동으로 로컬 서버가 실행되며 브라우저에서 `http://localhost:8765` 대시보드가 열립니다.

### 터미널 / Mac 직접 실행
```bash
# Windows PowerShell
cd C:\Users\wooji\.gemini\antigravity\scratch\woojin-total-housing\woojin-blog-studio
.\.venv\Scripts\python.exe app.py

# macOS / Linux
cd woojin-blog-studio
bash start_studio.sh
```

---

## 2. 네이버 공식 무료 API 키 발급 및 `.env` 설정 (탭 4 자동 조회용)

API 키를 넣지 않아도 **탭 1~3 전체 기능**, **탭 4 수동 포화도 분석**, **타겟 상위글 형태소 비교**는 모두 즉시 동작합니다.
월간 PC/MO 검색량과 블로그 문서수·포화도를 자동 조회하려면 아래 무료 API 키 2가지를 `.env`에 입력하세요.

1. `woojin-blog-studio\.env.example` 파일을 복사해 `.env` 이름으로 저장합니다.
2. **네이버 검색광고 API** (월간 검색량 · 연관키워드):
   - https://manage.searchad.naver.com 접속 → 도구 → **API 사용 관리** → 신규 발급
   - `NAVER_SEARCHAD_CUSTOMER_ID`, `NAVER_SEARCHAD_ACCESS_LICENSE`, `NAVER_SEARCHAD_SECRET_KEY` 입력
3. **네이버 개발자센터 오픈API** (블로그 총 문서수 · 포화도):
   - https://developers.naver.com 접속 → Application 등록 → 사용 API에서 **검색** 선택
   - `NAVER_OPENAPI_CLIENT_ID`, `NAVER_OPENAPI_CLIENT_SECRET` 입력
4. 서버를 재시작하면 탭 4 상단 배지가 `연결됨`으로 바뀝니다.

---

## 3. 핵심 5개 탭 구성

| 탭 | 기능 |
|---|---|
| **01 종합진단 · W-Index** | 287편 감사 + 네이버 통계 엑셀 12종 자동 누적, W-Index(C-Rank / D.I.A.+ / 위생도) 시각화, 드래그&드롭 통계 업로드(조회수 순위 TOP 30 자동 보호 잠금 병합) |
| **02 287편 감사 · 잠금 · 쿨다운** | 4등급 필터, 영구 보호 화이트리스트(`LOCKED`), 저속 수정 한도(주 3편) & `+7일/+14일` 재점검 알림 & 14일 재수정 금지 락, 1~10건 비로그인 안전 실노출 체크(8~15초 지연·캡차 시 즉시 중단) |
| **03 발행 전 원고 · DNA 진단기** | 1초 내 6대 진단: ① 스펙/가독성(2,200~3,700자·20~40장·75~115자/장) ② `kiwipiepy` 형태소 ③ 담당자 문체 DNA & AI 슬롭 탐지 ④ 287편 내부중복(≥35%) & 공식 홈페이지(≥20%) 실시간 검사 ⑤ 우진 5대 감점 차단 ⑥ A/B/C 안전 CTA 로테이션 + `/guides/...` 딥링크 + 3+3+2 가변 태그 |
| **04 키워드 · 상위글 형태소 비교** | 네이버 API / 수동 포화도 분석 + 엑셀 내보내기 + 타겟 키워드 상위 1~5위 공개글 `kiwipiepy` 형태소 비교(누락 핵심 키워드 3~5개 제안) |
| **05 실행 · API · 주간 루틴** | 실행 명령, `.env` 설정 가이드, 안전 운영 주간 루틴 |

---

## 4. 주간 안전 운영 루틴

1. **매월 1~3일:** 네이버 블로그 통계에서 전월 **조회수 · 조회수 순위 · 유입분석 · 평균사용시간** 엑셀을 내려받아 탭 1에 드래그&드롭 (TOP 30 효자 글 자동 보호 잠금 병합).
2. **신규 글 발행 전:** 탭 3 원고 진단기에서 **5대 감점 0건 · 내부중복 35% 미만 · 홈페이지 유사도 20% 미만** 통과 후, 제안된 **A→B→C 로테이션 하단 CTA**와 **3+3+2 가변 태그**를 복사해 발행.
3. **기존 글 보정 시:** `🔒 LOCKED` 글은 절대 건드리지 않고, `🟡/🔴` 비잠금 글만 **주 최대 3편** 한도로 보정한 뒤 탭 2 `[+ 수정 완료 등록]`에 기록해 `+7일/+14일` 실노출 회복을 추적.
