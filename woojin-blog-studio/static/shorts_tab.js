// ============================================================================
// 우진토탈하우징 통합관리센터 v4.1 — 🎬 숏츠 제작 · 오토파일럿 탭 (tab9)
// Strict XSS safety: every dynamic string passes through escapeHtml() or textContent.
// ============================================================================

const shortsState = {
  loadedOnce: false,
  status: null,
  projects: [],
  outputs: [],
  jobs: [],
  activeJobId: "",
  pollTimer: null,
  selectedOutputId: "",
  lastHookOptions: [],
  lastGatePreview: null,
  formats: [],
  voices: [],
  emotions: [],
  paces: [],
  engines: [],
  hiroomTopics: [],
  detail3dTopics: [],
  selectedFormatId: "insilvan_vlog",
  styleSortMode: "benchmark",
  platformFilter: "all",
  styleTableMode: false,
  sourceTab: "site",
  modalFormatId: "",
};

function openShortsStudioForSlug(slug) {
  if (typeof switchMenu === "function") {
    switchMenu("menu-marketing", "tab9");
  }
  const applySelect = () => {
    const sel = document.getElementById("shortsProjectSelect");
    if (sel && slug) {
      sel.value = slug;
      onShortsProjectSelected();
    }
    const panel = document.getElementById("shortsCreatePanel");
    if (panel) panel.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  if (!shortsState.loadedOnce) {
    loadShortsStudioAll().then(applySelect);
  } else {
    applySelect();
  }
}

async function loadShortsStudioAll() {
  shortsState.loadedOnce = true;
  if (typeof initShortsV6Director === "function") {
    initShortsV6Director();
  }
  await Promise.all([
    loadShortsStatus(),
    loadShortsProjects(),
    loadShortsOutputs(),
    loadShortsUploadQueues(),
    loadShortsJobsList(),
    loadShortsViewerReactions(),
  ]);
}

async function loadShortsStatus() {
  try {
    const res = await fetch("/api/shorts/status");
    if (!res.ok) return;
    const d = await res.json();
    shortsState.status = d;

    const env = d.environment || {};
    const ap = d.autopilot || {};
    const q = d.quota || {};
    const sf = d.safety || {};

    // 1. Autopilot card
    const apBtn = document.getElementById("btnShortsAutopilotToggle");
    const apVal = document.getElementById("shortsKpiAutopilot");
    const apSub = document.getElementById("shortsKpiAutopilotSub");
    if (apVal) apVal.textContent = ap.enabled ? "🟢 ON (자동 가동)" : "⚪ OFF (수동 대기)";
    if (apSub) apSub.textContent = ap.scheduleLabel || "매일 1일 3편 공식 API 예약";
    if (apBtn) {
      apBtn.textContent = ap.enabled ? "오토파일럿 끄기 (OFF)" : "오토파일럿 켜기 (ON)";
      apBtn.className = `btn btn-sm ${ap.enabled ? "" : "btn-primary"}`;
    }

    // 2. Today publish count
    const pubVal = document.getElementById("shortsKpiTodayPub");
    const pubSub = document.getElementById("shortsKpiTodayPubSub");
    const todayGen = Number(ap.todayGenerated || 0);
    const ytQ = Number(ap.ytQueuePending || 0);
    if (pubVal) pubVal.textContent = `${Number(ap.todayPublished || 0)} / ${Number(ap.dailyTarget || 3)}편 (생성 ${todayGen}편)`;
    if (pubSub) pubSub.textContent = ytQ > 0 ? `3h 간격 API 예약 대기 ${ytQ}편 · 비공개 6~24h 공개` : "공식 API 비공개 6~24h 예약 · 하루 최대 3편";

    // 3. FFmpeg / Uploader readiness
    const envVal = document.getElementById("shortsKpiEnv");
    const envSub = document.getElementById("shortsKpiEnvSub");
    const envBadge = document.getElementById("shortsEnvBadge");
    const readyAll = Boolean(env.ffmpegAvailable && env.autopilotScriptReady && env.uploaderScriptReady);
    if (envVal) envVal.textContent = readyAll ? "🟢 준비 완료" : "🟡 점검 필요";
    if (envSub) {
      envSub.textContent = `FFmpeg ${env.ffmpegAvailable ? "정상" : "없음"} · 유튜브 인증 ${env.youtubeUploadTokenPresent ? "완료" : "토큰 확인"}`;
    }
    if (envBadge) {
      envBadge.className = `badge ${readyAll ? "badge-GREEN" : "badge-WARN"}`;
      envBadge.textContent = sf.youtubeStatus === "active" ? "안전 가동" : sf.youtubeStatus || "점검";
    }

    // 3.5 Live Environment Pill Bar (FFmpeg / Blender / Omni V2V / YouTube Token)
    const pillsBar = document.getElementById("shortsEnvPillsBar");
    if (pillsBar) {
      const ffPill = env.ffmpegAvailable
        ? `<span class="badge badge-GREEN" title="${escapeHtml(env.ffmpegPath || "")}">✔ FFmpeg 준비</span>`
        : `<span class="badge badge-RED">✖ FFmpeg 없음</span>`;
      const blPill = env.blenderInstalled
        ? `<span class="badge badge-GREEN" title="${escapeHtml(env.blenderPath || "")}">✔ Blender 3D 준비</span>`
        : `<span class="badge badge-WARN">⚠ Blender 미설치</span>`;
      const omniPill = env.omniV2vAvailable
        ? `<span class="badge badge-GREEN">✔ Omni V2V 준비</span>`
        : `<span class="badge badge-WARN" title="클라우드 서버에는 Omni V2V가 없으므로 3D 하이브리드 선택 시 현장 실사 숏츠로 자동 전환됩니다">🔄 서버 실사 우선 (Omni 자동전환)</span>`;
      const ytPill = env.youtubeUploadTokenPresent
        ? `<span class="badge badge-GREEN">✔ 유튜브 API 토큰 정상</span>`
        : `<span class="badge badge-WARN">⚠ 유튜브 인증 필요</span>`;
      const hostTag = env.isLinuxServer
        ? `<span class="text-muted" style="margin-left:auto;">☁️ 클라우드 서버 모드 (24시간 가동)</span>`
        : `<span class="text-muted" style="margin-left:auto;">💻 로컬 PC 모드</span>`;
      pillsBar.innerHTML = `<strong>🖥️ 제작 환경:</strong> ${ffPill} ${blPill} ${omniPill} ${ytPill} ${hostTag}`;
    }

    // 4. Quota card
    const qVal = document.getElementById("shortsKpiQuota");
    const qSub = document.getElementById("shortsKpiQuotaSub");
    if (qVal) qVal.textContent = `${Number(q.videosInsertRemaining || 0)} / ${Number(q.videosInsertCap || 100)}`;
    if (qSub) qSub.textContent = `PT 기준 (${q.ptDate || "-"}) · 오늘 사용 ${Number(q.videosInsertUsed || 0)}회`;

    // 4.5 Unified duplicate guard summary
    const dg = d.duplicateGuard || {};
    const dgBadge = document.getElementById("shortsDupGuardBadge");
    const dgMeta = document.getElementById("shortsDupGuardMeta");
    if (dgBadge) {
      dgBadge.className = "badge badge-GREEN";
      dgBadge.textContent = `자동+수동 중복 차단 ON (${Number(dg.cooldownDays || 21)}일 쿨다운)`;
    }
    if (dgMeta) {
      dgMeta.textContent = `현재 21일 쿨다운 보호 현장 ${Number(dg.recentYoutubeSitesCount || 0)}곳 · 대기열 ${Number(dg.pendingQueueCount || 0)}건 · 중복 차단 ${Number(dg.blockedQueueCount || 0)}건 (실제 유튜브 DB + 대기열 + 파일 해시 대조)`;
    }

    // Populate Format / Voice / Emotion / Pace / Engine / Topic dropdowns + Visual 12-Style Gallery
    const cats = d.catalogs || {};
    shortsState.formats = cats.formats || [];
    shortsState.voices = cats.voices || [];
    shortsState.emotions = cats.emotions || [];
    shortsState.paces = cats.paces || [];
    shortsState.engines = cats.engines || [];
    shortsState.hiroomTopics = cats.hiroomTopics || [];
    shortsState.detail3dTopics = cats.detail3dTopics || [];

    const pSum = cats.platformSummary || {};
    const pfMap = {
      btnShortsPfAll: `전체 (${Number(pSum.all || shortsState.formats.length)})`,
      btnShortsPfIg: `📸 인스타 적합 (${Number(pSum.instagram || 0)})`,
      btnShortsPfYt: `📺 유튜브 적합 (${Number(pSum.youtube || 0)})`,
      btnShortsPfBoth: `🔥 둘 다 적합 (${Number(pSum.both || 0)})`,
    };
    Object.entries(pfMap).forEach(([id, txt]) => {
      const el = document.getElementById(id);
      if (el) el.textContent = txt;
    });

    const galHeading = document.getElementById("shortsStyleGalleryHeading");
    if (galHeading && shortsState.formats.length) {
      galHeading.textContent = `🎬 ${shortsState.formats.length}대 숏츠 스타일 갤러리 (3대 채널 분류 · 조회수 순 · 2.8초 실시간 미리보기)`;
    }

    _populateSelectOptions("shortsFormatSelect", shortsState.formats, (x) => `[${x.compatBadge || "⚡ 즉시"}] ${x.num} ${x.name} (${x.duration})`, "id");
    _populateSelectOptions("shortsVoiceSelect", shortsState.voices, (x) => x.name, "id");
    _populateSelectOptions("shortsEmotionSelect", shortsState.emotions, (x) => x.name, "id");
    _populateSelectOptions("shortsPaceSelect", shortsState.paces, (x) => x.name, "id");
    _populateSelectOptions("shortsEngineSelect", shortsState.engines, (x) => x.name, "id");
    _populateSelectOptions("shortsHiroomSelect", shortsState.hiroomTopics, (x) => x.title, "id");
    _populateSelectOptions("shortsDetail3dSelect", shortsState.detail3dTopics, (x) => x.title, "id");

    // Ensure safe default format (insilvan_vlog) is selected on initial load instead of 3D-only rank 1
    const fmtSel = document.getElementById("shortsFormatSelect");
    if (fmtSel && !fmtSel.dataset.userTouched) {
      if (shortsState.formats.some((x) => x.id === shortsState.selectedFormatId)) {
        fmtSel.value = shortsState.selectedFormatId;
      }
      _updateShortsFormatCompatHint(fmtSel.value);
    }
    renderShortsStyleGallery();

    // Quality Gate & Safety Audit Log Table
    const auditTbody = document.getElementById("shortsGateLogsTbody");
    if (auditTbody) {
      const logs = sf.auditLog || [];
      if (!logs.length) {
        setEmptyTableRow(auditTbody, 4, "아직 기록된 품질 게이트·업로드 안전 이력이 없습니다.");
      } else {
        auditTbody.innerHTML = logs
          .slice(0, 20)
          .map((lg) => {
            const isWarn = /pause|block|kill|error/i.test(lg.event || "");
            const bCls = isWarn ? "badge-RED" : "badge-GREEN";
            return `
              <tr>
                <td class="text-muted" style="white-space:nowrap;">${escapeHtml(lg.timestamp || "-")}</td>
                <td><span class="badge">${escapeHtml(lg.platform || "youtube")}</span></td>
                <td><span class="badge ${bCls}">${escapeHtml(lg.event || "-")}</span></td>
                <td>${escapeHtml(lg.detail || "-")}</td>
              </tr>
            `;
          })
          .join("");
      }
    }
  } catch (e) {
    console.error("Shorts status load error:", e);
  }
}

function _populateSelectOptions(elId, items, labelFn, valueKey) {
  const sel = document.getElementById(elId);
  if (!sel || sel.options.length > 0) return;
  sel.innerHTML = items
    .map((it) => `<option value="${escapeHtml(it[valueKey])}">${escapeHtml(labelFn(it))}</option>`)
    .join("");
}

function _rankMedalLabel(rank) {
  if (rank === 1) return "🏆 1위";
  if (rank === 2) return "🥈 2위";
  if (rank === 3) return "🥉 3위";
  return `${rank}위`;
}

function _platformBadgeClass(platformFit) {
  if (platformFit === "instagram") return "badge-IG";
  if (platformFit === "youtube") return "badge-YT";
  return "badge-BOTH";
}

function setShortsPlatformFilter(pf) {
  shortsState.platformFilter = pf || "all";
  document.querySelectorAll("[data-shorts-pf]").forEach((b) => {
    b.classList.toggle("active", b.dataset.shortsPf === shortsState.platformFilter);
  });
  renderShortsStyleGallery();
}

function _getSortedShortsFormats() {
  let arr = (shortsState.formats || []).slice();
  if (shortsState.platformFilter && shortsState.platformFilter !== "all") {
    arr = arr.filter((x) => x.platformFit === shortsState.platformFilter);
  }
  if (shortsState.styleSortMode === "woojin") {
    arr.sort((a, b) => (Number(b.woojinViews || 0) - Number(a.woojinViews || 0)) || (Number(b.benchmarkViews || 0) - Number(a.benchmarkViews || 0)));
  } else {
    arr.sort((a, b) => Number(b.benchmarkViews || 0) - Number(a.benchmarkViews || 0));
  }
  return arr;
}

function setShortsStyleSort(mode) {
  shortsState.styleSortMode = mode === "woojin" ? "woojin" : "benchmark";
  const b1 = document.getElementById("btnShortsSortBench");
  const b2 = document.getElementById("btnShortsSortWoojin");
  if (b1) b1.classList.toggle("active", shortsState.styleSortMode === "benchmark");
  if (b2) b2.classList.toggle("active", shortsState.styleSortMode === "woojin");
  renderShortsStyleGallery();
}

function toggleShortsStyleView() {
  shortsState.styleTableMode = !shortsState.styleTableMode;
  const grid = document.getElementById("shortsStyleCardsGrid");
  const tbl = document.getElementById("shortsStyleTableWrap");
  const btn = document.getElementById("btnShortsViewToggle");
  if (grid) grid.style.display = shortsState.styleTableMode ? "none" : "grid";
  if (tbl) tbl.style.display = shortsState.styleTableMode ? "block" : "none";
  if (btn) {
    btn.classList.toggle("active", shortsState.styleTableMode);
    btn.textContent = shortsState.styleTableMode ? "🎞️ 카드 갤러리 보기" : "📊 12대 비교표 보기";
  }
}

function renderShortsStyleGallery() {
  const grid = document.getElementById("shortsStyleCardsGrid");
  const tbody = document.getElementById("shortsStyleTableTbody");
  if (!grid || !shortsState.formats.length) return;
  const sorted = _getSortedShortsFormats();

  grid.innerHTML = sorted
    .map((f, idx) => {
      const dispRank = idx + 1;
      const isSel = f.id === shortsState.selectedFormatId;
      const woojinStr = Number(f.woojinViews || 0) > 0 ? ` · 우리 ${Number(f.woojinViews).toLocaleString()}회` : "";
      const chCls = _platformBadgeClass(f.platformFit);
      const compatCls = f.serverReady ? "badge-GREEN" : "badge-WARN";
      const compatTag = f.compatBadge ? `<span class="badge ${compatCls}" title="${escapeHtml(f.compatNote || "")}">${escapeHtml(f.compatBadge)}</span>` : "";
      const apTag = f.autopilot ? `<span class="badge badge-WHITE">자동생성</span>` : "";
      const vidHtml = f.previewUrl
        ? `<video src="${safeUrl(f.previewUrl)}" autoplay muted loop playsinline preload="metadata"></video>`
        : `<div class="shorts-thumb-empty" style="width:100%;height:100%;">2초</div>`;
      return `
        <div class="shorts-style-card ${isSel ? "selected" : ""}" onclick="selectShortsStyleCard('${escapeHtml(f.id)}')">
          <div class="shorts-style-vid-wrap">
            ${vidHtml}
            <button type="button" class="shorts-style-zoom-btn" onclick="openShortsStyleModal('${escapeHtml(f.id)}', event)">🔍</button>
          </div>
          <div class="shorts-style-body">
            <div style="display:flex; gap:4px; flex-wrap:wrap; margin-bottom:4px;">
              <span class="badge badge-WARN">${escapeHtml(_rankMedalLabel(dispRank))}</span>
              <span class="badge">${escapeHtml(f.num)}</span>
              <span class="badge ${chCls}">${escapeHtml(f.badge)}</span>
              ${compatTag}
              ${apTag}
            </div>
            <div class="shorts-style-title">${escapeHtml(f.name)}</div>
            <div class="shorts-style-views">🔥 ${escapeHtml(f.benchmarkLabel || "")}${escapeHtml(woojinStr)}</div>
            <div class="shorts-style-desc">${escapeHtml(f.platformReason || f.summary || "")}</div>
            <div class="shorts-style-up">✨ ${escapeHtml(f.upgradeNote || "")}</div>
          </div>
        </div>
      `;
    })
    .join("");

  if (tbody) {
    tbody.innerHTML = sorted
      .map((f, idx) => {
        const dispRank = idx + 1;
        const woojinStr = Number(f.woojinViews || 0) > 0 ? `<div style="color:#15803d;font-size:12px;">@인실반 ${Number(f.woojinViews).toLocaleString()}회</div>` : "";
        const chCls = _platformBadgeClass(f.platformFit);
        const vidHtml = f.previewUrl
          ? `<video class="shorts-style-tbl-vid" src="${safeUrl(f.previewUrl)}" autoplay muted loop playsinline onclick="openShortsStyleModal('${escapeHtml(f.id)}', event)"></video>`
          : "-";
        return `
          <tr style="cursor:pointer;" onclick="selectShortsStyleCard('${escapeHtml(f.id)}')">
            <td><span class="badge badge-WARN">${escapeHtml(_rankMedalLabel(dispRank))}</span><div class="text-muted">${escapeHtml(f.num)}</div></td>
            <td>${vidHtml}</td>
            <td><strong>${escapeHtml(f.name)}</strong><div class="text-muted">${escapeHtml(f.duration || "")}${f.autopilot ? " · 자동생성" : ""}</div></td>
            <td><strong style="color:#9a5b13;">${escapeHtml(f.benchmarkLabel || "")}</strong>${woojinStr}</td>
            <td><span class="badge ${chCls}">${escapeHtml(f.platformLabel || f.badge)}</span><div class="text-muted" style="font-size:11.5px;margin-top:3px;">${escapeHtml(f.platformReason || "")}</div></td>
            <td><div style="color:#15803d;font-size:12px;">✨ ${escapeHtml(f.upgradeNote || "")}</div><div class="text-muted">${escapeHtml(f.bestFor || "")}</div></td>
          </tr>
        `;
      })
      .join("");
  }
}

function _updateShortsFormatCompatHint(formatId) {
  const hint = document.getElementById("shortsTabFormatCompatHint");
  if (!hint) return;
  const f = shortsState.formats.find((x) => x.id === formatId);
  if (!f) {
    hint.textContent = "⚡ 선택한 스타일의 서버 호환 상태가 여기에 표시됩니다.";
    return;
  }
  const badge = f.compatBadge || "⚡ 즉시 제작";
  const note = f.compatNote || f.summary || "";
  hint.style.background = f.serverReady ? "#f0fdf4" : "#fffbeb";
  hint.style.borderColor = f.serverReady ? "#bbf7d0" : "#fde68a";
  hint.style.color = f.serverReady ? "#166534" : "#92400e";
  hint.textContent = `${badge} — ${note}`;
}

function selectShortsStyleCard(formatId) {
  const f = shortsState.formats.find((x) => x.id === formatId);
  if (!f) return;
  shortsState.selectedFormatId = f.id;
  const fmtSel = document.getElementById("shortsFormatSelect");
  if (fmtSel) fmtSel.dataset.userTouched = "1";
  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el && val) el.value = val;
  };
  setVal("shortsFormatSelect", f.id);
  setVal("shortsVoiceSelect", f.defaultVoice);
  setVal("shortsEmotionSelect", f.defaultEmotion || "auto");
  setVal("shortsPaceSelect", f.defaultPace || "standard");
  setVal("shortsEngineSelect", f.defaultEngine);
  if (f.defaultSource) {
    const btn = document.querySelector(`[data-shorts-src="${f.defaultSource}"]`);
    setShortsSourceTab(f.defaultSource, btn);
  }
  _updateShortsFormatCompatHint(f.id);
  renderShortsStyleGallery();
  showGlobalBanner(`🎬 [${f.num} ${f.name}] 스타일과 추천 목소리·감정·속도가 자동 세팅되었습니다.`, "green");
  const panel = document.getElementById("shortsCreatePanel");
  if (panel) panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function quickOneClickShortsPreset(presetKey) {
  if (presetKey === "physics_3d_loop") {
    if (typeof switchTab === "function") switchTab("tab13");
    if (typeof load3dStudioTab === "function") load3dStudioTab(true);
    showGlobalBanner("🧊 3D 영상 스튜디오로 이동했습니다. [🚀 토큰 0원 로컬 3D 렌더링 시작]을 누르면 바로 제작됩니다.", "green");
    return;
  }
  const presets = {
    recommended_vlog: {
      label: "⚡ 추천 현장 1편 바로 제작 (인실반 브이로그)",
      formatId: "insilvan_vlog",
      voiceId: "gemini:Kore",
      emotionId: "bright_vlog",
      paceId: "snappy",
    },
    fast_list_tips: {
      label: "🔥 초고속 꿀템 리스트 (58만형)",
      formatId: "fast_list_tips",
      voiceId: "gemini:Kore",
      emotionId: "bright_vlog",
      paceId: "turbo",
    },
    regret_top2: {
      label: "😤 구축 후회 TOP 2 (902만형)",
      formatId: "regret_top2_hook",
      voiceId: "gemini:Kore",
      emotionId: "empathy_advice",
      paceId: "snappy",
    },
    luxury_macro_16s: {
      label: "✨ 16초 하이엔드 무자막 (987만형)",
      formatId: "luxury_detail_macro_16s",
      voiceId: "none:bgm",
      emotionId: "luxury_architect",
      paceId: "snappy",
    },
  };
  const p = presets[presetKey];
  if (!p) return;

  // Ensure a non-cooldown recommended project is selected
  const sel = document.getElementById("shortsProjectSelect");
  if (sel) {
    const curSlug = (sel.value || "").trim();
    const curProj = shortsState.projects.find((x) => x.slug === curSlug);
    if (!curSlug || (curProj && curProj.cooldownBlocked)) {
      const best = shortsState.projects.find((x) => !x.cooldownBlocked && Number(x.photoCount || 0) > 0) || shortsState.projects[0];
      if (best) {
        sel.value = best.slug;
        onShortsProjectSelected();
      }
    }
  }
  const setVal = (id, val) => { const el = document.getElementById(id); if (el && val) el.value = val; };
  shortsState.selectedFormatId = p.formatId;
  setVal("shortsFormatSelect", p.formatId);
  setVal("shortsVoiceSelect", p.voiceId);
  setVal("shortsEmotionSelect", p.emotionId);
  setVal("shortsPaceSelect", p.paceId);
  setShortsSourceTab("site", document.querySelector('[data-shorts-src="site"]'));
  _updateShortsFormatCompatHint(p.formatId);
  renderShortsStyleGallery();

  await runShortsRender("single", false);
}

