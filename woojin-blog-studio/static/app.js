let state = {
  gradeFilter: "ALL",
  lockOnly: false,
  selectedLogNos: new Set(),
  lastKeywordRows: [],
  currentPostDetail: null,
  visPollTimer: null,
};

// Navigation Tabs
document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(btn.dataset.tab).classList.add("active");
  });
});

function switchTab(tabId) {
  const btn = document.querySelector(`.nav-tab[data-tab="${tabId}"]`);
  if (btn) btn.click();
}

function esc(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ---------- HEALTH ----------
async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const d = await res.json();
    document.getElementById("healthPill").textContent =
      `사무실접속 ${d.lanUrl || ""} · DB ${d.postsCount}편 · 🔒${d.lockedCount}`;

    const badges = document.getElementById("apiStatusBadges");
    badges.innerHTML = `
      <span class="badge ${d.searchAdConfigured ? "badge-PASS" : "badge-WARN"}">검색광고 API: ${d.searchAdConfigured ? "연결됨" : "미설정"}</span>
      <span class="badge ${d.openApiConfigured ? "badge-PASS" : "badge-WARN"}">오픈API: ${d.openApiConfigured ? "연결됨" : "미설정"}</span>
    `;
    const guide = document.getElementById("apiGuideBox");
    if (!d.searchAdConfigured || !d.openApiConfigured) {
      guide.style.display = "block";
      guide.innerHTML = `<strong>.env 무료 네이버 API 키 미설정 상태:</strong> 현재는 로컬 보유현황 조회와 아래 <strong>수동 입력 분석 모드</strong>가 즉시 동작합니다. 자동 월검색량·문서수 조회를 쓰려면 [05 실행 · API 설정] 탭을 참고해 <code>.env</code>를 설정하세요.`;
    } else {
      guide.style.display = "none";
    }
  } catch (e) {
    document.getElementById("healthPill").textContent = "서버 연결 오류";
  }
}

// ---------- TAB 1: DASHBOARD & W-INDEX ----------
function renderBarChart(containerId, items, labelKey, valueKey) {
  const box = document.getElementById(containerId);
  if (!items || !items.length) {
    box.innerHTML = `<div class="text-muted" style="padding:24px 0;">통계 엑셀을 업로드하면 추이 차트가 표시됩니다.</div>`;
    return;
  }
  const W = Math.max(520, items.length * 36);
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
  document.getElementById("kpiTotalPosts").textContent = `${b.totalPosts}편`;
  document.getElementById("kpiGradeSplit").textContent =
    `🟢${gc.GREEN || 0} · 🟡${gc.YELLOW || 0} · 🔴${gc.RED || 0} · ⚪${gc.WHITE || 0}`;
  document.getElementById("kpiLocked").textContent = `${b.lockedCount}편`;
  document.getElementById("kpiDwell").textContent = b.latestDwellText || "-";
  document.getElementById("kpiSearchShare").textContent =
    `최근월(${b.latestInflowMonth || "-"}) 검색 유입 비중 ${b.searchInflowPct}%`;
  document.getElementById("kpiDupPct").textContent = `내부중복 ${b.internalDupPct}%`;

  renderBarChart("monthlyChartBox", d.trends.monthlyViews, "period_key", "total_views");
  renderBarChart("dailyChartBox", d.trends.dailyViews, "period_key", "total_views");

  document.getElementById("inflowMonthLbl").textContent = b.latestInflowMonth ? `${b.latestInflowMonth} 기준` : "";
  const kwTbody = document.getElementById("topKeywordsTbody");
  const kws = d.trends.topSearchKeywords || [];
  kwTbody.innerHTML = kws.length
    ? kws.map((k, i) => `<tr><td>${i + 1}</td><td><strong>${esc(k.keyword)}</strong></td><td>${esc(k.channel)}</td><td>${k.pct}%</td></tr>`).join("")
    : `<tr><td colspan="4" class="text-muted">유입분석 엑셀 업로드 후 표시됩니다.</td></tr>`;

  document.getElementById("uploadCountLbl").textContent = `${(d.uploads || []).length}건`;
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
  fb.innerHTML = `<div class="alert">엑셀 ${files.length}개 파일 파싱 및 SQLite 누적 중...</div>`;
  const form = new FormData();
  for (const f of files) form.append("files", f);
  const res = await fetch("/api/stats/upload", { method: "POST", body: form });
  const data = await res.json();
  const lines = (data.results || []).map((r) =>
    r.ok
      ? `✔ <strong>${esc(r.filename)}</strong> (${esc(r.dataName)} · ${r.rowCount}행${r.newlyLockedCount ? ` · 🔒 신규 TOP30 보호 잠금 ${r.newlyLockedCount}편 병합!` : ""})`
      : `✖ ${esc(r.filename)}: ${esc(r.error)}`
  );
  fb.innerHTML = `<div class="alert alert-green">${lines.join("<br/>")}</div>`;
  loadDashboard();
  loadHealth();
  loadPosts();
}

