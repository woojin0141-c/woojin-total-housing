let state = {
  activeTab: "tab1",
  gradeFilter: "ALL",
  lockOnly: false,
  selectedLogNos: new Set(),
  lastKeywordRows: [],
  currentPostDetail: null,
  visPollTimer: null,
  health: null,
  savedDrafts: [],
  lastDraftScore: 0,
  autoSaveTimer: null,
  plansCache: [],
};

const LOCAL_DRAFT_KEY = "woojin_studio_v2_draft";
const HELP_COLLAPSED_KEY = "woojin_studio_v2_help_collapsed";

// ---------- RIGHT-SIDE EASY HELP GUIDE CONTENT ----------
const HELP_GUIDES = {
  tab1: {
    title: "01 건강점수 · 쉬운 설명서",
    cards: [
      {
        id: "h1-score",
        title: "점수 3가지가 무슨 뜻인가요?",
        html: `
          <p><strong>• 전문성·꾸준함:</strong> 인테리어 주제로 꾸준히 글을 잘 올리고 있는지 보는 점수입니다.</p>
          <p><strong>• 글 품질·읽는 시간:</strong> 손님이 우리 글을 오래 읽고, 네이버 검색으로 많이 들어오는지 보는 점수입니다.</p>
          <p><strong>• 중복·오타 없는 깨끗함:</strong> 예전 글과 똑같이 베껴 쓴 문장이나 오타가 없는지 봅니다. <strong>이 점수가 올라가면 블로그 노출이 확 좋아집니다!</strong></p>
        `,
      },
      {
        id: "h1-lock",
        title: "🔒 수정 금지 인기글이란?",
        html: `
          <p>지금 네이버 검색 1~5등에 뜨거나, 지난달에 손님이 가장 많이 본 상위 30개 글입니다.</p>
          <p><strong>효자 글은 살짝만 고쳐도 순위가 떨어질 수 있어서 자동으로 잠가 두었습니다.</strong></p>
        `,
      },
      {
        id: "h1-excel",
        title: "한 달에 한 번 엑셀 올리는 법",
        html: `
          <ol class="help-step-list">
            <li>매달 1~3일에 네이버 블로그 관리 &gt; 통계로 들어갑니다.</li>
            <li>조회수·조회수 순위·유입분석·평균사용시간 엑셀을 내려받습니다.</li>
            <li>왼쪽 점선 박스에 끌어다 놓으면 그래프와 인기글 보호가 자동으로 업데이트됩니다.</li>
          </ol>
        `,
      },
      {
        id: "h1-sync",
        title: "위쪽 버튼 2개는 언제 누르나요?",
        html: `
          <p><strong>• 새로 올린 글 가져오기:</strong> 네이버에 새 글을 올린 뒤 누르면 이 프로그램 목록에도 자동으로 추가됩니다.</p>
          <p><strong>• 홈페이지 사례 맞추기:</strong> 공식 홈페이지에 새 시공 사례를 올린 뒤 누르면 글 겹침 검사에 바로 반영됩니다.</p>
        `,
      },
    ],
  },
  tab2: {
    title: "02 전체 글 관리 · 쉬운 설명서",
    cards: [
      {
        id: "h2-colors",
        title: "색깔별 상태는 무슨 뜻인가요?",
        html: `
          <p><strong>🟢 상위 인기글:</strong> 검색이 아주 잘 되는 효자 글 (절대 수정 금지)</p>
          <p><strong>🟡 다듬을 글:</strong> 오타·겹침만 조금 고치면 순위가 올라갈 글</p>
          <p><strong>🔴 누락·겹침 주의:</strong> 검색에서 빠졌거나 다른 글과 너무 비슷한 글 (우선 수정 대상)</p>
          <p><strong>⚪ 확인 전·새글:</strong> 아직 순위 확인 전이거나 최근 새로 가져온 글</p>
        `,
      },
      {
        id: "h2-limit",
        title: "왜 일주일에 3개만 고치고 14일 쉬나요?",
        html: `
          <p>네이버는 옛날 글을 한꺼번에 여러 개 뜯어고치면 이상한 블로그로 의심해 전체 노출을 줄입니다.</p>
          <p><strong>일주일에 최대 3개</strong>만 고치고, 한 번 고친 글은 네이버가 다시 평가할 수 있게 <strong>14일 동안 그대로 두는 것</strong>이 가장 안전합니다.</p>
        `,
      },
      {
        id: "h2-track",
        title: "수정 후 7일·14일 기록 방법",
        html: `
          <ol class="help-step-list">
            <li>안 잠긴 글 중 🟡/🔴 글을 골라 오른쪽 <strong>[검사하기]</strong>를 눌러 고칠 점을 확인합니다.</li>
            <li>네이버 블로그에서 직접 수정한 뒤, 위쪽 <strong>[+ 글 수정 완료 기록]</strong>에 적습니다.</li>
            <li>7일·14일 뒤 검색해 보고 <strong>[7일 완료]</strong> 버튼을 눌러 순위가 올라왔는지 기록합니다.</li>
          </ol>
        `,
      },
      {
        id: "h2-check",
        title: "네이버 노출 확인 버튼이란?",
        html: `
          <p>표 왼쪽 네모칸을 1~10개 체크하고 누르면, 이 프로그램이 로그인 없이 천천히(8~15초 간격) 네이버에서 우리 글이 실제로 잘 뜨는지 대신 검색해 줍니다.</p>
        `,
      },
    ],
  },
  tab3: {
    title: "03 글쓰기 검사 · 쉬운 설명서",
    cards: [
      {
        id: "h3-step",
        title: "글 올리기 전 딱 3단계!",
        html: `
          <ol class="help-step-list">
            <li>왼쪽 칸에 <strong>제목·검색어·사진 장수·본문</strong>을 붙여넣습니다.</li>
            <li>검정색 <strong>[검사하기]</strong> 버튼을 누릅니다.</li>
            <li>오른쪽 결과에서 <strong>빨간 경고만 고친 뒤</strong>, 맨 아래 <strong>[완성본 전체 복사]</strong>를 눌러 네이버 블로그에 붙여넣고 올리세요!</li>
          </ol>
        `,
      },
      {
        id: "h3-spec",
        title: "글자수·사진은 어느 정도가 좋나요?",
        html: `
          <p><strong>• 제목:</strong> 45자 이내, 쉼표나 기호(<code>, | [</code>)는 2개 이하가 검색에 잘 걸립니다.</p>
          <p><strong>• 본문:</strong> 공백 빼고 2,200~3,700자, 사진은 20~40장(사진 1장당 2~3줄 설명)이 가장 좋습니다.</p>
        `,
      },
      {
        id: "h3-dup",
        title: "겹침 비율 · 말투 검사가 뭔가요?",
        html: `
          <p><strong>• 글 겹침 검사:</strong> 옛날 블로그 글(35% 이상)이나 우리 홈페이지(20% 이상)와 문장이 너무 비슷하면 네이버가 중복 글로 판단해 숨겨버립니다.</p>
          <p><strong>• 우진 말투 검사:</strong> 챗GPT가 쓴 것처럼 딱딱한 문장("결론적으로~", "전문가의 손길~")을 찾아내어 자연스러운 현장 말투로 바꿀 수 있게 알려줍니다.</p>
        `,
      },
      {
        id: "h3-cta",
        title: "맨 아래 연락처 A·B·C 돌려쓰기란?",
        html: `
          <p>매 글마다 똑같은 하단 인사말과 전화번호를 복붙하면 네이버가 싫어합니다.</p>
          <p><strong>A형 → B형 → C형</strong>으로 조금씩 다른 안내문과 맞춤 해시태그 8개를 자동으로 만들어 주니 그대로 복사해서 쓰세요!</p>
        `,
      },
      {
        id: "h3-share",
        title: "임시저장 · 인쇄 기능",
        html: `
          <p><strong>• 자동 저장:</strong> 글을 쓰다가 창을 닫아도 내용이 남으며, <strong>[임시저장(직원공유)]</strong>를 누르면 대표님 PC와 담당자 PC에서 서로 불러와 볼 수 있습니다.</p>
          <p><strong>• 검사표 인쇄:</strong> 연결된 사무실 삼성 프린터로 검사 결과만 깔끔하게 A4 용지로 출력됩니다.</p>
        `,
      },
    ],
  },
  tab4: {
    title: "04 키워드·일정표 · 쉬운 설명서",
    cards: [
      {
        id: "h4-board",
        title: "이번 주 글쓰기 일정표 사용법",
        html: `
          <p>대표님과 블로그 담당자가 <strong>"이번 주에 어떤 주제로 글을 쓸지"</strong> 함께 보고 체크하는 보드입니다.</p>
          <p>진행 상태를 <code>기획 → 작성중 → 검수완료 → 발행완료</code>로 바꾸면 두 PC에 실시간으로 같이 보입니다. <strong>[검사기]</strong>를 누르면 바로 글쓰기 화면으로 넘어갑니다.</p>
        `,
      },
      {
        id: "h4-kw",
        title: "좋은 검색어(키워드) 고르는 법",
        html: `
          <p><strong>• 월 합계(검색량):</strong> 한 달에 사람들이 네이버에서 몇 번 검색했는지입니다. (많을수록 좋음)</p>
          <p><strong>• 경쟁도(포화도):</strong> 검색량에 비해 다른 블로그 글이 얼마나 많은지입니다. <strong>숫자가 낮을수록(보통 1~3 이하) 우리 글이 1페이지에 뜨기 쉽습니다!</strong></p>
          <p>마음에 드는 검색어는 오른쪽 <strong>[+ 일정담기]</strong>를 눌러 바로 일정표에 저장하세요.</p>
        `,
      },
      {
        id: "h4-top5",
        title: "1~5등 글 단어 비교는 언제 쓰나요?",
        html: `
          <p>글을 다 썼는데 "경쟁 글보다 빠진 내용이 없나?" 싶을 때 쓰세요.</p>
          <p>네이버 1~5등 글에 공통으로 들어간 핵심 단어 중 <strong>내 글에 빠진 단어 5개</strong>를 콕 집어 알려줍니다.</p>
        `,
      },
    ],
  },
  tab5: {
    title: "05 공유·업데이트 · 쉬운 설명서",
    cards: [
      {
        id: "h5-share",
        title: "직원 PC에서 접속하는 방법",
        html: `
          <p>담당자 PC 크롬 주소창에 왼쪽의 <strong>직원 PC 접속 주소(http://100.100.215.25:8765)</strong>를 입력하고 즐겨찾기(북마크)해 두세요.</p>
          <p>외부 사람은 절대 들어올 수 없고, 우리 사무실 두 PC끼리만 안전하게 연결됩니다.</p>
        `,
      },
      {
        id: "h5-boot",
        title: "컴퓨터를 껐다 켜면 어떻게 되나요?",
        html: `
          <p>대표님 PC를 켜면 이 프로그램이 <strong>자동으로 뒤에서 켜지도록</strong> 설정해 두었습니다.</p>
          <p>만약 담당자 PC에서 갑자기 안 열리면 대표님 PC가 켜져 있는지 확인하고, 폴더의 <code>1_사무실PC_바로실행.bat</code>만 한 번 더블클릭해 주세요.</p>
        `,
      },
      {
        id: "h5-safe",
        title: "이 프로그램은 안전한가요?",
        html: `
          <p>네! 네이버에 로그인하거나 글을 자동으로 수정·삭제하지 않는 <strong>100% 안전한 읽기·검사 전용</strong> 프로그램입니다.</p>
        `,
      },
    ],
  },
};

