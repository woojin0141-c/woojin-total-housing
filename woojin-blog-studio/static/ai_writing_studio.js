// ============================================================================
// 우진토탈하우징 통합관리센터 v4.2 — ✨ Gemini 통합 글쓰기 스튜디오 (tab11)
// Strict XSS policy: all dynamic content rendered via escapeHtml() / safeUrl() / textContent.
// Zero unattended external auto-publish: all outputs are copy/vault/checker-assisted.
// ============================================================================

const aiStudioState = {
  initialized: false,
  projects: [],
  activeResultTab: "blog",
  drafts: {
    blog: null,
    facebook: null,
    instagram: null,
    youtube_shorts: null,
    gbp: null,
    geo: null,
  },
  vaultItems: [],
  fbPostType: "case_story",
  lastStatus: null,
};

if (typeof HELP_GUIDES !== "undefined") {
  HELP_GUIDES.tab11 = {
    title: "✨ Gemini 통합 글쓰기 · 쉬운 설명서",
    cards: [
      {
        id: "h11-osmu",
        title: "현장 1건 → 전 채널 동시 글쓰기 (OSMU)",
        html: `
          <p>홈페이지 시공 사례 51건+ 중 1곳을 고르거나 자유 주제를 입력하고 원하는 채널을 체크한 뒤 <strong>[✨ 선택 채널 한 번에 Gemini 글작성]</strong>을 누르면 블로그·페이스북·인스타·유튜브·GBP·GEO 원고가 한 번에 생성됩니다.</p>
        `,
      },
      {
        id: "h11-blog",
        title: "블로그 풀 초안 자동 검증 & 서명 로테이션",
        html: `
          <p>공백 제외 <strong>2,400~3,400자</strong> 분량에 <code>[사진 삽입 가이드]</code> 20~30곳, 하단 서명 A→B→C 자동 순환, 1단 로컬 유사도(&lt;35%)·7대 오타 검사가 자동 실행됩니다.</p>
        `,
      },
      {
        id: "h11-safe",
        title: "안전 운영 원칙 (무단 자동발행 금지)",
        html: `
          <p>생성된 원고는 <strong>로컬 초안 보관함</strong>에 저장되거나 <strong>원클릭 복사 · 블로그 검사기 전송</strong>으로 사용하며, 외부 플랫폼에 무단으로 자동 발행하지 않습니다.</p>
        `,
      },
    ],
  };
}

// ---------- TOP BAR MULTI-AI ENGINE STATUS CHIPS & CONNECTION PING ----------
function _paintEngineChip(el, label, info) {
  if (!el || !info) return;
  if (info.enabled) {
    el.textContent = `🟢 ${label} 활성`;
    el.style.background = "#dcfce7";
    el.style.color = "#166534";
    el.title = `${label} 활성 (${info.model || ""}) · .env: ${info.envVar || ""}`;
  } else {
    el.textContent = `⚪ ${label} 미설정`;
    el.style.background = "#f4f4f5";
    el.style.color = "#71717a";
    el.title = `미설정 — .env에 ${info.envVar || ""} 추가 시 자동 활성화`;
  }
}

async function refreshGeminiStatusBadge() {
  try {
    const res = await fetch("/api/ai/status");
    const data = await res.json();
    aiStudioState.lastStatus = data;
    const engines = data.engines || {};
    _paintEngineChip(document.getElementById("geminiLiveBadge"), "Gemini", engines.gemini);
    _paintEngineChip(document.getElementById("claudeLiveBadge"), "Claude", engines.claude);
    _paintEngineChip(document.getElementById("openaiLiveBadge"), "GPT", engines.openai);
  } catch (_) {}
}