function onShortsFormatSelectChanged() {
  const val = document.getElementById("shortsFormatSelect")?.value || "";
  if (val) selectShortsStyleCard(val);
}

function setShortsSourceTab(tab, btnEl) {
  shortsState.sourceTab = tab;
  document.querySelectorAll("[data-shorts-src]").forEach((b) => b.classList.toggle("active", b.dataset.shortsSrc === tab));
  const map = { site: "shortsSrcSiteBox", hiroom: "shortsSrcHiroomBox", detail3d: "shortsSrcDetail3dBox" };
  Object.entries(map).forEach(([k, id]) => {
    const el = document.getElementById(id);
    if (el) el.style.display = k === tab ? "block" : "none";
  });
}

function openShortsStyleModal(formatId, ev) {
  if (ev) ev.stopPropagation();
  const f = shortsState.formats.find((x) => x.id === formatId);
  if (!f) return;
  shortsState.modalFormatId = f.id;
  const modal = document.getElementById("shortsStyleModal");
  const vid = document.getElementById("shortsStyleModalVideo");
  if (vid && f.previewUrl) vid.src = f.previewUrl;
  const setTxt = (id, txt) => { const el = document.getElementById(id); if (el) el.textContent = txt; };
  const rankBadge = document.getElementById("shortsStyleModalRank");
  if (rankBadge) rankBadge.className = `badge ${_platformBadgeClass(f.platformFit)}`;
  setTxt("shortsStyleModalRank", `${_rankMedalLabel(f.rank)} · ${f.num} · ${f.platformLabel || f.badge}`);
  setTxt("shortsStyleModalTitle", f.name);
  setTxt("shortsStyleModalViews", `🔥 ${f.benchmarkLabel || ""}` + (f.woojinViews ? ` · @인실반 ${Number(f.woojinViews).toLocaleString()}회` : ""));
  setTxt("shortsStyleModalSummary", `${f.platformReason ? "[" + f.platformReason + "] " : ""}${f.summary || ""}`);
  setTxt("shortsStyleModalUpgrade", `✨ ${f.upgradeNote || ""}`);
  if (modal) modal.style.display = "flex";
}