function renderHelpSidebar(tabId) {
  const guide = HELP_GUIDES[tabId] || HELP_GUIDES.tab1;
  const titleEl = document.getElementById("helpSidebarTitle");
  const bodyEl = document.getElementById("helpSidebarBody");
  if (titleEl) titleEl.textContent = guide.title;
  if (bodyEl) {
    bodyEl.innerHTML = guide.cards
      .map(
        (c) => `
      <div id="${c.id}" class="help-card">
        <div class="help-card-title">${c.title}</div>
        ${c.html}
      </div>
    `
      )
      .join("");
  }
}

function toggleHelpSidebar(forceOpen = null) {
  const shell = document.getElementById("workspaceShell");
  const btn = document.getElementById("btnToggleHelpTop");
  const willCollapse = forceOpen === true ? false : forceOpen === false ? true : !shell.classList.contains("help-collapsed");
  shell.classList.toggle("help-collapsed", willCollapse);
  if (btn) btn.textContent = willCollapse ? "? 쉬운 설명서" : "설명서 접기";
  try {
    localStorage.setItem(HELP_COLLAPSED_KEY, willCollapse ? "1" : "0");
  } catch (_) {}
}

function focusHelp(cardId) {
  toggleHelpSidebar(true);
  const el = document.getElementById(cardId);
  if (!el) return;
  document.querySelectorAll(".help-card.highlight").forEach((x) => x.classList.remove("highlight"));
  el.classList.add("highlight");
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  setTimeout(() => el.classList.remove("highlight"), 2500);
}