async function testGeminiApiConnection() {
  const btn = document.getElementById("btnTestGeminiConn");
  if (btn) btn.disabled = true;
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner("🔌 활성화된 AI 엔진(Gemini · Claude · GPT) 연결을 테스트하고 있습니다...", "yellow");
  }
  try {
    const res = await fetch("/api/ai/test-connection", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ engine: "all" }),
    });
    const data = await res.json();
    await refreshGeminiStatusBadge();
    const results = data.results || {};
    const summaryParts = Object.entries(results).map(([k, v]) => {
      if (!v.enabled) return `${k.toUpperCase()}: 미설정`;
      return v.ok ? `${k.toUpperCase()}: 🟢 정상(${v.latency_ms}ms)` : `${k.toUpperCase()}: 🔴 실패`;
    });
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(
        `${data.ok ? "✔" : "🟡"} 엔진 연결 테스트 — ${summaryParts.join(" · ")}`,
        data.ok ? "green" : "yellow"
      );
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 연결 테스트 오류: ${err.message || err}`, "red");
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

// ---------- STUDIO INITIALIZATION & PROJECT LOADER ----------
async function initAiWritingStudio(preselectSlug = "") {
  await refreshGeminiStatusBadge();
  await loadAiStudioProjects(preselectSlug);
  await loadAiDraftsVault();
  aiStudioState.initialized = true;
}

async function loadAiStudioProjects(preselectSlug = "") {
  const sel = document.getElementById("aiStudioProjectSelect");
  if (!sel) return;
  try {
    const res = await fetch("/api/sns/roi-matrix?demo=false");
    const data = await res.json();
    const rows = data.rows || [];
    // Prioritize blog-missing or video-missing sites first
    rows.sort((a, b) => {
      const aNoBlog = !(a.blog && a.blog.logNo) ? 0 : 1;
      const bNoBlog = !(b.blog && b.blog.logNo) ? 0 : 1;
      if (aNoBlog !== bNoBlog) return aNoBlog - bNoBlog;
      const aNoYt = !(a.youtube && a.youtube.videoCount) ? 0 : 1;
      const bNoYt = !(b.youtube && b.youtube.videoCount) ? 0 : 1;
      return aNoYt - bNoYt;
    });
    aiStudioState.projects = rows;

    const opts = ['<option value="">-- 자유 주제 직접 입력 모드 --</option>'];
    for (const r of rows) {
      const badges = [];
      if (!(r.blog && r.blog.logNo)) badges.push("블로그미작성");
      if (!(r.youtube && r.youtube.videoCount)) badges.push("영상미제작");
      const tag = badges.length ? `[${badges.join("·")}] ` : "";
      const label = `${tag}${r.siteName || r.title || r.slug} (${r.location || ""} ${r.area || ""})`;
      opts.push(`<option value="${escapeHtml(r.slug)}">${escapeHtml(label)}</option>`);
    }
    sel.innerHTML = opts.join("");
    if (preselectSlug) {
      sel.value = preselectSlug;
      onAiStudioProjectChanged();
    }
  } catch (_) {}
}

function onAiStudioProjectChanged() {
  const sel = document.getElementById("aiStudioProjectSelect");
  if (!sel) return;
  const slug = sel.value;
  const proj = aiStudioState.projects.find((p) => p.slug === slug);
  if (!proj) return;
  const topicEl = document.getElementById("aiStudioTopic");
  const regEl = document.getElementById("aiStudioRegion");
  const pyEl = document.getElementById("aiStudioPyeong");
  if (topicEl) topicEl.value = proj.siteName || proj.title || "";
  if (regEl) regEl.value = proj.location || "";
  if (pyEl) pyEl.value = proj.area || "";
}

function openAiWritingForSlug(slug) {
  if (typeof switchMenu === "function") {
    switchMenu("menu-marketing", "tab11");
  }
  setTimeout(() => {
    initAiWritingStudio(slug);
  }, 60);
}

// ---------- COLLECT FORM INPUTS ----------
function _getAiStudioInputs() {
  const engine = (document.getElementById("aiStudioEngineSelect")?.value || "auto").trim();
  const slug = (document.getElementById("aiStudioProjectSelect")?.value || "").trim();
  const topic = (document.getElementById("aiStudioTopic")?.value || "").trim();
  const region = (document.getElementById("aiStudioRegion")?.value || "").trim();
  const pyeong = (document.getElementById("aiStudioPyeong")?.value || "").trim();
  const kwRaw = (document.getElementById("aiStudioKeywords")?.value || "").trim();
  const main_keywords = kwRaw ? kwRaw.split(/[,\n]+/).map((s) => s.trim()).filter(Boolean) : [];
  const field_notes = (document.getElementById("aiStudioFieldNotes")?.value || "").trim();
  const photo_count = Number(document.getElementById("aiStudioPhotoCount")?.value || 25);
  const channels = Array.from(document.querySelectorAll('input[name="aiStudioChannel"]:checked')).map((el) => el.value);
  return {
    engine,
    project_slug: slug,
    topic,
    region,
    pyeong,
    main_keywords,
    field_notes,
    photo_count,
    channels,
    facebook_post_type: aiStudioState.fbPostType || "case_story",
  };
}

// ---------- MULTI-CHANNEL & SINGLE-CHANNEL GENERATION ----------
async function runAiMultiChannelDraft() {
  const payload = _getAiStudioInputs();
  if (!payload.channels.length) {
    if (typeof showGlobalBanner === "function") showGlobalBanner("최소 1개 이상의 생성 대상 채널을 체크해 주세요.", "yellow");
    return;
  }
  const btn = document.getElementById("btnAiRunMulti");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ Gemini 글작성 중...";
  }
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(`✨ 선택한 ${payload.channels.length}개 채널 원고를 생성하고 품질 게이트를 검증 중입니다...`, "yellow");
  }
  try {
    const res = await fetch("/api/ai/multi-channel-draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      throw new Error(data.detail || "원고 생성 실패");
    }
    const drafts = data.drafts || {};
    for (const ch of Object.keys(drafts)) {
      aiStudioState.drafts[ch] = drafts[ch];
    }
    const firstCh = payload.channels[0] || "blog";
    switchAiResultTab(firstCh);
    renderAiChannelSignalBadges(data.signals || {});
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✔ ${data.channelsGenerated.length}개 채널 원고 생성 및 품질 게이트 검증 완료!`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 통합 글쓰기 오류: ${err.message || err}`, "red");
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "✨ 선택 채널 한 번에 Gemini 글작성";
    }
  }
}

async function runAiSingleChannelDraft(ch) {
  const inp = _getAiStudioInputs();
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(`✨ ${ch} 채널 원고를 생성 중입니다...`, "yellow");
  }
  try {
    let url = "/api/ai/channel-draft";
    let body = { engine: inp.engine, channel: ch, project_slug: inp.project_slug, topic: inp.topic, field_notes: inp.field_notes };
    if (ch === "blog") {
      url = "/api/ai/blog-draft";
      body = {
        engine: inp.engine,
        project_slug: inp.project_slug,
        topic: inp.topic,
        region: inp.region,
        pyeong: inp.pyeong,
        main_keywords: inp.main_keywords,
        field_notes: inp.field_notes,
        photo_count: inp.photo_count,
        signature_variant: "auto",
      };
    } else if (ch === "facebook") {
      url = "/api/ai/facebook-draft";
      body = {
        engine: inp.engine,
        project_slug: inp.project_slug,
        post_type: aiStudioState.fbPostType || "case_story",
        topic: inp.topic,
        field_notes: inp.field_notes,
        cta_target: "estimate",
      };
    } else if (ch === "geo") {
      url = "/api/ai/geo-brief";
      body = {
        engine: inp.engine,
        project_slug: inp.project_slug,
        topic: inp.topic || `${inp.region} ${inp.pyeong} 리모델링`,
        raw_facts: inp.field_notes,
      };
    }
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.detail || "생성 실패");
    aiStudioState.drafts[ch] = data;
    switchAiResultTab(ch);
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✔ ${ch} 채널 원고 생성 완료 (${data.mode || "local_fallback"})`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ ${ch} 생성 오류: ${err.message || err}`, "red");
    }
  }
}

function renderAiChannelSignalBadges(signals) {
  const map = { GREEN: "🟢", YELLOW: "🟡", RED: "🔴" };
  document.querySelectorAll("[data-ai-res-tab]").forEach((btn) => {
    const ch = btn.getAttribute("data-ai-res-tab");
    const sig = signals[ch];
    const dot = btn.querySelector(".ai-sig-dot");
    if (dot && sig) dot.textContent = map[sig] || "";
  });
}

function switchAiResultTab(ch) {
  aiStudioState.activeResultTab = ch;
  document.querySelectorAll("[data-ai-res-tab]").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-ai-res-tab") === ch);
  });
  renderAiResultPanel();
}

function setAiFacebookPostType(ptype) {
  aiStudioState.fbPostType = ptype;
  runAiSingleChannelDraft("facebook");
}

function renderAiResultPanel() {
  const panel = document.getElementById("aiStudioResultBody");
  if (!panel) return;
  const ch = aiStudioState.activeResultTab;
  const d = aiStudioState.drafts[ch];
  if (!d) {
    panel.innerHTML = `<div class="alert">좌측에서 현장 또는 주제를 입력하고 <strong>[✨ 선택 채널 한 번에 Gemini 글작성]</strong> 또는 <strong>[${escapeHtml(ch)} 단독 생성]</strong>을 클릭해 주세요.</div>`;
    return;
  }

  if (ch === "blog") {
    const qr = d.quality_report || {};
    const titles = d.title_candidates || [];
    const tags = d.tags || [];
    const sigIcon = qr.signal === "GREEN" ? "🟢" : qr.signal === "YELLOW" ? "🟡" : "🔴";
    const titleOpts = titles
      .map((t, idx) => `<label style="display:flex; align-items:center; gap:6px; margin-bottom:4px; font-size:13px; cursor:pointer;">
        <input type="radio" name="aiBlogTitleChoice" value="${escapeHtml(t)}" ${idx === 0 ? "checked" : ""} />
        <span><strong>안 ${idx + 1}.</strong> ${escapeHtml(t)}</span>
      </label>`)
      .join("");
    panel.innerHTML = `
      <div class="alert" style="margin-bottom:10px;">
        <strong>${sigIcon} 블로그 품질 리포트</strong> (${escapeHtml(d.mode || "")} · 서명 ${escapeHtml(d.signature_variant || "A")}형) —
        공백제외 <strong>${Number(qr.charCountNoSpace || 0).toLocaleString("ko-KR")}자</strong> ·
        사진마커 <strong>${Number(qr.photoMarkersCount || 0)}곳</strong> ·
        내부유사도 <strong>${Number(qr.maxInternalSimPct || 0)}%</strong> ·
        홈페이지유사도 <strong>${Number(qr.maxHomepageSimPct || 0)}%</strong> ·
        오타 <strong>${(qr.typos || []).length}건</strong>
      </div>
      <div class="mb-12">
        <label class="field-label">제목 후보 3안 선택</label>
        ${titleOpts}
      </div>
      <div class="mb-12">
        <label class="field-label">블로그 본문 에디터 (직접 수정 가능)</label>
        <textarea id="aiBlogBodyEditor" rows="12" style="width:100%; padding:10px; border:1px solid #d4d4d8; font-family:inherit; line-height:1.6;">${escapeHtml(d.body || "")}</textarea>
      </div>
      <div class="mb-12" style="font-size:13px;">
        <strong>추천 태그 (${tags.length}개):</strong> <span id="aiBlogTagsText">${escapeHtml(tags.map((t) => "#" + t).join(" "))}</span>
      </div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button class="btn btn-sm" onclick="polishActiveAiDraft('blog')">✨ 이 원고 Gemini로 다시 다듬기</button>
        <button class="btn btn-sm" onclick="sendAiBlogToChecker()">🔍 블로그 검사기로 보내기</button>
        <button class="btn btn-sm" onclick="copyAiStudioCurrent('blog')">📋 스마트에디터용 전체 복사</button>
        <button class="btn btn-primary btn-sm" onclick="saveAiStudioCurrent('blog')">💾 초안 보관함 저장</button>
      </div>
    `;
    return;
  }

  if (ch === "facebook") {
    const qr = d.quality_report || {};
    const sigIcon = qr.signal === "GREEN" ? "🟢" : qr.signal === "YELLOW" ? "🟡" : "🔴";
    const tags = (d.hashtags || []).map((t) => "#" + t).join(" ");
    panel.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:10px;">
        <div><strong>${sigIcon} 페이스북 품질 게이트</strong> (${escapeHtml(d.mode || "")} · utm_source=facebook 확인 · #shorts 차단)</div>
        <div style="display:flex; gap:4px;">
          <button class="btn btn-sm ${aiStudioState.fbPostType === "case_story" ? "btn-primary" : ""}" onclick="setAiFacebookPostType('case_story')">시공 스토리</button>
          <button class="btn btn-sm ${aiStudioState.fbPostType === "material_showroom" ? "btn-primary" : ""}" onclick="setAiFacebookPostType('material_showroom')">건자재·쇼룸</button>
          <button class="btn btn-sm ${aiStudioState.fbPostType === "public_tip" ? "btn-primary" : ""}" onclick="setAiFacebookPostType('public_tip')">관공서·팁</button>
        </div>
      </div>
      <div class="mb-12">
        <label class="field-label">페이스북 본문 (훅 + 본문 + CTA + 해시태그)</label>
        <textarea id="aiFbBodyEditor" rows="10" style="width:100%; padding:10px; border:1px solid #d4d4d8; font-family:inherit; line-height:1.55;">${escapeHtml(d.full_copy || d.body || "")}</textarea>
      </div>
      <div class="mb-12">
        <label class="field-label">첫 댓글 안내 문구 (링크 도달률 보호용)</label>
        <input id="aiFbFirstComment" type="text" style="width:100%; padding:8px 10px; border:1px solid #d4d4d8;" value="${escapeHtml(d.first_comment || "")}" />
      </div>
      <div class="mb-12" style="font-size:12px;" class="text-muted"><strong>해시태그 (${(d.hashtags || []).length}개):</strong> ${escapeHtml(tags)}</div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button class="btn btn-sm" onclick="polishActiveAiDraft('facebook')">✨ Gemini 다듬기</button>
        <button class="btn btn-sm" onclick="sendAiFacebookToPublisher()">📘 페북 발행탭으로 보내기</button>
        <button class="btn btn-sm" onclick="copyAiStudioCurrent('facebook')">📋 본문 복사</button>
        <button class="btn btn-sm" onclick="copyAiFbFirstComment()">📋 첫 댓글 복사</button>
        <button class="btn btn-primary btn-sm" onclick="saveAiStudioCurrent('facebook')">💾 초안 보관함 저장</button>
      </div>
    `;
    return;
  }

  if (ch === "geo") {
    const res = d.result || {};
    const md = res.citationMarkdown || "";
    panel.innerHTML = `
      <div class="alert" style="margin-bottom:10px;"><strong>🟢 AI 검색(GEO) Answer-First 팩트 블록</strong> (${escapeHtml(d.mode || "")})</div>
      <textarea id="aiChannelBodyEditor" rows="12" style="width:100%; padding:10px; border:1px solid #d4d4d8; font-family:inherit;">${escapeHtml(md)}</textarea>
      <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:10px;">
        <button class="btn btn-sm" onclick="copyAiStudioCurrent('geo')">📋 마크다운 전체 복사</button>
        <button class="btn btn-primary btn-sm" onclick="saveAiStudioCurrent('geo')">💾 초안 보관함 저장</button>
      </div>
    `;
    return;
  }

  // instagram | youtube_shorts | youtube_longform | gbp
  const qr = d.quality_report || {};
  const sigIcon = qr.signal === "GREEN" ? "🟢" : qr.signal === "YELLOW" ? "🟡" : "🔴";
  const titles = d.title_candidates || [];
  const titleHtml = titles.length
    ? `<div class="mb-12"><label class="field-label">추천 제목</label>${titles.map((t, i) => `<div style="font-size:13px; margin-bottom:3px;"><strong>${i + 1}.</strong> ${escapeHtml(t)}</div>`).join("")}</div>`
    : "";
  const pinnedHtml = d.pinned_comment
    ? `<div class="mb-12"><label class="field-label">고정 댓글 / 안내</label><input type="text" readonly style="width:100%; padding:8px; border:1px solid #d4d4d8;" value="${escapeHtml(d.pinned_comment)}" /></div>`
    : "";
  panel.innerHTML = `
    <div class="alert" style="margin-bottom:10px;">
      <strong>${sigIcon} ${escapeHtml(ch)} 품질 게이트</strong> (${escapeHtml(d.mode || "")} · 해시태그 ${Number(qr.hashtagCount || 0)}개 · 오타 ${(qr.typos || []).length}건)
    </div>
    ${titleHtml}
    <div class="mb-12">
      <label class="field-label">생성된 원고</label>
      <textarea id="aiChannelBodyEditor" rows="10" style="width:100%; padding:10px; border:1px solid #d4d4d8; font-family:inherit;">${escapeHtml(d.full_copy || d.body || "")}</textarea>
    </div>
    ${pinnedHtml}
    <div style="display:flex; gap:6px; flex-wrap:wrap;">
      <button class="btn btn-sm" onclick="polishActiveAiDraft('${escapeHtml(ch)}')">✨ Gemini 다듬기</button>
      <button class="btn btn-sm" onclick="copyAiStudioCurrent('${escapeHtml(ch)}')">📋 전체 복사</button>
      <button class="btn btn-primary btn-sm" onclick="saveAiStudioCurrent('${escapeHtml(ch)}')">💾 초안 보관함 저장</button>
    </div>
  `;
}

