// Dedicated 3D Video Studio Tab (tab13) — 우진토탈하우징 통합관리센터 v5.0.1
const studio3dState = {
  data: null,
  selectedFormatId: "physics_ab_3d_loop",
  selectedTopicId: "sink_drip_groove",
  videoFilter: "all",
};

function _3dEsc(v) {
  if (typeof escapeHtml === "function") return escapeHtml(v);
  return String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function load3dStudioTab(force = false) {
  const statusEl = document.getElementById("studio3dStatusBar");
  if (statusEl && !studio3dState.data) {
    statusEl.textContent = "🧊 3D 영상 스튜디오 데이터 불러오는 중...";
  }
  try {
    const res = await fetch("/api/shorts/3d-studio");
    if (!res.ok) throw new Error("HTTP " + res.status);
    const data = await res.json();
    studio3dState.data = data;
    render3dStudioAll();
  } catch (err) {
    if (statusEl) {
      statusEl.textContent = "⚠️ 3D 스튜디오 데이터를 불러오지 못했습니다: " + err.message;
    }
  }
}

function render3dStudioAll() {
  const d = studio3dState.data;
  if (!d) return;

  // 1. Status bar
  const statusEl = document.getElementById("studio3dStatusBar");
  if (statusEl) {
    const blBadge = d.blenderInstalled
      ? `<span class="badge badge-GREEN" title="${_3dEsc(d.blenderPath || "")}">✔ Blender 3D 준비됨</span>`
      : '<span class="badge badge-RED">✖ Blender 미설치</span>';
    const omniBadge = d.omniV2vAvailable
      ? '<span class="badge badge-GREEN">✔ Omni V2V 준비됨</span>'
      : '<span class="badge badge-WARN" title="클라우드 서버에서는 토큰 0원 순수 Blender 3D(15번) 즉시 제작 가능">☁️ 순수 3D 서버 모드</span>';
    statusEl.innerHTML =
      `${blBadge} ${omniBadge} ` +
      `<span class="badge">3D 전용 포맷 ${d.formats?.length || 0}종</span> ` +
      `<span class="badge badge-blue">제작된 3D 영상 ${d.videoCount || 0}편</span> ` +
      `<span class="text-muted" style="font-size:12px;">15번 BuildPedia 물리 A/B 루프는 API 비용 0원 순수 Blender 3D로 서버·PC 모두 즉시 제작 가능</span>`;
  }
  const renderBtn = document.getElementById("local3dRenderBtn");
  if (renderBtn && !d.blenderInstalled) {
    renderBtn.disabled = true;
    renderBtn.title = "Blender가 설치되어 있지 않아 3D 렌더링을 실행할 수 없습니다.";
  }

  // 2. Brand rules
  const rulesEl = document.getElementById("studio3dRulesBox");
  if (rulesEl && Array.isArray(d.brandRules)) {
    rulesEl.innerHTML = d.brandRules
      .map((r) => `<div style="margin-bottom:4px; font-size:13px;">${_3dEsc(r)}</div>`)
      .join("");
  }

  // 3. 4 3D Formats Gallery
  render3dFormatsGrid(d.formats || []);

  // 4. Topic Presets & 1-click prompt builder
  render3dTopicPresets(d.topicPresets || []);
  update3dPromptOutput();

  // 5. Rendered 3D Videos Gallery
  render3dVideosGallery(d.videos || []);
}

function render3dFormatsGrid(formats) {
  const grid = document.getElementById("studio3dFormatsGrid");
  if (!grid) return;
  if (!formats.length) {
    grid.innerHTML = '<div class="text-muted">등록된 3D 포맷이 없습니다.</div>';
    return;
  }
  grid.innerHTML = formats
    .map((f) => {
      const active = f.id === studio3dState.selectedFormatId;
      const borderStyle = active
        ? "border:2px solid #2563eb; box-shadow:0 4px 14px rgba(37,99,235,0.16);"
        : "border:1px solid #e2e8f0;";
      const costBadge = f.costLabel?.includes("0원")
        ? '<span class="badge badge-green">💰 API 0원</span>'
        : '<span class="badge">🎨 Blender+Omni</span>';
      const videoHtml = f.hasPreview
        ? `<video src="${_3dEsc(f.previewUrl)}" autoplay muted loop playsinline style="width:100%; height:220px; object-fit:cover; border-radius:8px; background:#0f172a;"></video>`
        : `<div style="width:100%; height:220px; border-radius:8px; background:linear-gradient(135deg,#0f172a,#1e293b); color:#94a3b8; display:flex; align-items:center; justify-content:center; font-size:12px;">미리보기 준비 중</div>`;
      return `
        <div class="card" style="${borderStyle} padding:12px; display:flex; flex-direction:column; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap;">
            <span class="badge badge-blue">${_3dEsc(f.num || f.id)}</span>
            ${costBadge}
          </div>
          ${videoHtml}
          <div style="font-weight:700; font-size:14px; line-height:1.35;">${_3dEsc(f.name)}</div>
          <div style="font-size:12px; color:#0f766e; font-weight:600;">📈 ${_3dEsc(f.benchmarkLabel || "")} · ⏱ ${_3dEsc(f.duration || "")}</div>
          <div style="font-size:12px; color:#475569; line-height:1.45;">${_3dEsc(f.summary || "")}</div>
          <div style="font-size:11px; color:#64748b; background:#f8fafc; padding:6px 8px; border-radius:6px;">
            추천 소재: ${_3dEsc(f.bestFor || "")}
          </div>
          <button class="btn ${active ? "btn-primary" : ""} btn-sm" style="margin-top:auto;" onclick="select3dFormat('${_3dEsc(f.id)}')">
            ${active ? "✅ 선택됨 (제작 빌더 적용)" : "이 3D 기법 선택"}
          </button>
        </div>
      `;
    })
    .join("");
}

function select3dFormat(formatId) {
  studio3dState.selectedFormatId = formatId;
  render3dFormatsGrid(studio3dState.data?.formats || []);
  update3dPromptOutput();
}

function render3dTopicPresets(presets) {
  const box = document.getElementById("studio3dTopicPresets");
  if (!box) return;
  box.innerHTML = presets
    .map((t) => {
      const active = t.id === studio3dState.selectedTopicId;
      return `
        <button type="button" class="btn btn-sm ${active ? "btn-primary" : ""}" style="text-align:left; white-space:normal; height:auto; padding:6px 10px;" onclick="select3dTopic('${_3dEsc(t.id)}', '${_3dEsc(t.formatId)}')">
          <div style="font-weight:700; font-size:12px;">[${_3dEsc(t.tag)}] ${_3dEsc(t.title)}</div>
          <div style="font-size:11px; opacity:0.85; font-weight:400;">${_3dEsc(t.desc)}</div>
        </button>
      `;
    })
    .join("");
}

function select3dTopic(topicId, formatId) {
  studio3dState.selectedTopicId = topicId;
  if (formatId) studio3dState.selectedFormatId = formatId;
  const customInput = document.getElementById("studio3dCustomTopic");
  if (customInput) customInput.value = "";
  render3dFormatsGrid(studio3dState.data?.formats || []);
  render3dTopicPresets(studio3dState.data?.topicPresets || []);
  update3dPromptOutput();
}

function update3dPromptOutput() {
  const out = document.getElementById("studio3dPromptOutput");
  if (!out || !studio3dState.data) return;
  const fmt = (studio3dState.data.formats || []).find((f) => f.id === studio3dState.selectedFormatId) || studio3dState.data.formats?.[0];
  const preset = (studio3dState.data.topicPresets || []).find((t) => t.id === studio3dState.selectedTopicId);
  const customTopic = (document.getElementById("studio3dCustomTopic")?.value || "").trim();
  const voiceSel = document.getElementById("studio3dVoiceSelect")?.value || (fmt?.defaultVoice || "gemini:Charon");
  const topicText = customTopic || (preset ? preset.title : "싱크대 상판 물끊기 홈 1개 차이");
  const promptText =
    `[우진토탈하우징 3D 영상 제작 요청]\n` +
    `- 기법: ${fmt?.num || ""} ${fmt?.name || studio3dState.selectedFormatId} (${fmt?.id || ""})\n` +
    `- 소재: ${topicText}\n` +
    `- 엔진: ${fmt?.defaultEngine || "blender_cycles_only"} (${fmt?.costLabel || ""})\n` +
    `- 목소리: ${voiceSel}\n` +
    `- 규칙: Blender 5.3.1 물리 정확도 검증 + 프레임 직접 검수 + SNS 안전규칙 v2026.12 준수`;
  out.value = promptText;
}

function copy3dPrompt() {
  const out = document.getElementById("studio3dPromptOutput");
  if (!out) return;
  navigator.clipboard?.writeText(out.value).then(() => {
    const btn = document.getElementById("studio3dCopyBtn");
    if (btn) {
      const old = btn.textContent;
      btn.textContent = "✅ 복사 완료! 안티그래비티 채팅에 붙여넣으세요";
      setTimeout(() => { btn.textContent = old; }, 2200);
    }
  });
}

function filter3dVideos(filterId) {
  studio3dState.videoFilter = filterId;
  document.querySelectorAll("[data-3d-filter]").forEach((b) => {
    b.classList.toggle("active", b.dataset["3dFilter"] === filterId);
  });
  render3dVideosGallery(studio3dState.data?.videos || []);
}

function render3dVideosGallery(videos) {
  const box = document.getElementById("studio3dVideosGrid");
  if (!box) return;
  const filtered = studio3dState.videoFilter === "all"
    ? videos
    : videos.filter((v) => v.formatId === studio3dState.videoFilter);
  if (!filtered.length) {
    box.innerHTML = '<div class="text-muted" style="padding:16px;">해당 조건에 제작된 3D 영상이 아직 없습니다.</div>';
    return;
  }
  const fmtLabels = {
    physics_ab_3d_loop: "15번 물리 A/B 루프",
    formatB_3d_hybrid: "9번 3D 하이브리드",
    volka_15s_3d_asmr: "10번 Volka ASMR",
    blueprint_3d_loop: "11번 순수 3D 도면",
  };
  box.innerHTML = filtered
    .map((v) => {
      const badgeText = fmtLabels[v.formatId] || v.formatId;
      return `
        <div class="card" style="padding:12px; display:flex; flex-direction:column; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
            <span class="badge badge-blue">${_3dEsc(badgeText)}</span>
            <span class="text-muted" style="font-size:11px;">${_3dEsc(v.sizeMb)} MB · ${_3dEsc(v.modifiedAt)}</span>
          </div>
          <video src="${_3dEsc(v.videoUrl)}" controls playsinline preload="metadata" style="width:100%; max-height:360px; border-radius:8px; background:#020617;"></video>
          <div style="font-weight:700; font-size:13px; word-break:break-all;">${_3dEsc(v.title || v.fileName)}</div>
          <div class="text-muted" style="font-size:11px; word-break:break-all;">📁 ${_3dEsc(v.relPath || v.fileName)}</div>
        </div>
      `;
    })
    .join("");
}

let _local3dPollTimer = null;

async function startLocal3dRender() {
  const btn = document.getElementById("local3dRenderBtn");
  const badge = document.getElementById("local3dJobBadge");
  const logEl = document.getElementById("local3dJobLog");
  const tpl = document.getElementById("local3dTemplate")?.value || "sample1";
  const fast2x = (document.getElementById("local3dSpeedMode")?.value || "fast") === "fast";
  const voice = document.getElementById("local3dVoice")?.value || "Charon";
  const outName = (document.getElementById("local3dOutName")?.value || "").trim();
  const rawLines = (document.getElementById("local3dCustomLines")?.value || "")
    .split("\n")
    .map((s) => s.trim())
    .filter(Boolean);

  if (rawLines.length > 0 && rawLines.length !== 7) {
    if (logEl) logEl.textContent = "⚠️ 커스텀 대본은 정확히 7줄(7개 컷)로 입력하거나 비워두셔야 합니다. (현재 " + rawLines.length + "줄)";
    return;
  }

  if (btn) btn.disabled = true;
  if (badge) badge.textContent = "요청 중...";
  if (logEl) logEl.textContent = "🚀 로컬 Blender 5.3.1 3D 렌더링 작업을 시작하는 중입니다...";

  try {
    const res = await fetch("/api/shorts/3d-studio/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        template_key: tpl,
        voice_name: voice,
        fast_2x: fast2x,
        out_name: outName,
        custom_lines: rawLines.length === 7 ? rawLines : null,
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      throw new Error(data.detail || "HTTP " + res.status);
    }
    const jobId = data.job.jobId;
    if (badge) badge.textContent = "렌더링 진행 중 (12%)";
    if (_local3dPollTimer) clearInterval(_local3dPollTimer);
    _local3dPollTimer = setInterval(() => pollLocal3dJob(jobId), 3000);
    pollLocal3dJob(jobId);
  } catch (err) {
    if (btn) btn.disabled = false;
    if (badge) badge.textContent = "오류";
    if (logEl) logEl.textContent = "❌ 3D 렌더링 시작 실패: " + err.message;
  }
}

async function pollLocal3dJob(jobId) {
  const btn = document.getElementById("local3dRenderBtn");
  const badge = document.getElementById("local3dJobBadge");
  const logEl = document.getElementById("local3dJobLog");
  try {
    const res = await fetch("/api/shorts/jobs/" + encodeURIComponent(jobId));
    if (!res.ok) return;
    const payload = await res.json();
    const job = payload.job || payload;
    const stMap = { queued: "⏳ 대기", running: "🔄 렌더링 중", done: "🟢 완료", failed: "🔴 실패" };
    if (badge) badge.textContent = `${stMap[job.status] || job.status} (${Number(job.progressPct || 0)}%)`;
    if (logEl && Array.isArray(job.logs)) {
      logEl.textContent = job.logs.slice(-12).join("\n");
      logEl.scrollTop = logEl.scrollHeight;
    }
    if (job.status === "done" || job.status === "failed") {
      if (_local3dPollTimer) {
        clearInterval(_local3dPollTimer);
        _local3dPollTimer = null;
      }
      if (btn) btn.disabled = false;
      if (job.status === "done") {
        if (typeof showGlobalBanner === "function") {
          showGlobalBanner("✅ 3D 물리 영상 렌더링 완료! 아래 보관함에서 바로 재생해 보세요.", "green");
        }
        load3dStudioTab(true);
      } else if (typeof showGlobalBanner === "function") {
        showGlobalBanner("🔴 3D 렌더링 실패 — 로그를 확인해 주세요.", "red");
      }
    }
  } catch (_e) {}
}