// Navigation fallback (overridden by control_center.js for 5-menu IA)
function switchTab(tabId) {
  document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === tabId));
  state.activeTab = tabId;
  renderHelpSidebar(tabId);
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;")
    .replace(/`/g, "&#96;");
}
const esc = escapeHtml;

function safeUrl(u) {
  const s = String(u ?? "").trim();
  if (/^https?:\/\//i.test(s) || s.startsWith("/")) {
    return escapeHtml(s);
  }
  return "#";
}

function setPlainAlert(container, message, cls = "alert") {
  container.textContent = "";
  const div = document.createElement("div");
  div.className = cls;
  div.textContent = message;
  container.appendChild(div);
}

function setEmptyTableRow(tbody, colspan, message) {
  tbody.textContent = "";
  const tr = document.createElement("tr");
  const td = document.createElement("td");
  td.colSpan = colspan;
  td.className = "text-muted";
  td.textContent = message;
  tr.appendChild(td);
  tbody.appendChild(tr);
}

function gradeBadgeLabel(code) {
  const map = {
    GREEN: "인기글",
    YELLOW: "다듬기",
    RED: "주의",
    WHITE: "확인전",
  };
  return map[code] || code;
}

function plainVerdict(code) {
  if (code === "PASS") return "🟢 바로 발행";
  if (code === "WARN") return "🟡 1~2곳 보완";
  return "🔴 발행 보류";
}

function buildBlogPrescription(r) {
  if (r.verdictCode === "PASS") {
    return "1줄 처방: 오타·겹침·분량 모두 안전합니다. 아래 [완성본 전체 복사]를 눌러 바로 발행하세요.";
  }
  if (r.penalties && r.penalties.length > 0) {
    return `1줄 처방: 빨간 경고(${r.penalties[0].category})를 먼저 고친 뒤 다시 [검사하기]를 눌러주세요.`;
  }
  if (r.suggestions && r.suggestions.length > 0) {
    return `1줄 처방: ${r.suggestions[0]}`;
  }
  return "1줄 처방: 아래 보완 항목 1~2곳만 가볍게 다듬은 뒤 발행하시면 됩니다.";
}

function plainStatusText(s) {
  const map = { 적정: "딱 좋아요", 부족: "조금 짧아요", 과다: "조금 길어요" };
  return map[s] || s;
}

async function copyTextSafe(text, successMsg) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    if (successMsg) alert(successMsg);
    return true;
  } catch (e) {
    alert("자동 복사가 차단되었습니다. 직접 선택해 Ctrl+C 해주세요.");
    return false;
  }
}

function printCurrentView(isDraftOnly) {
  const tsEl = document.getElementById("printTimestamp");
  if (tsEl) tsEl.textContent = new Date().toLocaleString("ko-KR");
  document.body.classList.toggle("printing-draft", Boolean(isDraftOnly));
  window.print();
  setTimeout(() => document.body.classList.remove("printing-draft"), 500);
}

// ---------- HEALTH & SHARE URL ----------
async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const d = await res.json();
    state.health = d;

    const shareUrl = d.officeShareUrl || d.lanUrl || "";
    document.getElementById("healthPill").innerHTML = `
      <span class="status-pill-url">직원PC <strong>${esc(shareUrl)}</strong></span>
      <button class="copy-mini-btn" onclick="copyShareUrl()">복사</button>
      <span class="status-pill-meta">· 글 ${d.postsCount}개 · 🔒${d.lockedCount}</span>
    `;

    const hpNote = document.getElementById("analyzerCorpusNote");
    if (hpNote) {
      hpNote.textContent = `블로그 ${d.postsCount}개 글 + 공식 홈페이지 ${d.homepageDocsCount}개 문서와 실시간 겹침 비교`;
    }
    const tplMeta = document.getElementById("kpiTplPct");
    if (tplMeta) {
      tplMeta.textContent = `최근 글 하단 복붙 93.3% · 홈페이지 ${d.homepageDocsCount}문서 비교 중`;
    }

    const badges = document.getElementById("apiStatusBadges");
    badges.innerHTML = `
      <span class="badge ${d.searchAdConfigured ? "badge-PASS" : "badge-WARN"}">네이버 검색량 조회: ${d.searchAdConfigured ? "연결됨" : "미설정"}</span>
      <span class="badge ${d.openApiConfigured ? "badge-PASS" : "badge-WARN"}">네이버 문서수 조회: ${d.openApiConfigured ? "연결됨" : "미설정"}</span>
    `;
    const guide = document.getElementById("apiGuideBox");
    if (!d.searchAdConfigured || !d.openApiConfigured) {
      guide.style.display = "block";
      guide.textContent = "네이버 키가 설정되지 않아 직접 입력 계산 모드만 사용 가능합니다.";
    } else {
      guide.style.display = "none";
    }

    const shareBox = document.getElementById("shareAddressBox");
    if (shareBox) {
      shareBox.innerHTML = `
        <div class="flex-between mb-12">
          <div><strong>직원(담당자) PC 접속 주소:</strong> <code>${esc(d.tailscaleUrl || d.lanUrl || "-")}</code></div>
          ${(d.tailscaleUrl || d.lanUrl) ? `<button class="btn btn-sm" onclick="copyTextSafe('${esc(d.tailscaleUrl || d.lanUrl)}', '직원 PC 접속 주소가 복사되었습니다.')">주소 복사</button>` : ""}
        </div>
        <div class="flex-between">
          <div><strong>같은 공유기 내부 주소:</strong> <code>${esc(d.lanUrl || "-")}</code></div>
          ${d.lanUrl ? `<button class="btn btn-sm btn-ghost" onclick="copyTextSafe('${esc(d.lanUrl)}', '내부 주소가 복사되었습니다.')">복사</button>` : ""}
        </div>
      `;
    }
    const syncStatus = document.getElementById("tab5SyncStatus");
    if (syncStatus) {
      const bSync = d.lastBlogSyncAt ? d.lastBlogSyncAt.slice(0, 16).replace("T", " ") : "아직 안 함";
      const hSync = d.lastHomepageSyncAt ? d.lastHomepageSyncAt.slice(0, 16).replace("T", " ") : "자동 반영됨";
      syncStatus.innerHTML = `
        • 저장된 블로그 글: <strong>${d.postsCount}개</strong> (최근 업데이트: ${esc(bSync)})<br/>
        • 비교 중인 홈페이지 사례: <strong>${d.homepageDocsCount}개 문서</strong> (최근 업데이트: ${esc(hSync)})
      `;
    }
  } catch (e) {
    document.getElementById("healthPill").textContent = "서버 연결 안 됨";
  }
}

function copyShareUrl() {
  const url = (state.health && (state.health.officeShareUrl || state.health.lanUrl)) || window.location.origin;
  copyTextSafe(url, `직원 PC 접속 주소(${url})가 복사되었습니다.`);
}

// ---------- V2 SYNC ACTIONS ----------
function showSyncBanner(html, tone = "green") {
  const el = document.getElementById("globalSyncBanner");
  if (!el) return;
  el.style.display = "block";
  el.className = `alert alert-${tone}`;
  el.innerHTML = html;
}

async function syncNaverBlog() {
  showSyncBanner("네이버 블로그(woojin0141)에서 새로 올라온 글이 있는지 확인 중입니다...", "yellow");
  try {
    const res = await fetch("/api/sync/naver-blog", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ max_new: 10 }),
    });
    const d = await res.json();
    if (!d.ok) {
      showSyncBanner(`✖ 새 글 가져오기 실패: ${esc(d.error || "오류")}`, "red");
      return;
    }
    if (d.addedCount > 0) {
      const titles = d.added.map((x) => `• [${x.logNo}] ${esc(x.title)} (검사 ${x.overallScore}점)`).join("<br/>");
      showSyncBanner(`✔ <strong>새로 올린 블로그 글 ${d.addedCount}개</strong>를 추가했습니다 (총 ${d.totalPosts}개).<br/>${titles}`, "green");
    } else {
      showSyncBanner(`✔ 최신 글 ${d.rssCheckedCount}개 확인 완료 — 이미 모든 글이 들어 있습니다 (총 ${d.totalPosts}개).`, "green");
    }
    loadHealth();
    loadDashboard();
    loadPosts();
  } catch (e) {
    showSyncBanner(`✖ 가져오기 오류: ${esc(e.message)}`, "red");
  }
}

async function syncHomepage() {
  showSyncBanner("공식 홈페이지 최신 시공 사례를 가져오는 중입니다...", "yellow");
  try {
    const res = await fetch("/api/sync/homepage", { method: "POST" });
    const d = await res.json();
    if (!d.ok) {
      showSyncBanner(`✖ 홈페이지 사례 맞추기 실패: ${esc(d.error || "오류")}`, "red");
      return;
    }
    showSyncBanner(
      `✔ 공식 홈페이지 최신 사례 <strong>${d.loadedHomepageDocs}개 문서</strong>가 글 겹침 검사에 반영되었습니다!`,
      "green"
    );
    loadHealth();
  } catch (e) {
    showSyncBanner(`✖ 홈페이지 동기화 오류: ${esc(e.message)}`, "red");
  }
}

// ---------- TAB 1: DASHBOARD ----------
function renderBarChart(containerId, items, labelKey, valueKey) {
  const box = document.getElementById(containerId);
  if (!items || !items.length) {
    box.textContent = "";
    const msg = document.createElement("div");
    msg.className = "text-muted";
    msg.style.padding = "24px 0";
    msg.textContent = "통계 엑셀을 올리면 그래프가 나타납니다.";
    box.appendChild(msg);
    return;
  }
  const W = Math.max(500, items.length * 34);
  const H = 180;
  const padL = 12, padR = 12, padT = 22, padB = 34;
  const maxVal = Math.max(...items.map((x) => Number(x[valueKey]) || 0), 1);
  const barW = Math.max(10, Math.floor((W - padL - padR) / items.length) - 6);
  const step = (W - padL - padR) / items.length;

  let rects = "";
  items.forEach((it, i) => {
    const v = Number(it[valueKey]) || 0;
    const h = Math.max(2, Math.round((v / maxVal) * (H - padT - padB)));
    const x = Math.round(padL + i * step + (step - barW) / 2);
    const y = H - padB - h;
    const rawLbl = String(it[labelKey] || "");
    const shortLbl = rawLbl.includes("~") ? rawLbl.slice(5, 7) + "월" : rawLbl.slice(5);
    const showVal = items.length <= 14 || i % 3 === 0 || i === items.length - 1;
    rects += `<rect x="${x}" y="${y}" width="${barW}" height="${h}" fill="#181818"></rect>`;
    if (showVal) {
      rects += `<text x="${x + barW / 2}" y="${y - 5}" text-anchor="middle" font-size="10" fill="#615f5a">${v.toLocaleString()}</text>`;
    }
    if (items.length <= 16 || i % 3 === 0 || i === items.length - 1) {
      rects += `<text x="${x + barW / 2}" y="${H - 12}" text-anchor="middle" font-size="10" fill="#615f5a">${esc(shortLbl)}</text>`;
    }
  });

  box.innerHTML = `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMinYMid meet">
    <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#e3e1da" stroke-width="1"/>
    ${rects}
  </svg>`;
}

function paintBar(barId, valId, score) {
  const el = document.getElementById(barId);
  el.style.width = `${Math.min(100, Math.max(0, score))}%`;
  el.className = "meter-fill " + (score >= 75 ? "green" : score >= 50 ? "yellow" : "red");
  document.getElementById(valId).textContent = `${score}점`;
}

async function loadDashboard() {
  const res = await fetch("/api/dashboard");
  const d = await res.json();
  document.getElementById("wIndexNum").textContent = d.wIndex;
  paintBar("barCRank", "valCRank", d.subScores.cRank);
  paintBar("barDia", "valDia", d.subScores.diaPlus);
  paintBar("barHygiene", "valHygiene", d.subScores.hygiene);

  const b = d.breakdown;
  const gc = b.gradeCounts || {};
  document.getElementById("kpiTotalPosts").textContent = `${b.totalPosts}개`;
  document.getElementById("kpiGradeSplit").textContent =
    `🟢${gc.GREEN || 0} · 🟡${gc.YELLOW || 0} · 🔴${gc.RED || 0} · ⚪${gc.WHITE || 0}`;
  document.getElementById("kpiLocked").textContent = `${b.lockedCount}개`;
  document.getElementById("kpiDwell").textContent = b.latestDwellText || "-";
  document.getElementById("kpiSearchShare").textContent =
    `${b.latestInflowMonth || "최근"} 검색 방문 비율 ${b.searchInflowPct}%`;
  document.getElementById("kpiDupPct").textContent = `글 겹침 ${b.internalDupPct}%`;

  const setTxt = (id, txt) => { const el = document.getElementById(id); if (el) el.textContent = txt; };
  setTxt("fltAll", `전체 (${b.totalPosts})`);
  setTxt("fltGreen", `🟢 상위 인기글 (${gc.GREEN || 0})`);
  setTxt("fltYellow", `🟡 다듬을 글 (${gc.YELLOW || 0})`);
  setTxt("fltRed", `🔴 누락·겹침 (${gc.RED || 0})`);
  setTxt("fltWhite", `⚪ 확인 전·새글 (${gc.WHITE || 0})`);

  renderBarChart("monthlyChartBox", d.trends.monthlyViews, "period_key", "total_views");
  renderBarChart("dailyChartBox", d.trends.dailyViews, "period_key", "total_views");

  document.getElementById("inflowMonthLbl").textContent = b.latestInflowMonth ? `${b.latestInflowMonth} 기준` : "";
  const kwTbody = document.getElementById("topKeywordsTbody");
  const kws = d.trends.topSearchKeywords || [];
  kwTbody.innerHTML = kws.length
    ? kws.map((k, i) => `<tr><td>${i + 1}위</td><td><strong>${esc(k.keyword)}</strong></td><td>${esc(k.channel)}</td><td>${k.pct}%</td></tr>`).join("")
    : `<tr><td colspan="4" class="text-muted">유입분석 엑셀을 올리면 표시됩니다.</td></tr>`;

  document.getElementById("uploadCountLbl").textContent = `${(d.uploads || []).length}개`;
  document.getElementById("uploadsTbody").innerHTML = (d.uploads || [])
    .map((u) => `<tr><td>${esc(u.filename)}</td><td><span class="badge">${esc(u.data_name)}</span></td><td>${esc(u.period)}</td><td>${u.row_count}</td></tr>`)
    .join("");
}

// Drag & Drop Excel Upload
const dz = document.getElementById("excelDropzone");
const fileInput = document.getElementById("excelFileInput");
dz.addEventListener("click", () => fileInput.click());
dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
dz.addEventListener("drop", (e) => {
  e.preventDefault(); dz.classList.remove("dragover");
  if (e.dataTransfer.files.length) uploadExcelFiles(e.dataTransfer.files);
});
fileInput.addEventListener("change", () => {
  if (fileInput.files.length) uploadExcelFiles(fileInput.files);
});

async function uploadExcelFiles(files) {
  const fb = document.getElementById("uploadFeedback");
  setPlainAlert(fb, `엑셀 ${files.length}개 파일을 읽어서 저장하는 중입니다...`, "alert");
  const form = new FormData();
  for (const f of files) form.append("files", f);
  const res = await fetch("/api/stats/upload", { method: "POST", body: form });
  const data = await res.json();
  const lines = (data.results || []).map((r) =>
    r.ok
      ? `✔ <strong>${escapeHtml(r.filename)}</strong> (${escapeHtml(r.dataName)} · ${Number(r.rowCount || 0)}줄 저장${r.newlyLockedCount ? ` · 🔒 인기글 ${Number(r.newlyLockedCount)}개 자동 보호!` : ""})`
      : `✖ ${escapeHtml(r.filename)}: ${escapeHtml(r.error)}`
  );
  fb.innerHTML = `<div class="alert alert-green">${lines.join("<br/>")}</div>`;
  loadDashboard();
  loadHealth();
  loadPosts();
}

// ---------- TAB 2: POSTS, LOCKS & EDIT TRACKER ----------
let searchTimer = null;
function debouncedLoadPosts() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadPosts, 220);
}

function setGradeFilter(grade, btn) {
  state.gradeFilter = grade;
  document.querySelectorAll(".pill-btn[data-grade]").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  if (!grade || grade === "ALL") {
    state.lockOnly = false;
    document.querySelectorAll('button[onclick*="toggleLockOnly"]').forEach((b) => b.classList.remove("active"));
  }
  loadPosts();
}

function toggleLockOnly(btn) {
  state.lockOnly = !state.lockOnly;
  btn.classList.toggle("active", state.lockOnly);
  loadPosts();
}

function updateSelectedBtn() {
  const btn = document.getElementById("btnSafeCheck");
  btn.textContent = `체크한 글 네이버 노출 확인 (${state.selectedLogNos.size}/10)`;
}

function toggleSelectPost(logNo, checkbox) {
  if (checkbox.checked) {
    if (state.selectedLogNos.size >= 10) {
      checkbox.checked = false;
      alert("안전을 위해 한 번에 최대 10개까지만 확인할 수 있습니다.");
      return;
    }
    state.selectedLogNos.add(logNo);
  } else {
    state.selectedLogNos.delete(logNo);
  }
  updateSelectedBtn();
}

async function loadPosts() {
  const q = document.getElementById("postSearchInput").value.trim();
  const params = new URLSearchParams();
  if (state.gradeFilter !== "ALL") params.set("grade", state.gradeFilter);
  if (state.lockOnly) params.set("locked", "LOCKED");
  if (q) params.set("q", q);

  const res = await fetch(`/api/posts?${params.toString()}`);
  const data = await res.json();
  const tbody = document.getElementById("postsTbody");

  if (!data.items.length) {
    setEmptyTableRow(tbody, 9, "찾는 글이 없습니다.");
    return;
  }

  tbody.innerHTML = data.items.map((p) => {
    const safeLogNo = escapeHtml(p.log_no);
    const checked = state.selectedLogNos.has(p.log_no) ? "checked" : "";
    const lockBadge = p.is_locked
      ? `<button class="btn btn-sm" style="background:#181818;color:#fff;" title="${escapeHtml(p.lock_reason)}" onclick="toggleLock('${safeLogNo}', false)">🔒 잠김</button>`
      : `<button class="btn btn-sm btn-ghost" onclick="toggleLock('${safeLogNo}', true)">🔓 열림</button>`;
    const cdTag = p.cooldown && p.cooldown.isIn14dLock
      ? `<span class="badge badge-RED" title="해제일 ${escapeHtml(p.cooldown.lockUntil14d)}">14일 쉬는중(~${escapeHtml(p.cooldown.lockUntil14d.slice(5))})</span>`
      : "";
    const dupCls = p.internal_dup_max_pct >= 65 ? "badge-RED" : p.internal_dup_max_pct >= 35 ? "badge-WARN" : "";
    return `
      <tr>
        <td><input type="checkbox" ${checked} onchange="toggleSelectPost('${safeLogNo}', this)" /></td>
        <td>${lockBadge}</td>
        <td><span class="badge badge-${escapeHtml(p.grade_code)}">${escapeHtml(gradeBadgeLabel(p.grade_code))}</span></td>
        <td>
          <a href="${safeUrl(p.url)}" target="_blank" rel="noopener noreferrer" style="color:inherit;font-weight:700;">${safeLogNo}</a>
          <div class="text-muted">${escapeHtml(p.add_date)}</div>
        </td>
        <td>
          <div style="font-weight:600;">${escapeHtml(p.title)}</div>
          <div class="text-muted">${escapeHtml(p.lock_reason || p.deduction_summary || p.grade_reason).slice(0, 90)} ${cdTag}</div>
        </td>
        <td>
          <div>${escapeHtml(p.title_search_status)}</div>
          <div class="text-muted">블로그탭: ${escapeHtml(p.kw_blog_tab_rank)}</div>
        </td>
        <td><span class="badge ${dupCls}">${Number(p.internal_dup_max_pct || 0)}%</span></td>
        <td>${p.monthly_views_latest ? Number(p.monthly_views_latest).toLocaleString() : "-"}</td>
        <td style="white-space:nowrap;">
          <button class="btn btn-sm" onclick="openPostModal('${safeLogNo}')">보기</button>
          <button class="btn btn-sm btn-ghost" onclick="sendPostToAnalyzer('${safeLogNo}')">검사하기</button>
          ${p.is_locked ? "" : `<button class="btn btn-sm" style="background:#181818;color:#fff;" onclick="sendPostToChromeBridge('${safeLogNo}')">수정패치</button>`}
        </td>
      </tr>
    `;
  }).join("");
}

async function toggleLock(logNo, nextLocked) {
  if (!nextLocked && !confirm(`글번호 ${logNo}의 수정금지 잠금을 풀까요?\n검색 상위에 뜨는 인기글은 잠금 유지를 권장합니다.`)) {
    return;
  }
  const res = await fetch(`/api/posts/${logNo}/lock`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_locked: nextLocked, lock_reason: nextLocked ? "직접 보호 잠금" : "" }),
  });
  if (res.ok) {
    loadPosts();
    loadHealth();
    loadDashboard();
  }
}

async function openPostModal(logNo) {
  const res = await fetch(`/api/posts/${logNo}`);
  const p = await res.json();
  state.currentPostDetail = p;
  document.getElementById("modalTitle").textContent = `[${p.log_no}] ${p.title}`;
  document.getElementById("modalBody").innerHTML = `
    <div class="flex-between mb-12">
      <div>
        <span class="badge badge-${esc(p.grade_code)}">${esc(gradeBadgeLabel(p.grade_code))}</span>
        ${p.is_locked ? `<span class="badge badge-LOCK">🔒 ${esc(p.lock_reason)}</span>` : ""}
        <span class="badge">${esc(p.category_name)}</span>
        <span class="badge">${p.char_count_no_space.toLocaleString()}자 / 사진 ${p.image_count}장</span>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <a class="btn btn-sm" href="${safeUrl(p.url)}" target="_blank" rel="noopener noreferrer">네이버에서 보기</a>
        ${p.is_locked ? "" : `<button class="btn btn-sm" style="background:#181818;color:#fff;" onclick="sendPostToChromeBridge('${escapeHtml(p.log_no)}'); closePostModal();">🧩 크롬 수정패치</button>`}
        <button class="btn btn-primary btn-sm" onclick="sendPostToAnalyzer('${escapeHtml(p.log_no)}'); closePostModal();">글쓰기 검사로 보내기</button>
      </div>
    </div>
    <div class="alert">
      <strong>요약:</strong> ${esc(p.grade_reason || p.deduction_summary || "특이사항 없음")}<br/>
      <strong>네이버 검색:</strong> ${esc(p.title_search_status)} · <strong>검색어:</strong> ${esc(p.target_keyword || "-")} (블로그탭 ${esc(p.kw_blog_tab_rank)})<br/>
      <strong>외부 링크 (${p.external_link_count}개):</strong> ${esc((p.externalLinks || []).join(", ") || "없음")}<br/>
      <strong>해시태그 (${(p.hashtags || []).length}개):</strong> ${esc((p.hashtags || []).map((t) => "#" + t).join(" ") || "없음")}
    </div>
    <div class="card-title">저장된 본문 내용</div>
    <pre class="code-block" style="max-height:360px; overflow-y:auto;">${esc(p.body_text)}</pre>
  `;
  document.getElementById("postModal").classList.add("open");
}

function closePostModal() {
  document.getElementById("postModal").classList.remove("open");
}

async function sendPostToAnalyzer(logNo) {
  const res = await fetch(`/api/posts/${logNo}`);
  const p = await res.json();
  document.getElementById("draftTitle").value = p.title || "";
  document.getElementById("draftKeyword").value = p.target_keyword || "";
  document.getElementById("draftImages").value = p.image_count || 25;
  document.getElementById("draftEditLogNo").value = p.log_no || "";
  document.getElementById("draftBody").value = p.body_text || "";
  onDraftInputChanged();
  switchTab("tab3");
  runDraftAnalyze();
}

// Cooldown & +7d/+14d Rank Tracker
async function loadCooldown() {
  const res = await fetch("/api/cooldown");
  const d = await res.json();
  document.getElementById("cooldownWeekly").textContent = `${d.weeklyUsed} / ${d.weeklyLimit}개`;
  document.getElementById("cooldownWeekStart").textContent = `이번 주(${d.weekStart}~) ${d.weeklyRemaining}개 더 수정 가능`;
  document.getElementById("cooldownActiveCount").textContent = `${d.active14dLocks.length}건`;
  const dueBox = document.getElementById("cooldownDueList");
  if (d.dueChecks.length) {
    dueBox.innerHTML = d.dueChecks.map((x) => `<div>⚠️ <strong>${esc(x.log_no)}</strong> (확인일: ${esc(x.next_check_7d)} / ${esc(x.next_check_14d)})</div>`).join("");
  } else if (d.active14dLocks.length) {
    dueBox.innerHTML = d.active14dLocks.slice(0, 3).map((x) => `<div>🕒 ${esc(x.log_no)} — 7일 뒤 확인일: ${esc(x.next_check_7d)}</div>`).join("");
  } else {
    dueBox.textContent = "예정된 확인 없음 (글 수정 기록 시 7일·14일 뒤 자동 알림)";
  }

  const logs = d.allLogs || [];
  document.getElementById("editLogCountLbl").textContent = `${logs.length}건`;
  const tbody = document.getElementById("editLogsTbody");
  if (!logs.length) {
    setEmptyTableRow(tbody, 6, "아직 수정 기록이 없습니다.");
    return;
  }
  tbody.innerHTML = logs.map((l) => {
    const c7 = l.check_7d_done
      ? `<span class="badge badge-PASS">완료</span> ${esc(l.check_7d_rank || "-")} <div class="text-muted">${esc(l.check_7d_note || "")}</div>`
      : `<span class="text-muted">${esc(l.next_check_7d)} 예정</span>`;
    const c14 = l.check_14d_done
      ? `<span class="badge badge-PASS">완료</span> ${esc(l.check_14d_rank || "-")} <div class="text-muted">${esc(l.check_14d_note || "")}</div>`
      : `<span class="text-muted">${esc(l.next_check_14d)} 예정</span>`;
    return `
      <tr>
        <td><strong>${esc(l.log_no)}</strong><div class="text-muted">${esc((l.edited_at || "").slice(0, 10))}</div></td>
        <td><div style="font-weight:600;">${esc((l.title || "").slice(0, 40))}</div><div class="text-muted">${esc(l.edit_summary)}</div></td>
        <td>${esc(l.before_rank || "-")}</td>
        <td>${c7}</td>
        <td>${c14}</td>
        <td style="white-space:nowrap;">
          ${!l.check_7d_done ? `<button class="btn btn-sm" onclick="openCheckStageModal(${Number(l.id)}, '7d', '${esc(l.log_no)}')">7일 완료</button>` : ""}
          ${!l.check_14d_done ? `<button class="btn btn-sm btn-ghost" onclick="openCheckStageModal(${Number(l.id)}, '14d', '${esc(l.log_no)}')">14일 완료</button>` : ""}
        </td>
      </tr>
    `;
  }).join("");
}

function openEditLogModal() {
  document.getElementById("editLogFeedback").textContent = "";
  document.getElementById("editLogModal").classList.add("open");
}
function closeEditLogModal() {
  document.getElementById("editLogModal").classList.remove("open");
}

async function submitEditLog() {
  const log_no = document.getElementById("editLogNoInput").value.trim();
  const edit_summary = document.getElementById("editSummaryInput").value.trim();
  const before_rank = document.getElementById("editBeforeRankInput").value.trim();
  const fb = document.getElementById("editLogFeedback");
  if (!log_no || !edit_summary) {
    setPlainAlert(fb, "글 번호와 고친 내용을 모두 적어주세요.", "alert alert-red");
    return;
  }
  const res = await fetch("/api/cooldown/log", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ log_no, edit_summary, before_rank }),
  });
  const data = await res.json();
  if (!res.ok) {
    setPlainAlert(fb, data.detail || "저장 실패", "alert alert-red");
    return;
  }
  setPlainAlert(fb, `기록 완료! 7일 뒤(${data.nextCheck7d})와 14일 뒤(${data.lockUntil14d}) 확인 일정이 자동 등록되었습니다.`, "alert alert-green");
  document.getElementById("editLogNoInput").value = "";
  document.getElementById("editSummaryInput").value = "";
  document.getElementById("editBeforeRankInput").value = "";
  loadCooldown();
  loadPosts();
}

function openCheckStageModal(logId, stage, logNo) {
  document.getElementById("checkStageLogId").value = logId;
  document.getElementById("checkStageType").value = stage;
  document.getElementById("checkStageTitle").textContent = `[${logNo}] ${stage === "7d" ? "7일 뒤" : "14일 뒤"} 순위 확인 기록`;
  document.getElementById("checkStageRank").value = "";
  document.getElementById("checkStageNote").value = "";
  document.getElementById("checkStageModal").classList.add("open");
}
function closeCheckStageModal() {
  document.getElementById("checkStageModal").classList.remove("open");
}

async function submitCheckStage() {
  const logId = document.getElementById("checkStageLogId").value;
  const stage = document.getElementById("checkStageType").value;
  const rank = document.getElementById("checkStageRank").value.trim();
  const note = document.getElementById("checkStageNote").value.trim();
  const res = await fetch(`/api/cooldown/log/${logId}/check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stage, rank, note }),
  });
  if (res.ok) {
    closeCheckStageModal();
    loadCooldown();
  }
}

