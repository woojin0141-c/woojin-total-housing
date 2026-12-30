// ============================================================================
// 우진토탈하우징 통합관리센터 v5.0 — 비개발자 3탭 초간단 모드 + Zero-Token PWA
// - 2-Tier Progressive Disclosure: [✨ 초간단 3탭 모드] ↔ [⚙️ 관리자 전체 화면]
// - Role Switch: [👷 직원 모드] ↔ [👑 대표 모드]
// - Strict XSS safety: all user/DB text escaped; every href wrapped in safeUrl()
// ============================================================================
(function () {
  "use strict";

  const MODE_KEY = "woojin_v5_ui_mode";
  const ROLE_KEY = "woojin_v5_role_mode";

  const v5State = {
    uiMode: "simple",
    roleMode: "owner",
    activeTab: "v5-today",
    todayData: null,
    projects: [],
    selectedPreset: "all_remodeling",
    lastDupCheck: null,
    lastDrafts: null,
    lastSoomgoCheck: null,
  };

  const PRESETS = [
    {
      id: "all_remodeling",
      label: "🏢 아파트 올수리",
      desc: "무몰딩·9mm 문선·포세린 타일·1등급 창호 기준",
      defaultChannels: ["blog", "instagram", "facebook"],
    },
    {
      id: "bathroom_partial",
      label: "🛁 욕실·부분 시공",
      desc: "덧방/현대리바트 바스/600각 포세린·힘펠 휴젠뜨",
      defaultChannels: ["blog", "instagram", "facebook"],
    },
    {
      id: "new_movein",
      label: "🔑 신축 입주 패키지",
      desc: "엄궁 더샵 리오몬트·입주 조명/필름/줄눈/탄성",
      defaultChannels: ["blog", "instagram", "facebook"],
    },
    {
      id: "material_cutting",
      label: "🪵 1층 건자재·보닥필름 컷팅",
      desc: "폭 1,220mm 1m 단위 재단·준불연 성적서·당일 픽업",
      defaultChannels: ["instagram", "facebook", "blog"],
    },
  ];

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    const raw = String(url || "").trim();
    if (!raw) return "#";
    if (raw.startsWith("https://") || raw.startsWith("http://") || raw.startsWith("/")) {
      return esc(raw);
    }
    return "#";
  }

  function authHeaders() {
    const h = { "Content-Type": "application/json" };
    try {
      const tok =
        (typeof window.STUDIO_ACCESS_TOKEN === "string" && window.STUDIO_ACCESS_TOKEN) ||
        localStorage.getItem("woojin_studio_token") ||
        "";
      if (tok) h["X-Studio-Token"] = tok;
    } catch (_) {}
    return h;
  }

  async function apiJson(path, opts) {
    const res = await fetch(path, opts || {});
    const data = await res.json().catch(() => ({ ok: false, detail: `HTTP ${res.status}` }));
    return { ok: res.ok, status: res.status, data };
  }

  function registerPwaSw() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/static/sw.js").catch(() => {});
    }
  }

  // ---------- MODE & ROLE TOGGLES ----------
  function v5SetUiMode(mode) {
    v5State.uiMode = mode === "admin" ? "admin" : "simple";
    try {
      localStorage.setItem(MODE_KEY, v5State.uiMode);
    } catch (_) {}

    const simpleShell = document.getElementById("v5SimpleShell");
    const adminShell = document.getElementById("workspaceShell");
    const btnSimple = document.getElementById("btnV5ModeSimple");
    const btnAdmin = document.getElementById("btnV5ModeAdmin");

    if (simpleShell) simpleShell.style.display = v5State.uiMode === "simple" ? "block" : "none";
    if (adminShell) adminShell.style.display = v5State.uiMode === "admin" ? "" : "none";
    if (btnSimple) btnSimple.classList.toggle("btn-primary", v5State.uiMode === "simple");
    if (btnAdmin) btnAdmin.classList.toggle("btn-primary", v5State.uiMode === "admin");

    if (v5State.uiMode === "simple") {
      v5SwitchTab(v5State.activeTab);
    }
  }

  function v5SetRoleMode(role) {
    v5State.roleMode = role === "staff" ? "staff" : "owner";
    try {
      localStorage.setItem(ROLE_KEY, v5State.roleMode);
    } catch (_) {}

    const btnStaff = document.getElementById("btnV5RoleStaff");
    const btnOwner = document.getElementById("btnV5RoleOwner");
    if (btnStaff) btnStaff.classList.toggle("btn-primary", v5State.roleMode === "staff");
    if (btnOwner) btnOwner.classList.toggle("btn-primary", v5State.roleMode === "owner");

    if (v5State.uiMode === "simple") {
      renderCurrentTab();
    }
  }

  function v5SwitchTab(tabId) {
    v5State.activeTab = tabId || "v5-today";
    document.querySelectorAll("[data-v5-tab]").forEach((b) => {
      b.classList.toggle("btn-primary", b.dataset.v5Tab === v5State.activeTab);
    });
    const map = {
      "v5-today": "v5TabToday",
      "v5-write": "v5TabWrite",
      "v5-inbox": "v5TabInbox",
    };
    Object.entries(map).forEach(([k, id]) => {
      const el = document.getElementById(id);
      if (el) el.style.display = k === v5State.activeTab ? "block" : "none";
    });
    renderCurrentTab();
  }

  function renderCurrentTab() {
    if (v5State.activeTab === "v5-today") loadTodayTab();
    else if (v5State.activeTab === "v5-write") renderWriteTab();
    else if (v5State.activeTab === "v5-inbox") loadInboxTab();
  }

  function updateBudgetBadge(budget) {
    const badge = document.getElementById("v5BudgetBadge");
    if (!badge || !budget) return;
    const spent = Math.round(budget.costKrw || 0).toLocaleString();
    const halt = Math.round(budget.hardCapKrw || 20000).toLocaleString();
    badge.textContent = `이번 달 AI 비용 ${spent}원 / ${halt}원`;
    if (budget.circuitState === "HARD_CAP_OPEN") badge.style.borderColor = "#B71C1C";
    else if (budget.circuitState === "WARN_DOWNGRADED") badge.style.borderColor = "#B26A00";
    else badge.style.borderColor = "#1E7E34";
  }

  // ---------- TAB 1: 📋 1. 오늘의 할 일 ----------
  async function loadTodayTab() {
    const box = document.getElementById("v5TabToday");
    if (!box) return;
    box.innerHTML = `<div class="card"><div class="text-muted">오늘의 할 일을 불러오는 중입니다...</div></div>`;

    const [todayRes, pwaRes] = await Promise.all([
      apiJson("/api/v5/today-inbox"),
      apiJson("/api/pwa/approvals"),
    ]);

    if (!todayRes.ok || !todayRes.data || !todayRes.data.ok) {
      box.innerHTML = `<div class="alert">오늘의 할 일을 불러오지 못했습니다. 새로고침을 눌러주세요.</div>`;
      return;
    }

    const d = todayRes.data;
    v5State.todayData = d;
    updateBudgetBadge(d.tokenBudget);

    const isOwner = v5State.roleMode === "owner";
    const approvals = (pwaRes.ok && pwaRes.data && pwaRes.data.items ? pwaRes.data.items : []).filter(
      (a) => a.status === "PENDING"
    );

    const cdRows = ["instagram", "facebook", "youtube"]
      .map((ch) => {
        const c = (d.channelCooldowns && d.channelCooldowns[ch]) || {};
        const label = ch === "instagram" ? "인스타그램" : ch === "facebook" ? "페이스북" : "유튜브";
        const ok = c.ok !== false && !c.blocked && c.allowed !== false;
        const isQuiet = String(c.reason || "") === "QUIET_HOURS_BLOCK";
        const statusLabel = ok
          ? "🟢 오늘 발행 가능"
          : isQuiet
            ? "🌙 새벽 차단 (07:10 이후 가능)"
            : "🟡 오늘 1편 완료 (내일 예약 전환)";
        return `<div class="card" style="padding:10px;">
          <div style="font-weight:700;">${esc(label)}</div>
          <div style="margin-top:4px; font-size:13px; color:${ok ? "#1E7E34" : "#B26A00"};">
            ${statusLabel}
          </div>
        </div>`;
      })
      .join("");

    const approvalHtml = isOwner
      ? approvals.length
        ? approvals
            .map(
              (a) => `<div style="border-bottom:1px solid #E5E3DD; padding:10px 0; display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;">
                <div>
                  <strong>${esc(a.action)}</strong>
                  <div class="text-muted" style="font-size:12px;">요청 시각: ${esc(a.created_at || "")} · 승인번호 ${esc(a.approval_id)}</div>
                </div>
                <div style="display:flex; gap:6px;">
                  <button class="btn btn-primary btn-sm" onclick="v5PwaApprove('${esc(a.approval_id)}')">✅ 1클릭 승인 (토큰 0원)</button>
                  <button class="btn btn-sm" onclick="v5PwaReject('${esc(a.approval_id)}')">거절</button>
                </div>
              </div>`
            )
            .join("")
        : `<div class="text-muted" style="padding:8px 0;">지금 승인 대기 중인 작업이 없습니다.</div>`
      : `<div class="text-muted" style="padding:8px 0;">승인 실행은 우측 상단 <strong>[👑 대표 모드]</strong>에서 진행할 수 있습니다.</div>`;

    const inboxPreview = (d.openInboxItems || []).length
      ? d.openInboxItems
          .slice(0, 5)
          .map(
            (it) => `<div style="border-bottom:1px solid #E5E3DD; padding:8px 0; display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <div>
                <span class="badge">${esc(it.platform)}</span>
                <strong>${esc(it.title)}</strong>
                <span class="text-muted" style="font-size:12px;">(${esc(it.sender || "고객")})</span>
              </div>
              <button class="btn btn-sm" onclick="v5SwitchTab('v5-inbox')">답변하기</button>
            </div>`
          )
          .join("")
      : `<div class="text-muted" style="padding:8px 0;">미답변 고객 문의가 없습니다.</div>`;

    box.innerHTML = `
      <div class="grid grid-4 mb-12">
        <div class="card card-surface">
          <div class="text-muted" style="font-size:12px;">대표님 승인 대기</div>
          <div style="font-size:26px; font-weight:800; margin-top:4px;">${approvals.length}건</div>
        </div>
        <div class="card card-surface">
          <div class="text-muted" style="font-size:12px;">미답변 고객 문의</div>
          <div style="font-size:26px; font-weight:800; margin-top:4px;">${Number(d.openInboxCount || 0)}건</div>
        </div>
        <div class="card card-surface">
          <div class="text-muted" style="font-size:12px;">네이버 인기글 자동 보호</div>
          <div style="font-size:26px; font-weight:800; margin-top:4px;">${Number((d.protection && d.protection.lockedBlogPosts) || 49)}편 잠금</div>
        </div>
        <div class="card card-surface">
          <div class="text-muted" style="font-size:12px;">이번 달 AI 사용료</div>
          <div style="font-size:22px; font-weight:800; margin-top:6px;">${Math.round((d.tokenBudget && d.tokenBudget.costKrw) || 0).toLocaleString()}원</div>
        </div>
      </div>

      <div class="grid grid-2 mb-12">
        <div class="card">
          <div class="card-title">
            <span>👑 대표님 1클릭 승인함 (토큰 소모 0원)</span>
            <button class="btn btn-sm" onclick="v5SwitchTab('v5-today')">새로고침</button>
          </div>
          ${approvalHtml}
        </div>
        <div class="card">
          <div class="card-title">
            <span>💬 미답변 고객 문의 (당근·숨고·스마트스토어)</span>
            <button class="btn btn-sm" onclick="v5SwitchTab('v5-inbox')">전체 보기</button>
          </div>
          ${inboxPreview}
        </div>
      </div>

      <div class="card">
        <div class="card-title">
          <span>🚦 오늘 채널별 발행 가능 여부 (1일 1편 안전 제한)</span>
          <button class="btn btn-primary btn-sm" onclick="v5SwitchTab('v5-write')">✍️ 바로 글쓰기</button>
        </div>
        <div class="grid grid-3">${cdRows}</div>
      </div>
    `;
  }

  async function v5PwaApprove(approvalId) {
    const res = await apiJson(`/api/pwa/approvals/${encodeURIComponent(approvalId)}/approve`, {
      method: "POST",
      headers: authHeaders(),
    });
    if (res.ok && res.data && res.data.ok) {
      alert("승인 및 실행이 완료되었습니다.");
      loadTodayTab();
    } else {
      alert(`승인 실패: ${(res.data && res.data.detail) || "오류"}`);
    }
  }

  async function v5PwaReject(approvalId) {
    const res = await apiJson(`/api/pwa/approvals/${encodeURIComponent(approvalId)}/reject`, {
      method: "POST",
      headers: authHeaders(),
    });
    if (res.ok) loadTodayTab();
  }

  // ---------- TAB 2: ✍️ 2. 3단계 글쓰기·발행 ----------
  async function ensureProjectsLoaded() {
    if (v5State.projects.length) return;
    const res = await apiJson("/api/sns/projects");
    if (res.ok && res.data && Array.isArray(res.data.projects)) {
      v5State.projects = res.data.projects;
    }
  }

  async function renderWriteTab() {
    const box = document.getElementById("v5TabWrite");
    if (!box) return;
    await ensureProjectsLoaded();

    const presetBtns = PRESETS.map(
      (p) => `<button class="btn ${v5State.selectedPreset === p.id ? "btn-primary" : ""}" onclick="v5SelectPreset('${esc(p.id)}')" style="text-align:left;">
        <div><strong>${esc(p.label)}</strong></div>
        <div style="font-size:11px; opacity:0.8;">${esc(p.desc)}</div>
      </button>`
    ).join("");

    const projectOpts = [`<option value="">-- 51개 실준공 현장 선택 (선택 시 사진·중복 자동 확인) --</option>`]
      .concat(
        v5State.projects.map(
          (p) => `<option value="${esc(p.slug)}">${esc(p.title || p.slug)} (${esc(p.area || "")})</option>`
        )
      )
      .join("");

    box.innerHTML = `
      <div class="card mb-12">
        <div class="card-title"><span>1단계 · 어떤 글인가요? (업무 유형 4종 선택)</span></div>
        <div class="grid grid-4 mb-12">${presetBtns}</div>
        <div class="grid grid-2" style="gap:10px;">
          <div>
            <label style="font-size:12px; font-weight:700; display:block; margin-bottom:4px;">실준공 현장 선택</label>
            <select id="v5ProjectSelect" class="status-select" style="width:100%;" onchange="v5OnProjectPicked()">${projectOpts}</select>
          </div>
          <div>
            <label style="font-size:12px; font-weight:700; display:block; margin-bottom:4px;">현장명 직접 입력 (어순 반전 중복 자동 검사)</label>
            <div style="display:flex; gap:6px;">
              <input id="v5TopicInput" type="text" placeholder="예: 주례럭키아파트 32평 올수리" style="flex:1;" />
              <button class="btn btn-sm" onclick="v5CheckDuplicate()">중복 확인</button>
            </div>
          </div>
        </div>
        <div id="v5DupBanner" style="margin-top:8px;"></div>
        <div style="margin-top:10px;">
          <label style="font-size:12px; font-weight:700; display:block; margin-bottom:4px;">핵심 시공 메모 (선택)</label>
          <textarea id="v5MemoInput" rows="2" style="width:100%;" placeholder="예: 600각 포세린 타일, 무몰딩 도배, 힘펠 휴젠뜨, 현대L&C 창호"></textarea>
        </div>
      </div>

      <div class="card mb-12">
        <div class="card-title"><span>2단계 · 올릴 곳을 고르고 1번만 누르세요</span></div>
        <div style="display:flex; gap:14px; flex-wrap:wrap; margin-bottom:10px;">
          <label><input id="v5ChkBlog" type="checkbox" checked /> 📝 네이버 블로그 (서식 복사)</label>
          <label><input id="v5ChkIg" type="checkbox" checked /> 📸 인스타그램 (자동 발행 가능)</label>
          <label><input id="v5ChkFb" type="checkbox" checked /> 📘 페이스북 (자동 발행 가능)</label>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button id="btnV5Generate" class="btn btn-primary" onclick="v5GenerateDrafts()">✨ 1클릭 원고 만들기</button>
          <button class="btn" onclick="v5PreviewOhouse()">🏠 오늘의집 등록용 필드 분할 보기</button>
          <button class="btn" onclick="v5BakeSampleTable()">🖼️ 블로그용 가격표 이미지(.webp) 만들기</button>
        </div>
      </div>

      <div id="v5WriteOutput"></div>
    `;
  }

  function v5SelectPreset(id) {
    v5State.selectedPreset = id;
    renderWriteTab();
  }

  async function v5OnProjectPicked() {
    const sel = document.getElementById("v5ProjectSelect");
    const topicEl = document.getElementById("v5TopicInput");
    if (!sel || !sel.value) return;
    const found = v5State.projects.find((p) => p.slug === sel.value);
    if (found && topicEl) {
      topicEl.value = found.title || found.slug;
    }
    await v5CheckDuplicate();
  }

  async function v5CheckDuplicate() {
    const sel = document.getElementById("v5ProjectSelect");
    const topicEl = document.getElementById("v5TopicInput");
    const banner = document.getElementById("v5DupBanner");
    const chkBlog = document.getElementById("v5ChkBlog");
    const slug = sel ? sel.value : "";
    const query = topicEl ? topicEl.value.trim() : "";
    if (!slug && !query) return;

    const res = await apiJson(
      `/api/v5/check-blog-duplicate?query=${encodeURIComponent(query)}&slug=${encodeURIComponent(slug)}`
    );
    if (!res.ok || !res.data) return;
    v5State.lastDupCheck = res.data;
    if (res.data.matched) {
      if (chkBlog) chkBlog.checked = false;
      if (banner) {
        banner.innerHTML = `<div class="alert" style="border-color:#B26A00; background:#FFF8E1; color:#6D4C00;">
          ⚠️ <strong>이미 작성된 네이버 블로그 글이 감지되었습니다!</strong> (${esc(res.data.title || "")}${res.data.isLocked ? " · 🔒 인기글 보호 잠금" : ""})<br/>
          중복 발행을 막기 위해 <strong>네이버 블로그 체크를 자동으로 해제</strong>했습니다. 인스타·페이스북만 발행하세요.
        </div>`;
      }
    } else if (banner) {
      banner.innerHTML = `<div class="text-muted" style="font-size:12px;">🟢 네이버 블로그 중복 없음 — 새 글 작성이 가능합니다.</div>`;
    }
  }

  async function v5GenerateDrafts() {
    const out = document.getElementById("v5WriteOutput");
    const btn = document.getElementById("btnV5Generate");
    const slug = (document.getElementById("v5ProjectSelect") || {}).value || "";
    const topic = ((document.getElementById("v5TopicInput") || {}).value || "").trim();
    const memo = ((document.getElementById("v5MemoInput") || {}).value || "").trim();
    if (!slug && !topic) {
      alert("현장을 선택하거나 현장명을 입력해 주세요.");
      return;
    }
    if (btn) btn.disabled = true;
    if (out) out.innerHTML = `<div class="card">✨ 우진 1위 블로그 말투로 원고를 만들고 있습니다...</div>`;

    const res = await apiJson("/api/publish/batch-drafts", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({
        engine: "auto",
        project_slug: slug,
        topic: topic || slug,
        field_notes: memo,
        auto_publish: false,
      }),
    });
    if (btn) btn.disabled = false;

    if (!res.ok || !res.data || !res.data.ok) {
      if (out) out.innerHTML = `<div class="alert">원고 생성 실패: ${esc((res.data && res.data.detail) || "오류")}</div>`;
      return;
    }
    v5State.lastDrafts = res.data;
    const chMap = res.data.channels || {};
    const wantBlog = (document.getElementById("v5ChkBlog") || {}).checked;
    const wantIg = (document.getElementById("v5ChkIg") || {}).checked;
    const wantFb = (document.getElementById("v5ChkFb") || {}).checked;

    const picked = [
      wantBlog ? ["blog", "📝 네이버 블로그"] : null,
      wantIg ? ["instagram", "📸 인스타그램"] : null,
      wantFb ? ["facebook", "📘 페이스북"] : null,
    ].filter(Boolean);

    const cards = picked
      .map(([key, label]) => {
        const item = chMap[key] || {};
        const body = item.body || item.content || "";
        const title = item.title || topic || slug;
        return `<div class="card">
          <div class="card-title">
            <span>${esc(label)}</span>
            <button class="btn btn-sm" onclick="v5CopyTextById('v5Draft_${esc(key)}')">📋 글 복사</button>
          </div>
          <div style="font-weight:700; margin-bottom:6px;">${esc(title)}</div>
          <textarea id="v5Draft_${esc(key)}" rows="8" style="width:100%; white-space:pre-wrap; font-size:12px;">${esc(body)}</textarea>
        </div>`;
      })
      .join("");

    if (out) {
      out.innerHTML = `<div class="card-title"><span>3단계 · 확인 후 복사하거나 바로 올리세요</span></div><div class="grid grid-3">${cards}</div>`;
    }
  }

  async function v5PreviewOhouse() {
    const out = document.getElementById("v5WriteOutput");
    const slug = (document.getElementById("v5ProjectSelect") || {}).value || "";
    if (!slug) {
      alert("오늘의집 분할을 위해 51개 실준공 현장에서 하나를 선택해 주세요.");
      return;
    }
    const res = await apiJson(`/api/v5/ohouse/project/${encodeURIComponent(slug)}`);
    if (!res.ok || !res.data || !res.data.ok) {
      alert(`조회 실패: ${(res.data && res.data.detail) || "오류"}`);
      return;
    }
    const f = res.data.ohouseFields || {};
    const secs = (f.spaceSections || [])
      .map(
        (s, idx) => `<div style="border-top:1px solid #E5E3DD; padding-top:8px; margin-top:8px;">
          <strong>${idx + 1}. ${esc(s.spaceName)}</strong>
          <div style="white-space:pre-wrap; font-size:12px; margin-top:4px;">${esc(s.caption)}</div>
        </div>`
      )
      .join("");
    if (out) {
      out.innerHTML = `<div class="card">
        <div class="card-title">
          <span>🏠 오늘의집 파트너하우스 입력용 분할 결과</span>
          <a class="btn btn-sm" href="${safeUrl("https://partners.ohou.se/")}" target="_blank" rel="noopener">사장님센터 열기</a>
        </div>
        <div><strong>제목:</strong> ${esc(f.title)}</div>
        <div class="text-muted" style="font-size:12px; margin:4px 0;">지역: ${esc(f.region)} · 평형: ${esc(f.pyeong)} · 사진 ${Number(f.photoCount || 0)}장 · 태그: ${esc((f.styleTags || []).join(", "))}</div>
        ${secs}
      </div>`;
    }
  }

  async function v5BakeSampleTable() {
    const out = document.getElementById("v5WriteOutput");
    const topic = ((document.getElementById("v5TopicInput") || {}).value || "시공·자재 요약 기준표").trim();
    const res = await apiJson("/api/v5/blog/table-webp", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({
        title: topic,
        headers: ["공정 항목", "적용 자재·규격", "시공 포인트"],
        rows: [
          ["벽체·도장", "무몰딩 도배 / 9mm 슬림 문선", "천장·벽 직선 마감으로 개방감 확보"],
          ["바닥·타일", "600각 포세린 타일 / LX 에디톤", "줄눈 컬러 일체화 및 수평 레벨링"],
          ["욕실·설비", "힘펠 휴젠뜨 / 현대리바트 바스", "환기·제습 및 방수 2차 점검 완료"],
        ],
      }),
    });
    if (!res.ok || !res.data || !res.data.ok) {
      alert("표 이미지 생성 실패");
      return;
    }
    const dlUrl = res.data.downloadUrl || "";
    if (out) {
      out.innerHTML = `<div class="card">
        <div class="card-title">
          <span>🖼️ 네이버 스마트에디터 ONE 전용 표 이미지(.webp) 완성</span>
          <a class="btn btn-primary btn-sm" href="${safeUrl(dlUrl)}" download>📥 이미지 저장</a>
        </div>
        <div class="text-muted" style="font-size:12px; margin-bottom:8px;">스마트에디터는 HTML 표 붙여넣기가 깨지므로 이 이미지를 바로 드래그해 올리세요.</div>
        <img src="${safeUrl(dlUrl)}" alt="표 이미지" style="max-width:100%; border:1px solid #E5E3DD;" />
      </div>`;
    }
  }

  // ---------- TAB 3: 💬 3. 통합 고객 문의·견적 ----------
  async function loadInboxTab() {
    const box = document.getElementById("v5TabInbox");
    if (!box) return;
    const [inboxRes, ssRes, dgRes, netRes] = await Promise.all([
      apiJson("/api/inbox/items?status=OPEN&limit=30"),
      apiJson("/api/v5/smartstore/status"),
      apiJson("/api/v5/daangn/status"),
      apiJson("/api/v5/network-info"),
    ]);
    const items = (inboxRes.ok && inboxRes.data && inboxRes.data.items) || [];
    const ssData = (ssRes.ok && ssRes.data) || {};
    const dgData = (dgRes.ok && dgRes.data) || {};
    const net = (netRes.ok && netRes.data) || {};
    const ssOk = !!ssData.configured;
    const ssBcrypt = !!ssData.bcryptReady;
    const dgOk = !!dgData.configured;
    const pubIp = net.publicIpv4 || "확인 중";
    const webhookUrl = net.mobileWebhookUrl || "http://127.0.0.1:8766/api/inbox/mobile-alert";
    const macroJson = net.macrodroidJsonPayload || "";

    const listHtml = items.length
      ? items
          .map(
            (it) => `<div class="card" style="margin-bottom:8px;">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                <div>
                  <span class="badge">${esc(it.platform)}</span>
                  <span class="badge">${esc(it.urgency)}</span>
                  <strong>${esc(it.title)}</strong>
                  <span class="text-muted" style="font-size:12px;">(${esc(it.sender || "고객")})</span>
                </div>
                <div style="display:flex; gap:6px;">
                  <button class="btn btn-sm" onclick="v5CopyTextById('v5Reply_${Number(it.id)}')">📋 추천 답변 복사</button>
                  <button class="btn btn-primary btn-sm" onclick="v5MarkInboxDone(${Number(it.id)})">✅ 답변 완료</button>
                </div>
              </div>
              <div style="font-size:13px; margin:6px 0;">${esc(it.body)}</div>
              <textarea id="v5Reply_${Number(it.id)}" rows="3" style="width:100%; font-size:12px; background:#F8F7F4;">${esc(it.reply_draft || "")}</textarea>
            </div>`
          )
          .join("")
      : `<div class="card"><div class="text-muted">미답변 고객 문의가 없습니다. 당근/숨고/스마트스토어 알림이 들어오면 여기에 모입니다.</div></div>`;

    box.innerHTML = `
      <div class="grid grid-2 mb-12">
        <div class="card card-white">
          <div class="card-title"><span>🛡️ 숨고 제12조 발송 전 안전 검수기 (계정 보호 필수)</span></div>
          <div class="text-muted" style="font-size:12px; margin-bottom:6px;">
            전화번호(051-311-0141)·홈페이지 주소·강변대로 570·카톡·인스타·검색 유도가 포함되면 자동으로 차단하고 안전한 문장으로 바꿔줍니다.
          </div>
          <textarea id="v5SoomgoText" rows="4" style="width:100%;" placeholder="숨고 견적서 또는 채팅 답변을 여기에 붙여넣으세요..."></textarea>
          <div style="display:flex; gap:8px; margin-top:8px;">
            <button class="btn btn-primary btn-sm" onclick="v5RunSoomgoPreflight()">🛡️ 제12조 안전 검사</button>
            <button id="btnV5CopySoomgo" class="btn btn-sm" style="display:none;" onclick="v5CopyTextById('v5SoomgoSafeOut')">📋 안전본 복사</button>
          </div>
          <div id="v5SoomgoResultBox" style="margin-top:8px;"></div>
        </div>

        <div class="card card-surface">
          <div class="card-title"><span>📲 네이버 · 당근 오늘 바로 개통하기 (1클릭 연결)</span></div>
          <div style="font-size:12px; line-height:1.7; margin-bottom:10px; background:#fff; border:1px solid #E5E3DD; padding:10px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
              <strong>🟢 네이버 스마트스토어 커머스 API: ${ssOk ? "연결됨" : "키 입력 대기"} (bcrypt: ${ssBcrypt ? "준비완료" : "미설치"})</strong>
              <div style="display:flex; gap:4px; flex-wrap:wrap;">
                <a class="btn btn-sm" href="${safeUrl(net.naverCommerceApiCenterUrl || "https://apicenter.commerce.naver.com/")}" target="_blank" rel="noopener">🔗 커머스 API 센터</a>
                <a class="btn btn-sm" href="${safeUrl("/api/wizard/export-smartstore-xlsx")}">📥 1층 자재 3종 엑셀</a>
              </div>
            </div>
            <div class="text-muted" style="font-size:11px; margin:4px 0;">
              허용 IPv4 등록값: <code id="v5PubIpText">${esc(pubIp)}</code>
              <button class="btn btn-sm" style="padding:2px 6px; font-size:11px;" onclick="v5CopyTextById('v5PubIpText')">📋 IP 복사</button>
            </div>
            <div style="display:grid; grid-template-columns:1fr 1fr auto; gap:4px; margin-top:6px;">
              <input id="v5SsClientId" type="text" placeholder="애플리케이션 ID (Client ID)" style="font-size:12px;" />
              <input id="v5SsClientSecret" type="password" placeholder="애플리케이션 시크릿 ($2a$04$...)" style="font-size:12px;" />
              <button class="btn btn-primary btn-sm" onclick="v5SaveSmartstoreKeys()">💾 저장·테스트</button>
            </div>
            <div id="v5SsConfigMsg" style="font-size:11px; margin-top:4px;"></div>
          </div>

          <div style="font-size:12px; line-height:1.7; margin-bottom:10px; background:#fff; border:1px solid #E5E3DD; padding:10px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
              <strong>🥕 당근 광고 OpenAPI: ${dgOk ? "연결됨" : "키 입력 대기"} · 채팅 웹훅 준비완료</strong>
              <a class="btn btn-sm" href="${safeUrl(net.daangnBusinessUrl || "https://business.daangn.com/")}" target="_blank" rel="noopener">🔗 당근 비즈니스</a>
            </div>
            <div style="display:grid; grid-template-columns:1fr 1fr auto; gap:4px; margin-top:6px;">
              <input id="v5DgApiKey" type="password" placeholder="당근 광고 API Key" style="font-size:12px;" />
              <input id="v5DgAcctId" type="text" placeholder="광고계정 ID (예: 44268)" style="font-size:12px;" />
              <button class="btn btn-primary btn-sm" onclick="v5SaveDaangnKeys()">💾 저장·테스트</button>
            </div>
            <div id="v5DgConfigMsg" style="font-size:11px; margin-top:4px;"></div>
            <div style="margin-top:8px; padding-top:8px; border-top:1px dashed #E5E3DD;">
              <div style="font-size:11px; color:#555; margin-bottom:4px;">
                <strong>당근 채팅 MacroDroid 웹훅 URL (PC웹채팅 종료 대응):</strong>
                <code id="v5WebhookUrlText">${esc(webhookUrl)}</code>
                <button class="btn btn-sm" style="padding:2px 6px; font-size:11px;" onclick="v5CopyTextById('v5WebhookUrlText')">📋 URL 복사</button>
                <button class="btn btn-sm" style="padding:2px 6px; font-size:11px;" onclick="v5CopyTextById('v5MacroPayloadText')">📋 JSON 복사</button>
                <button class="btn btn-sm" style="padding:2px 6px; font-size:11px;" onclick="v5TestDaangnWebhook()">🧪 수신 테스트</button>
              </div>
              <textarea id="v5MacroPayloadText" rows="2" readonly style="display:none;">${esc(macroJson)}</textarea>
            </div>
          </div>

          <div style="display:grid; grid-template-columns:120px 1fr; gap:6px; margin-bottom:6px;">
            <select id="v5NewInqPlat" class="status-select">
              <option value="daangn">당근</option>
              <option value="soomgo">숨고</option>
              <option value="smartstore">스마트스토어</option>
              <option value="ohouse">오늘의집</option>
            </select>
            <input id="v5NewInqTitle" type="text" placeholder="문의 제목 (예: 사하구 33평 올수리 견적 문의)" />
          </div>
          <textarea id="v5NewInqBody" rows="2" style="width:100%;" placeholder="고객 문의 내용 간단 기록..."></textarea>
          <button class="btn btn-sm" style="margin-top:6px;" onclick="v5AddManualInquiry()">+ 수신함에 추가</button>
        </div>
      </div>

      <div class="card-title"><span>📥 미답변 통합 고객 수신함 (${items.length}건)</span></div>
      ${listHtml}
    `;
  }

  async function v5RunSoomgoPreflight() {
    const txt = ((document.getElementById("v5SoomgoText") || {}).value || "").trim();
    const resBox = document.getElementById("v5SoomgoResultBox");
    const copyBtn = document.getElementById("btnV5CopySoomgo");
    if (!txt) return;
    const res = await apiJson("/api/v5/soomgo/preflight", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ text: txt }),
    });
    if (!res.ok || !res.data) return;
    const d = res.data;
    const viols = (d.violations || [])
      .map((v) => `<li><strong>[${esc(v.ruleId)}] ${esc(v.category)}</strong>: "${esc(v.matched)}"</li>`)
      .join("");
    if (resBox) {
      resBox.innerHTML = `<div class="alert" style="border-color:${d.blocked ? "#B71C1C" : "#1E7E34"}; background:${d.blocked ? "#FDECEA" : "#E9F7EF"}; color:#181818;">
        <strong>${d.blocked ? `⛔ 발송 차단 (${d.violationCount}건 위반)` : "✅ 숨고 제12조 안전 통과"}</strong>
        ${viols ? `<ul style="margin:6px 0 6px 18px; font-size:12px;">${viols}</ul>` : ""}
        <div style="font-size:12px; margin-top:4px;">${esc(d.safeNotice || "")}</div>
        <textarea id="v5SoomgoSafeOut" rows="3" style="width:100%; margin-top:6px; font-size:12px;">${esc(d.sanitizedText || "")}</textarea>
      </div>`;
    }
    if (copyBtn) copyBtn.style.display = "inline-block";
  }

  async function v5AddManualInquiry() {
    const platform = (document.getElementById("v5NewInqPlat") || {}).value || "daangn";
    const title = ((document.getElementById("v5NewInqTitle") || {}).value || "").trim();
    const body = ((document.getElementById("v5NewInqBody") || {}).value || "").trim();
    if (!title) {
      alert("문의 제목을 입력해 주세요.");
      return;
    }
    await apiJson("/api/inbox/mobile-alert", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ platform, sender: "고객", title, body }),
    });
    loadInboxTab();
  }

  async function v5MarkInboxDone(itemId) {
    await apiJson(`/api/inbox/items/${Number(itemId)}`, {
      method: "PATCH",
      headers: authHeaders(),
      body: JSON.stringify({ status: "DONE" }),
    });
    loadInboxTab();
  }

  async function v5CopyTextById(elId) {
    const el = document.getElementById(elId);
    if (!el) return;
    try {
      await navigator.clipboard.writeText(el.value || el.textContent || "");
      alert("클립보드에 복사되었습니다!");
    } catch (_) {
      el.select && el.select();
      document.execCommand("copy");
      alert("클립보드에 복사되었습니다!");
    }
  }

  async function v5SaveSmartstoreKeys() {
    const cid = ((document.getElementById("v5SsClientId") || {}).value || "").trim();
    const csec = ((document.getElementById("v5SsClientSecret") || {}).value || "").trim();
    const msg = document.getElementById("v5SsConfigMsg");
    if (!cid || !csec) {
      if (msg) msg.textContent = "Client ID와 Client Secret을 모두 입력해 주세요.";
      return;
    }
    if (msg) msg.textContent = "저장 및 네이버 커머스 OAuth 토큰 발급 테스트 중...";
    const res = await apiJson("/api/v5/smartstore/configure", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ client_id: cid, client_secret: csec, test_connection: true }),
    });
    if (res.ok && res.data) {
      const t = res.data.connectionTest || {};
      if (msg) msg.textContent = (t.ok ? "✅ " : "⚠️ 저장됨 / 테스트 결과: ") + (t.detail || "완료");
      loadInboxTab();
    } else if (msg) {
      msg.textContent = "저장 오류: " + ((res.data && res.data.detail) || res.status);
    }
  }

  async function v5SaveDaangnKeys() {
    const key = ((document.getElementById("v5DgApiKey") || {}).value || "").trim();
    const acct = ((document.getElementById("v5DgAcctId") || {}).value || "").trim();
    const msg = document.getElementById("v5DgConfigMsg");
    if (!key || !acct) {
      if (msg) msg.textContent = "당근 광고 API 키와 광고계정 ID를 모두 입력해 주세요.";
      return;
    }
    if (msg) msg.textContent = "저장 및 당근 광고 OpenAPI 연결 테스트 중...";
    const res = await apiJson("/api/v5/daangn/configure", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ api_key: key, account_id: acct, test_connection: true }),
    });
    if (res.ok && res.data) {
      const t = res.data.connectionTest || {};
      if (msg) msg.textContent = (t.ok ? "✅ " : "⚠️ 저장됨 / 테스트 결과: ") + (t.detail || "완료");
      loadInboxTab();
    } else if (msg) {
      msg.textContent = "저장 오류: " + ((res.data && res.data.detail) || res.status);
    }
  }

  async function v5TestDaangnWebhook() {
    const res = await apiJson("/api/inbox/mobile-alert", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({
        platform: "daangn",
        sender: "연결테스트",
        title: "[테스트] 당근 채팅 알림 웹훅 정상 수신 확인",
        body: "스마트폰 MacroDroid에서 이 주소로 보내면 수신함에 자동 등록됩니다.",
        urgency: "NORMAL",
      }),
    });
    if (res.ok) {
      alert("✅ 당근 모바일 웹훅 수신 테스트 성공! 아래 통합 수신함을 확인하세요.");
      loadInboxTab();
    }
  }

  // Expose globals for inline handlers
  window.v5SetUiMode = v5SetUiMode;
  window.v5SetRoleMode = v5SetRoleMode;
  window.v5SwitchTab = v5SwitchTab;
  window.v5SelectPreset = v5SelectPreset;
  window.v5OnProjectPicked = v5OnProjectPicked;
  window.v5CheckDuplicate = v5CheckDuplicate;
  window.v5GenerateDrafts = v5GenerateDrafts;
  window.v5PreviewOhouse = v5PreviewOhouse;
  window.v5BakeSampleTable = v5BakeSampleTable;
  window.v5RunSoomgoPreflight = v5RunSoomgoPreflight;
  window.v5AddManualInquiry = v5AddManualInquiry;
  window.v5MarkInboxDone = v5MarkInboxDone;
  window.v5PwaApprove = v5PwaApprove;
  window.v5PwaReject = v5PwaReject;
  window.v5CopyTextById = v5CopyTextById;
  window.v5SaveSmartstoreKeys = v5SaveSmartstoreKeys;
  window.v5SaveDaangnKeys = v5SaveDaangnKeys;
  window.v5TestDaangnWebhook = v5TestDaangnWebhook;

  document.addEventListener("DOMContentLoaded", () => {
    registerPwaSw();

    // Auto-switch from Simple 3-Tab Mode to Admin Full View whenever the user clicks
    // any Left Sidebar menu or Top Quick-Action button (prevents hidden #workspaceShell).
    if (typeof window.switchMenu === "function" && !window.switchMenu.__v5Wrapped) {
      const origSwitchMenu = window.switchMenu;
      const wrappedSwitchMenu = function (...args) {
        if (v5State.uiMode === "simple") {
          v5SetUiMode("admin");
        }
        return origSwitchMenu.apply(this, args);
      };
      wrappedSwitchMenu.__v5Wrapped = true;
      window.switchMenu = wrappedSwitchMenu;
    }

    const leftSidebar = document.getElementById("leftSidebar");
    const quickBar = document.querySelector(".quick-bar");
    [leftSidebar, quickBar].forEach((el) => {
      if (!el) return;
      el.addEventListener(
        "click",
        (ev) => {
          if (v5State.uiMode === "simple" && ev.target && ev.target.closest("button")) {
            v5SetUiMode("admin");
          }
        },
        true
      );
    });

    let savedMode = "simple";
    let savedRole = "owner";
    try {
      savedMode = localStorage.getItem(MODE_KEY) || "simple";
      savedRole = localStorage.getItem(ROLE_KEY) || "owner";
    } catch (_) {}
    v5State.roleMode = savedRole === "staff" ? "staff" : "owner";
    v5SetRoleMode(v5State.roleMode);
    v5SetUiMode(savedMode);
  });
})();
