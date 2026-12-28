// Woojin Control Center v5.0 — Chrome Side Panel UI Controller
// Strict XSS safety: DOM elements built via textContent (no raw HTML injection).

let lastSoomgoSafeText = "";
let lastOhouseData = null;

function sendBg(payload) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(payload, (resp) => {
      if (chrome.runtime.lastError) {
        resolve({ ok: false, detail: chrome.runtime.lastError.message });
      } else {
        resolve(resp || { ok: false, detail: "응답 없음" });
      }
    });
  });
}

async function detectActiveSite() {
  const label = document.getElementById("activeSiteLabel");
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const url = (tab && tab.url) || "";
    if (url.includes("blog.naver.com")) {
      label.textContent = "🟢 네이버 블로그 감지 — 초안 복사 및 표 이미지(.webp) 업로드 권장";
    } else if (url.includes("sell.smartstore.naver.com")) {
      label.textContent = "🟢 스마트스토어센터 감지 — 구매평/문의 답변 보조 모드";
    } else if (url.includes("business.daangn.com")) {
      label.textContent = "🟠 당근 비즈니스 감지 — 소식 발행·광고 확인 (채팅은 모바일 앱 연동)";
    } else if (url.includes("soomgo.com")) {
      label.textContent = "🔴 숨고 감지 — 제12조 외부 연락처 차단 검수기 필수 사용!";
    } else if (url.includes("ohou.se")) {
      label.textContent = "🔵 오늘의집 파트너하우스 감지 — 51건 현장 필드 분할 복사 가능";
    } else {
      label.textContent = "일반 페이지 (5대 플랫폼 이동 시 자동 맞춤 안내)";
    }
  } catch {
    label.textContent = "탭 정보 권한 대기 중";
  }
}

async function checkHealth() {
  const pill = document.getElementById("connPill");
  const res = await sendBg({ type: "GET_HEALTH" });
  if (res.ok && res.data && res.data.ok) {
    pill.textContent = `연결됨 (${res.data.version || "v5.0"})`;
    pill.className = "pill pill-ok";
  } else {
    pill.textContent = "로컬 서버 꺼짐";
    pill.className = "pill pill-err";
  }
}

async function runSoomgoCheck() {
  const input = document.getElementById("soomgoInput").value;
  const resultBox = document.getElementById("soomgoResult");
  const copyBtn = document.getElementById("btnCopySoomgoSafe");
  resultBox.textContent = "검사 중...";
  copyBtn.disabled = true;

  const res = await sendBg({ type: "PREFLIGHT_SOOMGO", text: input });
  resultBox.textContent = "";
  if (!res.ok || !res.data || !res.data.ok) {
    const errDiv = document.createElement("div");
    errDiv.className = "alert-red";
    errDiv.textContent = `검사 실패: ${res.detail || (res.data && res.data.detail) || "서버 미응답"}`;
    resultBox.appendChild(errDiv);
    return;
  }

  const d = res.data;
  lastSoomgoSafeText = d.sanitizedText || "";
  const box = document.createElement("div");
  box.className = d.blocked ? "alert-red" : "alert-green";

  const head = document.createElement("div");
  head.style.fontWeight = "700";
  head.textContent = d.blocked
    ? `⛔ 발송 차단 (${d.violationCount}건 위반 감지)`
    : "✅ 숨고 제12조 안전 통과";
  box.appendChild(head);

  if (d.violations && d.violations.length) {
    d.violations.forEach((v) => {
      const line = document.createElement("div");
      line.textContent = `• [${v.ruleId}] ${v.category}: "${v.matched}"`;
      box.appendChild(line);
    });
  }

  const notice = document.createElement("div");
  notice.style.marginTop = "6px";
  notice.textContent = d.safeNotice || "";
  box.appendChild(notice);
  resultBox.appendChild(box);
  copyBtn.disabled = !lastSoomgoSafeText;
}

async function loadOhouseProject() {
  const slug = document.getElementById("ohouseSlugInput").value.trim();
  const preview = document.getElementById("ohousePreview");
  const btnTitle = document.getElementById("btnCopyOhouseTitle");
  const btnIntro = document.getElementById("btnCopyOhouseIntro");
  preview.textContent = "불러오는 중...";
  btnTitle.disabled = true;
  btnIntro.disabled = true;

  const res = await sendBg({ type: "GET_OHOUSE_PROJECT", slug });
  if (!res.ok || !res.data || !res.data.ok) {
    preview.textContent = `조회 실패: ${(res.data && res.data.detail) || res.detail || "슬러그 확인 필요"}`;
    return;
  }
  lastOhouseData = res.data.ohouseFields;
  preview.textContent = `${lastOhouseData.title} · 사진 ${lastOhouseData.photoCount}장 · 섹션 ${(lastOhouseData.spaceSections || []).length}개 준비됨`;
  btnTitle.disabled = false;
  btnIntro.disabled = false;
}

async function loadRecentDrafts() {
  const box = document.getElementById("draftsList");
  box.textContent = "초안 불러오는 중...";
  const res = await sendBg({ type: "LIST_DRAFTS" });
  box.textContent = "";
  const items = (res.ok && res.data && (res.data.items || res.data.drafts)) || [];
  if (!items.length) {
    box.textContent = "저장된 최근 초안이 없습니다.";
    return;
  }
  items.slice(0, 6).forEach((item) => {
    const row = document.createElement("div");
    row.style.borderBottom = "1px solid #E5E3DD";
    row.style.padding = "6px 0";

    const titleEl = document.createElement("div");
    titleEl.style.fontWeight = "700";
    titleEl.textContent = `[${item.channel || "etc"}] ${item.title || "제목 없음"}`;
    row.appendChild(titleEl);

    const btn = document.createElement("button");
    btn.textContent = "📋 본문 복사";
    btn.style.marginTop = "4px";
    btn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(item.body || "");
      btn.textContent = "✅ 복사 완료";
      setTimeout(() => { btn.textContent = "📋 본문 복사"; }, 1500);
    });
    row.appendChild(btn);
    box.appendChild(row);
  });
}

document.getElementById("btnRefreshAll").addEventListener("click", () => {
  detectActiveSite();
  checkHealth();
  loadRecentDrafts();
});
document.getElementById("btnCheckSoomgo").addEventListener("click", runSoomgoCheck);
document.getElementById("btnCopySoomgoSafe").addEventListener("click", async () => {
  if (!lastSoomgoSafeText) return;
  await navigator.clipboard.writeText(lastSoomgoSafeText);
  const btn = document.getElementById("btnCopySoomgoSafe");
  btn.textContent = "✅ 안전본 복사됨";
  setTimeout(() => { btn.textContent = "📋 안전본 복사"; }, 1500);
});
document.getElementById("btnLoadOhouse").addEventListener("click", loadOhouseProject);
document.getElementById("btnCopyOhouseTitle").addEventListener("click", async () => {
  if (lastOhouseData) await navigator.clipboard.writeText(lastOhouseData.title || "");
});
document.getElementById("btnCopyOhouseIntro").addEventListener("click", async () => {
  if (lastOhouseData) await navigator.clipboard.writeText(lastOhouseData.introText || "");
});

detectActiveSite();
checkHealth();
loadRecentDrafts();