// Safe Live Visibility Checker
async function runSelectedVisibilityCheck() {
  const ids = Array.from(state.selectedLogNos);
  if (!ids.length) {
    alert("표 왼쪽에서 네이버 노출을 확인할 글을 1~10개 체크해 주세요.");
    return;
  }
  if (!confirm(`체크한 ${ids.length}개 글을 네이버에서 안전하게 천천히(글당 8~15초 간격) 확인합니다. 시작할까요?`)) {
    return;
  }
  const res = await fetch("/api/visibility/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ log_nos: ids }),
  });
  const job = await res.json();
  if (!res.ok) {
    alert(job.detail || "시작 실패");
    return;
  }
  const banner = document.getElementById("visJobBanner");
  banner.style.display = "block";
  pollVisJob(job.jobId);
}

async function pollVisJob(jobId) {
  clearTimeout(state.visPollTimer);
  const res = await fetch(`/api/visibility/jobs/${jobId}`);
  const j = await res.json();
  const banner = document.getElementById("visJobBanner");
  banner.className = "alert " + (j.status === "ABORTED" ? "alert-red" : j.status === "DONE" ? "alert-green" : "alert-yellow");
  const statusKor = j.status === "RUNNING" ? "확인 중" : j.status === "DONE" ? "확인 완료" : "안전 중단";
  const rowsHtml = (j.results || []).map((r) => `<div>• ${esc(r.logNo)}: 제목 검색 <strong>${esc(r.titleStatus)}</strong> / 블로그탭 <strong>${esc(r.kwBlogTabRank)}</strong></div>`).join("");
  banner.innerHTML = `
    <strong>[네이버 노출 확인 · ${statusKor}]</strong> ${esc(j.progress)} (${j.completedCount}/${j.totalCount})
    ${j.abortedReason ? `<div style="margin-top:6px;"><strong>⚠️ ${esc(j.abortedReason)}</strong></div>` : ""}
    <div style="margin-top:6px;">${rowsHtml}</div>
  `;
  if (j.status === "RUNNING") {
    state.visPollTimer = setTimeout(() => pollVisJob(jobId), 3000);
  } else {
    state.selectedLogNos.clear();
    updateSelectedBtn();
    loadPosts();
  }
}

