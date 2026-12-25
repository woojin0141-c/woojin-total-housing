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
  await Promise.all([
    loadShortsStatus(),
    loadShortsProjects(),
    loadShortsOutputs(),
    loadShortsJobsList(),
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
    if (pubVal) pubVal.textContent = `${Number(ap.todayPublished || 0)} / ${Number(ap.dailyTarget || 3)}편`;
    if (pubSub) pubSub.textContent = "공식 API 비공개 6~24h 예약 · 하루 최대 3편";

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

    // 4. Quota card
    const qVal = document.getElementById("shortsKpiQuota");
    const qSub = document.getElementById("shortsKpiQuotaSub");
    if (qVal) qVal.textContent = `${Number(q.videosInsertRemaining || 0)} / ${Number(q.videosInsertCap || 100)}`;
    if (qSub) qSub.textContent = `PT 기준 (${q.ptDate || "-"}) · 오늘 사용 ${Number(q.videosInsertUsed || 0)}회`;

    // Populate Format / Voice / Pace dropdowns once
    const cats = d.catalogs || {};
    _populateSelectOptions("shortsFormatSelect", cats.formats || [], (x) => `${x.num} ${x.name} (${x.duration})`, "id");
    _populateSelectOptions("shortsVoiceSelect", cats.voices || [], (x) => x.name, "id");
    _populateSelectOptions("shortsPaceSelect", cats.paces || [], (x) => x.name, "id");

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
            const tag = p.recommendedPriority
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
  const badge = p.recommendedPriority ? "🟢 쇼츠 제작 1순위 (블로그 인기글 · 유튜브 0편)" : p.youtubeVideoCount === 0 ? "🟡 유튜브 미제작 현장" : `유튜브 ${p.youtubeVideoCount}편 (${Number(p.youtubeViews || 0).toLocaleString()}회)`;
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
  const res = await fetch("/api/shorts/preview-gate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, description, project_slug: slug }),
  });
  const d = await res.json();
  shortsState.lastGatePreview = d;

  const vCls = d.verdict === "GREEN" ? "PASS" : d.verdict === "YELLOW" ? "WARN" : "FAIL";
  const vLbl = d.verdict === "GREEN" ? "🟢 품질 게이트 통과 (즉시 발행 가능)" : d.verdict === "YELLOW" ? "🟡 보완 권장 항목 확인" : "🔴 수정 필요";
  const fixes = (d.typoFixes || []).concat((d.legacyRemoved || []).map((x) => `구 표현 제거: ${x}`));
  const warns = d.warnings || [];

  box.innerHTML = `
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

async function runShortsRender(mode = "single") {
  const slug = (document.getElementById("shortsProjectSelect")?.value || "").trim();
  const format_id = document.getElementById("shortsFormatSelect")?.value || "insilvan_vlog";
  const voice_id = document.getElementById("shortsVoiceSelect")?.value || "gemini:Kore";
  const pace_id = document.getElementById("shortsPaceSelect")?.value || "standard";
  const custom_title = (document.getElementById("shortsTitleInput")?.value || "").trim();
  const custom_description = (document.getElementById("shortsDescInput")?.value || "").trim();

  if (mode === "single" && !slug) {
    alert("먼저 숏츠를 생성할 시공 현장을 선택해 주세요.");
    return;
  }
  const msg = mode === "random_pack"
    ? "서로 다른 3개 현장 × 3개 포맷 랜덤 3편 자동 생성을 백그라운드로 시작할까요?"
    : `선택한 현장(${slug})의 쇼츠 영상 렌더링을 백그라운드로 시작할까요?`;
  if (!confirm(msg)) return;

  const res = await fetch("/api/shorts/render", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project_slug: slug,
      format_id,
      voice_id,
      pace_id,
      mode,
      count: mode === "random_pack" ? 3 : 1,
      custom_title,
      custom_description,
    }),
  });
  const d = await res.json();
  if (!res.ok || !d.ok) {
    alert(d.detail || "숏츠 생성 시작 실패");
    return;
  }
  shortsState.activeJobId = d.job.jobId;
  showGlobalBanner(`🎬 숏츠 생성 작업(${d.job.jobId})을 백그라운드에서 시작했습니다. 아래 로그에서 진행률을 확인하세요.`, "green");
  renderActiveJobPanel(d.job);
  pollShortsJob(d.job.jobId);
  loadShortsStatus();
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
              </div>
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:10px;">
              <button type="button" class="btn btn-primary btn-sm" onclick="selectShortsOutputPreview('${escapeHtml(item.outputId)}')">▶ 미리보기</button>
              ${item.hasMeta ? `<button type="button" class="btn btn-sm" onclick="copyShortsOutputMeta('${escapeHtml(item.outputId)}')">upload_info 복사</button>` : ""}
              <button type="button" class="btn btn-sm" onclick="uploadSingleShortsOutput('${escapeHtml(item.outputId)}')">🚀 안전 업로드</button>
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
  if (
    !confirm(
      `[${item.fileName}] 영상을 공통 품질 게이트(7대 오타·UTM 전환 블록·5태그) 검증 후 공식 YouTube Data API v3 비공개(6~24시간 뒤 예약 공개)로 업로드할까요?`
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
    alert(d.detail || "안전 업로드 시작 실패");
    return;
  }
  shortsState.activeJobId = d.job.jobId;
  showGlobalBanner(`🚀 단건 안전 업로드(${d.job.jobId})가 시작되었습니다. 품질 게이트 통과 완료.`, "green");
  renderActiveJobPanel(d.job);
  pollShortsJob(d.job.jobId);
  loadShortsStatus();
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
  if (!box || !logPre) return;
  const stMap = { running: "🔄 진행 중", done: "🟢 완료", failed: "🔴 실패", queued: "⏳ 대기" };
  box.textContent = `[${job.jobId}] ${stMap[job.status] || job.status} · 진행률 ${Number(job.progressPct || 0)}% · 시작 ${job.createdAt || "-"}`;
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
      await Promise.all([loadShortsOutputs(), loadShortsStatus()]);
    }
  } catch (_) {}
}
