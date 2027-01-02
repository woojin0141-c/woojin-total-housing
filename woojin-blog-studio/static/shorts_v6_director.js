// ============================================================================
// 우진토탈하우징 숏츠 디렉터 스튜디오 v6.0 (Storyboard-First Visual Director)
// - 원하는 현장 100% 시각적 선택 (검색 + 썸네일 카드)
// - 진짜 자유주제 제작 (전체 51개 현장 600+장 실사 사진 자동 매칭)
// - 3초 컷별 스토리보드 미리보기 + 사진 1클릭 교체 + 자막/대사 직접 수정
// - 확인된 스토리보드 그대로 1~2분 고속 렌더링 (Safe-Zone 완벽 준수)
// ============================================================================

const v6DirectorState = {
  loaded: false,
  mode: "site", // "site" | "free_topic"
  sites: [],
  filteredSites: [],
  selectedSlug: "",
  storyboard: null, // { title, subtitle, description, cuts: [...], ... }
  swapCutIndex: -1,
  photoLibraryCache: [],
};

function _v6Esc(v) {
  if (typeof escapeHtml === "function") return escapeHtml(v);
  return String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function initShortsV6Director(force = false) {
  if (v6DirectorState.loaded && !force) return;
  const grid = document.getElementById("v6SitesGrid");
  if (grid && !v6DirectorState.sites.length) {
    grid.innerHTML = `<div class="text-muted" style="padding:12px;">시공 현장 51곳+ 실사 사진 목록을 불러오는 중입니다...</div>`;
  }
  try {
    const res = await fetch("/api/shorts/v6/sites");
    if (!res.ok) throw new Error("HTTP " + res.status);
    const data = await res.json();
    v6DirectorState.sites = data.sites || [];
    v6DirectorState.loaded = true;
    const cntEl = document.getElementById("v6SitesSummary");
    if (cntEl) {
      cntEl.textContent = `전체 ${Number(data.siteCount || 0)}개 시공 현장 · 실사 ${Number(data.photoCount || 0)}장 연동됨`;
    }
    filterV6Sites();
  } catch (err) {
    if (grid) {
      grid.innerHTML = `<div class="alert alert-red">현장 목록 불러오기 실패: ${_v6Esc(err.message)}</div>`;
    }
  }
}

function setV6DirectorMode(mode) {
  if (mode === "3d") {
    if (typeof switchTab === "function") switchTab("tab13");
    if (typeof load3dStudioTab === "function") load3dStudioTab(true);
    return;
  }
  v6DirectorState.mode = mode === "free_topic" ? "free_topic" : "site";
  document.querySelectorAll("[data-v6-mode]").forEach((b) => {
    const isAct = b.dataset.v6Mode === v6DirectorState.mode;
    b.classList.toggle("btn-primary", isAct);
  });
  const siteBox = document.getElementById("v6ModeSiteBox");
  const freeBox = document.getElementById("v6ModeFreeTopicBox");
  if (siteBox) siteBox.style.display = v6DirectorState.mode === "site" ? "block" : "none";
  if (freeBox) freeBox.style.display = v6DirectorState.mode === "free_topic" ? "block" : "none";
}

function filterV6Sites() {
  const q = (document.getElementById("v6SiteSearchInput")?.value || "").trim().toLowerCase();
  const list = q
    ? v6DirectorState.sites.filter((s) =>
        `${s.siteName} ${s.title} ${s.location} ${s.area} ${(s.roomTags || []).join(" ")}`.toLowerCase().includes(q)
      )
    : v6DirectorState.sites;
  v6DirectorState.filteredSites = list;
  renderV6SitesGrid();
}

function renderV6SitesGrid() {
  const grid = document.getElementById("v6SitesGrid");
  if (!grid) return;
  const list = v6DirectorState.filteredSites;
  if (!list.length) {
    grid.innerHTML = `<div class="text-muted" style="padding:14px;">검색 조건에 맞는 시공 현장이 없습니다.</div>`;
    return;
  }
  grid.innerHTML = list
    .slice(0, 36)
    .map((s) => {
      const isSel = s.slug === v6DirectorState.selectedSlug;
      const border = isSel
        ? "border:2px solid #2563eb; background:#eff6ff; box-shadow:0 4px 12px rgba(37,99,235,0.16);"
        : "border:1px solid #e5e3dd; background:#ffffff;";
      const tagHtml = s.cooldownBlocked
        ? `<span class="badge badge-RED">21일 쿨다운</span>`
        : s.recommendedPriority
        ? `<span class="badge badge-GREEN">추천 1순위</span>`
        : s.youtubeVideoCount === 0
        ? `<span class="badge badge-WARN">쇼츠 미제작</span>`
        : `<span class="badge">유튜브 ${s.youtubeVideoCount}편</span>`;
      return `
        <div onclick="selectV6Site('${_v6Esc(s.slug)}')" style="${border} border-radius:8px; padding:8px; cursor:pointer; display:flex; gap:8px; align-items:center; transition:all 0.15s;">
          <img src="${_v6Esc(s.coverUrl)}" alt="${_v6Esc(s.siteName)}" loading="lazy" style="width:62px; height:62px; object-fit:cover; border-radius:6px; flex-shrink:0; background:#f1f5f9;" />
          <div style="min-width:0; flex:1;">
            <div style="font-weight:700; font-size:12.5px; line-height:1.3; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${isSel ? "✅ " : ""}${_v6Esc(s.siteName)}</div>
            <div class="text-muted" style="font-size:11px; margin:2px 0;">${_v6Esc(s.location || "-")} · 완공 ${Number(s.afterCount || 0)}장</div>
            <div style="display:flex; gap:4px; flex-wrap:wrap;">${tagHtml}</div>
          </div>
        </div>
      `;
    })
    .join("");
}

function selectV6Site(slug) {
  v6DirectorState.selectedSlug = slug;
  const s = v6DirectorState.sites.find((x) => x.slug === slug);
  const badge = document.getElementById("v6SelectedSiteBanner");
  if (badge && s) {
    badge.style.display = "flex";
    badge.innerHTML = `
      <img src="${_v6Esc(s.coverUrl)}" alt="" style="width:44px; height:44px; object-fit:cover; border-radius:6px;" />
      <div style="flex:1; min-width:0;">
        <div style="font-weight:700; font-size:13.5px; color:#1e3a8a;">✅ 선택된 현장: ${_v6Esc(s.siteName)} (${_v6Esc(s.area || "-")})</div>
        <div style="font-size:11.5px; color:#334155;">완공 사진 ${Number(s.afterCount || 0)}장 · 시공전 ${Number(s.beforeCount || 0)}장 · 공간: ${_v6Esc((s.roomTags || []).join(", ") || "전체")}</div>
      </div>
    `;
  }
  renderV6SitesGrid();
}

function applyV6FreeTopicChip(topicText) {
  const inp = document.getElementById("v6FreeTopicInput");
  if (inp) {
    inp.value = topicText;
    inp.focus();
  }
}

async function planV6Storyboard() {
  const btn = document.getElementById("btnV6PlanStoryboard");
  const statusBox = document.getElementById("v6StoryboardStatus");
  const mode = v6DirectorState.mode;
  const slug = v6DirectorState.selectedSlug;
  const customTopic = (document.getElementById("v6FreeTopicInput")?.value || "").trim();
  const formatId = document.getElementById("v6FormatSelect")?.value || "insilvan_vlog";
  const voiceId = document.getElementById("v6VoiceSelect")?.value || "gemini:Kore";
  const paceId = document.getElementById("v6PaceSelect")?.value || "standard";
  const cutCount = Number(document.getElementById("v6CutCountSelect")?.value || 6);

  if (mode === "site" && !slug) {
    alert("먼저 위 목록에서 숏츠로 만들 시공 현장을 클릭해 선택해 주세요!");
    return;
  }
  if (mode === "free_topic" && !customTopic) {
    alert("자유주제 입력칸에 만들고 싶은 주제를 입력해 주세요! (예: 구축 아파트 욕실 리모델링 후회 TOP 5)");
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ AI 스토리보드 · 실사 사진 매칭 중 (3~5초)...";
  }
  if (statusBox) {
    statusBox.style.display = "block";
    statusBox.className = "alert alert-yellow mb-12";
    statusBox.textContent = mode === "site"
      ? "선택한 현장의 실제 시공 사진과 설명을 1:1로 매칭해 스토리보드를 생성 중입니다..."
      : `[자유주제: ${customTopic}] 전체 51개 현장 600+장 사진 중 주제에 딱 맞는 실사 사진을 찾아 스토리보드를 기획 중입니다...`;
  }

  try {
    const res = await fetch("/api/shorts/v6/storyboard", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode,
        project_slug: slug,
        custom_topic: customTopic,
        format_id: formatId,
        voice_id: voiceId,
        pace_id: paceId,
        cut_count: cutCount,
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      throw new Error(data.detail || "스토리보드 생성 실패");
    }
    v6DirectorState.storyboard = data;
    if (statusBox) {
      statusBox.className = "alert alert-green mb-12";
      statusBox.textContent = `✅ 스토리보드 기획 완료 (${data.cuts.length}컷 · ${data.aiUsed ? "Gemini AI 매칭" : "현장 메타 정밀 매칭"}) — 아래 각 컷의 사진과 자막을 확인·수정한 뒤 [🚀 이 스토리보드 그대로 렌더링]을 눌러주세요!`;
    }
    renderV6StoryboardEditor();
  } catch (err) {
    if (statusBox) {
      statusBox.className = "alert alert-red mb-12";
      statusBox.textContent = `❌ 스토리보드 기획 실패: ${err.message}`;
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "✨ 1단계: AI 스토리보드 · 사진 자동 기획 (3초)";
    }
  }
}

function renderV6StoryboardEditor() {
  const wrap = document.getElementById("v6StoryboardEditorWrap");
  const sb = v6DirectorState.storyboard;
  if (!wrap || !sb) return;
  wrap.style.display = "block";

  const titleEl = document.getElementById("v6SbTitleInput");
  const subEl = document.getElementById("v6SbSubtitleInput");
  const descEl = document.getElementById("v6SbDescInput");
  if (titleEl) titleEl.value = sb.title || "";
  if (subEl) subEl.value = sb.subtitle || "";
  if (descEl) descEl.value = sb.description || "";

  const cutsBox = document.getElementById("v6StoryboardCutsGrid");
  if (!cutsBox) return;

  cutsBox.innerHTML = (sb.cuts || [])
    .map(
      (c, idx) => `
      <div class="card" style="padding:10px; border:1px solid #cbd5e1; background:#ffffff; display:flex; flex-direction:column; gap:8px;">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
          <span class="badge badge-blue">컷 #${idx + 1}</span>
          <div style="display:flex; gap:4px;">
            <button type="button" class="btn btn-sm" style="padding:2px 6px; font-size:11px;" onclick="moveV6Cut(${idx}, -1)" ${idx === 0 ? "disabled" : ""}>◀</button>
            <button type="button" class="btn btn-sm" style="padding:2px 6px; font-size:11px;" onclick="moveV6Cut(${idx}, 1)" ${idx === sb.cuts.length - 1 ? "disabled" : ""}>▶</button>
            <button type="button" class="btn btn-sm" style="padding:2px 6px; font-size:11px; color:#b91c1c;" onclick="deleteV6Cut(${idx})" ${sb.cuts.length <= 2 ? "disabled" : ""}>삭제</button>
          </div>
        </div>
        <div style="position:relative;">
          <img src="${_v6Esc(c.photoUrl)}" alt="${_v6Esc(c.photoAlt || "")}" style="width:100%; height:175px; object-fit:cover; border-radius:6px; background:#0f172a;" />
          <button type="button" class="btn btn-primary btn-sm" style="position:absolute; right:6px; bottom:6px; font-size:11px; padding:3px 8px;" onclick="openV6PhotoSwapModal(${idx})">🖼️ 사진 교체</button>
        </div>
        <div class="text-muted" style="font-size:11px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${_v6Esc(c.photoAlt || "")}">
          📷 ${_v6Esc(c.filename)} · ${_v6Esc(c.photoAlt || "")}
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px;">
          <div>
            <label style="font-size:11px; font-weight:700;">상단 공간 태그</label>
            <input type="text" value="${_v6Esc(c.roomTag || "")}" oninput="updateV6CutField(${idx}, 'roomTag', this.value)" style="font-size:12px; padding:4px 6px;" />
          </div>
          <div>
            <label style="font-size:11px; font-weight:700;">상단 소제목</label>
            <input type="text" value="${_v6Esc(c.headline || "")}" oninput="updateV6CutField(${idx}, 'headline', this.value)" style="font-size:12px; padding:4px 6px;" />
          </div>
        </div>
        <div>
          <label style="font-size:11px; font-weight:700;">하단 메인 자막 (안전영역 표시)</label>
          <input type="text" value="${_v6Esc(c.caption || "")}" oninput="updateV6CutField(${idx}, 'caption', this.value)" style="font-size:12.5px; font-weight:700; padding:5px 7px;" />
        </div>
        <div>
          <label style="font-size:11px; font-weight:700;">나레이션 대사 (음성 읽기)</label>
          <textarea rows="2" oninput="updateV6CutField(${idx}, 'voiceText', this.value)" style="font-size:12px; padding:5px 7px;">${_v6Esc(c.voiceText || "")}</textarea>
        </div>
      </div>
    `
    )
    .join("");

  wrap.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function updateV6CutField(idx, field, val) {
  if (!v6DirectorState.storyboard?.cuts?.[idx]) return;
  v6DirectorState.storyboard.cuts[idx][field] = val;
}

function moveV6Cut(idx, delta) {
  const cuts = v6DirectorState.storyboard?.cuts;
  if (!cuts) return;
  const nxt = idx + delta;
  if (nxt < 0 || nxt >= cuts.length) return;
  const tmp = cuts[idx];
  cuts[idx] = cuts[nxt];
  cuts[nxt] = tmp;
  renderV6StoryboardEditor();
}

function deleteV6Cut(idx) {
  const cuts = v6DirectorState.storyboard?.cuts;
  if (!cuts || cuts.length <= 2) return;
  cuts.splice(idx, 1);
  renderV6StoryboardEditor();
}

async function openV6PhotoSwapModal(cutIdx) {
  v6DirectorState.swapCutIndex = cutIdx;
  const modal = document.getElementById("v6PhotoSwapModal");
  const hdr = document.getElementById("v6PhotoSwapTitle");
  if (hdr) hdr.textContent = `🖼️ 컷 #${cutIdx + 1} 사진 교체 (클릭 시 즉시 적용)`;
  if (modal) modal.style.display = "flex";
  await loadV6PhotoSwapResults();
}

function closeV6PhotoSwapModal() {
  const modal = document.getElementById("v6PhotoSwapModal");
  if (modal) modal.style.display = "none";
}

async function loadV6PhotoSwapResults() {
  const grid = document.getElementById("v6PhotoSwapGrid");
  if (!grid) return;
  const q = (document.getElementById("v6SwapSearchInput")?.value || "").trim();
  const room = document.getElementById("v6SwapRoomFilter")?.value || "all";
  const scope = document.getElementById("v6SwapScopeSelect")?.value || "current";
  const slugParam = scope === "current" && v6DirectorState.mode === "site" ? v6DirectorState.selectedSlug : "";

  grid.innerHTML = `<div class="text-muted" style="padding:12px;">사진 검색 중...</div>`;
  try {
    const params = new URLSearchParams({ q, room, slug: slugParam, limit: "90" });
    const res = await fetch("/api/shorts/v6/photo-library?" + params.toString());
    const data = await res.json();
    const items = data.items || [];
    if (!items.length) {
      grid.innerHTML = `<div class="text-muted" style="padding:12px;">조건에 맞는 사진이 없습니다. 범위를 [전체 51개 현장]으로 넓혀보세요.</div>`;
      return;
    }
    v6DirectorState.photoLibraryCache = items;
    grid.innerHTML = items
      .map(
        (p, i) => `
        <div onclick="applyV6SwappedPhoto(${i})" style="border:1px solid #e2e8f0; border-radius:8px; padding:6px; cursor:pointer; background:#fff;">
          <img src="${_v6Esc(p.url)}" alt="${_v6Esc(p.alt)}" loading="lazy" style="width:100%; height:110px; object-fit:cover; border-radius:6px;" />
          <div style="font-size:11px; font-weight:700; margin-top:4px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">[${_v6Esc(p.roomTag)}] ${_v6Esc(p.siteName)}</div>
          <div class="text-muted" style="font-size:10.5px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${_v6Esc(p.alt)}</div>
        </div>
      `
      )
      .join("");
  } catch (err) {
    grid.innerHTML = `<div class="alert alert-red">사진 조회 오류: ${_v6Esc(err.message)}</div>`;
  }
}

function applyV6SwappedPhoto(cacheIdx) {
  const p = v6DirectorState.photoLibraryCache[cacheIdx];
  const cIdx = v6DirectorState.swapCutIndex;
  if (!p || cIdx < 0 || !v6DirectorState.storyboard?.cuts?.[cIdx]) return;
  const cut = v6DirectorState.storyboard.cuts[cIdx];
  cut.photoId = p.photoId;
  cut.slug = p.slug;
  cut.filename = p.filename;
  cut.photoPath = p.path;
  cut.photoUrl = p.url;
  cut.photoAlt = p.alt;
  cut.roomTag = p.roomTag;
  closeV6PhotoSwapModal();
  renderV6StoryboardEditor();
}

async function renderV6StoryboardNow() {
  const sb = v6DirectorState.storyboard;
  if (!sb || !sb.cuts || !sb.cuts.length) {
    alert("먼저 [✨ 1단계: AI 스토리보드 · 사진 자동 기획]을 눌러 컷을 생성해 주세요.");
    return;
  }
  const title = (document.getElementById("v6SbTitleInput")?.value || sb.title || "").trim();
  const subtitle = (document.getElementById("v6SbSubtitleInput")?.value || sb.subtitle || "").trim();
  const description = (document.getElementById("v6SbDescInput")?.value || sb.description || "").trim();
  const formatId = document.getElementById("v6FormatSelect")?.value || sb.formatId || "insilvan_vlog";
  const voiceId = document.getElementById("v6VoiceSelect")?.value || sb.voiceId || "gemini:Kore";
  const paceId = document.getElementById("v6PaceSelect")?.value || sb.paceId || "standard";

  const btn = document.getElementById("btnV6RenderNow");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "🚀 고속 렌더링 요청 중...";
  }
  try {
    const res = await fetch("/api/shorts/v6/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: sb.mode || v6DirectorState.mode,
        slug: sb.slug || v6DirectorState.selectedSlug || "free_topic",
        formatId,
        voiceId,
        paceId,
        title,
        subtitle,
        description,
        cuts: sb.cuts,
      }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      throw new Error(d.detail || "v6 렌더링 시작 실패");
    }
    if (typeof shortsState !== "undefined") {
      shortsState.activeJobId = d.job.jobId;
    }
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`🎬 v6 스토리보드 고속 렌더링 시작 (${d.job.jobId}) — 약 1~2분 뒤 자동 미리보기됩니다!`, "green");
    }
    if (typeof renderActiveJobPanel === "function") renderActiveJobPanel(d.job);
    const logBox = document.getElementById("shortsJobStatusBox");
    if (logBox) logBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
    if (typeof pollShortsJob === "function") pollShortsJob(d.job.jobId);
  } catch (err) {
    alert("렌더링 시작 오류: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🚀 2단계: 이 스토리보드 그대로 고속 렌더링 (1~2분)";
    }
  }
}