// ---------- TAB 3: DRAFT CHECKER ----------
function readDraftFields() {
  return {
    title: document.getElementById("draftTitle").value || "",
    target_keyword: document.getElementById("draftKeyword").value || "",
    image_count: parseInt(document.getElementById("draftImages").value || "28", 10),
    editing_log_no: document.getElementById("draftEditLogNo").value || "",
    body: document.getElementById("draftBody").value || "",
  };
}

function updateLiveTitleCounter() {
  const t = document.getElementById("draftTitle").value || "";
  const delims = (t.match(/[,|ㅣ(\[]/g) || []).length;
  const el = document.getElementById("liveTitleCounter");
  el.textContent = `제목 ${t.length}자 (추천 45자 이하) · 기호 ${delims}개`;
  el.style.color = t.length > 45 || delims >= 3 ? "#991b1b" : "#615f5a";

  const rawBody = document.getElementById("draftBody").value || "";
  const cleanBody = rawBody
    .replace(/!\[[^\]]*\]\([^)\s]+\)/g, "")
    .replace(/\[사진\s*삽입\s*가이드[^\]]*\]/g, "");
  const bodyNs = cleanBody.replace(/\s+/g, "").length;
  const bEl = document.getElementById("liveBodyCounter");
  if (bEl) {
    bEl.textContent = `본문 ${bodyNs.toLocaleString()}자 (추천 2,200~3,700자 · 사진URL 제외)`;
    bEl.style.color = bodyNs > 0 && (bodyNs < 2200 || bodyNs > 3700) ? "#92400e" : "#615f5a";
  }
}

function renderTab3PhotosPreview() {
  const bEl = document.getElementById("draftBody");
  if (!bEl) return;
  let box = document.getElementById("tab3PhotosPreviewBox");
  if (!box) {
    box = document.createElement("div");
    box.id = "tab3PhotosPreviewBox";
    box.style.marginTop = "10px";
    bEl.parentNode && bEl.parentNode.insertBefore(box, bEl.nextSibling);
  }
  const bodyVal = String(bEl.value || "");
  const matches = Array.from(bodyVal.matchAll(/^!\[([^\]]*)\]\(([^)\s]+)\)$/gm));
  const thumbs = matches.length
    ? `<div style="display:flex; gap:8px; overflow-x:auto; padding:6px 0 2px 0;">
        ${matches
          .map(
            (m, i) => `
            <div style="flex:0 0 120px; width:120px; max-width:120px; overflow:hidden; border:1px solid #e5e3dd; background:#fff; padding:4px; text-align:center;">
              <img src="${esc(m[2])}" alt="${esc(m[1])}" style="width:110px; height:76px; object-fit:cover; display:block; margin:0 auto;" />
              <div style="font-size:10px; color:#555; margin-top:3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${esc(m[1])}">${i + 1}. ${esc(m[1])}</div>
            </div>`
          )
          .join("")}
      </div>`
    : `<div class="text-muted" style="font-size:12px; padding:4px 0;">현재 본문에 삽입된 사진이 없습니다. 우측 버튼으로 구글드라이브 관련 실사를 자동 삽입할 수 있습니다.</div>`;

  box.innerHTML = `
    <div style="border:1px solid #d4d4d8; background:#faf9f6; padding:10px;">
      <div class="flex-between" style="gap:8px; flex-wrap:wrap; margin-bottom:4px;">
        <strong style="font-size:12px;">🖼️ 본문 첨부 사진 (${matches.length}장)</strong>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn btn-sm" onclick="loadDrivePhotosIntoTab3()">📂 구글드라이브 실사 자동 삽입</button>
          <button type="button" class="btn btn-sm" onclick="copyTab3WithPhotos(false)">📋 사진+서식만 복사</button>
          <button type="button" class="btn btn-primary btn-sm" onclick="copyTab3WithPhotos(true)">🚀 사진+서식 복사 & 네이버 글쓰기 열기</button>
        </div>
      </div>
      ${thumbs}
    </div>
  `;
}

async function loadDrivePhotosIntoTab3() {
  const title = (document.getElementById("draftTitle")?.value || "").trim();
  const kw = (document.getElementById("draftKeyword")?.value || "").trim();
  const bEl = document.getElementById("draftBody");
  if (!bEl) return;
  try {
    const res = await fetch("/api/ai/match-drive-photos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic: title || kw || "부산 아파트 리모델링", region: kw, max_photos: 6 }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok || !(data.images || []).length) {
      if (typeof showGlobalBanner === "function") showGlobalBanner("매칭된 구글드라이브 실사 사진이 없습니다.", "yellow");
      return;
    }
    let val = String(bEl.value || "");
    let inserted = 0;
    (data.images || []).slice(0, 4).forEach((im) => {
      if (!im.url || val.includes(im.url)) return;
      const label = String(im.label || "시공 실사").replace(/[\[\]]/g, "");
      const block = im.caption ? `![${label}](${im.url})\n${im.caption}` : `![${label}](${im.url})`;
      const phRe = /^\[사진[^\]]*\]$/m;
      if (phRe.test(val)) {
        val = val.replace(phRe, block);
      } else {
        val = `${block}\n\n${val}`.trim();
      }
      inserted += 1;
    });
    bEl.value = val;
    onDraftInputChanged();
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`📂 구글드라이브 실사 ${inserted}장(${data.matchedTitle || "연관 현장"})을 본문에 삽입했습니다!`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") showGlobalBanner(`실사 불러오기 오류: ${err.message || err}`, "red");
  }
}

async function copyTab3WithPhotos(openNaver = false) {
  const title = (document.getElementById("draftTitle")?.value || "").trim();
  const body = (document.getElementById("draftBody")?.value || "").trim();
  const tags = (document.getElementById("draftTags")?.value || "").trim();
  if (!body) return;
  const raw = [body, tags].filter(Boolean).join("\n\n");
  if (typeof formatForNaverSmartEditorAsync === "function" && typeof _copyRichOrPlain === "function") {
    const formatted = await formatForNaverSmartEditorAsync(raw);
    const ok = await _copyRichOrPlain(formatted.plain, formatted.html);
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(
        ok ? "📋 사진(실제 이미지) + 본문 서식 복사 완료! 네이버 스마트에디터 본문에서 Ctrl+V 하세요." : "⚠ 클립보드 복사 실패",
        ok ? "green" : "red"
      );
    }
    if (ok && openNaver) {
      window.open("https://blog.naver.com/GoBlogWrite.naver?blogId=woojin0141", "_blank", "noopener");
    }
  } else if (typeof formatForNaverSmartEditor === "function" && typeof _copyRichOrPlain === "function") {
    const formatted = formatForNaverSmartEditor(raw);
    const ok = await _copyRichOrPlain(formatted.plain, formatted.html);
    if (ok && openNaver) {
      window.open("https://blog.naver.com/GoBlogWrite.naver?blogId=woojin0141", "_blank", "noopener");
    }
  }
}

function onDraftInputChanged() {
  updateLiveTitleCounter();
  renderTab3PhotosPreview();
  const payload = readDraftFields();
  try {
    localStorage.setItem(LOCAL_DRAFT_KEY, JSON.stringify({ ...payload, savedAt: new Date().toISOString() }));
  } catch (_) {}
  const st = document.getElementById("draftSaveStatus");
  if (st) st.textContent = "자동 저장 중...";
  clearTimeout(state.autoSaveTimer);
  state.autoSaveTimer = setTimeout(() => saveServerDraft(false), 1800);
}

function restoreLocalDraft() {
  try {
    const raw = localStorage.getItem(LOCAL_DRAFT_KEY);
    if (!raw) return;
    const d = JSON.parse(raw);
    if (!d.title && !d.body) return;
    document.getElementById("draftTitle").value = d.title || "";
    document.getElementById("draftKeyword").value = d.target_keyword || "";
    document.getElementById("draftImages").value = d.image_count || 28;
    document.getElementById("draftEditLogNo").value = d.editing_log_no || "";
    document.getElementById("draftBody").value = d.body || "";
    updateLiveTitleCounter();
    const st = document.getElementById("draftSaveStatus");
    if (st) st.textContent = "이전에 쓰던 글을 자동으로 불러왔습니다";
  } catch (_) {}
}

function clearDraftEditor() {
  if ((document.getElementById("draftBody").value || "").trim() && !confirm("지금 쓴 글을 비우고 새 글을 시작할까요?")) {
    return;
  }
  document.getElementById("draftTitle").value = "";
  document.getElementById("draftKeyword").value = "";
  document.getElementById("draftImages").value = 28;
  document.getElementById("draftEditLogNo").value = "";
  document.getElementById("draftBody").value = "";
  state.lastDraftScore = 0;
  try { localStorage.removeItem(LOCAL_DRAFT_KEY); } catch (_) {}
  updateLiveTitleCounter();
  document.getElementById("draftSaveStatus").textContent = "새 글 작성 준비 완료";
}