function closeShortsStyleModal() {
  const modal = document.getElementById("shortsStyleModal");
  if (modal) modal.style.display = "none";
}

function applyShortsStyleFromModal() {
  if (shortsState.modalFormatId) selectShortsStyleCard(shortsState.modalFormatId);
  closeShortsStyleModal();
}

function copyShortsAntigravityPrompt() {
  const fId = document.getElementById("shortsFormatSelect")?.value || shortsState.selectedFormatId;
  const f = shortsState.formats.find((x) => x.id === fId) || { num: "", name: fId, id: fId, rank: "-" };
  const getSelText = (id) => {
    const el = document.getElementById(id);
    return el && el.selectedOptions && el.selectedOptions[0] ? el.selectedOptions[0].textContent : "";
  };
  let srcDesc = "";
  if (shortsState.sourceTab === "site") {
    srcDesc = `우리 시공 현장 — ${getSelText("shortsProjectSelect")}`;
  } else if (shortsState.sourceTab === "hiroom") {
    const custom = (document.getElementById("shortsHiroomCustom")?.value || "").trim();
    srcDesc = custom ? `공감·하자경고·썰(직접입력) — ${custom}` : getSelText("shortsHiroomSelect");
  } else {
    const custom = (document.getElementById("shortsDetail3dCustom")?.value || "").trim();
    srcDesc = custom ? `3D 시공 단면(직접입력) — ${custom}` : getSelText("shortsDetail3dSelect");
  }
  const titleVal = (document.getElementById("shortsTitleInput")?.value || "").trim();
  const lines = [
    "[우진토탈하우징 숏츠 제작 요청 — 통합관리센터]",
    `1. 포맷/소재: ${_rankMedalLabel(f.rank)} ${f.num} ${f.name} (${f.id})`,
    `2. 채널 적합도: ${f.platformLabel || f.badge || ""}${f.platformReason ? " — " + f.platformReason : ""}`,
    `3. 목소리: ${getSelText("shortsVoiceSelect")}`,
    `4. 목소리 감정/말투: ${getSelText("shortsEmotionSelect")}`,
    `5. 영상 속도/호흡: ${getSelText("shortsPaceSelect")}`,
    `6. 영상 렌더링 방식: ${getSelText("shortsEngineSelect")}`,
    `7. 콘텐츠 소스: ${srcDesc}`,
    "🛡️ 안전 운영 규칙: SNS Automation Safety Rules v2026.12 (공식 API 전용 · 비공개 6~24h 예약 · 지터 · AI 고지)",
  ];
  if (titleVal) lines.push(`※ 희망 제목: ${titleVal}`);
  copyTextSafe(lines.join("\n"), "안티그래비티 요청문이 복사되었습니다! 채팅창에 그대로 붙여넣으세요.");
}