// ---------- ACTIONS: POLISH, COPY, SEND TO CHECKER, SAVE TO VAULT ----------
async function polishActiveAiDraft(ch) {
  const editorId = ch === "blog" ? "aiBlogBodyEditor" : ch === "facebook" ? "aiFbBodyEditor" : "aiChannelBodyEditor";
  const ta = document.getElementById(editorId);
  if (!ta || !ta.value.trim()) return;
  const polishCh = ch.startsWith("youtube") ? "youtube" : ch;
  if (typeof showGlobalBanner === "function") showGlobalBanner("✨ Gemini로 문장 흐름과 7대 표기를 다듬고 있습니다...", "yellow");
  try {
    const res = await fetch("/api/ai/polish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel: polishCh, body: ta.value }),
    });
    const data = await res.json();
    if (data && data.ok && data.result && data.result.polishedBody) {
      ta.value = data.result.polishedBody;
      if (typeof showGlobalBanner === "function") showGlobalBanner(`✔ ${data.notice || "다듬기 완료"}`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") showGlobalBanner(`✖ 다듬기 오류: ${err.message || err}`, "red");
  }
}

function sendAiBlogToChecker() {
  const selectedTitle = document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || "";
  const body = document.getElementById("aiBlogBodyEditor")?.value || "";
  const tags = document.getElementById("aiBlogTagsText")?.textContent || "";
  if (typeof switchMenu === "function") switchMenu("menu-marketing", "tab3");
  setTimeout(() => {
    const tEl = document.getElementById("draftTitle");
    const bEl = document.getElementById("draftBody");
    const tagEl = document.getElementById("draftTags");
    if (tEl) tEl.value = selectedTitle;
    if (bEl) bEl.value = body;
    if (tagEl && tags) tagEl.value = tags;
    if (typeof onDraftInputChanged === "function") onDraftInputChanged();
    if (typeof runDraftAnalyze === "function") runDraftAnalyze();
  }, 80);
}

function sendAiFacebookToPublisher() {
  const body = document.getElementById("aiFbBodyEditor")?.value || "";
  const fbDraft = aiStudioState.drafts.facebook || {};
  const photoUrl = fbDraft.photo_url || "";
  if (typeof switchMenu === "function") switchMenu("menu-marketing", "tab10");
  setTimeout(() => {
    const ta = document.getElementById("fbDraftInput");
    const photoEl = document.getElementById("fbDraftPhotoUrl");
    if (ta) ta.value = body;
    if (photoEl && photoUrl) photoEl.value = photoUrl;
    if (typeof updateFbPhotoPreview === "function") updateFbPhotoPreview();
    if (typeof checkFacebookDraft === "function") checkFacebookDraft();
  }, 80);
}

async function copyAiStudioCurrent(ch) {
  let text = "";
  if (ch === "blog") {
    const title = document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || "";
    const body = document.getElementById("aiBlogBodyEditor")?.value || "";
    const tags = document.getElementById("aiBlogTagsText")?.textContent || "";
    text = `${title}\n\n${body}\n\n${tags}`.trim();
  } else if (ch === "facebook") {
    text = document.getElementById("aiFbBodyEditor")?.value || "";
  } else {
    text = document.getElementById("aiChannelBodyEditor")?.value || "";
  }
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    if (typeof showGlobalBanner === "function") showGlobalBanner("📋 클립보드에 전체 원고를 복사했습니다.", "green");
  } catch (_) {}
}