async function loadSavedDraftsList() {
  try {
    const res = await fetch("/api/drafts");
    const d = await res.json();
    state.savedDrafts = d.items || [];
    const sel = document.getElementById("savedDraftSelect");
    if (!sel) return;
    const cur = sel.value;
    sel.innerHTML = `<option value="">저장해 둔 글 (${state.savedDrafts.length}개)...</option>` +
      state.savedDrafts.map((x) => {
        const label = `${(x.title || "(제목없음)").slice(0, 26)} [${(x.updated_at || "").slice(5, 16).replace("T", " ")}]`;
        return `<option value="${x.id}">${esc(label)}</option>`;
      }).join("");
    if (cur) sel.value = cur;
  } catch (_) {}
}

async function saveServerDraft(manual = false) {
  const f = readDraftFields();
  if (!f.title.trim() && !f.body.trim()) {
    if (manual) alert("저장할 제목이나 본문을 먼저 입력해 주세요.");
    return;
  }
  const key = manual
    ? `saved-${(f.title || f.target_keyword || "draft").replace(/[^0-9A-Za-z가-힣]+/g, "_").slice(0, 32)}`
    : "auto-current";
  const res = await fetch("/api/drafts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      draft_key: key,
      ...f,
      last_score: state.lastDraftScore || 0,
      updated_by: window.location.hostname === "localhost" ? "대표님PC" : "담당자PC",
    }),
  });
  if (res.ok) {
    const st = document.getElementById("draftSaveStatus");
    const hm = new Date().toTimeString().slice(0, 5);
    if (st) st.textContent = `${manual ? "직원 공유 저장 완료" : "자동 저장 완료"} (${hm})`;
    loadSavedDraftsList();
  }
}

function loadSelectedServerDraft() {
  const id = parseInt(document.getElementById("savedDraftSelect").value || "0", 10);
  const found = state.savedDrafts.find((x) => x.id === id);
  if (!found) { alert("불러올 글을 먼저 선택해 주세요."); return; }
  document.getElementById("draftTitle").value = found.title || "";
  document.getElementById("draftKeyword").value = found.target_keyword || "";
  document.getElementById("draftImages").value = found.image_count || 28;
  document.getElementById("draftEditLogNo").value = found.editing_log_no || "";
  document.getElementById("draftBody").value = found.body || "";
  updateLiveTitleCounter();
  document.getElementById("draftSaveStatus").textContent = `저장된 글 불러옴 (${(found.updated_at || "").slice(5, 16).replace("T", " ")})`;
}

async function deleteSelectedServerDraft() {
  const id = parseInt(document.getElementById("savedDraftSelect").value || "0", 10);
  if (!id || !confirm("선택한 저장 글을 지울까요?")) return;
  await fetch(`/api/drafts/${id}`, { method: "DELETE" });
  loadSavedDraftsList();
}

function loadSampleDraft() {
  document.getElementById("draftTitle").value = "[해운대 센텀SK뷰 34평] 600각 포세린 욕실 2개소 조적 파티션 시공 후기";
  document.getElementById("draftKeyword").value = "센텀SK뷰 욕실 리모델링";
  document.getElementById("draftImages").value = 26;
  document.getElementById("draftEditLogNo").value = "";
  document.getElementById("draftBody").value = `안녕하세요, 부산 사상구 엄궁동 건축자재판매단지 내 200평 직영 건자재 매장과 쇼룸을 운영하는 우진토탈하우징입니다.

오늘은 해운대 센텀SK뷰 34평 아파트의 거실 욕실과 안방 욕실 2개소 리모델링 시공 현장을 소개해 드릴게요.
고객님께서는 기존 유광 타일의 물때와 좁아 보이는 젠다이 구조 때문에 고민이 많으셨어요.
그래서 유지 관리가 편한 600각 베이지 포세린 타일로 벽과 바닥을 통일하고, 조적 하프파티션과 매립 3단 선반으로 동선을 정리했습니다.

01. 거실 욕실 — 600각 포세린 & 조적 하프파티션
철거 단계에서 기존 방수층 상태를 꼼꼼하게 확인한 뒤, 구배를 다시 잡아 물 고임이 없도록 시공했어요.
샤워 공간에는 유리 파티션 대신 조적 하프파티션을 세우고 안쪽으로 매립 선반을 넣어 샴푸와 바디워시가 깔끔하게 수납되도록 마감했습니다.
실링펜과 환풍기 연동 배선도 함께 점검해 습기 배출 효율을 높였어요.

02. 안방 욕실 — 따뜻한 우드 포인트와 실용 수납
안방 욕실은 아메리칸스텐다드 도기와 무광 니켈 수전을 조합해 호텔처럼 차분한 분위기로 완성했습니다.
세면대 하부는 청소하기 편하도록 배수 트랩을 깔끔하게 정리했고, 거울 간접등을 더해 밤에도 눈부심 없이 사용할 수 있게 시공했어요.
결론적으로 전문가의 손길이 닿아 만족도가 높습니다.

↓ 동래점 쇼룸 구경가기 ↓
#명지아파트인테리 #센텀욕실`;
  onDraftInputChanged();
  runDraftAnalyze();
}

async function runDraftAnalyze(forcedRotation = null) {
  const f = readDraftFields();
  const pane = document.getElementById("draftResultPane");
  setPlainAlert(pane, "글 길이·오타·말투·옛날 글 겹침을 1초 만에 검사하고 있습니다...", "card card-surface");

  const res = await fetch("/api/draft/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...f, cta_rotation: forcedRotation }),
  });
  const r = await res.json();
  state.lastDraftScore = r.overallScore;

  const blogN = (r.corpusCounts && r.corpusCounts.blogDocs) || 287;
  const hpN = (r.corpusCounts && r.corpusCounts.homepageDocs) || 40;

  const penHtml = r.penalties.length
    ? r.penalties.map((p) => `<div class="alert alert-red" style="margin-bottom:6px;padding:8px 10px;"><strong>${esc(p.category)}</strong>: ${esc(p.detail)}</div>`).join("")
    : `<div class="alert alert-green" style="padding:8px 10px;">✔ 오타·예전 동래점 문구·제목 길이·금지어 모두 통과했습니다!</div>`;

  const slopHtml = r.styleDna.aiSlopHits.length
    ? r.styleDna.aiSlopHits.map((s) => `<span class="chip chip-warn" title="${esc(s.snippet)}">어색한 AI 표현: ${esc(s.phrase)}</span>`).join("")
    : `<span class="chip chip-good">어색한 AI 표현 없음 (자연스러움)</span>`;

  const intHtml = r.similarity.internalMatches.length
    ? r.similarity.internalMatches.map((m) => `
      <tr>
        <td>${esc(m.logNo)}</td>
        <td>${esc(m.title).slice(0, 32)}</td>
        <td><span class="badge ${m.flagged ? "badge-RED" : ""}">${m.similarityPct}%</span></td>
        <td class="text-muted">${esc((m.sharedPhrases || []).slice(0, 2).join(", "))}</td>
      </tr>`).join("")
    : `<tr><td colspan="4" class="text-muted">옛날 블로그 글과 많이 겹치는 부분 없음 (안전)</td></tr>`;

  const hpHtml = r.similarity.homepageMatches.length
    ? r.similarity.homepageMatches.map((m) => `
      <div>• <code>${esc(m.source)}</code> — <span class="badge ${m.flagged ? "badge-RED" : ""}">${m.similarityPct}% 겹침</span></div>`).join("")
    : `<div class="text-muted">공식 홈페이지 ${hpN}개 글과 겹침 없음 (최대 ${r.similarity.maxHomepagePct}%)</div>`;

  const nounsHtml = r.morpheme.top20Nouns
    .map((n) => `<span class="chip">${esc(n.word)} <strong>${n.count}번</strong></span>`)
    .join("");

  const overHtml = r.morpheme.overstuffed.length
    ? `<div class="alert alert-yellow mt-12">⚠️ 너무 많이 반복된 단어: ${r.morpheme.overstuffed.map((x) => `${esc(x.word)}(${x.count}번)`).join(", ")} — 조금 줄여주세요.</div>`
    : "";

  const rotBtns = (r.ctaSuggestion.allRotations || []).map((t) =>
    `<button class="btn btn-sm ${t.id === r.ctaSuggestion.rotationId ? "btn-primary" : ""}" onclick="runDraftAnalyze('${esc(t.id)}')">${esc(t.id)}번 안내문</button>`
  ).join("");

  const cleanedNotes = r.ctaSuggestion.autoCleanedNotes || [];
  const cleanedBanner = cleanedNotes.length
    ? `<div class="alert alert-green" style="padding:8px 10px;margin-bottom:8px;">✨ 완성본에서 자동으로 고쳐 드렸어요: ${esc(cleanedNotes.join(" · "))}</div>`
    : "";

  const rxLine = buildBlogPrescription(r);

  pane.innerHTML = `
    <div class="verdict-banner ${esc(r.verdictCode)}">
      <div class="verdict-headline">
        <span>${esc(plainVerdict(r.verdictCode))}</span>
        <span>${r.overallScore} / 100점</span>
      </div>
      <div class="verdict-rx">${esc(rxLine)}</div>
    </div>

    <div class="card card-surface mb-12">
      <div style="font-weight:700; font-size:14px;">제목: ${esc(f.title || "(제목 안 적음)")}</div>
      <div class="grid grid-3 mt-12" style="gap:8px;">
        <div class="card" style="padding:10px;"><div class="text-muted">글 길이·읽기 편함</div><strong>${r.scores.specReadability}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">핵심 단어 분포</div><strong>${r.scores.morpheme}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">우진 자연스러운 말투</div><strong>${r.scores.styleDna}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">겹침 없음(안전)</div><strong>${r.scores.uniqueness}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">오타·금지어 차단</div><strong>${r.scores.fivePenalties}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">사진 1장당 글자수</div><strong>${r.spec.charsPerImage}자</strong> (${esc(plainStatusText(r.spec.cpiStatus))})</div>
      </div>
      <ul style="margin:12px 0 0; padding-left:18px; font-size:13.5px;">
        ${r.suggestions.map((s) => `<li>${esc(s)}</li>`).join("")}
      </ul>
    </div>

    <div class="card mb-12">
      <div class="card-title">① 꼭 고쳐야 할 실수 (오타 · 예전 동래점 · 금지어)</div>
      ${penHtml}
    </div>

    <div class="card mb-12">
      <div class="card-title">② 글 분량 · 우진 말투 점검 <button class="help-q" onclick="focusHelp('h3-dup')">?</button></div>
      <div class="text-muted mb-12">
        글자수(공백 제외) <strong>${r.spec.charCountNoSpace.toLocaleString()}자</strong>(${esc(plainStatusText(r.spec.charStatus))}, 추천 2,200~3,700자) ·
        사진 <strong>${r.spec.imageCount}장</strong>(${esc(plainStatusText(r.spec.imgStatus))}, 추천 20~40장) ·
        외부 링크 ${r.spec.externalLinkCount}개
      </div>
      <div class="text-muted mb-12">
        말투 비율 — ~습니다 <strong>${r.styleDna.draftEndingRatios.formal_sumnida}%</strong> ·
        ~해요 <strong>${r.styleDna.draftEndingRatios.polite_haeyo}%</strong> ·
        ~죠/네요 <strong>${r.styleDna.draftEndingRatios.conversational_jyo_neyo}%</strong>
      </div>
      ${r.styleDna.endingDrifts.length ? `<div class="alert alert-yellow" style="padding:8px 10px;">말투 참고: ${esc(r.styleDna.endingDrifts.join(" / "))}</div>` : ""}
      <div class="chip-list">${slopHtml}</div>
    </div>

    <div class="card mb-12">
      <div class="card-title"><span>③ 글에서 자주 쓴 핵심 단어 TOP 20</span><span class="text-muted">검색어 '${esc(r.morpheme.targetKeyword || "-")}' ${r.morpheme.targetKeywordCount}번 들어감</span></div>
      <div class="chip-list">${nounsHtml || "<span class='text-muted'>추출된 단어 없음</span>"}</div>
      ${overHtml}
    </div>

    <div class="card mb-12">
      <div class="card-title">④ 옛날 글(${blogN}개) · 공식 홈페이지(${hpN}개)와 겹침 검사 <button class="help-q" onclick="focusHelp('h3-dup')">?</button></div>
      <div class="table-wrap mb-12">
        <table>
          <thead><tr><th>옛날 글번호</th><th>제목</th><th>겹침 비율</th><th>비슷한 문장</th></tr></thead>
          <tbody>${intHtml}</tbody>
        </table>
      </div>
      <div class="card-title" style="margin-top:8px;">공식 홈페이지(${hpN}개)와 겹치는 글</div>
      ${hpHtml}
    </div>

    <div class="card card-surface mb-12">
      <div class="card-title">
        <span>⑤ 글 맨 아래 연락처 안내문 (${esc(r.ctaSuggestion.rotationId)}번) &amp; 추천 해시태그 8개 <button class="help-q" onclick="focusHelp('h3-cta')">?</button></span>
        <div class="no-print" style="display:flex;gap:4px;">${rotBtns}</div>
      </div>
      <div class="text-muted mb-12">
        함께 들어갈 홈페이지 안내 링크: <a href="${safeUrl(r.ctaSuggestion.deepLink.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(r.ctaSuggestion.deepLink.label)}</a>
      </div>
      <pre id="ctaCopyBlock" class="code-block">${esc(r.ctaSuggestion.fullCopyText)}</pre>
      <div class="flex-between mt-12 no-print">
        <span class="text-muted">지역 3개 + 공사 3개 + 브랜드 2개 = 맞춤 태그 ${r.ctaSuggestion.tags332.allTags.length}개</span>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-sm" onclick="copyCtaBlock()">안내문+태그만 복사</button>
          <button class="btn btn-primary btn-sm" onclick="advanceRotation()">글 올렸어요 → 다음 번호로 바꾸기</button>
        </div>
      </div>
    </div>

    <div class="card no-print">
      <div class="card-title">
        <span>⑥ 바로 네이버 블로그에 붙여넣을 완성본 (오타 자동수정 + 안내문 + 태그)</span>
        <button class="btn btn-primary btn-sm" onclick="copyPublishReady()">완성본 전체 복사</button>
      </div>
      ${cleanedBanner}
      <pre id="publishReadyBlock" class="code-block" style="max-height:240px; overflow-y:auto; white-space:pre-wrap;">${esc(
        typeof formatForNaverSmartEditor === "function"
          ? formatForNaverSmartEditor(r.ctaSuggestion.publishReadyText || r.ctaSuggestion.fullCopyText).plain.replace(/\r\n/g, "\n")
          : (r.ctaSuggestion.publishReadyText || r.ctaSuggestion.fullCopyText)
      )}</pre>
    </div>
  `;
}

