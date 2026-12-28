# 노트북 이어서 작업 핸드오프 가이드 (2026-12-28)

> **사무실 PC 기준 최신화 완료 시각**: 2026-12-28 15:18 KST  
> **노트북에서 가장 먼저 실행할 명령**:
> ```powershell
> cd "D:\woojin home"; git pull origin main
> cd "D:\woojin-contract-portal"; git pull origin main
> ```

---

## 1. 오늘 사무실 PC에서 완료·반영된 작업
1. **셀프견적기 + 직원 상담용 견적시스템 단가 일괄 -15% 인하**
   - 홈페이지 셀프견적기(`bb57791`): 실서버 자동 배포 완료 (`https://woojin-total-housing.pages.dev/estimate`)
   - 직원 계약포털(`6938a8c`): GitHub `origin/main` 푸시 완료 (아래 1번 항목에서 실서버 배포만 남음)
2. **당근비즈니스 · 페이스북 · 구글 비즈니스 프로필 · 유튜브 연동 완료**
   - 당근비즈니스 2027 새해인사 + 무료 실측 쿠폰 소식 발행 완료
   - 페이스북 본계정 리리파이 자료 9건 삭제 · `인테리어 실무반` 공식 페이지 새 게시물 발행 · 홈페이지 JSON-LD `sameAs`·`/llms.txt` 및 구글 비즈니스 프로필 소셜 링크 등록 완료
   - YouTube Analytics + Reporting API OAuth 개통 및 고객 문의 댓글 7건 추가 대댓글 발송 완료
3. **통합관리센터 v4.2 멀티 AI 통합 글쓰기 스튜디오 + 페이스북 탭 완성**
   - **Gemini (`gemini-helium`) · Claude (`claude-sonnet-5-6`) · GPT (`gpt-4o`)** 3대 AI 엔진 `.env` 자동 활성화 및 실연동 핑 3/3 OK
   - 페이스북 탭(`tab10`) + 자동 사진 첨부(`/photos`) + 네이버 블로그 추천안/사진 첨부 + 실시간 업로드 제한시간 패널 + `pytest` **81/81 통과**
   - 오늘의 1순위 현장 **6개 채널 원고**(`#10~#15`) 생성 및 로컬 초안 보관함 저장 완료

---

## 2. 노트북 켜면 이어서 작업할 항목 TOP 5
1. **[최우선] 직원 계약포털(`woojin-contract-portal`) `-15%` 단가 실서버 배포**
   - 노트북에서 `cd D:\woojin-contract-portal; git pull origin main; npm run deploy` 실행 (Cloudflare Workers 반영)
2. **[16:07 KST 이후] 페이스북 2차 게시물 1클릭 공식 API 발행**
   - 통합관리센터(`http://127.0.0.1:8766`) → `✨ 통합 글쓰기` → 초안 보관함 `#11`(해운대 센텀SK뷰 욕실 2개소) 불러오기 → `[📘 페북 발행탭으로 보내기]` → **`공식 API로 사진+글 발행`** 클릭
3. **네이버 블로그 1순위 원고 발행 (담당자 최종 확인 후 클릭)**
   - 초안 보관함 `#10`(해운대 센텀SK뷰 욕실 2개소 · 4,467자 · 사진 마커 25곳 · `🟢 GREEN`) 복사 → 네이버 스마트에디터에서 사진 배치 후 `[발행]`
4. **유튜브 롱폼 2편 3안 A/B 썸네일 테스트 & 기존 쇼츠 '관련 동영상' 연결**
   - `reports/2026-12-28_longform_repackaging_ab_kit.md` 기준 YouTube Studio에서 `aH-qlcKIma8` · `c8cQjU4KTaA` A/B 테스트 등록 및 쇼츠 연결
5. **1호 검색형 롱폼(장림윌더하임 28평) 프리뷰 시트 검수 & 2층 쇼룸 4K 클립 촬영**
   - `shorts-pipeline/build_longform_jangrim_28py_v5.py --preview-only`로 1프레임 검수 시트 확인 후 본 렌더링 진행

> **주의**: `.env`(API 키), `woojin-blog-studio/data/studio.db`, `secrets/`는 보안상 Git에 올라가지 않습니다. 노트북 `.env`에 `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `META_FB_PAGE_ACCESS_TOKEN`을 동일하게 두시면 3대 AI 엔진과 페이스북 자동 발행이 즉시 동일하게 켜집니다.