// ---------- TAB 2: POSTS, LOCKS & COOLDOWN ----------
let searchTimer = null;
function debouncedLoadPosts() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadPosts, 220);
}

function setGradeFilter(grade, btn) {
  state.gradeFilter = grade;
  document.querySelectorAll(".pill-btn[data-grade]").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  loadPosts();
}

function toggleLockOnly(btn) {
  state.lockOnly = !state.lockOnly;
  btn.classList.toggle("active", state.lockOnly);
  loadPosts();
}

function updateSelectedBtn() {
  const btn = document.getElementById("btnSafeCheck");
  btn.textContent = `선택 글 안전 실노출 체크 (${state.selectedLogNos.size}/10)`;
}

function toggleSelectPost(logNo, checkbox) {
  if (checkbox.checked) {
    if (state.selectedLogNos.size >= 10) {
      checkbox.checked = false;
      alert("안전 조회는 1회 최대 10건까지 선택할 수 있습니다.");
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
    tbody.innerHTML = `<tr><td colspan="9" class="text-muted">조건에 맞는 게시글이 없습니다.</td></tr>`;
    return;
  }

  tbody.innerHTML = data.items.map((p) => {
    const checked = state.selectedLogNos.has(p.log_no) ? "checked" : "";
    const lockBadge = p.is_locked
      ? `<button class="btn btn-sm" style="background:#181818;color:#fff;" title="${esc(p.lock_reason)}" onclick="toggleLock('${p.log_no}', false)">🔒 LOCK</button>`
      : `<button class="btn btn-sm btn-ghost" onclick="toggleLock('${p.log_no}', true)">🔓 해제</button>`;
    const cdTag = p.cooldown && p.cooldown.isIn14dLock
      ? `<span class="badge badge-RED" title="해제일 ${esc(p.cooldown.lockUntil14d)}">14일 쿨다운(~${esc(p.cooldown.lockUntil14d.slice(5))})</span>`
      : "";
    const dupCls = p.internal_dup_max_pct >= 65 ? "badge-RED" : p.internal_dup_max_pct >= 35 ? "badge-WARN" : "";
    return `
      <tr>
        <td><input type="checkbox" ${checked} onchange="toggleSelectPost('${p.log_no}', this)" /></td>
        <td>${lockBadge}</td>
        <td><span class="badge badge-${esc(p.grade_code)}">${esc(p.grade_code)}</span></td>
        <td>
          <a href="${esc(p.url)}" target="_blank" style="color:inherit;font-weight:700;">${esc(p.log_no)}</a>
          <div class="text-muted">${esc(p.add_date)}</div>
        </td>
        <td>
          <div style="font-weight:600;">${esc(p.title)}</div>
          <div class="text-muted">${esc(p.lock_reason || p.deduction_summary || p.grade_reason).slice(0, 95)} ${cdTag}</div>
        </td>
        <td>
          <div>${esc(p.title_search_status)}</div>
          <div class="text-muted">블로그: ${esc(p.kw_blog_tab_rank)}</div>
        </td>
        <td><span class="badge ${dupCls}">${p.internal_dup_max_pct}%</span></td>
        <td>${p.monthly_views_latest ? p.monthly_views_latest.toLocaleString() : "-"}</td>
        <td style="white-space:nowrap;">
          <button class="btn btn-sm" onclick="openPostModal('${p.log_no}')">상세</button>
          <button class="btn btn-sm btn-ghost" onclick="sendPostToAnalyzer('${p.log_no}')">진단기</button>
        </td>
      </tr>
    `;
  }).join("");
}

async function toggleLock(logNo, nextLocked) {
  if (!nextLocked && !confirm(`글번호 ${logNo}의 영구 보호 잠금(LOCK)을 해제하시겠습니까? 상위 노출 글은 보호 유지를 권장합니다.`)) {
    return;
  }
  const res = await fetch(`/api/posts/${logNo}/lock`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_locked: nextLocked, lock_reason: nextLocked ? "수동 보호 잠금" : "" }),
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
        <span class="badge badge-${esc(p.grade_code)}">${esc(p.grade)}</span>
        ${p.is_locked ? `<span class="badge badge-LOCK">🔒 ${esc(p.lock_reason)}</span>` : ""}
        <span class="badge">${esc(p.category_name)}</span>
        <span class="badge">${p.char_count_no_space.toLocaleString()}자 / 사진 ${p.image_count}장</span>
      </div>
      <div style="display:flex;gap:6px;">
        <a class="btn btn-sm" href="${esc(p.url)}" target="_blank">네이버 원글 보기</a>
        <button class="btn btn-primary btn-sm" onclick="sendPostToAnalyzer('${p.log_no}'); closePostModal();">원고 진단기로 보내기</button>
      </div>
    </div>
    <div class="alert">
      <strong>진단 요약:</strong> ${esc(p.grade_reason || p.deduction_summary || "특이사항 없음")}<br/>
      <strong>제목검색:</strong> ${esc(p.title_search_status)} · <strong>타겟키워드:</strong> ${esc(p.target_keyword)} (${esc(p.kw_nexearch_status)} / 블로그 ${esc(p.kw_blog_tab_rank)})<br/>
      <strong>외부링크 (${p.external_link_count}개):</strong> ${esc((p.externalLinks || []).join(", ") || "없음")}<br/>
      <strong>해시태그 (${(p.hashtags || []).length}개):</strong> ${esc((p.hashtags || []).map((t) => "#" + t).join(" ") || "없음")}
    </div>
    <div class="card-title">본문 원문 (읽기 전용 백업본)</div>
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
  updateLiveTitleCounter();
  switchTab("tab3");
  runDraftAnalyze();
}