function copyCtaBlock() {
  const txt = document.getElementById("ctaCopyBlock").textContent;
  copyTextSafe(txt, "맨 아래 안내문과 해시태그 8개가 복사되었습니다.");
}

async function copyPublishReady() {
  const txt = document.getElementById("publishReadyBlock").textContent;
  if (typeof formatForNaverSmartEditor === "function" && typeof _copyRichOrPlain === "function") {
    const formatted = formatForNaverSmartEditor(txt);
    const ok = await _copyRichOrPlain(formatted.plain, formatted.html);
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(
        ok
          ? "📋 네이버 스마트에디터용 완성본(문단·줄바꿈 유지)이 복사되었습니다! Ctrl+V로 붙여넣으세요."
          : "⚠ 복사에 실패했습니다.",
        ok ? "green" : "red"
      );
    } else if (ok) {
      alert("네이버 블로그에 바로 붙여넣을 완성본(문단·줄바꿈 유지)이 복사되었습니다!");
    }
    return;
  }
  copyTextSafe(txt, "네이버 블로그에 바로 붙여넣을 완성본이 복사되었습니다!");
}

async function advanceRotation() {
  const res = await fetch("/api/cta-rotation/advance", { method: "POST" });
  const d = await res.json();
  alert(`다음 글부터 자동으로 ${d.nextRotation}번 안내문이 선택됩니다.`);
  runDraftAnalyze(d.nextRotation);
}

// ---------- TAB 4: KEYWORDS & SCHEDULE BOARD ----------
async function loadPlans() {
  try {
    const res = await fetch("/api/plans");
    const d = await res.json();
    const items = d.items || [];
    document.getElementById("plansCountLbl").textContent = `${items.length}건`;
    const tbody = document.getElementById("plansTbody");
    if (!items.length) {
      setEmptyTableRow(tbody, 6, "일정이 비어 있습니다. 위에서 추가하거나 아래 검색 결과에서 [+ 일정담기]를 누르세요.");
      return;
    }
    const statuses = ["기획", "작성중", "검수완료", "발행완료"];
    tbody.innerHTML = items.map((p) => {
      const opts = statuses.map((s) => `<option value="${s}" ${p.status === s ? "selected" : ""}>${s}</option>`).join("");
      const volStr = p.search_volume ? `월 ${Number(p.search_volume).toLocaleString()}회 / 경쟁 ${p.saturation}` : "-";
      return `
        <tr>
          <td>
            <select class="status-select" onchange="updatePlanStatus(${Number(p.id)}, this.value)">${opts}</select>
          </td>
          <td><strong>${esc(p.keyword)}</strong></td>
          <td>${esc(p.planned_title || p.memo || "-")}</td>
          <td>${esc(volStr)}</td>
          <td>${esc(p.target_date || "-")} <div class="text-muted">${esc(p.assignee)}</div></td>
          <td class="no-print" style="white-space:nowrap;">
            <button class="btn btn-sm" onclick="openPlanInEditor(${Number(p.id)})">글쓰기</button>
            <button class="btn btn-sm btn-ghost" onclick="deletePlan(${Number(p.id)})">삭제</button>
          </td>
        </tr>
      `;
    }).join("");
    state.plansCache = items;
  } catch (_) {}
}

async function addContentPlan(preset = null) {
  const keyword = preset ? preset.keyword : document.getElementById("planKeyword").value.trim();
  const planned_title = preset ? (preset.planned_title || "") : document.getElementById("planTitle").value.trim();
  const target_date = preset ? "" : document.getElementById("planDate").value.trim();
  const assignee = preset ? "블로그담당자" : document.getElementById("planAssignee").value;
  if (!keyword) { alert("쓸 주제/검색어를 입력해 주세요."); return; }

  const res = await fetch("/api/plans", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      keyword,
      planned_title,
      target_date,
      assignee,
      search_volume: preset ? (preset.totalVolume || 0) : 0,
      saturation: preset ? (preset.saturation || 0) : 0,
    }),
  });
  if (res.ok) {
    if (!preset) {
      document.getElementById("planKeyword").value = "";
      document.getElementById("planTitle").value = "";
    }
    loadPlans();
  }
}