async function loadShortsProjects() {
  try {
    const res = await fetch("/api/shorts/projects");
    if (!res.ok) return;
    const d = await res.json();
    shortsState.projects = d.projects || [];

    const meta = document.getElementById("shortsProjectsMeta");
    if (meta) {
      const sf = d.sourceFolder || {};
      meta.textContent = `전체 ${Number(d.totalProjects || 0)}개 현장 · 🟢블로그 인기글 미제작 추천 ${Number(d.recommendedCount || 0)}곳 · D:\\숏츠 원본 ${Number(sf.rawMp4Count || 0)}개`;
    }

    const sel = document.getElementById("shortsProjectSelect");
    if (sel) {
      const prev = sel.value;
      sel.innerHTML =
        `<option value="">숏츠로 제작할 시공 현장을 선택하세요...</option>` +
        shortsState.projects
          .map((p) => {
            const tag = p.cooldownBlocked
              ? "🔒 [21일 중복차단] "
              : p.recommendedPriority
              ? "★ [블로그🟢·쇼츠미제작] "
              : p.youtubeVideoCount === 0
              ? "[미제작] "
              : `[유튜브 ${p.youtubeVideoCount}편] `;
            const label = `${tag}${p.siteName} (${p.location || "-"} · 사진 ${Number(p.photoCount || 0)}장)`;
            return `<option value="${escapeHtml(p.slug)}">${escapeHtml(label)}</option>`;
          })
          .join("");
      if (prev) sel.value = prev;
      else if (shortsState.projects.length) {
        sel.value = shortsState.projects[0].slug;
        onShortsProjectSelected();
      }
    }
  } catch (e) {
    console.error("Shorts projects load error:", e);
  }
}

function onShortsProjectSelected() {
  const slug = (document.getElementById("shortsProjectSelect")?.value || "").trim();
  const p = shortsState.projects.find((x) => x.slug === slug);
  const infoEl = document.getElementById("shortsSelectedProjectInfo");
  if (!infoEl) return;
  if (!p) {
    infoEl.textContent = "현장을 선택하면 사진 수, 블로그 순위, 유튜브 제작 여부가 표시됩니다.";
    return;
  }
  const cd = p.cooldownInfo;
  const badge = p.cooldownBlocked
    ? `🔴 21일 중복 차단 중 (${cd?.date || "최근"} 업로드됨 · ${cd?.videoId || cd?.source || "기존 영상"})`
    : p.recommendedPriority
    ? "🟢 쇼츠 제작 1순위 (블로그 인기글 · 유튜브 0편)"
    : p.youtubeVideoCount === 0
    ? "🟡 유튜브 미제작 현장"
    : `유튜브 ${p.youtubeVideoCount}편 (${Number(p.youtubeViews || 0).toLocaleString()}회)`;
  infoEl.textContent = `${badge} · 사진 ${Number(p.photoCount || 0)}장 · ${p.location || "-"} · ${p.area || "-"}`;

  // Auto-fill clean starter title if title box is empty
  const titleIn = document.getElementById("shortsTitleInput");
  const descIn = document.getElementById("shortsDescInput");
  if (titleIn && !titleIn.value.trim()) {
    titleIn.value = `${p.siteName} 인테리어 시공 전후 디테일 #shorts`;
  }
  if (descIn && !descIn.value.trim()) {
    descIn.value = `${p.location || "부산"} ${p.siteName} (${p.area || "실준공 사례"}) 현장 시공 디테일을 60초 쇼츠로 정리했습니다.\n\n#부산인테리어 #우진토탈하우징 #인실반`;
  }
}