// Cooldown Manager
async function loadCooldown() {
  const res = await fetch("/api/cooldown");
  const d = await res.json();
  document.getElementById("cooldownWeekly").textContent = `${d.weeklyUsed} / ${d.weeklyLimit}`;
  document.getElementById("cooldownWeekStart").textContent = `이번 주(${d.weekStart}~) 잔여 ${d.weeklyRemaining}편`;
  document.getElementById("cooldownActiveCount").textContent = `${d.active14dLocks.length}건`;
  const dueBox = document.getElementById("cooldownDueList");
  if (d.dueChecks.length) {
    dueBox.innerHTML = d.dueChecks.map((x) => `<div>⚠️ <strong>${esc(x.log_no)}</strong> (+7일:${esc(x.next_check_7d)} / +14일:${esc(x.next_check_14d)})</div>`).join("");
  } else if (d.active14dLocks.length) {
    dueBox.innerHTML = d.active14dLocks.slice(0, 3).map((x) => `<div>🕒 ${esc(x.log_no)} — +7일 점검: ${esc(x.next_check_7d)}</div>`).join("");
  } else {
    dueBox.textContent = "등록된 수정 이력 없음 (수정 완료 등록 시 +7일/+14일 자동 생성)";
  }
}

function openEditLogModal() {
  document.getElementById("editLogFeedback").innerHTML = "";
  document.getElementById("editLogModal").classList.add("open");
}
function closeEditLogModal() {
  document.getElementById("editLogModal").classList.remove("open");
}