async function updatePlanStatus(id, status) {
  await fetch(`/api/plans/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  loadPlans();
}

async function deletePlan(id) {
  if (!confirm("이 일정을 지울까요?")) return;
  await fetch(`/api/plans/${id}`, { method: "DELETE" });
  loadPlans();
}

function openPlanInEditor(id) {
  const item = (state.plansCache || []).find((x) => x.id === id);
  if (!item) return;
  document.getElementById("draftKeyword").value = item.keyword || "";
  if (item.planned_title) document.getElementById("draftTitle").value = item.planned_title;
  onDraftInputChanged();
  switchTab("tab3");
}

function addKeywordRowToBoard(idx) {
  const r = state.lastKeywordRows[idx];
  if (!r) return;
  addContentPlan({
    keyword: r.keyword,
    totalVolume: Number(r.totalVolume || 0),
    saturation: Number(r.saturation || 0),
  });
  alert(`'${r.keyword}' 검색어를 이번 주 글쓰기 일정표에 담았습니다.`);
}

function renderKeywordRows(rows) {
  state.lastKeywordRows = rows || [];
  const tbody = document.getElementById("kwResultTbody");
  if (!rows || !rows.length) {
    setEmptyTableRow(tbody, 9, "결과가 없습니다.");
    return;
  }
  tbody.innerHTML = rows.map((r, idx) => `
    <tr>
      <td><strong>${esc(r.keyword)}</strong></td>
      <td>${r.pcVolume ?? "-"}</td>
      <td>${r.moVolume ?? "-"}</td>
      <td><strong>${r.totalVolume ?? "-"}</strong></td>
      <td>${r.blogDocCount != null ? Number(r.blogDocCount).toLocaleString() : "-"}</td>
      <td>${r.saturation != null ? r.saturation : "-"}</td>
      <td><span class="badge">${esc(r.grade || "-")}</span></td>
      <td>${r.woojinPostCount || 0}개</td>
      <td><button class="btn btn-sm btn-ghost" onclick="addKeywordRowToBoard(${idx})">+ 일정담기</button></td>
    </tr>
  `).join("");
}

async function runKeywordApi() {
  const raw = document.getElementById("kwSeedInput").value;
  const keywords = raw.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean);
  if (!keywords.length) { alert("검색어를 입력해 주세요."); return; }
  const include_related = document.getElementById("kwIncludeRelated").checked;
  const res = await fetch("/api/keywords/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ keywords, include_related }),
  });
  const d = await res.json();
  if (!d.ok) { alert(d.error || "조회 실패"); return; }
  renderKeywordRows(d.rows);
}

async function runKeywordManual() {
  const lines = document.getElementById("kwManualInput").value.split("\n").map((l) => l.trim()).filter(Boolean);
  const items = lines.map((line) => {
    const [keyword, pc, mo, doc] = line.split(",").map((x) => (x || "").trim());
    return { keyword, pcVolume: parseInt(pc || "0", 10), moVolume: parseInt(mo || "0", 10), blogDocCount: parseInt(doc || "0", 10) };
  });
  const res = await fetch("/api/keywords/manual", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items }),
  });
  const d = await res.json();
  renderKeywordRows(d.rows);
}

async function exportKeywordsXlsx() {
  if (!state.lastKeywordRows.length) {
    alert("먼저 검색량 조회를 실행해 주세요.");
    return;
  }
  const res = await fetch("/api/keywords/export", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows: state.lastKeywordRows }),
  });
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "woojin_keywords_analysis.xlsx";
  a.click();
}

async function runTargetMorphemes() {
  const keyword = document.getElementById("tmKeyword").value.trim();
  const sample_count = parseInt(document.getElementById("tmSampleCount").value || "3", 10);
  const draft_text = document.getElementById("tmDraftText").value.trim() || document.getElementById("draftBody").value.trim();
  if (!keyword) { alert("비교할 검색어를 입력해 주세요."); return; }

  const btn = document.getElementById("btnTmRun");
  const box = document.getElementById("tmResultBox");
  btn.disabled = true;
  setPlainAlert(box, `네이버 1~${sample_count}등 블로그 글을 읽어 단어를 비교하고 있습니다 (10~18초 소요)...`, "alert");

  try {
    const res = await fetch("/api/keywords/target-morphemes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ keyword, draft_text, sample_count }),
    });
    const d = await res.json();
    if (!d.ok) {
      setPlainAlert(box, d.error || "비교 실패", "alert alert-red");
      return;
    }
    box.innerHTML = `
      <div class="alert alert-green">
        <strong>네이버 1~${d.sampledCount}등 글 평균:</strong> 본문 ${d.competitorBenchmarks.avgCharCountNoSpace.toLocaleString()}자 / 사진 ${d.competitorBenchmarks.avgImageCount}장
      </div>
      <div class="card-title">내 글에 꼭 추가해 보면 좋은 단어 (TOP 5)</div>
      <div class="chip-list mb-12">
        ${(d.missingRecommended || []).slice(0, 6).map((m) => `<span class="chip chip-warn">+ ${esc(m.word)} (${d.sampledCount}편 중 ${m.docCount}편 사용)</span>`).join("") || "<span class='chip chip-good'>1~5등 글의 핵심 단어가 이미 다 들어 있어요!</span>"}
      </div>
      <div class="card-title">1~5등 글에 공통으로 들어간 단어</div>
      <div class="chip-list mb-12">
        ${(d.commonTopMorphemes || []).slice(0, 15).map((m) => `<span class="chip">${esc(m.word)} (${m.docCount}편)</span>`).join("")}
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>순위</th><th>블로그</th><th>글 제목</th><th>글자 / 사진</th></tr></thead>
          <tbody>
            ${d.sampledPosts.map((p) => `<tr><td>${Number(p.rank || 0)}등</td><td>${escapeHtml(p.blogId)}</td><td><a href="${safeUrl(p.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(p.title)}</a></td><td>${Number(p.charCountNoSpace || 0)}자 / ${Number(p.imageCount || 0)}장</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    `;
  } finally {
    btn.disabled = false;
  }
}

// ---------- CHROME EDITOR BRIDGE (HUMAN-IN-THE-LOOP) ----------
function toggleBridgeInstallGuide() {
  const el = document.getElementById("bridgeInstallGuideBox");
  if (!el) return;
  el.style.display = el.style.display === "none" ? "block" : "none";
}

function showBridgeBanner(message, tone = "green") {
  const el = document.getElementById("bridgeActionBanner");
  if (!el) return;
  el.style.display = "block";
  el.className = `alert alert-${tone}`;
  el.textContent = message;
}

async function loadEditorBridgePatches() {
  const badge = document.getElementById("bridgeStatusBadge");
  const tbody = document.getElementById("bridgePatchesTbody");
  if (!tbody) return;
  try {
    const [stRes, listRes] = await Promise.all([
      fetch("/api/editor-bridge/status"),
      fetch("/api/editor-bridge/patches?limit=20"),
    ]);
    const st = await stRes.json();
    const list = await listRes.json();
    if (badge && st.ok) {
      badge.textContent = `대기 ${st.pendingPatchesCount}건 · 이번 주 남은 수정 ${st.weeklyRemaining}/${st.weeklyLimit}편 · 🔒${st.lockedPostsCount}편 보호`;
    }
    const items = (list.items || []).filter((x) => x.status !== "CANCELLED");
    if (!items.length) {
      setEmptyTableRow(
        tbody,
        4,
        "대기 중인 크롬 수정 패치가 없습니다. 아래 표에서 잠기지 않은 글의 [수정패치]를 눌러 보내세요."
      );
      return;
    }

    const statusLabel = {
      READY: "적용 대기",
      APPLIED: "에디터 반영됨",
      PUBLISHED: "발행 기록 완료",
    };
    const statusCls = {
      READY: "badge-WARN",
      APPLIED: "badge-YELLOW",
      PUBLISHED: "badge-PASS",
    };

    tbody.innerHTML = items
      .map((p) => {
        const repCnt = (p.replacements || []).length;
        const remCnt = (p.removeLines || []).length;
        const tagCnt = (p.newTags || []).length;
        const editUrl = safeUrl(p.naverEditUrl);
        const actions =
          p.status === "PUBLISHED"
            ? `<span class="text-muted">14일 쿨다운 등록됨</span>`
            : `
              <a class="btn btn-primary btn-sm" href="${editUrl}" target="_blank" rel="noopener noreferrer">네이버 수정창 열기</a>
              <button class="btn btn-sm" onclick="markBridgePatchPublished(${Number(p.id)}, '${escapeHtml(p.logNo)}')">발행 기록</button>
              <button class="btn btn-sm btn-ghost" onclick="cancelBridgePatch(${Number(p.id)})">취소</button>
            `;
        return `
          <tr>
            <td><span class="badge ${statusCls[p.status] || ""}">${escapeHtml(statusLabel[p.status] || p.status)}</span></td>
            <td>
              <strong>${escapeHtml(p.logNo)}</strong>
              <div style="font-weight:600;">${escapeHtml(p.newTitle || p.origTitle)}</div>
              <div class="text-muted">${escapeHtml(p.editSummary || "")}</div>
            </td>
            <td>
              <div>제목 ${p.titleChanged ? "교정" : "유지"} · 오타/치환 ${repCnt}건 · 구 문구 제거 ${remCnt}줄</div>
              <div class="text-muted">하단 ${escapeHtml(p.ctaRotation)}형 CTA · 3+3+2 태그 ${tagCnt}개</div>
            </td>
            <td class="no-print" style="white-space:nowrap;">${actions}</td>
          </tr>
        `;
      })
      .join("");
  } catch (_) {
    if (badge) badge.textContent = "브릿지 확인 실패";
  }
}

async function sendPostToChromeBridge(logNo, customPayload = null) {
  const cleanNo = String(logNo || "").replace(/[^0-9]/g, "");
  if (!cleanNo) {
    alert("기존 블로그 글 번호(숫자)가 필요합니다. 새 글은 기존 [완성본 전체 복사]를 사용해 주세요.");
    return;
  }
  const body = Object.assign(
    {
      log_no: cleanNo,
      created_by: window.location.hostname === "localhost" ? "대표님PC" : "담당자PC",
    },
    customPayload || {}
  );

  try {
    const res = await fetch("/api/editor-bridge/patches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const d = await res.json();
    if (!res.ok) {
      const msg = d.detail || "수정 패치 생성 차단";
      showBridgeBanner(`✖ ${msg}`, "red");
      alert(msg);
      return;
    }
    const p = d.patch;
    showBridgeBanner(
      `✔ [${p.logNo}] 크롬 수정 패치 준비 완료 (${p.editSummary}). 네이버 수정창에서 우측 하단 패널 ①→② 실행 후 직접 [발행]을 눌러주세요.`,
      "green"
    );
    await loadEditorBridgePatches();
    const shouldOpen = confirm(
      `[${p.logNo}] 크롬 수정 패치가 준비되었습니다!\n\n• 적용 내용: ${p.editSummary}\n• 기존 사진 100% 보존 · 최종 [발행]은 직접 클릭\n\n지금 네이버 블로그 수정창을 새 탭으로 열까요?`
    );
    if (shouldOpen && p.naverEditUrl && /^https:\/\/blog\.naver\.com\//i.test(p.naverEditUrl)) {
      window.open(p.naverEditUrl, "_blank", "noopener,noreferrer");
    }
  } catch (err) {
    alert(`크롬 수정 패치 전송 오류: ${err.message}`);
  }
}

async function sendDraftToChromeBridge() {
  const f = readDraftFields();
  const cleanNo = String(f.editing_log_no || "").replace(/[^0-9]/g, "");
  if (!cleanNo) {
    alert("기존 블로그 글을 수정할 때만 크롬 수정패치를 보낼 수 있습니다.\n④ [옛날 글 번호] 칸에 수정할 글 번호를 넣거나, 전체 글 관리 탭에서 [검사하기]로 불러와 주세요.");
    return;
  }
  await sendPostToChromeBridge(cleanNo, {
    custom_title: f.title || null,
    custom_body: f.body || null,
  });
}

async function markBridgePatchPublished(patchId, logNo) {
  if (
    !confirm(
      `글번호 ${logNo}의 네이버 [발행]을 직접 완료하셨나요?\n확인 시 수정 기록과 14일 쿨다운·7일/14일 순위 알림이 자동 저장됩니다.`
    )
  ) {
    return;
  }
  const res = await fetch(`/api/editor-bridge/patches/${patchId}/mark-published`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  const d = await res.json();
  if (!res.ok) {
    alert(d.detail || "발행 기록 실패");
    return;
  }
  showBridgeBanner(
    `✔ [${logNo}] 발행 기록 완료! 7일 확인(${d.cooldown.nextCheck7d}) · 14일 쿨다운(${d.cooldown.lockUntil14d}) 자동 등록됨.`,
    "green"
  );
  loadEditorBridgePatches();
  loadCooldown();
  loadPosts();
}

async function cancelBridgePatch(patchId) {
  if (!confirm("대기 중인 이 수정 패치를 취소할까요?")) return;
  const res = await fetch(`/api/editor-bridge/patches/${patchId}`, { method: "DELETE" });
  if (res.ok) {
    loadEditorBridgePatches();
  }
}

// ---------- BOOT ----------
renderHelpSidebar("tab1");
try {
  if (localStorage.getItem(HELP_COLLAPSED_KEY) === "1") {
    toggleHelpSidebar(false);
  }
} catch (_) {}
loadHealth();
loadDashboard();
loadPosts();
loadCooldown();
loadEditorBridgePatches();
loadSavedDraftsList();
loadPlans();
restoreLocalDraft();