async function fetchGeminiHooksForShorts() {
  const slug = (document.getElementById("shortsProjectSelect")?.value || "").trim();
  const box = document.getElementById("shortsHooksSuggestBox");
  const btn = document.getElementById("btnShortsFetchHooks");
  if (!box) return;
  if (!slug) {
    box.style.display = "block";
    setPlainAlert(box, "먼저 제작할 시공 현장을 선택해 주세요.", "alert alert-yellow");
    return;
  }
  box.style.display = "block";
  setPlainAlert(box, "선택한 현장 데이터로 Gemini 후킹 제목 3안과 3초 대본을 불러오는 중입니다...", "alert");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/ai/hooks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_slug: slug, platform: "youtube" }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      setPlainAlert(box, d.detail || "후킹 제목 불러오기 실패", "alert alert-red");
      return;
    }
    const r = d.result || {};
    shortsState.lastHookOptions = r.options || [];
    const footer = r.conversionFooter || "";
    const tags = (r.hashtags || []).map((t) => `#${t}`).join(" ");
    shortsState.lastHooksFooter = `${footer}\n\n${tags}`.trim();

    box.innerHTML = `
      <div class="alert ${d.aiUsed ? "alert-green" : "alert-yellow"}" style="margin-bottom:8px;">
        ${escapeHtml(d.notice || "")} — 아래 3안 중 마음에 드는 카드의 <strong>[제목·설명 적용]</strong>을 누르세요.
      </div>
      <div class="grid grid-3">
        ${shortsState.lastHookOptions
          .map(
            (o, idx) => `
          <div class="card">
            <div class="flex-between mb-12">
              <span class="badge badge-LOCK">${idx + 1}안 · ${escapeHtml(o.angle)}</span>
              <button type="button" class="btn btn-primary btn-sm" style="min-height:30px;padding:3px 8px;font-size:12px;" onclick="applyShortsHookOption(${idx})">제목·설명 적용</button>
            </div>
            <div style="font-weight:700; margin-bottom:6px;">${escapeHtml(o.title)}</div>
            <div class="text-muted"><strong>3초 훅:</strong> ${escapeHtml(o.hook_3sec)}</div>
          </div>
        `
          )
          .join("")}
      </div>
    `;
  } catch (e) {
    setPlainAlert(box, `후킹 제목 불러오기 오류: ${e.message}`, "alert alert-red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function applyShortsHookOption(idx) {
  const opt = shortsState.lastHookOptions[idx];
  if (!opt) return;
  const titleIn = document.getElementById("shortsTitleInput");
  const descIn = document.getElementById("shortsDescInput");
  if (titleIn) titleIn.value = opt.title || "";
  if (descIn) {
    const outline = (opt.body_outline || []).map((x) => `· ${x}`).join("\n");
    descIn.value = `${opt.hook_3sec || ""}\n\n${outline}\n\n${shortsState.lastHooksFooter || ""}`.trim();
  }
  runShortsQualityGatePreview();
}

async function runShortsQualityGatePreview() {
  const slug = (document.getElementById("shortsProjectSelect")?.value || "").trim();
  const title = (document.getElementById("shortsTitleInput")?.value || "").trim();
  const description = (document.getElementById("shortsDescInput")?.value || "").trim();
  const box = document.getElementById("shortsGatePreviewBox");
  if (!box) return;
  if (!title) {
    box.style.display = "block";
    setPlainAlert(box, "품질 게이트를 확인할 쇼츠 제목을 먼저 입력하세요.", "alert alert-yellow");
    return;
  }
  box.style.display = "block";
  const [res, dupRes] = await Promise.all([
    fetch("/api/shorts/preview-gate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, description, project_slug: slug }),
    }),
    fetch("/api/shorts/duplicate-check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "youtube", project_slug: slug, title, description }),
    }),
  ]);
  const d = await res.json();
  const dup = dupRes.ok ? await dupRes.json() : { blocked: false, reason: "" };
  shortsState.lastGatePreview = d;

  const vCls = d.verdict === "GREEN" ? "PASS" : d.verdict === "YELLOW" ? "WARN" : "FAIL";
  const vLbl = d.verdict === "GREEN" ? "🟢 품질 게이트 통과 (즉시 발행 가능)" : d.verdict === "YELLOW" ? "🟡 보완 권장 항목 확인" : "🔴 수정 필요";
  const fixes = (d.typoFixes || []).concat((d.legacyRemoved || []).map((x) => `구 표현 제거: ${x}`));
  const warns = d.warnings || [];
  const dupHtml = dup.blocked
    ? `<div class="alert alert-red" style="margin-bottom:8px;"><strong>🚫 중복 업로드 차단 감지:</strong> ${escapeHtml(dup.reason || "이미 업로드된 현장/영상입니다.")}</div>`
    : dup.severity === "warning"
    ? `<div class="alert alert-yellow" style="margin-bottom:8px;"><strong>⚠️ 과거 업로드 이력 참고:</strong> ${escapeHtml(dup.reason || "")}</div>`
    : `<div class="alert alert-green" style="margin-bottom:8px;"><strong>🟢 중복 검사 통과:</strong> 최근 21일 내 동일 현장·동일 영상 업로드 이력 없음</div>`;

  box.innerHTML = `
    ${dupHtml}
    <div class="verdict-banner ${vCls}">
      <div class="verdict-headline">
        <span>${vLbl}</span>
        <span>해시태그 ${(d.hashtags || []).length} / ${Number(d.maxHashtags || 5)}개</span>
      </div>
      <div class="verdict-rx">${escapeHtml(fixes.length ? "자동 보정 완료: " + fixes.join(" · ") : "7대 오타 0건 · 공식 전환 블록(UTM·051-311-0141·영업시간) 자동 보장됨")}</div>
    </div>
    ${warns.length ? `<div class="alert alert-yellow">${warns.map((w) => `<div>⚠️ ${escapeHtml(w)}</div>`).join("")}</div>` : ""}
    <div class="flex-between mb-12">
      <strong>최종 적용 제목 · 설명란 미리보기</strong>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button type="button" class="btn btn-sm" onclick="applyGatePreviewToInputs()">보정본 입력칸에 적용</button>
        <button type="button" class="btn btn-sm" onclick="copyTextSafe((shortsState.lastGatePreview?.title || '') + '\\n\\n' + (shortsState.lastGatePreview?.description || ''), '품질 게이트 통과 제목·설명란이 복사되었습니다.')">복사</button>
      </div>
    </div>
    <div class="code-block" style="padding:8px 10px; background:#f8f7f4; border:1px solid #e5e3dd; font-weight:700;">${escapeHtml(d.title || "")}</div>
    <pre class="code-block" style="max-height:200px; overflow-y:auto;">${escapeHtml(d.description || "")}</pre>
  `;
}

function applyGatePreviewToInputs() {
  const g = shortsState.lastGatePreview;
  if (!g) return;
  const t = document.getElementById("shortsTitleInput");
  const d = document.getElementById("shortsDescInput");
  if (t && g.title) t.value = g.title;
  if (d && g.description) d.value = g.description;
  showGlobalBanner("✔ 7대 오타 교정 및 공식 전환 블록이 반영된 제목·설명란을 적용했습니다.", "green");
}

