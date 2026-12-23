# 비주얼 단계별 견적 시스템 v2 (`/estimate`) 복원(Rollback) 가이드

이 문서는 **비주얼 단계별 견적 시스템 v2 (`/estimate`)** 도입 이후 문제가 발생하거나 즉시 이전 운영 상태로 되돌리고 싶을 때 사용할 수 있는 **3단계 안전 복원 방법**을 정리한 문서입니다.

- **영구 백업 Git 태그**: `v1.0-pre-estimator-backup` (도입 직전 `main` 안정 커밋 `e74e3c4`)
- **영구 백업 Git 브랜치**: `backup/v1-stable-20261223`
- **신규 개발 브랜치**: `feat/visual-estimator-v2` (PR 검수 후 병합)

> 참고: 기존 메인 페이지 상담 폼(`/#reservation`, `functions/api/inquiry.ts`), 22건 포트폴리오(`/projects/*`), 실무 가이드(`/guides/*`), 관리자 업로드(`/upload`)는 모두 그대로 유지되며, 신규 견적기는 독립 경로(`/estimate`)로 분리되어 있습니다.

---

## 방법 ① 기능 스위치 OFF (10초 · 코드 삭제 없이 즉시 숨김)

코드나 커밋을 되돌리지 않고 **헤더 메뉴(`[셀프 견적]`) 및 메인·가이드 페이지의 견적기 CTA 버튼 노출만 즉시 끄는 가장 빠른 방법**입니다.

1. GitHub 저장소에서 `src/data/company.json` 파일을 엽니다.
2. `featureFlags.visualEstimatorEnabled` 값을 `false`로 수정하고 커밋(Commit)합니다.
   ```json
   "featureFlags": {
     "visualEstimatorEnabled": false
   }
   ```
3. 약 1~2분 후 Cloudflare Pages가 자동 재빌드되면 헤더 메뉴와 CTA 버튼에서 견적기 진입점이 즉시 사라집니다.
   *(다시 켜고 싶을 때는 `true`로 변경하면 바로 복구됩니다.)*

---

## 방법 ② GitHub PR Revert 클릭 복원 (30초 · 안전 이력 유지)

PR이 `main`에 병합된 뒤 전체 변경 사항을 깔끔하게 되돌리고 싶을 때 사용하는 권장 방법입니다.

1. GitHub 저장소 상단 **Pull requests** → **Closed** 탭에서 `feat/visual-estimator-v2` 병합 PR을 엽니다.
2. PR 하단의 **`Revert`** 버튼을 클릭합니다.
3. 자동 생성된 `Revert ...` PR에서 **`Create pull request`** → **`Merge pull request`**를 순서대로 클릭합니다.
4. Cloudflare Pages가 자동으로 `main`을 재배포하며 v1 운영 상태로 원상 복원됩니다.

---

## 방법 ③ 백업 태그(`v1.0-pre-estimator-backup`) 강제 복원 명령어 (완전 원복)

로컬 PC 터미널(PowerShell / Git Bash)에서 도입 직전 100% 동일 시점으로 즉시 복원해야 할 때 사용합니다.

### 옵션 A. 안전한 되돌림 커밋 방식 (권장 · 히스토리 보존)
```powershell
git fetch origin --tags
git checkout main
git pull origin main
git checkout v1.0-pre-estimator-backup -- .
git commit -m "revert: restore main to v1.0-pre-estimator-backup"
git push origin main
```

### 옵션 B. `main` 브랜치를 백업 태그 시점으로 강제 리셋 (완전 초기화)
```powershell
git fetch origin --tags
git checkout main
git reset --hard v1.0-pre-estimator-backup
git push --force-with-lease origin main
```

### 백업 브랜치(`backup/v1-stable-20261223`)에서 확인이 필요할 때
```powershell
git checkout backup/v1-stable-20261223
npm run build
```

---

## 복원 후 확인 체크리스트

- [ ] 메인 페이지(`/`) 및 상담 폼(`/#reservation`) 정상 표시·접수 확인
- [ ] 기존 포트폴리오 목록(`/projects`) 및 상세 페이지 정상 표시 확인
- [ ] 관리자 허브(`/upload`) 현장 업로드 정상 동작 및 `noindex` 유지 확인
- [ ] `/robots.txt`, `/sitemap-index.xml`, `/llms.txt` 정상 응답 확인
