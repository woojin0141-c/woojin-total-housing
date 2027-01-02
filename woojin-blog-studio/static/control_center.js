// ============================================================================
// 우진토탈하우징 통합관리센터 v4.0 — 5-Menu Control Center Controller
// Strict XSS safety: every external/DB string passes through escapeHtml() or textContent.
// ============================================================================

const centerState = {
  activeMenu: "menu-home",
  homeSummary: null,
  geoStatus: null,
  geoCitations: [],
  portalData: null,
  systemData: null,
};

const MENU_TITLES = {
  "menu-home": "🏠 오늘의 관제실",
  "menu-geo": "🌐 홈페이지 · AI 검색 센터",
  "menu-marketing": "📣 마케팅 · 4채널 스튜디오",
  "menu-portal": "📋 견적 · 계약 · 현장 포털",
  "menu-system": "⚙️ 자동화 · 시스템 · 가이드",
};

// Add help guide entries for the 5 Control Center menus
if (typeof HELP_GUIDES !== "undefined") {
  HELP_GUIDES["menu-home"] = {
    title: "오늘의 관제실 · 쉬운 설명서",
    cards: [
      {
        id: "hc-lights",
        title: "상단 5대 신호등 보는 법",
        html: `
          <p><strong>🟢 초록불:</strong> 정상 작동 · 우수한 상태입니다.</p>
          <p><strong>🟡 노란불:</strong> 확인·보완 또는 연동 대기가 있습니다.</p>
          <p><strong>🔴 빨간불:</strong> 즉시 점검이 필요한 항목입니다.</p>
          <p>각 신호등 카드를 클릭하면 해당 관리 화면으로 바로 이동합니다.</p>
        `,
      },
      {
        id: "hc-quick",
        title: "상단 원클릭 버튼 4가지",
        html: `
          <p>어떤 화면에 있든 맨 위 버튼으로 <strong>블로그 검사 · 인스타 검사 · 전체 동기화 · 주간 리포트 다운로드</strong>를 1번 클릭으로 실행할 수 있습니다.</p>
        `,
      },
    ],
  };
  HELP_GUIDES["menu-geo"] = {
    title: "홈페이지 · AI 검색 센터 · 설명서",
    cards: [
      {
        id: "hgeo-endpoints",
        title: "AI 검색(GEO) 14항목 점검이란?",
        html: `
          <p>ChatGPT·퍼플렉시티·제미나이·네이버 AI가 우리 홈페이지를 정확히 읽어 추천할 수 있는지 14개 항목을 한 번에 점검합니다.</p>
        `,
      },
      {
        id: "hgeo-cite",
        title: "AI 검색 노출 추적 보드 사용법",
        html: `
          <p>대표님이나 담당자가 AI 비서에 핵심 질문을 검색해 보고 우진토탈하우징이 추천되면 <strong>[노출]</strong>, 아직 안 나오면 <strong>[개선필요]</strong>로 바꿔 기록합니다.</p>
        `,
      },
    ],
  };
  HELP_GUIDES["tab9"] = {
    title: "숏츠 제작·오토파일럿 · 설명서",
    cards: [
      {
        id: "hshorts-flow",
        title: "원클릭 숏츠 제작 3단계",
        html: `
          <p>1) <strong>★ 블로그🟢·쇼츠미제작</strong> 현장을 고르거나 3채널 ROI 표에서 <strong>[🎬 숏츠 제작]</strong>을 누르세요.</p>
          <p>2) <strong>[✨ Gemini 후킹 제목 3안]</strong> → <strong>[🛡️ 품질 게이트 미리보기]</strong>로 7대 오타와 전환 링크를 확인하세요.</p>
          <p>3) <strong>[🎬 숏츠 생성 실행]</strong> 후 아래 보관함에서 MP4를 바로 재생해 보고 <strong>[🚀 안전 업로드]</strong>를 누르면 비공개 예약 업로드됩니다.</p>
        `,
      },
    ],
  };
  HELP_GUIDES["menu-portal"] = {
    title: "견적 · 계약 · 현장 포털 · 설명서",
    cards: [
      {
        id: "hportal-main",
        title: "사내 핵심 사이트 바로가기",
        html: `
          <p>비주얼 견적·전자계약 포털(V6.1)의 서버 정상 여부(HTTP 200)를 확인하고, 현장 사진 업로드와 지도 관리 화면을 북마크 없이 바로 열 수 있습니다.</p>
        `,
      },
    ],
  };
  HELP_GUIDES["menu-system"] = {
    title: "자동화 · 시스템 · 가이드 · 설명서",
    cards: [
      {
        id: "hsys-backup",
        title: "무중단 DB 백업이란?",
        html: `
          <p>프로그램을 끄지 않고도 모든 블로그·유튜브·인스타·AI 추적 데이터를 안전하게 백업합니다. 최근 14개 백업본이 자동 보관됩니다.</p>
        `,
      },
    ],
  };
}

// ---------- SIDEBAR & NAVIGATION ----------
function toggleMobileSidebar(forceOpen = null) {
  const sb = document.getElementById("leftSidebar");
  const bd = document.getElementById("sidebarBackdrop");
  if (!sb || !bd) return;
  const open = forceOpen === null ? !sb.classList.contains("open") : Boolean(forceOpen);
  sb.classList.toggle("open", open);
  bd.classList.toggle("open", open);
}

function switchMenu(menuId, optionalTabId = "") {
  toggleMobileSidebar(false);
  centerState.activeMenu = menuId;
  document.querySelectorAll(".side-menu-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.menu === menuId);
  });
  document.querySelectorAll(".menu-section").forEach((s) => {
    s.classList.toggle("active", s.id === menuId);
  });
  const bc = document.getElementById("topbarBreadcrumb");
  if (bc) bc.textContent = MENU_TITLES[menuId] || "우진토탈하우징 통합관리센터";

  if (menuId === "menu-marketing") {
    const targetTab = optionalTabId || state.activeTab || "tab1";
    activateMarketingSubTab(targetTab);
  } else {
    renderHelpSidebar(menuId);
  }

  if (menuId === "menu-home") loadHomeSummary(true);
  if (menuId === "menu-geo") loadGeoCenter(true);
  if (menuId === "menu-portal") loadPortalHub(true);
  if (menuId === "menu-system") loadSystemOverview();
}

function activateMarketingSubTab(tabId) {
  const validTabs = ["tab1", "tab2", "tab3", "tab4", "tab6", "tab7", "tab8", "tab9", "tab10", "tab11", "tab12", "tab13"];
  const resolved = validTabs.includes(tabId) ? tabId : "tab1";
  state.activeTab = resolved;

  document.querySelectorAll("#menu-marketing .tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === resolved);
  });

  // Top segmented bar highlight (tab2 highlights '네이버 블로그' segment)
  const segTarget = resolved === "tab2" ? "tab1" : resolved;
  document.querySelectorAll("#menu-marketing .segment-bar .nav-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === segTarget);
  });

  // Inner blog switcher visibility
  const blogSwitch = document.getElementById("blogInnerSwitch");
  if (blogSwitch) {
    blogSwitch.style.display = resolved === "tab1" || resolved === "tab2" ? "flex" : "none";
    blogSwitch.querySelectorAll("[data-blog-sub]").forEach((b) => {
      b.classList.toggle("active", b.dataset.blogSub === resolved);
    });
  }

  renderHelpSidebar(resolved);

  if (["tab6", "tab7", "tab8"].includes(resolved) && typeof refreshAllSnsTabs === "function") {
    if (!snsState.loadedOnce) {
      refreshAllSnsTabs();
    } else if (resolved === "tab8" && typeof loadRoiMatrix === "function") {
      loadRoiMatrix();
    }
  }
  if (resolved === "tab3" && typeof loadBlogRecommendations === "function") {
    loadBlogRecommendations();
  }
  if (resolved === "tab9" && typeof loadShortsStudioAll === "function") {
    loadShortsStudioAll();
  }
  if (resolved === "tab13" && typeof load3dStudioTab === "function") {
    load3dStudioTab();
  }
  if (resolved === "tab10" && typeof loadFacebookTab === "function") {
    loadFacebookTab();
  }
  if (resolved === "tab11" && typeof initAiWritingStudio === "function") {
    initAiWritingStudio();
  }
}

// Override global switchTab so all existing buttons in app.js & sns_tabs.js route cleanly
window.switchTab = function (tabId) {
  if (tabId === "tab5") {
    switchMenu("menu-system");
    return;
  }
  switchMenu("menu-marketing", tabId);
};