async function runShortsRender(mode = "single", autoUpload = false) {
  const slug = (document.getElementById("shortsProjectSelect")?.value || "").trim();
  const format_id = document.getElementById("shortsFormatSelect")?.value || "insilvan_vlog";
  const voice_id = document.getElementById("shortsVoiceSelect")?.value || "gemini:Kore";
  const emotion_id = document.getElementById("shortsEmotionSelect")?.value || "auto";
  const pace_id = document.getElementById("shortsPaceSelect")?.value || "standard";
  const platform_target = document.getElementById("shortsAutopilotPlatformTarget")?.value || "all";
  const custom_title = (document.getElementById("shortsTitleInput")?.value || "").trim();
  const custom_description = (document.getElementById("shortsDescInput")?.value || "").trim();

  if (mode === "single" && !slug && format_id !== "physics_ab_3d_loop") {
    const best = shortsState.projects.find((x) => !x.cooldownBlocked && Number(x.photoCount || 0) > 0) || shortsState.projects[0];
    if (best) {
      const sel = document.getElementById("shortsProjectSelect");
      if (sel) {
        sel.value = best.slug;
        onShortsProjectSelected();
      }
    }
  }
  const effSlug = (document.getElementById("shortsProjectSelect")?.value || slug || "").trim();
  const targetDescMap = {
    all: "🏆 @인실반 실측 조회수 TOP 3 포맷 순",
    balanced: "3채널 균형 편성 (📸 인스타 1편 + 📺 유튜브 1편 + 🔥 모두 1편)",
    instagram: "📸 인스타 적합 위주 3편",
    youtube: "📺 유튜브 적합 위주 3편",
    both: "🔥 유튜브+인스타 모두 적합 위주 3편",
  };
  const msg = mode === "views_rank_pack"
    ? `[${targetDescMap[platform_target] || platform_target}] 조회수순 3편 생성 + 공식 API 안전 예약(1편 즉시 비공개 예약 · 2~3편 3시간 간격 자동 큐)을 실행할까요?`
    : mode === "random_pack"
    ? `[${targetDescMap[platform_target] || platform_target}] 서로 다른 3개 현장 자동 생성을 백그라운드로 시작할까요?`
    : `선택한 현장(${effSlug || "추천 1순위 자동"}) × [${format_id}] 쇼츠 렌더링을 시작할까요?`;
  if (!confirm(msg)) return;

  const res = await fetch("/api/shorts/render", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project_slug: effSlug,
      format_id,
      voice_id,
      emotion_id,
      pace_id,
      mode,
      platform_target,
      count: mode === "single" ? 1 : 3,
      auto_upload: Boolean(autoUpload),
      custom_title,
      custom_description,
    }),
  });
  const d = await res.json();
  if (!res.ok || !d.ok) {
    const errMsg = typeof d.detail === "object" ? (d.detail.message || JSON.stringify(d.detail)) : (d.detail || "숏츠 생성 시작 실패");
    alert(errMsg);
    return;
  }
  shortsState.activeJobId = d.job.jobId;
  if (d.job.routedFrom && d.job.routeReason) {
    showGlobalBanner(`🔄 [자동 전환] ${d.job.routeReason} (작업 ${d.job.jobId} 시작됨)`, "yellow");
  } else {
    showGlobalBanner(`🎬 숏츠 생성 작업(${d.job.jobId})을 시작했습니다. 완료 시 미리보기 플레이어에 자동 표시됩니다.`, "green");
  }
  renderActiveJobPanel(d.job);
  const logBox = document.getElementById("shortsJobStatusBox");
  if (logBox) logBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
  pollShortsJob(d.job.jobId);
  loadShortsStatus();
}

async function runLongform5MinRender(defaultQuery = "더룸") {
  const voice_id = document.getElementById("shortsVoiceSelect")?.value || "gemini:Kore";
  if (
    !confirm(
      `[${defaultQuery}] 주제로 통합관리센터 블로그 게시글 + 구글 드라이브 자료를 취합해 16:9 Full HD 5분 롱폼 영상을 생성할까요?`
    )
  ) {
    return;
  }
  const res = await fetch("/api/shorts/longform/render", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: defaultQuery,
      voice_id,
      target_duration_sec: 300,
    }),
  });
  const d = await res.json();
  if (!res.ok || !d.ok) {
    alert(d.detail || "5분 롱폼 영상 생성 시작 실패");
    return;
  }
  shortsState.activeJobId = d.job.jobId;
  showGlobalBanner(`🎞️ 5분 롱폼 영상 생성(${d.job.jobId})이 시작되었습니다. 완료 시 결과물 보관함에서 바로 미리보기할 수 있습니다.`, "green");
  renderActiveJobPanel(d.job);
  pollShortsJob(d.job.jobId);
}

async function loadShortsViewerReactions() {
  const trBody = document.getElementById("shortsTrackedReactionsTbody");
  const fpBody = document.getElementById("shortsFormatPerfTbody");
  const cntBadge = document.getElementById("shortsTrackedCountBadge");
  const syncMeta = document.getElementById("shortsReactionsSyncMeta");
  if (!trBody && !fpBody) return;
  try {
    const res = await fetch("/api/shorts/reactions");
    if (!res.ok) return;
    const d = await res.json();
    const tracked = d.trackedVideos || [];
    const perf = d.formatPerformance || [];
    if (cntBadge) cntBadge.textContent = `${tracked.length}편`;
    if (syncMeta) {
      const ts = d.syncedAt ? String(d.syncedAt).slice(0, 16).replace("T", " ") : "미수집";
      syncMeta.textContent = `최근 반영: ${ts} · 채널 쇼츠 ${Number(d.channelShortsCount || 0)}편 누적 ${Number(d.totalChannelShortsViews || 0).toLocaleString()}회`;
    }
    if (trBody) {
      if (!tracked.length) {
        setEmptyTableRow(trBody, 4, "오늘(2026-12-26) 이후 생성된 영상이 아직 없습니다. [🔥 조회수순 3편 생성 + API 안전 예약]을 실행해 주세요.");
      } else {
        trBody.innerHTML = tracked
          .map((v) => {
            const stCls = v.uploadStatus === "scheduled_private" ? "badge-GREEN" : v.uploadStatus === "queued_3h_spacing" ? "badge-WARN" : "badge";
            const linkHtml = v.youtubeUrl
              ? `<a href="${safeUrl(v.youtubeUrl)}" target="_blank" rel="noopener noreferrer" style="font-size:12px;text-decoration:underline;">YouTube 확인 ↗</a>`
              : "";
            const deltaStr = Number(v.viewsDelta || 0) > 0 ? ` (+${Number(v.viewsDelta).toLocaleString()})` : "";
            return `
              <tr>
                <td><span class="badge badge-WARN">${v.viewsRank ? `${v.viewsRank}위` : "-"}</span><div class="text-muted">${escapeHtml(v.date || "-")}</div></td>
                <td><strong>${escapeHtml(v.title || v.slug)}</strong><div class="text-muted">${escapeHtml(v.formatName || v.format)} · ${escapeHtml(v.voiceLabel || "")}</div></td>
                <td><span class="badge ${stCls}">${escapeHtml(v.uploadLabel || v.uploadStatus)}</span><div>${linkHtml}</div></td>
                <td><strong>${Number(v.views || 0).toLocaleString()}회${escapeHtml(deltaStr)}</strong><div class="text-muted">👍 ${Number(v.likes || 0)} · 💬 ${Number(v.comments || 0)} · 문의 ${Number(v.inquiryComments || 0)}</div></td>
              </tr>
            `;
          })
          .join("");
      }
    }
    if (fpBody) {
      if (!perf.length) {
        setEmptyTableRow(fpBody, 4, "실측 조회수 데이터가 아직 없습니다.");
      } else {
        fpBody.innerHTML = perf
          .map((fp) => {
            const dStr = Number(fp.viewsDelta || 0) > 0 ? ` (+${Number(fp.viewsDelta).toLocaleString()})` : "";
            return `
              <tr>
                <td><span class="badge badge-GREEN">${Number(fp.liveViewsRank || 0)}위</span></td>
                <td><strong>${escapeHtml(fp.formatName || fp.format)}</strong><div class="text-muted">${Number(fp.videoCount || 0)}편 실측</div></td>
                <td><strong>${Number(fp.maxViews || 0).toLocaleString()}회${escapeHtml(dStr)}</strong><div class="text-muted">평균 ${Number(fp.avgViews || 0).toLocaleString()}회</div></td>
                <td>👍 ${Number(fp.likes || 0)} · 💬 ${Number(fp.comments || 0)}<div class="text-muted">반응점수 ${Number(fp.engagementScore || 0)}</div></td>
              </tr>
            `;
          })
          .join("");
      }
    }
  } catch (e) {
    console.error("Shorts viewer reactions load error:", e);
  }
}