async function submitEditLog() {
  const log_no = document.getElementById("editLogNoInput").value.trim();
  const edit_summary = document.getElementById("editSummaryInput").value.trim();
  const fb = document.getElementById("editLogFeedback");
  if (!log_no || !edit_summary) {
    fb.innerHTML = `<div class="alert alert-red">글번호와 수정 내용 요약을 모두 입력하세요.</div>`;
    return;
  }
  const res = await fetch("/api/cooldown/log", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ log_no, edit_summary }),
  });
  const data = await res.json();
  if (!res.ok) {
    fb.innerHTML = `<div class="alert alert-red">${esc(data.detail || "등록 실패")}</div>`;
    return;
  }
  fb.innerHTML = `<div class="alert alert-green">등록 완료! +7일 재점검(${data.nextCheck7d}) · +14일 쿨다운(~${data.lockUntil14d}) 적용됨.</div>`;
  loadCooldown();
  loadPosts();
}

// Safe Live Visibility Checker
async function runSelectedVisibilityCheck() {
  const ids = Array.from(state.selectedLogNos);
  if (!ids.length) {
    alert("테이블에서 실노출을 확인할 게시글을 1~10개 체크하세요.");
    return;
  }
  if (!confirm(`선택한 ${ids.length}편을 비로그인(8~15초 무작위 지연, 캡차 시 즉시 중단)으로 안전 검증합니다. 시작할까요?`)) {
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
  const rowsHtml = (j.results || []).map((r) => `<div>• ${esc(r.logNo)}: 제목 <strong>${esc(r.titleStatus)}</strong> / 블로그탭 <strong>${esc(r.kwBlogTabRank)}</strong></div>`).join("");
  banner.innerHTML = `
    <strong>[실노출 안전 체크 ${esc(j.status)}]</strong> ${esc(j.progress)} (${j.completedCount}/${j.totalCount}) · 정책: ${esc(j.delayPolicy)}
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

// ---------- TAB 3: DRAFT ANALYZER ----------
function updateLiveTitleCounter() {
  const t = document.getElementById("draftTitle").value || "";
  const delims = (t.match(/[,|ㅣ(\[]/g) || []).length;
  const el = document.getElementById("liveTitleCounter");
  el.textContent = `제목 ${t.length}자 (권장 ≤45) / 구분자 ${delims}개 (권장 ≤2)`;
  el.style.color = t.length > 45 || delims >= 3 ? "#991b1b" : "#615f5a";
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
  updateLiveTitleCounter();
  runDraftAnalyze();
}

async function runDraftAnalyze(forcedRotation = null) {
  const title = document.getElementById("draftTitle").value;
  const body = document.getElementById("draftBody").value;
  const image_count = parseInt(document.getElementById("draftImages").value || "25", 10);
  const target_keyword = document.getElementById("draftKeyword").value;
  const editing_log_no = document.getElementById("draftEditLogNo").value;

  const pane = document.getElementById("draftResultPane");
  pane.innerHTML = `<div class="card card-surface">kiwipiepy 형태소 · 문체 DNA · 287편 유사문서 실시간 진단 중...</div>`;

  const res = await fetch("/api/draft/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, body, image_count, target_keyword, editing_log_no, cta_rotation: forcedRotation }),
  });
  const r = await res.json();

  const penHtml = r.penalties.length
    ? r.penalties.map((p) => `<div class="alert alert-red" style="margin-bottom:6px;padding:8px 10px;"><strong>${esc(p.category)}</strong>: ${esc(p.detail)}</div>`).join("")
    : `<div class="alert alert-green" style="padding:8px 10px;">✔ 우진 5대 감점 요인(오타·구 동래점·제목과밀·상업어·외부링크) 0건 통과</div>`;

  const slopHtml = r.styleDna.aiSlopHits.length
    ? r.styleDna.aiSlopHits.map((s) => `<span class="chip chip-warn" title="${esc(s.snippet)}">AI상투어: ${esc(s.phrase)}</span>`).join("")
    : `<span class="chip chip-good">AI 슬롭 상투어 0건</span>`;

  const intHtml = r.similarity.internalMatches.length
    ? r.similarity.internalMatches.map((m) => `
      <tr>
        <td>${esc(m.logNo)}</td>
        <td>${esc(m.title).slice(0, 34)}</td>
        <td><span class="badge ${m.flagged ? "badge-RED" : ""}">${m.similarityPct}%</span></td>
        <td class="text-muted">${esc((m.sharedPhrases || []).slice(0, 2).join(", "))}</td>
      </tr>`).join("")
    : `<tr><td colspan="4" class="text-muted">22% 이상 겹치는 기존 블로그 글 없음 (안전)</td></tr>`;

  const hpHtml = r.similarity.homepageMatches.length
    ? r.similarity.homepageMatches.map((m) => `
      <div>• <code>${esc(m.source)}</code> — <span class="badge ${m.flagged ? "badge-RED" : ""}">${m.similarityPct}%</span></div>`).join("")
    : `<div class="text-muted">공식 홈페이지 35개 문서와 충돌 없음 (최대 ${r.similarity.maxHomepagePct}%)</div>`;

  const nounsHtml = r.morpheme.top20Nouns
    .map((n) => `<span class="chip">${esc(n.word)} <strong>${n.count}</strong></span>`)
    .join("");

  const overHtml = r.morpheme.overstuffed.length
    ? `<div class="alert alert-yellow mt-12">⚠️ 과밀 반복 주의: ${r.morpheme.overstuffed.map((x) => `${esc(x.word)}(${x.count}회/${x.densityPct}%)`).join(", ")}</div>`
    : "";

  const rotBtns = (r.ctaSuggestion.allRotations || []).map((t) =>
    `<button class="btn btn-sm ${t.id === r.ctaSuggestion.rotationId ? "btn-primary" : ""}" onclick="runDraftAnalyze('${t.id}')">${esc(t.id)}형</button>`
  ).join("");

  pane.innerHTML = `
    <div class="card card-surface mb-12">
      <div class="flex-between">
        <div>
          <span class="badge badge-${esc(r.verdictCode)}">${esc(r.verdict)}</span>
          <span class="badge">엔진: ${esc(r.morphEngine)}</span>
        </div>
        <div style="font-size:28px; font-weight:800;">${r.overallScore}<span style="font-size:13px;font-weight:500;"> / 100</span></div>
      </div>
      <div class="grid grid-3 mt-12" style="gap:8px;">
        <div class="card" style="padding:10px;"><div class="text-muted">① 가독성·스펙</div><strong>${r.scores.specReadability}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">② 형태소·키워드</div><strong>${r.scores.morpheme}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">③ 문체 DNA</div><strong>${r.scores.styleDna}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">④ 유사문서 안전</div><strong>${r.scores.uniqueness}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">⑤ 5대 감점 차단</div><strong>${r.scores.fivePenalties}점</strong></div>
        <div class="card" style="padding:10px;"><div class="text-muted">사진당 글자수</div><strong>${r.spec.charsPerImage}자</strong> (${esc(r.spec.cpiStatus)})</div>
      </div>
      <ul style="margin:12px 0 0; padding-left:18px; font-size:12.5px;">
        ${r.suggestions.map((s) => `<li>${esc(s)}</li>`).join("")}
      </ul>
    </div>

    <div class="card mb-12">
      <div class="card-title">⑤ 우진 5대 감점 자동 차단기</div>
      ${penHtml}
    </div>

    <div class="card mb-12">
      <div class="card-title">① 기본 스펙 &amp; ③ 담당자 문체 DNA · AI 슬롭 탐지</div>
      <div class="text-muted mb-12">
        공백제외 <strong>${r.spec.charCountNoSpace.toLocaleString()}자</strong>(${esc(r.spec.charStatus)}, 권장 2,200~3,700) ·
        사진 <strong>${r.spec.imageCount}장</strong>(${esc(r.spec.imgStatus)}, 권장 20~40) ·
        문단평균 ${r.spec.avgParaChars}자 · 외부링크 ${r.spec.externalLinkCount}개
      </div>
      <div class="text-muted mb-12">
        어미 비율 — 습니다 <strong>${r.styleDna.draftEndingRatios.formal_sumnida}%</strong>(기준 ${r.styleDna.benchmarkEndingRatios.formal_sumnida}%) ·
        해요 <strong>${r.styleDna.draftEndingRatios.polite_haeyo}%</strong>(기준 ${r.styleDna.benchmarkEndingRatios.polite_haeyo}%) ·
        죠/네요 <strong>${r.styleDna.draftEndingRatios.conversational_jyo_neyo}%</strong>(기준 ${r.styleDna.benchmarkEndingRatios.conversational_jyo_neyo}%) ·
        명사형 <strong>${r.styleDna.draftEndingRatios.noun_or_fragment}%</strong>
      </div>
      ${r.styleDna.endingDrifts.length ? `<div class="alert alert-yellow" style="padding:8px 10px;">문체 이탈: ${esc(r.styleDna.endingDrifts.join(" / "))}</div>` : ""}
      <div class="chip-list">${slopHtml}</div>
    </div>

    <div class="card mb-12">
      <div class="card-title"><span>② 한국어 형태소 TOP 20 (${esc(r.morpheme.engine)})</span><span class="text-muted">다양성 ${r.morpheme.diversityPct}% · 타겟 '${esc(r.morpheme.targetKeyword || "-")}' ${r.morpheme.targetKeywordCount}회</span></div>
      <div class="chip-list">${nounsHtml || "<span class='text-muted'>명사 없음</span>"}</div>
      ${overHtml}
    </div>

    <div class="card mb-12">
      <div class="card-title">④ 내부 287편 자기잠식(≥35%) &amp; 공식 홈페이지 충돌(≥20%)</div>
      <div class="table-wrap mb-12">
        <table>
          <thead><tr><th>기존 글번호</th><th>제목</th><th>유사도</th><th>겹치는 구절</th></tr></thead>
          <tbody>${intHtml}</tbody>
        </table>
      </div>
      <div class="card-title" style="margin-top:8px;">공식 홈페이지(35개 문서) 충돌 검사</div>
      ${hpHtml}
    </div>

    <div class="card card-surface">
      <div class="card-title">
        <span>⑥ 안전 하단 CTA 로테이션 (${esc(r.ctaSuggestion.rotationName)}) &amp; 3+3+2 가변 태그</span>
        <div style="display:flex;gap:4px;">${rotBtns}</div>
      </div>
      <div class="text-muted mb-12">
        추천 공식 딥링크: <a href="${esc(r.ctaSuggestion.deepLink.url)}" target="_blank">${esc(r.ctaSuggestion.deepLink.label)}</a>
      </div>
      <pre id="ctaCopyBlock" class="code-block">${esc(r.ctaSuggestion.fullCopyText)}</pre>
      <div class="flex-between mt-12">
        <span class="text-muted">지역 3 + 공정 3 + 브랜드 2 = 총 ${r.ctaSuggestion.tags332.allTags.length}개 (오타 태그 완전 차단)</span>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-sm" onclick="copyCtaBlock()">CTA+태그 복사</button>
          <button class="btn btn-primary btn-sm" onclick="advanceRotation()">발행 완료 → 다음 로테이션(A→B→C)</button>
        </div>
      </div>
    </div>
  `;
}

async function copyCtaBlock() {
  const txt = document.getElementById("ctaCopyBlock").textContent;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(txt);
    } else {
      const ta = document.createElement("textarea");
      ta.value = txt;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    alert("하단 안전 CTA + 공식 가이드 링크 + 3+3+2 태그가 클립보드에 복사되었습니다.");
  } catch (e) {
    alert("자동 복사가 차단되었습니다. 박스 안의 텍스트를 직접 선택해 Ctrl+C 해주세요.");
  }
}

async function advanceRotation() {
  const res = await fetch("/api/cta-rotation/advance", { method: "POST" });
  const d = await res.json();
  alert(`다음 글 기본 로테이션이 ${d.previous}형 → ${d.nextRotation}형으로 전환되었습니다.`);
  runDraftAnalyze(d.nextRotation);
}

// ---------- TAB 4: KEYWORD & TARGET MORPHEMES ----------
function renderKeywordRows(rows) {
  state.lastKeywordRows = rows || [];
  const tbody = document.getElementById("kwResultTbody");
  if (!rows || !rows.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-muted">결과가 없습니다.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows.map((r) => `
    <tr>
      <td><strong>${esc(r.keyword)}</strong></td>
      <td>${r.pcVolume ?? "-"}</td>
      <td>${r.moVolume ?? "-"}</td>
      <td><strong>${r.totalVolume ?? "-"}</strong></td>
      <td>${r.blogDocCount != null ? Number(r.blogDocCount).toLocaleString() : "-"}</td>
      <td>${r.saturation != null ? r.saturation : "-"}</td>
      <td><span class="badge">${esc(r.grade || "-")}</span></td>
      <td>${r.woojinPostCount || 0}편</td>
    </tr>
  `).join("");
}

async function runKeywordApi() {
  const raw = document.getElementById("kwSeedInput").value;
  const keywords = raw.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean);
  if (!keywords.length) { alert("키워드를 입력하세요."); return; }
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
    alert("먼저 키워드 분석을 실행하세요.");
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
  if (!keyword) { alert("타겟 키워드를 입력하세요."); return; }

  const btn = document.getElementById("btnTmRun");
  const box = document.getElementById("tmResultBox");
  btn.disabled = true;
  box.innerHTML = `<div class="alert">상위 1~${sample_count}위 공개 블로그 저부하 샘플링 및 Kiwi 형태소 비교 중 (약 10~18초 소요)...</div>`;

  try {
    const res = await fetch("/api/keywords/target-morphemes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ keyword, draft_text, sample_count }),
    });
    const d = await res.json();
    if (!d.ok) {
      box.innerHTML = `<div class="alert alert-red">${esc(d.error || "비교 실패")}</div>`;
      return;
    }
    box.innerHTML = `
      <div class="alert alert-green">
        <strong>상위 ${d.sampledCount}편 평균 스펙:</strong> 공백제외 ${d.competitorBenchmarks.avgCharCountNoSpace.toLocaleString()}자 / 사진 ${d.competitorBenchmarks.avgImageCount}장
      </div>
      <div class="card-title">내 원고에 빠진 추천 핵심 형태소 (TOP 5)</div>
      <div class="chip-list mb-12">
        ${(d.missingRecommended || []).slice(0, 6).map((m) => `<span class="chip chip-warn">+ ${esc(m.word)} (${m.docCount}/${d.sampledCount}편 출현)</span>`).join("") || "<span class='chip chip-good'>상위글 핵심 형태소를 모두 포함 중입니다!</span>"}
      </div>
      <div class="card-title">상위글 공통 핵심 형태소</div>
      <div class="chip-list mb-12">
        ${(d.commonTopMorphemes || []).slice(0, 15).map((m) => `<span class="chip">${esc(m.word)} (${m.docCount}편)</span>`).join("")}
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>순위</th><th>블로그</th><th>제목</th><th>글자/사진</th></tr></thead>
          <tbody>
            ${d.sampledPosts.map((p) => `<tr><td>${p.rank}위</td><td>${esc(p.blogId)}</td><td><a href="${esc(p.url)}" target="_blank">${esc(p.title)}</a></td><td>${p.charCountNoSpace}자 / ${p.imageCount}장</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    `;
  } finally {
    btn.disabled = false;
  }
}

// ---------- BOOT ----------
loadHealth();
loadDashboard();
loadPosts();
loadCooldown();