async function copyAiFbFirstComment() {
  const val = document.getElementById("aiFbFirstComment")?.value || "";
  if (!val) return;
  try {
    await navigator.clipboard.writeText(val);
    if (typeof showGlobalBanner === "function") showGlobalBanner("📋 페이스북 첫 댓글 문구를 복사했습니다.", "green");
  } catch (_) {}
}

async function saveAiStudioCurrent(ch) {
  const inp = _getAiStudioInputs();
  const d = aiStudioState.drafts[ch] || {};
  let title = inp.topic || `${ch} 초안`;
  let body = "";
  let tags = [];
  let first_comment = "";
  let cta_block = "";

  if (ch === "blog") {
    title = document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || title;
    body = document.getElementById("aiBlogBodyEditor")?.value || d.body || "";
    tags = d.tags || [];
  } else if (ch === "facebook") {
    title = d.hook_line ? String(d.hook_line).split("\n")[0].slice(0, 60) : title;
    body = document.getElementById("aiFbBodyEditor")?.value || d.full_copy || "";
    tags = d.hashtags || [];
    first_comment = document.getElementById("aiFbFirstComment")?.value || d.first_comment || "";
    cta_block = d.cta_block || "";
  } else {
    title = (d.title_candidates && d.title_candidates[0]) || title;
    body = document.getElementById("aiChannelBodyEditor")?.value || d.full_copy || (d.result && d.result.citationMarkdown) || "";
    tags = d.hashtags || [];
    first_comment = d.pinned_comment || "";
  }

  if (!body.trim()) return;
  const res = await fetch("/api/ai/drafts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      channel: ch,
      project_slug: inp.project_slug,
      topic: inp.topic,
      title,
      body,
      tags,
      first_comment,
      cta_block,
      mode: d.used_engine || d.mode || "local_fallback",
      quality: d.quality_report || {},
      meta: {
        requested_engine: d.requested_engine || inp.engine || "auto",
        used_engine: d.used_engine || "local_fallback",
        used_model: d.used_model || "",
      },
    }),
  });
  const saved = await res.json();
  if (saved && saved.ok) {
    if (typeof showGlobalBanner === "function") showGlobalBanner("💾 로컬 초안 보관함에 저장했습니다.", "green");
    loadAiDraftsVault();
  }
}