async function syncShortsViewerReactionsNow() {
  const btn = document.getElementById("btnShortsSyncReactions");
  if (btn) btn.disabled = true;
  try {
    showGlobalBanner("📊 @인실반 유튜브 실시간 시청자 반응(조회수·좋아요·댓글·문의)을 수집해 데이터에 반영하는 중입니다...", "yellow");
    const res = await fetch("/api/shorts/reactions/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tracking_since: "2026-12-26", sync_live_api: true }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      showGlobalBanner(`시청자 반응 수집 실패: ${d.detail || "오류"}`, "red");
      return;
    }
    showGlobalBanner(
      `✅ 시청자 반응 수집·반영 완료! 채널 쇼츠 ${Number(d.channelShortsCount || 0)}편(누적 ${Number(d.totalChannelShortsViews || 0).toLocaleString()}회) · 오늘~ 추적 ${Number(d.trackedCount || 0)}편 반영됨`,
      "green"
    );
    await Promise.all([loadShortsStatus(), loadShortsViewerReactions()]);
  } catch (e) {
    showGlobalBanner(`시청자 반응 수집 오류: ${e.message}`, "red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function toggleShortsAutopilotNow() {
  const cur = Boolean(shortsState.status && shortsState.status.autopilot && shortsState.status.autopilot.enabled);
  const next = !cur;
  const res = await fetch("/api/shorts/autopilot/toggle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled: next }),
  });
  const d = await res.json();
  if (res.ok && d.ok) {
    showGlobalBanner(`⚙️ 1일 3회 오토파일럿 ${next ? "ON(켜짐)" : "OFF(꺼짐)"} — ${d.message || ""}`, next ? "green" : "yellow");
    await loadShortsStatus();
  }
}

async function loadShortsOutputs() {
  const grid = document.getElementById("shortsOutputsGrid");
  const cnt = document.getElementById("shortsOutputsCount");
  if (!grid) return;
  try {
    const res = await fetch("/api/shorts/outputs");
    if (!res.ok) return;
    const d = await res.json();
    shortsState.outputs = d.items || [];
    if (cnt) cnt.textContent = `${shortsState.outputs.length}편`;

    if (!shortsState.outputs.length) {
      grid.innerHTML = `<div class="card card-surface"><div class="text-muted">아직 생성된 MP4 숏츠 결과물이 없습니다. 위에서 [🎬 숏츠 생성 실행]을 눌러 만들어 보세요.</div></div>`;
      return;
    }

    grid.innerHTML = shortsState.outputs
      .slice(0, 12)
      .map((item) => {
        const isSel = item.outputId === shortsState.selectedOutputId;
        const dup = item.duplicateCheck || {};
        const isDupBlocked = Boolean(dup.blocked);
        const dupBadgeHtml = isDupBlocked
          ? `<div style="margin-top:4px;"><span class="badge badge-RED">🚫 중복 차단</span> <span class="text-muted" style="font-size:11.5px;">${escapeHtml(dup.reason || "이미 업로드된 현장/영상")}</span></div>`
          : dup.severity === "warning"
          ? `<div style="margin-top:4px;"><span class="badge badge-WARN">⚠️ 과거 이력</span> <span class="text-muted" style="font-size:11.5px;">${escapeHtml(dup.reason || "")}</span></div>`
          : `<div style="margin-top:4px;"><span class="badge badge-GREEN">🟢 중복 없음 · 업로드 가능</span></div>`;
        const uploadBtnHtml = isDupBlocked
          ? `<button type="button" class="btn btn-sm" style="border-color:#c0392b; color:#c0392b;" onclick="uploadSingleShortsOutput('${escapeHtml(item.outputId)}')">🚫 중복 차단됨</button>`
          : `<button type="button" class="btn btn-sm" onclick="uploadSingleShortsOutput('${escapeHtml(item.outputId)}')">🚀 안전 업로드</button>`;
        const thumbHtml = item.thumbnailUrl
          ? `<img src="${safeUrl(item.thumbnailUrl)}" alt="${escapeHtml(item.fileName)}" class="shorts-thumb" loading="lazy" />`
          : `<div class="shorts-thumb shorts-thumb-empty">MP4</div>`;
        return `
          <div class="shorts-output-card ${isSel ? "selected" : ""}">
            <div style="display:flex; gap:10px; align-items:flex-start;">
              ${thumbHtml}
              <div style="flex:1; min-width:0;">
                <div style="font-weight:700; font-size:13.5px; word-break:break-word;">${escapeHtml(item.folderName)}</div>
                <div class="text-muted" style="word-break:break-all;">${escapeHtml(item.fileName)}</div>
                <div class="text-muted">${Number(item.sizeMb || 0)} MB · ${escapeHtml(item.modifiedAt || "-")}</div>
                ${dupBadgeHtml}
              </div>
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:10px;">
              <button type="button" class="btn btn-primary btn-sm" onclick="selectShortsOutputPreview('${escapeHtml(item.outputId)}')">▶ 미리보기</button>
              ${item.hasMeta ? `<button type="button" class="btn btn-sm" onclick="copyShortsOutputMeta('${escapeHtml(item.outputId)}')">upload_info 복사</button>` : ""}
              ${uploadBtnHtml}
            </div>
          </div>
        `;
      })
      .join("");

    if (!shortsState.selectedOutputId && shortsState.outputs.length) {
      selectShortsOutputPreview(shortsState.outputs[0].outputId, false);
    }
  } catch (e) {
    console.error("Shorts outputs load error:", e);
  }
}

function selectShortsOutputPreview(outputId, scrollToPlayer = true) {
  const item = shortsState.outputs.find((x) => x.outputId === outputId);
  if (!item) return;
  shortsState.selectedOutputId = outputId;

  const titleEl = document.getElementById("shortsPreviewTitle");
  const videoEl = document.getElementById("shortsVideoPlayer");
  const metaPre = document.getElementById("shortsMetaPreviewPre");
  if (titleEl) titleEl.textContent = `${item.folderName} — ${item.fileName} (${item.sizeMb} MB)`;
  if (videoEl) {
    videoEl.src = item.videoUrl;
    if (item.thumbnailUrl) videoEl.poster = item.thumbnailUrl;
    videoEl.load();
  }
  if (metaPre) {
    metaPre.textContent = item.metaPreview || "이 폴더에 upload_info.txt 파일이 없습니다.";
  }
  if (scrollToPlayer) {
    const playerBox = document.getElementById("shortsPreviewCard");
    if (playerBox) playerBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function copyShortsOutputMeta(outputId) {
  const item = shortsState.outputs.find((x) => x.outputId === outputId);
  if (!item || !item.metaPreview) {
    alert("복사할 upload_info.txt 내용이 없습니다.");
    return;
  }
  copyTextSafe(item.metaPreview, `${item.metaFileName || "upload_info.txt"} 내용이 복사되었습니다.`);
}

async function uploadSingleShortsOutput(outputId) {
  const item = shortsState.outputs.find((x) => x.outputId === outputId);
  if (!item) return;

  // Live pre-upload duplicate verification before user confirmation (covers manual uploads too!)
  const dupPre = await fetch("/api/shorts/duplicate-check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ platform: "youtube", output_id: outputId }),
  });
  const dupData = dupPre.ok ? await dupPre.json() : { blocked: false };
  if (dupData.blocked) {
    alert(
      `🚫 [통합관리센터 중복 업로드 차단]\n\n` +
        `${dupData.reason || "이미 업로드된 현장 또는 동일 영상입니다."}\n\n` +
        `같은 현장·영상의 중복 업로드는 추천 노출 저하 방지를 위해 자동 차단됩니다.`
    );
    return;
  }

  if (
    !confirm(
      `[${item.fileName}] 영상을 중복 검사 통과 + 공통 품질 게이트(7대 오타·UTM 전환 블록·5태그) 검증 후 공식 YouTube Data API v3 비공개(6~24시간 뒤 예약 공개)로 업로드할까요?`
    )
  ) {
    return;
  }
  const res = await fetch("/api/shorts/upload", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ output_id: outputId, slot_index: 0 }),
  });
  const d = await res.json();
  if (!res.ok || !d.ok) {
    const errMsg = typeof d.detail === "object" ? (d.detail.message || JSON.stringify(d.detail)) : (d.detail || "안전 업로드 시작 실패");
    alert(errMsg);
    loadShortsStatus();
    loadShortsOutputs();
    return;
  }
  shortsState.activeJobId = d.job.jobId;
  showGlobalBanner(`🚀 단건 안전 업로드(${d.job.jobId})가 시작되었습니다. 중복·품질 게이트 통과 완료.`, "green");
  renderActiveJobPanel(d.job);
  pollShortsJob(d.job.jobId);
  loadShortsStatus();
  loadShortsUploadQueues();
}