// ---------- TOP QUICK-ACTION BAR HANDLERS ----------
let _globalBannerTimer = null;
function showGlobalBanner(msg, tone = "green") {
  const el = document.getElementById("globalActionBanner");
  if (!el) return;
  el.style.display = "flex";
  el.style.alignItems = "center";
  el.style.justifyContent = "space-between";
  el.style.gap = "10px";
  el.className = `alert alert-${tone} no-print`;
  el.textContent = "";
  const span = document.createElement("span");
  span.textContent = msg;
  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.textContent = "✕";
  closeBtn.setAttribute("aria-label", "알림 닫기");
  closeBtn.style.cssText = "border:none; background:transparent; cursor:pointer; font-weight:700; font-size:14px; padding:0 4px; color:inherit;";
  closeBtn.onclick = () => {
    el.style.display = "none";
  };
  el.appendChild(span);
  el.appendChild(closeBtn);
  clearTimeout(_globalBannerTimer);
  _globalBannerTimer = setTimeout(() => {
    el.style.display = "none";
  }, 8000);
}

function quickGoBlogCheck() {
  switchMenu("menu-marketing", "tab3");
  const titleEl = document.getElementById("draftTitle");
  if (titleEl) titleEl.focus();
}

function quickGoInstaCheck() {
  switchMenu("menu-marketing", "tab7");
  setTimeout(() => {
    const card = document.getElementById("igCaptionCheckerCard");
    if (card) card.scrollIntoView({ behavior: "smooth", block: "start" });
    const ta = document.getElementById("igCaptionInput");
    if (ta) ta.focus();
  }, 80);
}

function quickGoAiWritingStudio() {
  switchMenu("menu-marketing", "tab11");
}

function quickGoFacebook() {
  switchMenu("menu-marketing", "tab10");
}

function quickGoShortsStudio() {
  switchMenu("menu-marketing", "tab9");
}