// ---------- DRAFTS VAULT CRUD ----------
async function loadAiDraftsVault() {
  const box = document.getElementById("aiDraftsVaultTbody");
  if (!box) return;
  const ch = document.getElementById("aiVaultChannelFilter")?.value || "";
  const q = document.getElementById("aiVaultSearchInput")?.value || "";
  try {
    const qs = new URLSearchParams();
    if (ch) qs.set("channel", ch);
    if (q) qs.set("q", q);
    const res = await fetch(`/api/ai/drafts?${qs.toString()}`);
    const data = await res.json();
    aiStudioState.vaultItems = data.items || [];
    if (!aiStudioState.vaultItems.length) {
      box.innerHTML = '<tr><td colspan="5" class="text-muted">저장된 초안이 없습니다. 위에서 원고를 생성한 뒤 [💾 초안 보관함 저장]을 눌러 보관하세요.</td></tr>';
      return;
    }
    box.innerHTML = aiStudioState.vaultItems
      .map((it) => `<tr>
        <td><span class="badge">${escapeHtml(it.channel)}</span></td>
        <td>${escapeHtml(it.title || "(제목 없음)")}</td>
        <td>${escapeHtml(it.mode || "")}</td>
        <td>${escapeHtml(String(it.updated_at || "").slice(0, 16).replace("T", " "))}</td>
        <td style="white-space:nowrap;">
          <button class="btn btn-sm" onclick="loadVaultDraftIntoEditor(${Number(it.id)})">불러오기</button>
          <button class="btn btn-sm" onclick="deleteVaultDraft(${Number(it.id)})">삭제</button>
        </td>
      </tr>`)
      .join("");
  } catch (_) {}
}