async function loadShortsUploadQueues() {
  const tbody = document.getElementById("shortsUploadQueuesTbody");
  const badge = document.getElementById("shortsQueueSummaryBadge");
  if (!tbody) return;
  try {
    const res = await fetch("/api/shorts/upload-queues");
    if (!res.ok) return;
    const d = await res.json();
    const sum = d.summary || {};
    if (badge) {
      badge.textContent = `대기 ${Number(sum.pending || 0)} · 중복차단 ${Number(sum.blockedDuplicate || 0)} · 완료 ${Number(sum.done || 0)}`;
    }
    const items = d.items || [];
    if (!items.length) {
      setEmptyTableRow(tbody, 5, "등록된 업로드 대기열 항목이 없습니다.");
      return;
    }
    const stLabelMap = {
      pending: { txt: "⏳ 업로드 대기", cls: "badge-WARN" },
      queued: { txt: "⏳ 교차 대기", cls: "badge-WARN" },
      done: { txt: "🟢 예약 완료", cls: "badge-GREEN" },
      published: { txt: "🟢 발행 완료", cls: "badge-GREEN" },
      blocked_duplicate: { txt: "🚫 중복 차단", cls: "badge-RED" },
      deleted_duplicate: { txt: "🗑️ 중복 삭제됨", cls: "badge" },
      cancelled: { txt: "⚪ 취소됨", cls: "badge" },
      failed: { txt: "🔴 실패", cls: "badge-RED" },
    };
    tbody.innerHTML = items
      .slice(0, 20)
      .map((it) => {
        const stMeta = stLabelMap[it.status] || { txt: it.status, cls: "badge" };
        const canCancel = it.status === "pending" || it.status === "queued";
        const linkHtml = it.url
          ? `<a href="${safeUrl(it.url)}" target="_blank" rel="noopener noreferrer" style="font-size:12px;text-decoration:underline;">링크 ↗</a>`
          : "";
        return `
          <tr>
            <td><span class="badge">${escapeHtml((it.platform || "youtube").toUpperCase())}</span></td>
            <td>
              <div style="font-weight:700;">${escapeHtml(it.title || it.slug || "-")}</div>
              <div class="text-muted" style="font-size:11.5px;">${escapeHtml(it.slug || "-")} · ${escapeHtml(it.format || "-")}</div>
            </td>
            <td class="text-muted" style="white-space:nowrap; font-size:12px;">
              <div>업로드: ${escapeHtml((it.scheduledUploadKst || "-").slice(0, 16).replace("T", " "))}</div>
              <div>공개: ${escapeHtml((it.publishAtKst || "-").slice(0, 16).replace("T", " "))}</div>
            </td>
            <td>
              <span class="badge ${stMeta.cls}">${escapeHtml(stMeta.txt)}</span> ${linkHtml}
              ${it.blockReason ? `<div class="text-muted" style="font-size:11.5px; margin-top:3px;">${escapeHtml(it.blockReason)}</div>` : ""}
            </td>
            <td>
              ${
                canCancel
                  ? `<button type="button" class="btn btn-sm" onclick="cancelShortsQueueItem('${escapeHtml(it.id)}', '${escapeHtml(it.platform || "youtube")}')">대기 취소</button>`
                  : `<span class="text-muted">-</span>`
              }
            </td>
          </tr>
        `;
      })
      .join("");
  } catch (e) {
    console.error("Upload queues load error:", e);
  }
}

async function cancelShortsQueueItem(queueId, platform = "youtube") {
  if (!confirm("이 업로드 대기 항목을 취소할까요?")) return;
  const res = await fetch(`/api/shorts/queues/${encodeURIComponent(queueId)}/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ platform, reason: "통합관리센터 관리자 수동 취소" }),
  });
  const d = await res.json();
  if (!res.ok || !d.ok) {
    alert(d.detail || "대기 취소 실패");
    return;
  }
  showGlobalBanner(`✔ 업로드 대기 항목(${queueId})을 취소했습니다.`, "green");
  loadShortsUploadQueues();
  loadShortsStatus();
  loadShortsOutputs();
}

async function loadShortsJobsList() {
  try {
    const res = await fetch("/api/shorts/jobs");
    if (!res.ok) return;
    const d = await res.json();
    shortsState.jobs = d.items || [];
    if (shortsState.jobs.length && !shortsState.activeJobId) {
      renderActiveJobPanel(shortsState.jobs[0]);
    }
  } catch (_) {}
}

function renderActiveJobPanel(job) {
  const box = document.getElementById("shortsJobStatusBox");
  const fill = document.getElementById("shortsJobProgressFill");
  const logPre = document.getElementById("shortsJobLogsPre");
  const routeNotice = document.getElementById("shortsJobRouteNotice");
  if (!box || !logPre) return;
  const stMap = { running: "🔄 진행 중", done: "🟢 완료", failed: "🔴 실패", queued: "⏳ 대기" };
  box.textContent = `[${job.jobId}] ${stMap[job.status] || job.status} · 진행률 ${Number(job.progressPct || 0)}% · 시작 ${job.createdAt || "-"}`;
  if (routeNotice) {
    if (job.routedFrom && job.routeReason) {
      routeNotice.style.display = "block";
      routeNotice.textContent = `🔄 자동 전환 안내: ${job.routeReason}`;
    } else if (job.autoSelectedProject && job.projectSlug) {
      routeNotice.style.display = "block";
      routeNotice.textContent = `🎯 추천 1순위 현장(${job.projectSlug})이 자동 선택되어 제작 중입니다.`;
    } else {
      routeNotice.style.display = "none";
    }
  }
  if (fill) fill.style.width = `${Math.max(5, Math.min(100, Number(job.progressPct || 0)))}%`;
  logPre.textContent = (job.logs || []).join("\n") || "로그 대기 중...";
  logPre.scrollTop = logPre.scrollHeight;
}

async function pollShortsJob(jobId) {
  clearTimeout(shortsState.pollTimer);
  try {
    const res = await fetch(`/api/shorts/jobs/${encodeURIComponent(jobId)}`);
    if (!res.ok) return;
    const d = await res.json();
    if (!d.ok || !d.job) return;
    renderActiveJobPanel(d.job);
    if (d.job.status === "running" || d.job.status === "queued") {
      shortsState.pollTimer = setTimeout(() => pollShortsJob(jobId), 2500);
    } else {
      await Promise.all([loadShortsOutputs(), loadShortsStatus(), loadShortsViewerReactions()]);
      if (d.job.status === "done") {
        showGlobalBanner(`✅ 숏츠 제작 완료! (${jobId}) 아래 미리보기 플레이어에서 바로 확인하세요.`, "green");
        if (shortsState.outputs.length) {
          selectShortsOutputPreview(shortsState.outputs[0].outputId, true);
        }
      } else if (d.job.status === "failed") {
        showGlobalBanner(`🔴 숏츠 제작 실패 (${jobId}) — 아래 작업 로그에서 원인을 확인해 주세요.`, "red");
      }
    }
  } catch (_) {}
}