async function quickSyncAll() {
  const btn = document.getElementById("btnQuickSyncAll");
  if (btn) btn.disabled = true;
  showGlobalBanner("블로그 최신 글 · 홈페이지 시공 사례 · 채널 지표를 한 번에 동기화하고 있습니다...", "yellow");
  try {
    const [bRes, hRes, fbRes] = await Promise.all([
      fetch("/api/sync/naver-blog", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ max_new: 10 }),
      }),
      fetch("/api/sync/homepage", { method: "POST" }),
      fetch("/api/sns/fb/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ limit: 20 }),
      }).catch(() => null),
    ]);
    const bData = bRes.ok ? await bRes.json() : {};
    const hData = hRes.ok ? await hRes.json() : {};
    const fbData = fbRes && fbRes.ok ? await fbRes.json() : {};
    await Promise.all([
      loadHealth(),
      loadDashboard(),
      loadPosts(),
      loadHomeSummary(false),
      typeof loadUploadLimits === "function" ? loadUploadLimits() : Promise.resolve(),
      typeof refreshAllSnsTabs === "function" ? refreshAllSnsTabs() : Promise.resolve(),
    ]);
    const added = Number(bData.addedCount || 0);
    const hpDocs = Number(hData.homepageDocsCount || 0);
    const fbSynced = Number(fbData.syncedCount || 0);
    showGlobalBanner(
      `✔ 전체 동기화 완료 — 블로그 새 글 ${added}건 · 홈페이지 ${hpDocs}건 · 페이스북 ${fbSynced}건 최신화`,
      "green"
    );
  } catch (e) {
    showGlobalBanner(`✖ 동기화 중 오류가 발생했습니다: ${e.message}`, "red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function quickWeeklyReport() {
  showGlobalBanner("주간 3채널 통합 리포트 엑셀 파일을 내려받습니다...", "green");
  window.location.href = "/api/sns/export/weekly-excel?demo=false";
}

// ---------- MENU 1: HOME COMMAND CENTER ----------
async function loadHomeSummary(probeLive = false) {
  if (typeof loadSelfEvolutionStatus === "function") {
    loadSelfEvolutionStatus();
  }
  const grid = document.getElementById("homeLightsGrid");
  const recGrid = document.getElementById("homeRecommendationsGrid");
  if (!grid || !recGrid) return;
  try {
    const res = await fetch(`/api/center/home-summary?probe_live=${probeLive ? "true" : "false"}`);
    if (!res.ok) return;
    const d = await res.json();
    centerState.homeSummary = d;

    const desc = document.getElementById("homeUpdatedDesc");
    if (desc && d.updatedAt) {
      desc.textContent = `기준 시각 ${d.updatedAt} · 각 신호등 카드를 클릭하면 바로 관리 화면으로 이동합니다.`;
    }

    const order = ["geo", "blog", "youtube", "instagram", "facebook", "portal"];
    const lightText = { GREEN: "정상", YELLOW: "확인", RED: "점검" };
    grid.innerHTML = order
      .map((key) => {
        const item = d.lights[key];
        if (!item) return "";
        const lCode = escapeHtml(item.light || "YELLOW");
        const menuArg = escapeHtml(item.targetMenu || "menu-home");
        const tabArg = escapeHtml(item.targetTab || "");
        return `
          <button type="button" class="light-card" onclick="switchMenu('${menuArg}', '${tabArg}')">
            <div class="light-card-top">
              <span class="light-card-title">${escapeHtml(item.title)}</span>
              <span class="light-dot ${lCode}" title="${escapeHtml(lightText[item.light] || "확인")}"></span>
            </div>
            <div class="light-card-val">${escapeHtml(item.headline)}</div>
            <div class="light-card-sub">${escapeHtml(item.subtext)}</div>
          </button>
        `;
      })
      .join("");

    const recs = d.recommendations || [];
    recGrid.innerHTML = recs
      .map((r) => {
        const bCls = r.level === "GREEN" ? "badge-GREEN" : r.level === "RED" ? "badge-RED" : "badge-WARN";
        const menuArg = escapeHtml(r.targetMenu || "menu-home");
        const tabArg = escapeHtml(r.targetTab || "");
        return `
          <div class="rec-card">
            <div>
              <div class="flex-between">
                <span class="badge ${bCls}">${escapeHtml(r.badge)}</span>
                <span class="text-muted">추천 ${Number(r.priority || 1)}순위</span>
              </div>
              <div class="rec-title">${escapeHtml(r.title)}</div>
              <p class="rec-desc">${escapeHtml(r.description)}</p>
            </div>
            <div>
              <button class="btn btn-primary btn-sm" style="width:100%;" onclick="switchMenu('${menuArg}', '${tabArg}')">${escapeHtml(r.actionLabel)} →</button>
            </div>
          </div>
        `;
      })
      .join("");
  } catch (e) {
    console.error("Home summary error:", e);
  }
}

// ---------- MENU 2: HOMEPAGE & AI SEARCH (GEO) CENTER ----------
async function loadGeoCenter(probeLive = false) {
  const btn = document.getElementById("btnGeoProbe");
  if (btn && probeLive) btn.disabled = true;
  try {
    const [stRes, citRes] = await Promise.all([
      fetch(`/api/center/geo/status?probe_live=${probeLive ? "true" : "false"}`),
      fetch("/api/center/geo/citations"),
    ]);
    if (stRes.ok) {
      centerState.geoStatus = await stRes.json();
      renderGeoStatus();
    }
    if (citRes.ok) {
      const cd = await citRes.json();
      centerState.geoCitations = cd.items || [];
      renderGeoCitations();
    }
  } catch (e) {
    console.error("GEO center load error:", e);
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderGeoStatus() {
  const d = centerState.geoStatus;
  if (!d) return;

  const meta = document.getElementById("geoEndpointMeta");
  if (meta) meta.textContent = `${d.baseUrl} · 실준공 사례 ${Number(d.projectCount || 0)}건 자동 반영`;

  const epGrid = document.getElementById("geoEndpointsGrid");
  if (epGrid) {
    epGrid.innerHTML = (d.endpoints || [])
      .map((ep) => {
        let bCls = "badge-WHITE";
        let bTxt = "미확인";
        if (ep.ok === true) {
          bCls = "badge-GREEN";
          bTxt = `정상 (HTTP ${Number(ep.statusCode)} · ${Number(ep.latencyMs || 0)}ms)`;
        } else if (ep.ok === false) {
          bCls = "badge-RED";
          bTxt = ep.statusCode ? `오류 (HTTP ${Number(ep.statusCode)})` : "연결 실패";
        }
        return `
          <div class="card card-surface" style="padding:14px;">
            <div class="flex-between mb-12">
              <strong style="font-size:14px;">${escapeHtml(ep.label)}</strong>
              <span class="badge ${bCls}">${escapeHtml(bTxt)}</span>
            </div>
            <div class="text-muted" style="word-break:break-all; margin-bottom:8px;">
              <a href="${safeUrl(ep.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(ep.url)}</a>
            </div>
            <div class="text-muted">${ep.checkedAt ? `최근 확인: ${escapeHtml(ep.checkedAt)}` : "상단 [실시간 주소 확인] 클릭"}</div>
          </div>
        `;
      })
      .join("");
  }

  // Last audit box
  const auditBox = document.getElementById("geoAuditResultBox");
  const auditBadge = document.getElementById("geoAuditBadge");
  if (d.lastAudit && auditBox && auditBadge) {
    const a = d.lastAudit;
    auditBadge.className = `badge ${a.ok ? "badge-GREEN" : "badge-RED"}`;
    auditBadge.textContent = `${Number(a.passed || 0)}/${Number(a.total || 0)} 통과 (${a.checkedAt || ""})`;
    auditBox.innerHTML = (a.checks || [])
      .map(
        (c) =>
          `<div style="margin-bottom:4px; font-size:13.5px;">${c.ok ? "🟢" : "🔴"} ${escapeHtml(c.text)}</div>`
      )
      .join("");
  }

  // Last IndexNow box
  const inBox = document.getElementById("geoIndexNowBox");
  const inBadge = document.getElementById("geoIndexNowBadge");
  if (d.lastIndexNow && inBox && inBadge) {
    const ix = d.lastIndexNow;
    inBadge.className = `badge ${ix.ok ? "badge-GREEN" : "badge-RED"}`;
    inBadge.textContent = ix.ok ? `전송 완료 (${ix.checkedAt || ""})` : "전송 실패";
    inBox.innerHTML = `<pre class="code-block" style="max-height:170px; overflow-y:auto;">${escapeHtml(ix.output || "")}</pre>`;
  }

  // Quality Gate logs
  const qTbody = document.getElementById("geoQualityLogsTbody");
  if (qTbody) {
    const logs = d.qualityGateLogs || [];
    if (!logs.length) {
      setEmptyTableRow(qTbody, 5, "아직 기록된 자동 업로드 품질 게이트 이력이 없습니다.");
    } else {
      qTbody.innerHTML = logs
        .map((lg) => {
          const stCls = lg.status === "통과" || lg.status === "정상" ? "badge-GREEN" : "badge-RED";
          return `
            <tr>
              <td><strong>${escapeHtml(lg.source)}</strong></td>
              <td>${escapeHtml(lg.event)}</td>
              <td><span class="badge ${stCls}">${escapeHtml(lg.status)}</span></td>
              <td style="font-size:13.5px;">${escapeHtml(lg.detail)}</td>
              <td class="text-muted" style="white-space:nowrap;">${escapeHtml(lg.timestamp || "-")}</td>
            </tr>
          `;
        })
        .join("");
    }
  }
}

async function runGeoAuditNow() {
  const btn = document.getElementById("btnGeoAudit");
  const banner = document.getElementById("geoActionBanner");
  if (btn) btn.disabled = true;
  if (banner) {
    banner.style.display = "block";
    setPlainAlert(banner, "공식 홈페이지 AI 검색(GEO) 14항목 자동 점검을 실행 중입니다...", "alert alert-yellow");
  }
  try {
    const res = await fetch("/api/center/geo/audit", { method: "POST" });
    const d = await res.json();
    if (res.ok) {
      if (banner) {
        setPlainAlert(
          banner,
          `${d.ok ? "🟢" : "🔴"} AI 검색 점검 완료: ${Number(d.passed || 0)}/${Number(d.total || 0)} 항목 통과 (${d.checkedAt || ""})`,
          d.ok ? "alert alert-green" : "alert alert-red"
        );
      }
      await loadGeoCenter(false);
      await loadHomeSummary(false);
    } else if (banner) {
      setPlainAlert(banner, `✖ 점검 실패: ${d.detail || "오류"}`, "alert alert-red");
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function runIndexNowNow() {
  const btn = document.getElementById("btnGeoIndexNow");
  const banner = document.getElementById("geoActionBanner");
  if (btn) btn.disabled = true;
  if (banner) {
    banner.style.display = "block";
    setPlainAlert(banner, "네이버 서치어드바이저 및 글로벌 IndexNow에 최신 URL을 제출 중입니다...", "alert alert-yellow");
  }
  try {
    const res = await fetch("/api/center/geo/indexnow", { method: "POST" });
    const d = await res.json();
    if (res.ok && d.ok) {
      if (banner) setPlainAlert(banner, `🟢 검색엔진 즉시 색인 제출 완료 (${d.checkedAt || ""})`, "alert alert-green");
      await loadGeoCenter(false);
    } else if (banner) {
      setPlainAlert(banner, `✖ 색인 요청 실패: ${d.detail || d.output || "오류"}`, "alert alert-red");
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

function buildCitationSelect(id, field, currentVal) {
  const opts = ["노출", "미확인", "개선필요"];
  const cls = currentVal === "노출" ? "badge-GREEN" : currentVal === "개선필요" ? "badge-RED" : "";
  return `
    <select class="status-select ${cls}" onchange="updateGeoCitationField(${Number(id)}, '${escapeHtml(field)}', this.value)">
      ${opts.map((o) => `<option value="${o}" ${o === currentVal ? "selected" : ""}>${o}</option>`).join("")}
    </select>
  `;
}

function renderGeoCitations() {
  const tbody = document.getElementById("geoCitationsTbody");
  const cnt = document.getElementById("geoCitationsCount");
  if (!tbody) return;
  const items = centerState.geoCitations || [];
  if (cnt) cnt.textContent = `${items.length}개 핵심 질문`;
  if (!items.length) {
    setEmptyTableRow(tbody, 7, "등록된 AI 검색 질문이 없습니다.");
    return;
  }
  tbody.innerHTML = items
    .map(
      (c) => `
      <tr>
        <td>
          <span class="badge" style="margin-bottom:4px;">${escapeHtml(c.category || "핵심")}</span>
          <div style="font-weight:700;">${escapeHtml(c.query_text)}</div>
        </td>
        <td>${buildCitationSelect(c.id, "perplexity_status", c.perplexity_status)}</td>
        <td>${buildCitationSelect(c.id, "chatgpt_status", c.chatgpt_status)}</td>
        <td>${buildCitationSelect(c.id, "gemini_status", c.gemini_status)}</td>
        <td>${buildCitationSelect(c.id, "claude_status", c.claude_status)}</td>
        <td>${buildCitationSelect(c.id, "naver_ai_status", c.naver_ai_status)}</td>
        <td style="min-width:170px;">
          <div class="text-muted" style="margin-bottom:4px;">점검: ${escapeHtml(c.last_checked_at || "미기록")}</div>
          <input type="text" value="${escapeHtml(c.memo || "")}" placeholder="메모 입력 후 Enter" style="min-height:34px; font-size:13px;" onchange="updateGeoCitationField(${Number(c.id)}, 'memo', this.value)" />
        </td>
      </tr>
    `
    )
    .join("");
}

async function addGeoCitation() {
  const qEl = document.getElementById("newCitationQuery");
  const cEl = document.getElementById("newCitationCategory");
  const q = (qEl?.value || "").trim();
  const cat = (cEl?.value || "").trim() || "핵심 검색어";
  if (!q) {
    alert("추가할 AI 검색 질문을 입력해 주세요.");
    return;
  }
  const res = await fetch("/api/center/geo/citations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query_text: q, category: cat }),
  });
  const d = await res.json();
  if (!res.ok) {
    alert(d.detail || "질문 추가 실패");
    return;
  }
  qEl.value = "";
  cEl.value = "";
  await loadGeoCenter(false);
  await loadHomeSummary(false);
}

async function updateGeoCitationField(id, field, value) {
  const res = await fetch(`/api/center/geo/citations/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ [field]: value }),
  });
  if (res.ok) {
    await loadGeoCenter(false);
    await loadHomeSummary(false);
  }
}

// ---------- MENU 4: CONTRACT / ESTIMATE / FIELD PORTAL HUB ----------
async function loadPortalHub(force = false) {
  const btn = document.getElementById("btnPortalRefresh");
  if (btn && force) btn.disabled = true;
  try {
    const res = await fetch(`/api/center/portal-health?force=${force ? "true" : "false"}`);
    if (!res.ok) return;
    const d = await res.json();
    centerState.portalData = d;

    const p = d.portal || {};
    const badge = document.getElementById("portalLiveBadge");
    if (badge) {
      badge.className = `badge ${p.ok ? "badge-GREEN" : "badge-RED"}`;
      badge.textContent = p.ok
        ? `🟢 정상 연결 (HTTP ${Number(p.statusCode)} · ${Number(p.latencyMs || 0)}ms)`
        : `🔴 연결 확인 필요 (${p.statusCode ? "HTTP " + p.statusCode : p.error || "응답 없음"})`;
    }
    const meta = document.getElementById("portalHeroMeta");
    if (meta) {
      meta.textContent = `${p.url || ""} · 최근 확인 ${d.checkedAt || ""}`;
    }

    const grid = document.getElementById("portalShortcutsGrid");
    if (grid) {
      grid.innerHTML = (d.shortcuts || [])
        .map((sc) => {
          const isFeat = sc.id === "contract-portal" || sc.id === "official-homepage" || sc.id === "staff-estimate";
          let healthBadge = `<span class="badge badge-GREEN">바로가기 활성</span>`;
          if (sc.health) {
            healthBadge = sc.health.ok
              ? `<span class="badge badge-GREEN">HTTP ${Number(sc.health.statusCode)} 정상 (${Number(sc.health.latencyMs || 0)}ms)</span>`
              : `<span class="badge badge-RED">연결 점검</span>`;
          }
          return `
            <div class="portal-card ${isFeat ? "featured" : ""}">
              <div>
                <div class="flex-between">
                  <span class="badge">${escapeHtml(sc.badge)}</span>
                  ${healthBadge}
                </div>
                <div class="portal-card-title">${escapeHtml(sc.title)}</div>
                <p class="portal-card-desc">${escapeHtml(sc.description)}</p>
              </div>
              <div>
                <a class="btn ${isFeat ? "btn-primary" : ""} btn-sm" style="width:100%;" href="${safeUrl(sc.url)}" target="_blank" rel="noopener noreferrer">새 창으로 열기 →</a>
              </div>
            </div>
          `;
        })
        .join("");
    }
  } catch (e) {
    console.error("Portal hub load error:", e);
  } finally {
    if (btn) btn.disabled = false;
  }
}

function copyOfficialNap() {
  const txt = document.getElementById("officialNapBlock")?.textContent || "";
  copyTextSafe(txt, "우진토탈하우징 공식 업체 정보(주소·전화·영업시간·링크)가 복사되었습니다.");
}

// ---------- MENU 5: SYSTEM, AUTOMATION & STAFF GUIDE ----------
function renderSafeMarkdownGuide(mdText) {
  const lines = String(mdText || "").split(/\r?\n/);
  const out = [];
  let inList = false;
  let inTable = false;
  let tableHeaderDone = false;

  const fmtInline = (raw) => {
    let s = escapeHtml(raw);
    s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    return s;
  };

  const closeList = () => {
    if (inList) {
      out.push("</ul>");
      inList = false;
    }
  };
  const closeTable = () => {
    if (inTable) {
      out.push("</tbody></table></div>");
      inTable = false;
      tableHeaderDone = false;
    }
  };

  lines.forEach((line) => {
    const t = line.trim();
    if (!t) {
      closeList();
      closeTable();
      return;
    }
    if (t === "---") {
      closeList();
      closeTable();
      out.push("<hr style='border:none;border-top:1px solid #e5e3dd;margin:16px 0;'/>");
      return;
    }
    if (t.startsWith("|") && t.endsWith("|")) {
      closeList();
      const cells = t.slice(1, -1).split("|").map((c) => c.trim());
      if (cells.every((c) => /^[-:]+$/.test(c))) {
        return;
      }
      if (!inTable) {
        inTable = true;
        tableHeaderDone = true;
        out.push(`<div class="table-wrap mb-12"><table><thead><tr>${cells.map((c) => `<th>${fmtInline(c)}</th>`).join("")}</tr></thead><tbody>`);
      } else {
        out.push(`<tr>${cells.map((c) => `<td>${fmtInline(c)}</td>`).join("")}</tr>`);
      }
      return;
    }
    closeTable();

    if (t.startsWith("### ")) {
      closeList();
      out.push(`<h3>${fmtInline(t.slice(4))}</h3>`);
    } else if (t.startsWith("## ")) {
      closeList();
      out.push(`<h2>${fmtInline(t.slice(3))}</h2>`);
    } else if (t.startsWith("# ")) {
      closeList();
      out.push(`<h1>${fmtInline(t.slice(2))}</h1>`);
    } else if (t.startsWith("> ")) {
      closeList();
      out.push(`<blockquote>${fmtInline(t.slice(2))}</blockquote>`);
    } else if (t.startsWith("- ") || /^\d+\.\s/.test(t)) {
      if (!inList) {
        out.push("<ul>");
        inList = true;
      }
      const content = t.startsWith("- ") ? t.slice(2) : t.replace(/^\d+\.\s+/, "");
      out.push(`<li>${fmtInline(content)}</li>`);
    } else {
      closeList();
      out.push(`<p style="margin:6px 0;">${fmtInline(t)}</p>`);
    }
  });
  closeList();
  closeTable();
  return out.join("");
}

async function loadSystemOverview() {
  if (typeof loadKnowledgeHubSummary === "function") {
    loadKnowledgeHubSummary(false);
  }
  try {
    const res = await fetch("/api/center/system/overview");
    if (!res.ok) return;
    const d = await res.json();
    centerState.systemData = d;

    // 1. APIs & Quotas
    const apis = d.apis || {};
    const nq = (apis.naver && apis.naver.quota) || {};
    const ytq = ((apis.youtube && apis.youtube.quota) || {}).buckets || {};
    const ytRem = ytq.daily_default ? `${Number(ytq.daily_default.remaining).toLocaleString()} / ${Number(ytq.daily_default.limit).toLocaleString()}` : "확인 중";
    const apiGrid = document.getElementById("systemApisGrid");
    if (apiGrid) {
      apiGrid.innerHTML = `
        <div class="card">
          <div class="card-title"><span>네이버 검색·광고 API</span><span class="badge ${apis.naver?.openApiConfigured ? "badge-GREEN" : "badge-WARN"}">${apis.naver?.openApiConfigured ? "연결됨" : "미설정"}</span></div>
          <div style="font-size:14px;">검색광고: <strong>${apis.naver?.searchAdConfigured ? "정상" : "미설정"}</strong></div>
          <div class="text-muted">오늘 사용: ${Number(nq.dayUsed || 0).toLocaleString()} / ${Number(nq.dayLimit || 25000).toLocaleString()}회</div>
        </div>
        <div class="card">
          <div class="card-title"><span>유튜브 API (태평양시간 기준)</span><span class="badge ${apis.youtube?.dataApiConfigured ? "badge-GREEN" : "badge-WARN"}">${apis.youtube?.dataApiConfigured ? "연결됨" : "미설정"}</span></div>
          <div style="font-size:14px;">OAuth 인증: <strong>${apis.youtube?.oauthTokenPresent ? "완료" : apis.youtube?.oauthClientPresent ? "키 파일 준비됨" : "미설정"}</strong></div>
          <div class="text-muted">일일 잔여 한도: ${escapeHtml(ytRem)}</div>
        </div>
        <div class="card">
          <div class="card-title"><span>메타 인스타그램 (${escapeHtml(apis.meta?.apiVersion || "v26.0")})</span><span class="badge ${apis.meta?.graphApiConfigured ? "badge-GREEN" : "badge-WARN"}">${apis.meta?.graphApiConfigured ? "연결됨" : "토큰 대기"}</span></div>
          <div style="font-size:14px;">비즈니스 ID: <strong>${apis.meta?.igBusinessIdConfigured ? "등록됨" : "미등록"}</strong></div>
          <div class="text-muted">미연결 시 Meta CSV 업로드 지원</div>
        </div>
        <div class="card">
          <div class="card-title"><span>제미나이 AI · 사내 MCP</span><span class="badge ${apis.gemini?.apiKeyConfigured ? "badge-GREEN" : "badge-WHITE"}">${apis.gemini?.apiKeyConfigured ? "하이브리드 활성" : "로컬 폴백"}</span></div>
          <div style="font-size:14px;">모델: <strong>${escapeHtml(apis.gemini?.model || "gemini-helium")}</strong> · MCP <strong>5도구</strong></div>
          <div class="text-muted">버튼 클릭 시에만 호출 · 키 미설정 시 로컬 자동 교정</div>
        </div>
      `;
    }

    // 2. Scheduler
    const sched = d.scheduler || {};
    const sb = document.getElementById("sysSchedulerBadge");
    if (sb) {
      sb.className = `badge ${sched.running ? "badge-GREEN" : "badge-WARN"}`;
      sb.textContent = sched.running ? "🟢 자동 실행 중" : "중지됨";
    }
    const sjTbody = document.getElementById("sysSchedulerJobsTbody");
    if (sjTbody) {
      const jobs = sched.jobs || [];
      if (!jobs.length) {
        setEmptyTableRow(sjTbody, 2, "등록된 예약 작업이 없습니다.");
      } else {
        const jobKr = {
          ig_story_6h_snapshot: "인스타 스토리 6시간 자동 저장",
          sns_weekly_channel_snapshot: "주간 유튜브·인스타 점수 자동 기록",
          sns_token_expiry_check: "SNS 토큰 만료 10일 전 알림 점검",
        };
        sjTbody.innerHTML = jobs
          .map(
            (j) => `
            <tr>
              <td><strong>${escapeHtml(jobKr[j.id] || j.name)}</strong></td>
              <td class="text-muted">${escapeHtml((j.nextRunTime || "-").replace("T", " ").slice(0, 19))}</td>
            </tr>
          `
          )
          .join("");
      }
    }

    // 3. Backups
    const bks = d.backups || {};
    const bb = document.getElementById("sysBackupCountBadge");
    if (bb) bb.textContent = `${Number(bks.count || 0)} / ${Number(bks.retentionLimit || 14)}개`;
    const bkTbody = document.getElementById("sysBackupsTbody");
    if (bkTbody) {
      const items = bks.items || [];
      if (!items.length) {
        setEmptyTableRow(bkTbody, 3, "아직 백업 파일이 없습니다. 상단 [지금 DB 무중단 백업]을 눌러 생성하세요.");
      } else {
        bkTbody.innerHTML = items
          .map((b) => {
            const fullTs = String(b.createdAt || "");
            const shortTs = fullTs.length >= 16 ? fullTs.slice(5, 16) : fullTs;
            return `
            <tr>
              <td><code style="font-size:11.5px;word-break:break-all;">${escapeHtml(b.filename)}</code></td>
              <td style="white-space:nowrap;">${Number(b.sizeKb || 0).toLocaleString()} KB</td>
              <td class="text-muted" title="${escapeHtml(fullTs)}" style="font-size:12px;">${escapeHtml(shortTs)}</td>
            </tr>
          `;
          })
          .join("");
      }
    }

    // 4. Built-in Staff Guide Viewer
    const gv = document.getElementById("staffGuideViewer");
    if (gv) {
      gv.innerHTML = d.staffGuideMarkdown
        ? renderSafeMarkdownGuide(d.staffGuideMarkdown)
        : "<p class='text-muted'>직원 실무 퀵 가이드 문서를 찾을 수 없습니다.</p>";
    }
  } catch (e) {
    console.error("System overview load error:", e);
  }
}

async function runSystemBackupNow() {
  const btn = document.getElementById("btnRunDbBackup");
  const banner = document.getElementById("systemActionBanner");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/system/backup", { method: "POST" });
    const d = await res.json();
    if (banner) {
      banner.style.display = "block";
      if (res.ok && d.ok) {
        setPlainAlert(
          banner,
          `🟢 데이터베이스 무중단 백업 완료: ${d.filename} (보관 중 ${Number(d.retainedCount || 0)}개)`,
          "alert alert-green"
        );
      } else {
        setPlainAlert(banner, `✖ 백업 실패: ${d.detail || "오류"}`, "alert alert-red");
      }
    }
    await loadSystemOverview();
  } finally {
    if (btn) btn.disabled = false;
  }
}

// ---------- GEMINI HYBRID AI ASSISTANT (v4.0 Stage 3) ----------
const aiHybridState = {
  lastBlogPolish: null,
  lastIgPolish: null,
  lastGeoMarkdown: "",
  lastHooksCopyText: "",
};

async function loadAiHybridStatusBadge() {
  const badge = document.getElementById("aiHybridModeBadge");
  if (!badge) return;
  try {
    const res = await fetch("/api/ai/status");
    if (!res.ok) return;
    const d = await res.json();
    if (d.hybridReady) {
      badge.className = "badge badge-GREEN";
      badge.textContent = `✨ Gemini 연결됨 (${d.model})`;
    } else {
      badge.className = "badge badge-WARN";
      badge.textContent = "로컬 1차 모드 (GEMINI_API_KEY 선택)";
    }
  } catch (_) {}
}

function populateAiRoiProjectSelect(rows) {
  const sel = document.getElementById("aiRoiProjectSelect");
  if (!sel) return;
  const prev = sel.value;
  const list = Array.isArray(rows) ? rows : [];
  sel.innerHTML =
    `<option value="">공식 홈페이지 시공 사례 선택 (${list.length}건)...</option>` +
    list
      .map((r) => {
        const ytTag = r.youtube && r.youtube.videoCount > 0 ? "유튜브O" : "쇼츠 미제작";
        const label = `${r.siteName} (${r.location || "-"} · ${r.area || "-"}) [${ytTag}]`;
        return `<option value="${escapeHtml(r.slug)}">${escapeHtml(label)}</option>`;
      })
      .join("");
  if (prev) sel.value = prev;
  else if (list.length) {
    const preferred = list.find((r) => r.blog && r.blog.gradeCode === "GREEN" && (!r.youtube || r.youtube.videoCount === 0));
    sel.value = (preferred || list[0]).slug;
  }
}

async function runBlogAiHybridPolish() {
  const f = typeof readDraftFields === "function" ? readDraftFields() : { title: "", body: "" };
  const box = document.getElementById("blogAiHybridBox");
  const btn = document.getElementById("btnBlogAiHybrid");
  if (!box) return;
  if (!(f.body || "").trim()) {
    box.style.display = "block";
    setPlainAlert(box, "먼저 왼쪽 입력란에 블로그 본문을 붙여넣어 주세요.", "alert alert-yellow");
    return;
  }
  box.style.display = "block";
  setPlainAlert(box, "1차 로컬 검사(7대 오타·유사도·말투) + Gemini 하이브리드 교정 제안을 생성 중입니다...", "alert");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/ai/polish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        channel: "blog",
        title: f.title || "",
        body: f.body || "",
        target_keyword: f.target_keyword || "",
        image_count: f.image_count || 28,
        editing_log_no: f.editing_log_no || "",
      }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      setPlainAlert(box, d.detail || "하이브리드 제안 생성에 실패했습니다.", "alert alert-red");
      return;
    }
    aiHybridState.lastBlogPolish = d.result;
    const r = d.result || {};
    const modeBadge = d.aiUsed
      ? `<span class="badge badge-GREEN">✨ Gemini (${escapeHtml(d.model)})</span>`
      : `<span class="badge badge-WARN">로컬 자동 보정</span>`;
    const changesHtml = (r.changeSummary || []).map((c) => `<li>${escapeHtml(c)}</li>`).join("");
    const tagsStr = (r.recommendedHashtags || []).map((t) => `#${t}`).join(" ");
    box.innerHTML = `
      <div class="card card-strong ai-hybrid-card">
        <div class="card-title">
          <span>✨ 블로그 스마트 다듬기 제안</span>
          <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
            ${modeBadge}
            <button type="button" class="btn btn-sm" onclick="copyAiBlogPolished()">교정본 복사</button>
            <button type="button" class="btn btn-primary btn-sm" onclick="applyAiBlogPolished()">에디터에 적용</button>
          </div>
        </div>
        <div class="alert ${d.aiUsed ? "alert-green" : "alert-yellow"}" style="margin-bottom:10px;">${escapeHtml(d.notice || "")}</div>
        <div class="text-muted mb-12"><strong>문체 유지 메모:</strong> ${escapeHtml(r.preservedToneNotes || "-")} · 잔여 7대 오타: <strong>${(d.remainingTypos || []).length}건</strong></div>
        <div style="font-weight:700; margin-bottom:4px;">교정 제목</div>
        <div class="code-block" style="padding:8px 10px; margin-bottom:8px; background:#f8f7f4; border:1px solid #e5e3dd;">${escapeHtml(r.polishedTitle || "")}</div>
        <div style="font-weight:700; margin-bottom:4px;">핵심 수정 내역</div>
        <ul class="help-step-list mb-12">${changesHtml}</ul>
        <div style="font-weight:700; margin-bottom:4px;">교정 본문 미리보기</div>
        <pre class="code-block" style="max-height:240px; overflow-y:auto;">${escapeHtml(r.polishedBody || "")}</pre>
        ${tagsStr ? `<div class="text-muted mt-12"><strong>추천 태그:</strong> ${escapeHtml(tagsStr)}</div>` : ""}
      </div>
    `;
  } catch (e) {
    setPlainAlert(box, `하이브리드 제안 오류: ${e.message}`, "alert alert-red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function applyAiBlogPolished() {
  const p = aiHybridState.lastBlogPolish;
  if (!p) return;
  if (p.polishedTitle) document.getElementById("draftTitle").value = p.polishedTitle;
  if (p.polishedBody) document.getElementById("draftBody").value = p.polishedBody;
  if (typeof onDraftInputChanged === "function") onDraftInputChanged();
  if (typeof runDraftAnalyze === "function") runDraftAnalyze();
  showGlobalBanner("✔ 하이브리드 교정안을 블로그 에디터에 적용하고 1초 재검사를 완료했습니다.", "green");
}

function copyAiBlogPolished() {
  const p = aiHybridState.lastBlogPolish;
  if (!p) return;
  const full = `${p.polishedTitle || ""}\n\n${p.polishedBody || ""}`.trim();
  copyTextSafe(full, "블로그 교정본(제목+본문)이 복사되었습니다.");
}

async function runIgAiHybridPolish() {
  const caption = (document.getElementById("igCaptionInput")?.value || "").trim();
  const box = document.getElementById("igAiHybridBox");
  const btn = document.getElementById("btnIgAiHybrid");
  if (!box) return;
  if (!caption) {
    box.style.display = "block";
    setPlainAlert(box, "먼저 왼쪽 입력란에 인스타그램 캡션을 입력해 주세요.", "alert alert-yellow");
    return;
  }
  box.style.display = "block";
  setPlainAlert(box, "1차 5태그·7대 오타 검사 + Gemini 하이브리드 인스타 다듬기를 실행 중입니다...", "alert");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/ai/polish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel: "instagram", title: "", body: caption }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      setPlainAlert(box, d.detail || "인스타 하이브리드 제안 생성에 실패했습니다.", "alert alert-red");
      return;
    }
    aiHybridState.lastIgPolish = d.result;
    const r = d.result || {};
    const tags = (r.recommendedHashtags || []).slice(0, 5).map((t) => `#${t}`).join(" ");
    const modeBadge = d.aiUsed
      ? `<span class="badge badge-GREEN">✨ Gemini (${escapeHtml(d.model)})</span>`
      : `<span class="badge badge-WARN">로컬 자동 보정</span>`;
    box.innerHTML = `
      <div class="card ai-hybrid-card">
        <div class="card-title">
          <span>✨ 인스타 캡션 스마트 다듬기 (5태그 상한 준수)</span>
          <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
            ${modeBadge}
            <button type="button" class="btn btn-sm" onclick="copyAiIgPolished()">캡션 복사</button>
            <button type="button" class="btn btn-primary btn-sm" onclick="applyAiIgPolished()">캡션에 적용</button>
          </div>
        </div>
        <div class="alert ${d.aiUsed ? "alert-green" : "alert-yellow"}" style="margin-bottom:8px;">${escapeHtml(d.notice || "")}</div>
        <ul class="help-step-list mb-12">${(r.changeSummary || []).map((c) => `<li>${escapeHtml(c)}</li>`).join("")}</ul>
        <pre class="code-block" style="max-height:200px; overflow-y:auto;">${escapeHtml(r.polishedBody || "")}</pre>
        <div class="text-muted mt-12"><strong>추천 5태그:</strong> ${escapeHtml(tags || "-")}</div>
      </div>
    `;
  } catch (e) {
    setPlainAlert(box, `인스타 하이브리드 오류: ${e.message}`, "alert alert-red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function applyAiIgPolished() {
  const p = aiHybridState.lastIgPolish;
  if (!p) return;
  const ta = document.getElementById("igCaptionInput");
  if (ta) {
    const tags = (p.recommendedHashtags || []).slice(0, 5).map((t) => `#${t}`).join(" ");
    const body = (p.polishedBody || "").trim();
    ta.value = body.includes("#") || !tags ? body : `${body}\n\n${tags}`;
  }
  if (typeof runIgCaptionCheck === "function") runIgCaptionCheck();
  showGlobalBanner("✔ 하이브리드 교정안을 인스타 캡션에 적용하고 즉시 재검사했습니다.", "green");
}

function copyAiIgPolished() {
  const p = aiHybridState.lastIgPolish;
  if (!p) return;
  copyTextSafe(p.polishedBody || "", "인스타 교정 캡션이 복사되었습니다.");
}

function quickRunRoiHybridForSlug(slug) {
  const sel = document.getElementById("aiRoiProjectSelect");
  if (sel) sel.value = slug;
  const card = document.getElementById("roiAiHybridCard");
  if (card) card.scrollIntoView({ behavior: "smooth", block: "start" });
  runRoiAiHooks();
}

async function runRoiAiHooks() {
  const slug = (document.getElementById("aiRoiProjectSelect")?.value || "").trim();
  const box = document.getElementById("roiAiHybridResultBox");
  const btn = document.getElementById("btnRoiAiHooks");
  if (!box) return;
  if (!slug) {
    box.style.display = "block";
    setPlainAlert(box, "먼저 공식 홈페이지 시공 사례를 1곳 선택해 주세요.", "alert alert-yellow");
    return;
  }
  box.style.display = "block";
  setPlainAlert(box, "선택한 실제 시공 사례 데이터를 바탕으로 부산·경남 실수요자 타깃 쇼츠/릴스 3안을 생성 중입니다...", "alert");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/ai/hooks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_slug: slug, platform: "both" }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      setPlainAlert(box, d.detail || "쇼츠/릴스 3안 생성 실패", "alert alert-red");
      return;
    }
    const r = d.result || {};
    const opts = r.options || [];
    const copyLines = [
      `[${r.siteSummary || slug}]`,
      ...opts.map(
        (o, idx) =>
          `\n=== ${idx + 1}안 (${o.angle}) ===\n제목: ${o.title}\n초반 3초: ${o.hook_3sec}\n전개: ${(o.body_outline || []).join(" / ")}\nCTA: ${o.cta}`
      ),
      `\n[공식 설명란 전환 블록]\n${r.conversionFooter || ""}`,
      `\n해시태그: ${(r.hashtags || []).map((t) => "#" + t).join(" ")}`,
    ];
    aiHybridState.lastHooksCopyText = copyLines.join("\n");

    const modeBadge = d.aiUsed
      ? `<span class="badge badge-GREEN">✨ Gemini (${escapeHtml(d.model)})</span>`
      : `<span class="badge badge-WARN">로컬 현장 템플릿</span>`;
    box.innerHTML = `
      <div class="alert ${d.aiUsed ? "alert-green" : "alert-yellow"}" style="margin-bottom:10px;">
        <div class="flex-between">
          <span>${escapeHtml(d.notice || "")}</span>
          <div style="display:flex; gap:6px; align-items:center;">
            ${modeBadge}
            <button type="button" class="btn btn-sm" onclick="copyTextSafe(aiHybridState.lastHooksCopyText, '쇼츠·릴스 3안과 공식 전환 블록이 복사되었습니다.')">전체 3안 복사</button>
          </div>
        </div>
      </div>
      <div class="text-muted mb-12"><strong>선택 현장:</strong> ${escapeHtml(r.siteSummary || "")}</div>
      <div class="grid grid-3 mb-12">
        ${opts
          .map(
            (o, i) => `
          <div class="card">
            <div class="flex-between mb-12">
              <span class="badge badge-LOCK">${i + 1}안 · ${escapeHtml(o.angle)}</span>
              <span class="text-muted">${(o.title || "").length}자</span>
            </div>
            <div style="font-weight:700; font-size:15px; margin-bottom:8px;">${escapeHtml(o.title)}</div>
            <div style="background:#f8f7f4; border:1px solid #e5e3dd; padding:8px 10px; font-size:13.5px; margin-bottom:8px;">
              <strong>초반 3초 훅:</strong> ${escapeHtml(o.hook_3sec)}
            </div>
            <ul class="help-step-list" style="margin-bottom:8px;">
              ${(o.body_outline || []).map((b) => `<li>${escapeHtml(b)}</li>`).join("")}
            </ul>
            <div class="text-muted"><strong>전환 CTA:</strong> ${escapeHtml(o.cta)}</div>
          </div>
        `
          )
          .join("")}
      </div>
      <div class="card-title">설명란 고정 전환 블록 &amp; 추천 5태그</div>
      <pre class="code-block">${escapeHtml((r.conversionFooter || "") + "\n\n" + (r.hashtags || []).map((t) => "#" + t).join(" "))}</pre>
    `;
  } catch (e) {
    setPlainAlert(box, `쇼츠/릴스 생성 오류: ${e.message}`, "alert alert-red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function runRoiAiGeoBrief() {
  const slug = (document.getElementById("aiRoiProjectSelect")?.value || "").trim();
  const box = document.getElementById("roiAiHybridResultBox");
  const btn = document.getElementById("btnRoiAiGeo");
  if (!box) return;
  if (!slug) {
    box.style.display = "block";
    setPlainAlert(box, "먼저 AI 검색 팩트 블록을 생성할 시공 사례를 선택해 주세요.", "alert alert-yellow");
    return;
  }
  box.style.display = "block";
  setPlainAlert(box, "AI 검색(퍼플렉시티·ChatGPT·제미나이·클로드·네이버 AI) 인용용 3줄 요약 및 FAQ를 생성 중입니다...", "alert");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/ai/geo-brief", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_slug: slug }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      setPlainAlert(box, d.detail || "GEO 팩트 블록 생성 실패", "alert alert-red");
      return;
    }
    const r = d.result || {};
    aiHybridState.lastGeoMarkdown = r.citationMarkdown || "";
    const modeBadge = d.aiUsed
      ? `<span class="badge badge-GREEN">✨ Gemini (${escapeHtml(d.model)})</span>`
      : `<span class="badge badge-WARN">로컬 NAP 팩트 생성</span>`;
    box.innerHTML = `
      <div class="alert ${d.aiUsed ? "alert-green" : "alert-yellow"}" style="margin-bottom:10px;">
        <div class="flex-between">
          <span>${escapeHtml(d.notice || "")}</span>
          <div style="display:flex; gap:6px; align-items:center;">
            ${modeBadge}
            <button type="button" class="btn btn-sm" onclick="copyTextSafe(aiHybridState.lastGeoMarkdown, 'AI 검색 인용용 마크다운 팩트 블록이 복사되었습니다.')">마크다운 복사</button>
          </div>
        </div>
      </div>
      <div class="grid grid-2">
        <div class="card">
          <div class="card-title">Answer-First 3줄 핵심 요약</div>
          <ul class="help-step-list">${(r.answerFirstSummary || []).map((ln) => `<li>${escapeHtml(ln)}</li>`).join("")}</ul>
          <div class="card-title mt-12">검증 팩트</div>
          <ul class="help-step-list">${(r.factBullets || []).map((fb) => `<li>${escapeHtml(fb)}</li>`).join("")}</ul>
        </div>
        <div class="card">
          <div class="card-title">AI 인용 최적화 FAQ (${(r.faqs || []).length}건)</div>
          ${(r.faqs || [])
            .map(
              (f) => `
            <div style="border-bottom:1px solid #e5e3dd; padding:8px 0;">
              <div style="font-weight:700; margin-bottom:4px;">Q. ${escapeHtml(f.question)}</div>
              <div style="font-size:13.5px; color:#3d3c38;">A. ${escapeHtml(f.answer)}</div>
            </div>
          `
            )
            .join("")}
        </div>
      </div>
      <div class="card-title mt-12">바로 붙여넣기용 마크다운</div>
      <pre class="code-block" style="max-height:220px; overflow-y:auto;">${escapeHtml(r.citationMarkdown || "")}</pre>
    `;
  } catch (e) {
    setPlainAlert(box, `GEO 팩트 블록 생성 오류: ${e.message}`, "alert alert-red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

// ---------- BOOT CONTROL CENTER ----------
switchMenu("menu-home");
loadPortalHub(false);
loadAiHybridStatusBadge();


// ============================================================================
// REAL-TIME PLATFORM UPLOAD LIMITS & COOLDOWN STRIP (60s auto-refresh)
// ============================================================================
async function loadUploadLimits() {
  const grid = document.getElementById("homeUploadLimitsGrid");
  const tsEl = document.getElementById("uploadLimitsUpdatedAt");
  if (!grid) return;
  try {
    const res = await fetch("/api/sns/upload-limits");
    const data = await res.json();
    if (!data || !data.ok) return;
    if (tsEl) {
      tsEl.textContent = `${data.nowKst || ""} · 야간차단 ${data.quietHoursWindow || "01:00~05:00 KST"}`;
    }
    const list = data.platforms || [];
    grid.innerHTML = list
      .map((p) => {
        const badge = p.canUploadNow
          ? '<span class="badge" style="background:#dcfce7;color:#166534;">지금 가능</span>'
          : '<span class="badge" style="background:#fef3c7;color:#92400e;">대기 중</span>';
        const label = escapeHtml(p.label || p.platform);
        const rem = Number(p.remaining || 0);
        const lim = Number(p.dailyLimit || 0);
        const used = Number(p.todayUsed || 0);
        const nextTxt = escapeHtml(p.nextAllowedAt || "-");
        const statusTxt = escapeHtml(p.statusText || "");
        const note = escapeHtml(p.note || "");
        return `<div class="card">
          <div class="card-title" style="font-size:13px;">
            <span>${label}</span>
            ${badge}
          </div>
          <div class="kpi-num" style="font-size:22px;">남음 ${rem} / ${lim}회</div>
          <div class="kpi-meta" style="margin-top:4px;">오늘 ${used}회 사용 · 다음 가능: <strong>${nextTxt}</strong></div>
          <div class="text-muted" style="font-size:11px; margin-top:4px;">${statusTxt}</div>
          <div class="text-muted" style="font-size:11px; margin-top:2px;">${note}</div>
        </div>`;
      })
      .join("");
  } catch (err) {
    grid.innerHTML = `<div class="card"><div class="text-muted">제한시간 조회 실패: ${escapeHtml(err.message || err)}</div></div>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadUploadLimits();
  setInterval(loadUploadLimits, 60000);
});


async function runSystemSelfCheck() {
  switchMenu("menu-home");
  const panel = document.getElementById("selfCheckPanel");
  if (panel) {
    panel.style.display = "block";
    panel.innerHTML = '<div class="text-muted">🩺 전체 시스템 8대 항목 자가진단 실행 중 (DB · 백업 · 홈페이지 · 포털 · 4채널 API · AI 엔진 · 숏츠 v6 · 지식 허브)...</div>';
  }
  showGlobalBanner("전체 시스템 8대 항목 자가진단을 실행하고 있습니다...", "yellow");
  try {
    const res = await fetch("/api/center/self-check");
    const data = await res.json();
    const rows = (data.checks || [])
      .map((c) => {
        const icon = c.level === "GREEN" ? "🟢" : c.level === "YELLOW" ? "🟡" : "🔴";
        return `<div style="display:flex; justify-content:space-between; gap:10px; padding:6px 0; border-bottom:1px solid #f4f4f5; font-size:13px;">
          <strong>${icon} ${escapeHtml(c.name || "")}</strong>
          <span class="text-muted">${escapeHtml(c.detail || "")}</span>
        </div>`;
      })
      .join("");
    if (panel) {
      panel.innerHTML = `<div class="card-title">
        <span>🩺 시스템 자가진단 결과 (${Number(data.passed || 0)}/${Number(data.total || 0)} 정상 · v${escapeHtml(data.version || "6.0.0")})</span>
        <span class="text-muted">${escapeHtml(data.checkedAt || "")}</span>
      </div>${rows}`;
    }
    showGlobalBanner(
      `✔ 자가진단 완료 — ${Number(data.passed || 0)}/${Number(data.total || 0)} 항목 정상 (${data.checkedAt || ""})`,
      data.allGreen ? "green" : "yellow"
    );
  } catch (err) {
    showGlobalBanner(`✖ 자가진단 오류: ${err.message || err}`, "red");
  }
}

async function loadKnowledgeHubSummary(force = false) {
  const badge = document.getElementById("khSummaryBadge");
  const geoBox = document.getElementById("khGeoRulesGrid");
  try {
    const res = await fetch(`/api/center/knowledge/summary?force=${force ? "true" : "false"}`);
    if (!res.ok) return;
    const d = await res.json();
    if (badge) {
      badge.textContent = `전체 ${Number(d.totalDocs || 0)}편 (핵심 ${Number(d.coreKnowledgeDocs || 0)} + 시공사례 ${Number(d.projectCaseDocs || 0)} · ${d.totalSizeKb || 0}KB)`;
    }
    if (geoBox && Array.isArray(d.geoBestPractices)) {
      geoBox.innerHTML = d.geoBestPractices
        .map(
          (g) => `
          <div class="card card-surface" style="padding:10px; font-size:12px;">
            <div style="font-weight:700; margin-bottom:4px;">🌐 ${escapeHtml(g.title || "")}</div>
            <div class="text-muted" style="line-height:1.45;">${escapeHtml(g.rule || "")}</div>
          </div>
        `
        )
        .join("");
    }
    await searchKnowledgeHubUi();
  } catch (e) {
    console.error("Knowledge hub load error:", e);
  }
}

async function searchKnowledgeHubUi() {
  const listEl = document.getElementById("khDocsList");
  if (!listEl) return;
  const q = (document.getElementById("khSearchInput")?.value || "").trim();
  const cat = document.getElementById("khCategoryFilter")?.value || "all";
  try {
    const params = new URLSearchParams({ q, category: cat, limit: "24" });
    const res = await fetch("/api/center/knowledge/search?" + params.toString());
    if (!res.ok) return;
    const d = await res.json();
    const items = d.items || [];
    if (!items.length) {
      listEl.innerHTML = `<div class="text-muted" style="padding:10px;">검색 조건에 맞는 MD 지식 문서가 없습니다.</div>`;
      return;
    }
    listEl.innerHTML = items
      .map(
        (it) => `
        <div class="card" onclick="openKnowledgeDocViewer('${escapeHtml(it.relPath)}')" style="padding:10px; cursor:pointer; border:1px solid #e5e3dd; background:#fff;">
          <div style="display:flex; justify-content:space-between; gap:6px; margin-bottom:4px;">
            <span class="badge">${escapeHtml(it.category || "")}</span>
            <span class="text-muted" style="font-size:11px;">${escapeHtml(it.sizeKb)}KB</span>
          </div>
          <div style="font-weight:700; font-size:12.5px; margin-bottom:4px; line-height:1.35;">${escapeHtml(it.title || it.fileName)}</div>
          <div class="text-muted" style="font-size:11px; line-height:1.4; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;">${escapeHtml(it.excerpt || it.relPath)}</div>
        </div>
      `
      )
      .join("");
  } catch (e) {
    listEl.innerHTML = `<div class="alert alert-red">검색 오류: ${escapeHtml(e.message || e)}</div>`;
  }
}

async function openKnowledgeDocViewer(relPath) {
  const box = document.getElementById("khDocPreviewBox");
  const titleEl = document.getElementById("khDocPreviewTitle");
  const pre = document.getElementById("khDocPreviewPre");
  if (!box || !pre) return;
  box.style.display = "block";
  if (titleEl) titleEl.textContent = `📄 ${relPath} 불러오는 중...`;
  pre.textContent = "문서 로딩 중...";
  try {
    const res = await fetch("/api/center/knowledge/doc?rel_path=" + encodeURIComponent(relPath));
    const d = await res.json();
    if (!res.ok || !d.ok) {
      pre.textContent = d.detail || "문서를 불러올 수 없습니다.";
      return;
    }
    if (titleEl) titleEl.textContent = `📄 ${d.relPath} (${d.sizeKb}KB${d.truncated ? " · 일부 표시" : ""})`;
    pre.textContent = d.content || "";
    box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (e) {
    pre.textContent = "문서 열람 오류: " + (e.message || e);
  }
}

async function loadSelfEvolutionStatus() {
  const badge = document.getElementById("evoScoreBadge");
  const sumEl = document.getElementById("evoSummaryLine");
  const grid = document.getElementById("evoDetailsGrid");
  if (!badge && !sumEl) return;
  try {
    const res = await fetch("/api/center/evolution/status?limit=5");
    if (!res.ok) return;
    const d = await res.json();
    _renderSelfEvolutionUi(d);
  } catch (e) {
    console.error("Evolution status load error:", e);
  }
}

function _renderSelfEvolutionUi(d) {
  const badge = document.getElementById("evoScoreBadge");
  const sumEl = document.getElementById("evoSummaryLine");
  const grid = document.getElementById("evoDetailsGrid");
  const score = Number(d.evolutionScore || 0);
  const cyc = Number(d.cycleNo || 0);
  if (badge) {
    badge.className = `badge ${score >= 85 ? "badge-GREEN" : score >= 60 ? "badge-WARN" : "badge"}`;
    badge.textContent = cyc > 0 ? `진화 #${cyc} · ${score}점/100` : "첫 사이클 대기";
  }
  if (sumEl) {
    sumEl.textContent = d.summary || "자가개발 대기 중";
  }
  if (!grid) return;
  const healed = d.healedActions || [];
  const actions = d.evolutionActions || [];
  if (!healed.length && !actions.length) {
    grid.style.display = "none";
    return;
  }
  grid.style.display = "grid";
  const healedHtml = healed.length
    ? healed.map((h) => `<div style="font-size:12px; margin-bottom:4px;">✅ ${escapeHtml(h)}</div>`).join("")
    : `<div class="text-muted" style="font-size:12px;">자동 복구 이력 없음</div>`;
  const actHtml = actions
    .map((a) => {
      const bCls = a.priority === "HIGH" ? "badge-RED" : a.priority === "MEDIUM" ? "badge-WARN" : "badge-GREEN";
      const navJs = a.targetMenu
        ? `onclick="switchMenu('${escapeHtml(a.targetMenu)}'${a.targetTab ? `, '${escapeHtml(a.targetTab)}'` : ""})"`
        : "";
      return `
        <div ${navJs} style="cursor:pointer; padding:6px 8px; margin-bottom:6px; border:1px solid #e2e8f0; border-radius:6px; background:#fff;">
          <div style="display:flex; gap:6px; align-items:center; margin-bottom:2px;">
            <span class="badge ${bCls}" style="font-size:10px;">${escapeHtml(a.priority || "INFO")}</span>
            <strong style="font-size:12px;">${escapeHtml(a.title || "")}</strong>
          </div>
          <div class="text-muted" style="font-size:11.5px;">${escapeHtml(a.detail || "")}</div>
        </div>
      `;
    })
    .join("");
  grid.innerHTML = `
    <div style="background:#ffffff; border:1px solid #e5e3dd; border-radius:8px; padding:10px;">
      <div style="font-weight:700; font-size:12.5px; margin-bottom:6px;">🛠️ 최근 자동 복구 · 최적화 완료 (${healed.length}건)</div>
      ${healedHtml}
    </div>
    <div style="background:#ffffff; border:1px solid #e5e3dd; border-radius:8px; padding:10px;">
      <div style="font-weight:700; font-size:12.5px; margin-bottom:6px;">🚀 자가진화 추천 과제 (클릭 시 바로 이동)</div>
      ${actHtml}
    </div>
  `;
}

async function runSelfEvolutionNow() {
  switchMenu("menu-home");
  const b1 = document.getElementById("btnRunSelfEvolutionTop");
  const b2 = document.getElementById("btnRunSelfEvolutionCard");
  if (b1) b1.disabled = true;
  if (b2) {
    b2.disabled = true;
    b2.textContent = "🧬 자가진단 · 자가복구 · 자가학습 실행 중...";
  }
  showGlobalBanner("🧬 4단계 자율 자가개발 사이클(진단 → 자가복구 → 크로스채널 학습 → 진화과제 도출)을 실행 중입니다...", "yellow");
  try {
    const res = await fetch("/api/center/evolution/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ probe_ai: true, trigger: "manual_ui" }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      throw new Error(d.detail || "자가개발 실행 실패");
    }
    _renderSelfEvolutionUi(d);
    showGlobalBanner(`✅ ${d.summary}`, "green");
  } catch (err) {
    showGlobalBanner(`✖ 자가개발 실행 오류: ${err.message || err}`, "red");
  } finally {
    if (b1) b1.disabled = false;
    if (b2) {
      b2.disabled = false;
      b2.textContent = "🚀 지금 자가개발 1사이클 실행";
    }
  }
}