function loadVaultDraftIntoEditor(id) {
  const it = aiStudioState.vaultItems.find((x) => Number(x.id) === Number(id));
  if (!it) return;
  const ch = it.channel || "blog";
  aiStudioState.drafts[ch] = {
    ok: true,
    mode: it.mode || "local_fallback",
    channel: ch,
    title_candidates: [it.title || ""],
    body: it.body || "",
    full_copy: it.body || "",
    tags: it.tags || [],
    hashtags: it.tags || [],
    first_comment: it.first_comment || "",
    pinned_comment: it.first_comment || "",
    cta_block: it.cta_block || "",
    quality_report: it.quality || {},
    result: ch === "geo" ? { citationMarkdown: it.body || "" } : undefined,
  };
  switchAiResultTab(ch);
}

async function deleteVaultDraft(id) {
  await fetch(`/api/ai/drafts/${Number(id)}`, { method: "DELETE" });
  loadAiDraftsVault();
}

// ---------- CROSS-TAB 1-CLICK BRIDGES (tab3, tab7, tab10) ----------
async function quickConvertIgToFacebook() {
  const igText = (document.getElementById("igCaptionInput")?.value || "").trim();
  if (typeof switchMenu === "function") switchMenu("menu-marketing", "tab11");
  setTimeout(async () => {
    await initAiWritingStudio();
    const notesEl = document.getElementById("aiStudioFieldNotes");
    if (notesEl && igText) notesEl.value = igText;
    await runAiSingleChannelDraft("facebook");
  }, 80);
}

