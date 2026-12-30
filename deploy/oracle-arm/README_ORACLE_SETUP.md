# 우진토탈하우징 24시간 클라우드 전환 가이드 (A안: Oracle Cloud ARM + Google Drive + Cloudflare R2/Tunnel)

> **목표**: 노트북·사무실 PC 전원이 꺼져도 통합관리센터(`8766`), 20초 Drive 명령 큐, SNS 자동발행, 모바일 PWA 승인, 당근 알림 웹훅이 **365일 24시간 월 0원**으로 무중단 가동되도록 전환합니다.

---

## 1단계. Oracle Cloud 무료 계정 생성 & 종량제 전환 (대표님 5분)
1. **가입**: https://signup.cloud.oracle.com/
   - **홈 리전(Home Region)**: `South Korea Central (Seoul)` 또는 `South Korea North (Chuncheon)` 선택
   - 본인인증용 해외결제 가능 신용/체크카드 등록 (약 \$1 가승인 후 자동 취소)
2. **종량제(Pay-As-You-Go) 업그레이드 권장 (월 0원 유지 + 재고 확보 핵심 팁)**
   - 무료 티어 상태에서는 서울 리전 ARM 생성 시 `Out of host capacity`가 자주 발생합니다.
   - `Billing & Cost Management → Upgrade and Manage Payment`에서 **Pay-As-You-Go**로 전환하고, `Budgets`에서 **월 \$1 알림**을 걸어두면 **Always Free 한도(ARM 4 OCPU · 24GB RAM · 200GB 디스크) 안에서 계속 월 0원**이면서 재고 대기·유휴 회수 위험이 사라집니다.

## 2단계. Ubuntu ARM64 서버 1대 생성
1. `Compute → Instances → Create instance`
2. **Image**: `Canonical Ubuntu 24.04` (또는 `22.04`)
3. **Shape**: `Ampere` (`VM.Standard.A1.Flex`) → **2 OCPU / 12GB RAM** 선택 (Always Free 한도 4 OCPU/24GB 이내)
4. **Boot Volume**: `100GB` (Always Free 한도 200GB 이내)
5. **SSH Keys**: `Save private key` 클릭해 PC에 보관 (`oracle_woojin.key`)
6. 생성 완료 후 **Public IPv4 주소**를 확인합니다 (→ 이 고정 IPv4를 네이버 커머스 API 센터에도 등록!).

## 3단계. 서버 1줄 자동 설치 (SSH 접속 후 복사·실행)
```bash
curl -fsSL https://raw.githubusercontent.com/woojin0141-c/woojin-total-housing/main/deploy/oracle-arm/install_woojin_oracle.sh | bash
```

## 4단계. 로컬 비밀 파일 & DB 안전 전송 (대표님 PC PowerShell)
*(Git에는 절대 올리지 않는 `.env`, `secrets/`, `data/studio.db`만 암호화 `scp`로 1회 전송)*
```powershell
$KEY = "C:\경로\oracle_woojin.key"
$IP  = "오라클_공인_IP"
scp -i $KEY woojin-blog-studio\.env ubuntu@${IP}:~/woojin-total-housing/woojin-blog-studio/.env
scp -i $KEY -r woojin-blog-studio\secrets ubuntu@${IP}:~/woojin-total-housing/woojin-blog-studio/
scp -i $KEY woojin-blog-studio\data\studio.db ubuntu@${IP}:~/woojin-total-housing/woojin-blog-studio/data/studio.db
```
전송 후 서버에서:
```bash
chmod 600 ~/woojin-total-housing/woojin-blog-studio/.env
sudo systemctl restart woojin-control-center
curl http://127.0.0.1:8766/health
```

## 5단계. Cloudflare Tunnel (보안 HTTPS) & R2 (인스타 공개 사진 10GB 무료)
1. **Cloudflare Zero Trust → Networks → Tunnels → Create a tunnel**:
   - 서버에서 `sudo cloudflared service install <토큰>` 1줄 실행 (인바운드 포트 개방 0개!)
   - Public Hostname 연결: `studio.자사도메인` → `http://127.0.0.1:8766`
   - **Cloudflare Access** 정책으로 대표님·직원 Google 이메일만 로그인 허용 + `.env`에 `STUDIO_ACCESS_TOKEN` 설정.
2. **Cloudflare R2 → Create bucket (`woojin-media`)**:
   - Public Access 도메인 활성화 후 API Token을 `.env`에 입력:
     - `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_PUBLIC_BASE_URL`
   - 이후 보정된 현장 사진은 Git 푸시 없이 **0.3초 만에 R2 공개 HTTPS JPEG로 업로드 → 인스타 즉시 발행**됩니다.