async function quickGenerateIgCaptionFromStudio() {
  const igText = (document.getElementById("igCaptionInput")?.value || "").trim();
  if (typeof showGlobalBanner === "function") showGlobalBanner("✨ Gemini로 새 인스타 캡션을 생성 중입니다...", "yellow");
  try {
    const res = await fetch("/api/ai/channel-draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel: "instagram", topic: "부산·경남 인테리어 시공 사례", field_notes: igText }),
    });
    const data = await res.json();
    const ta = document.getElementById("igCaptionInput");
    if (ta && data && data.full_copy) {
      ta.value = data.full_copy;
      if (typeof runIgCaptionCheck === "function") runIgCaptionCheck();
      if (typeof showGlobalBanner === "function") showGlobalBanner("✔ 새 인스타 캡션 생성 및 1분 검사 완료!", "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") showGlobalBanner(`✖ 인스타 생성 오류: ${err.message || err}`, "red");
  }
}

async function runFbTabGeminiPolish() {
  const ta = document.getElementById("fbDraftInput");
  if (!ta || !ta.value.trim()) return;
  if (typeof showGlobalBanner === "function") showGlobalBanner("✨ Gemini로 페이스북 본문을 다듬고 있습니다...", "yellow");
  try {
    const res = await fetch("/api/ai/polish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel: "facebook", body: ta.value }),
    });
    const data = await res.json();
    if (data && data.ok && data.result && data.result.polishedBody) {
      ta.value = data.result.polishedBody;
      if (typeof checkFacebookDraft === "function") checkFacebookDraft();
      if (typeof showGlobalBanner === "function") showGlobalBanner(`✔ ${data.notice || "페이스북 Gemini 다듬기 완료"}`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") showGlobalBanner(`✖ 페이스북 다듬기 오류: ${err.message || err}`, "red");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  refreshGeminiStatusBadge();
});
