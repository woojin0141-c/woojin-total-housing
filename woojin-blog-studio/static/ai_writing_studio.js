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
  await loadAiStyleReferences();
  await loadAiSelfLearningStatus();
  await loadAiDraftsVault();
  await refreshAiStudioLiveSchedule();
  aiStudioState.initialized = true;
}

async function loadAiSelfLearningStatus() {
  const el = document.getElementById("aiSelfLearningMeta");
  if (!el) return;
  try {
    const res = await fetch("/api/ai/self-learning/status?limit=5");
    const data = await res.json();
    if (!res.ok || !data.ok) return;
    const fb = data.feedback || {};
    const avoidN = (fb.avoidPhrases || []).length;
    const prefN = (fb.preferredPhrases || []).length;
    const perf = data.performance || {};
    const perfText = perf.topAvgChars ? ` · 상위20% 기준 ${perf.topAvgChars}자/${perf.topAvgImages || 24}장` : "";
    el.textContent = `세대 #${Number(data.generation || 0)} · 사용자 수정 피드백 ${Number(data.feedbackCount || 0)}건 (비선호 ${avoidN} · 선호 ${prefN})${perfText}`;
  } catch (_) {}
}

async function runAiSelfLearningCycle() {
  const btn = document.getElementById("btnAiSelfLearnRun");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ 학습 중...";
  }
  try {
    const res = await fetch("/api/ai/self-learning/run", { method: "POST" });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.detail || "자기학습 실패");
    await Promise.all([loadAiStyleReferences(), loadAiSelfLearningStatus()]);
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`🧠 ${data.summary || "자기학습 완료!"}`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 자기학습 오류: ${err.message || err}`, "red");
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🧠 지금 자기학습";
    }
  }
}

function captureAiEditFeedbackSilently(ch, editedBody, projectSlug = "") {
  const orig = (aiStudioState.originalGeneratedBodies && aiStudioState.originalGeneratedBodies[ch]) || "";
  if (!orig || !editedBody || orig.trim() === String(editedBody).trim()) return;
  fetch("/api/ai/self-learning/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      channel: ch,
      project_slug: projectSlug || "",
      original_body: orig,
      edited_body: String(editedBody),
    }),
  })
    .then((r) => r.json())
    .then((d) => {
      if (d && d.recorded) {
        aiStudioState.originalGeneratedBodies[ch] = String(editedBody);
        loadAiSelfLearningStatus();
      }
    })
    .catch(() => {});
}

async function loadAiStyleReferences() {
  const sel = document.getElementById("aiStudioRefPostSelect");
  const meta = document.getElementById("aiStudioStyleDnaMeta");
  try {
    const res = await fetch("/api/ai/style-references?limit=30");
    const data = await res.json();
    if (!res.ok || !data.ok) return;
    if (sel) {
      const posts = data.posts || [];
      sel.innerHTML =
        '<option value="">-- 자동 매칭 (주제와 같은 카테고리 우진 1위 글 자동 모방) --</option>' +
        posts
          .map(
            (p) =>
              `<option value="${escapeHtml(p.logNo)}">[조회 ${Number(p.views || 0)}] ${escapeHtml(String(p.title || "").slice(0, 48))}</option>`
          )
          .join("");
    }
    if (meta) {
      const m = data.metrics || {};
      const fs = data.formatSignature || {};
      meta.textContent = `학습 완료(${data.analyzedPostsCount || 0}편 · ${data.version || "v4"}) — Woojin구분선 ${fs.brandDividerPct || 0}% · 견적안내 ${fs.quoteNoticePct || 0}% · 평균 문단 ${m.avgCharsPerParagraph || 30}자(짧은호흡 ${m.shortPunchLinePct || 85}%)`;
    }
  } catch (_) {}
}

async function runAiStyleRelearn() {
  const btn = document.getElementById("btnAiStyleRelearn");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ 학습 중...";
  }
  try {
    const res = await fetch("/api/ai/style-relearn", { method: "POST" });
    const data = await res.json();
    if (res.ok && data.ok) {
      await loadAiStyleReferences();
      if (typeof showGlobalBanner === "function") {
        showGlobalBanner(`✔ 우리 블로그 인기글 ${data.analyzedPostsCount || 49}편 양식 DNA(${data.version || "v4-exact"}) 최신 재학습 완료!`, "green");
      }
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 재학습 실패: ${err.message || err}`, "red");
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🔄 49편 다시 학습";
    }
  }
}

const _STUDIO_CH_TO_LIMIT_KEY = {
  blog: "naver_blog",
  instagram: "instagram",
  facebook: "facebook",
  youtube_shorts: "youtube",
};

const _TOMORROW_SLOTS = {
  blog: "내일 10:00 KST",
  facebook: "내일 10:30 KST",
  instagram: "내일 19:30 KST",
  youtube_shorts: "내일 14:00 KST",
  gbp: "내일 11:00 KST",
};

async function refreshAiStudioLiveSchedule() {
  const pillsEl = document.getElementById("aiStudioSchedulePills");
  const listEl = document.getElementById("aiStudioUpcomingScheduleList");
  try {
    const [limRes, boardRes] = await Promise.all([
      fetch("/api/sns/upload-limits").then((r) => r.json()).catch(() => ({})),
      fetch("/api/control/publish-board").then((r) => r.json()).catch(() => ({})),
    ]);
    const platforms = {};
    (limRes.platforms || []).forEach((p) => {
      platforms[String(p.platform || "").toLowerCase()] = p;
    });
    const scheduledItems = boardRes.scheduled || [];
    const scheduledChannels = new Set(scheduledItems.map((s) => String(s.channel || "").toLowerCase()));
    aiStudioState.liveLimits = platforms;
    aiStudioState.scheduledChannels = scheduledChannels;
    aiStudioState.scheduledItems = scheduledItems;

    if (pillsEl) {
      const order = [
        { key: "naver_blog", ch: "blog", icon: "📝", name: "블로그" },
        { key: "instagram", ch: "instagram", icon: "📸", name: "인스타" },
        { key: "facebook", ch: "facebook", icon: "📘", name: "페북" },
        { key: "youtube", ch: "youtube_shorts", icon: "🎬", name: "유튜브" },
      ];
      pillsEl.innerHTML = order
        .map((o) => {
          const p = platforms[o.key] || { todayUsed: 0, dailyLimit: 1, remaining: 1, canUploadNow: true };
          const hasSched = scheduledChannels.has(o.ch);
          const exhausted = Number(p.remaining || 0) <= 0;
          const bg = exhausted ? "#fee2e2" : hasSched ? "#fef3c7" : "#dcfce7";
          const fg = exhausted ? "#991b1b" : hasSched ? "#92400e" : "#166534";
          const status = exhausted ? "오늘 완료" : hasSched ? "예약됨" : "가능";
          return `<span style="padding:3px 7px; border-radius:4px; background:${bg}; color:${fg}; font-weight:600;" title="${escapeHtml(p.statusText || "")}">${o.icon} ${o.name} ${p.todayUsed}/${p.dailyLimit} (${status})</span>`;
        })
        .join("");
    }

    if (listEl) {
      if (scheduledItems.length) {
        listEl.innerHTML =
          `<strong>📌 예약된 스케줄 (${scheduledItems.length}건):</strong> ` +
          scheduledItems
            .slice(0, 4)
            .map((s) => `[${escapeHtml(s.channel)}] ${escapeHtml((s.title || "").slice(0, 18))} (${escapeHtml(s.scheduledAt || "예정")})`)
            .join(" · ");
      } else {
        listEl.textContent = "📌 현재 예약 대기 중인 스케줄이 없습니다.";
      }
    }

    applyScheduleAutoExcludeToCheckboxes();
  } catch (_) {}
}

function applyScheduleAutoExcludeToCheckboxes() {
  const autoExclude = Boolean(document.getElementById("aiStudioAutoExcludeExhausted")?.checked);
  const schedTomorrow = Boolean(document.getElementById("aiStudioScheduleTomorrow")?.checked);
  const platforms = aiStudioState.liveLimits || {};
  const scheduledChannels = aiStudioState.scheduledChannels || new Set();

  document.querySelectorAll('input[name="aiStudioChannel"]').forEach((cb) => {
    const ch = cb.value;
    const limKey = _STUDIO_CH_TO_LIMIT_KEY[ch];
    if (!limKey) return;
    const p = platforms[limKey];
    const exhausted = p && Number(p.remaining || 0) <= 0;
    const hasSched = scheduledChannels.has(ch);

    if (autoExclude && !schedTomorrow && (exhausted || hasSched)) {
      cb.checked = false;
      if (cb.parentElement) cb.parentElement.style.opacity = "0.55";
    } else {
      if (cb.parentElement) cb.parentElement.style.opacity = "1";
    }
  });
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

function _buildAutoKeywords(topic, region, pyeong, category = "") {
  const kws = [];
  const regShort = String(region || "")
    .replace(/부산광역시\s*/g, "부산 ")
    .replace(/경상남도\s*/g, "")
    .trim();
  const gu = (regShort.match(/([가-힣]+구|[가-힣]+군|[가-힣]+시)/) || [])[1] || "";
  const pyMatch = String(pyeong || topic || "").match(/(\d{2}\s*평)/);
  const py = pyMatch ? pyMatch[1].replace(/\s+/g, "") : "";
  const siteClean = String(topic || "")
    .replace(/리모델링|인테리어|올수리|시공|사례|현장/g, "")
    .trim()
    .split(/\s+/)
    .slice(0, 3)
    .join(" ");

  if (siteClean) kws.push(`${siteClean} 인테리어`);
  if (gu) kws.push(`부산 ${gu} 인테리어`);
  if (gu && py) kws.push(`${gu} ${py} 리모델링`);
  else if (py) kws.push(`부산 ${py} 아파트 리모델링`);
  if (String(category || "").includes("관공서") || String(topic || "").includes("관공서")) {
    kws.push("부산 관공서 인테리어");
  } else {
    kws.push("부산 아파트 리모델링");
  }
  kws.push("우진토탈하우징");
  return Array.from(new Set(kws.map((x) => x.replace(/\s+/g, " ").trim()).filter(Boolean))).slice(0, 6);
}

let _aiKwReqSeq = 0;

async function _enrichKeywordsFromKeywordSystem(seedKeywords, baseKeywords) {
  const kwEl = document.getElementById("aiStudioKeywords");
  if (!kwEl || !seedKeywords.length) return;
  const reqId = ++_aiKwReqSeq;
  try {
    const res = await fetch("/api/keywords/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        keywords: seedKeywords.slice(0, 2),
        include_related: true,
        max_related: 12,
      }),
    });
    if (!res.ok || reqId !== _aiKwReqSeq) return;
    const data = await res.json();
    const rows = Array.isArray(data?.rows) ? data.rows : [];
    if (!rows.length) return;
    // Prefer golden/blue-ocean grades, then lower saturation, then higher totalVolume
    const gradeScore = (g) => {
      const s = String(g || "");
      if (s.includes("황금") || s.includes("🟢")) return 3;
      if (s.includes("블루") || s.includes("🟡") || s.includes("보통")) return 2;
      return 1;
    };
    const rankedObjs = [...rows]
      .filter((r) => r && r.keyword && Number(r.totalVolume || 0) >= 10)
      .sort((a, b) => {
        const gs = gradeScore(b.grade) - gradeScore(a.grade);
        if (gs !== 0) return gs;
        const satA = Number(a.saturation ?? 999999);
        const satB = Number(b.saturation ?? 999999);
        if (satA !== satB) return satA - satB;
        return Number(b.totalVolume || 0) - Number(a.totalVolume || 0);
      });
    const ranked = rankedObjs.map((r) => String(r.keyword).trim());
    if (!ranked.length || reqId !== _aiKwReqSeq) return;
    const goldenCnt = rankedObjs.slice(0, 4).filter((r) => gradeScore(r.grade) >= 2).length;
    const merged = Array.from(
      new Set([baseKeywords[0], ...ranked.slice(0, 4), "우진토탈하우징"].filter(Boolean))
    ).slice(0, 6);
    kwEl.value = merged.join(", ");
    const metaEl = document.getElementById("aiStudioKwMeta");
    if (metaEl) {
      metaEl.textContent = goldenCnt > 0
        ? `🟢 황금·블루오션 키워드 ${goldenCnt}개 포함 · 총 ${merged.length}개 자동 반영 (검색량·포화도 기준)`
        : `🔍 네이버 키워드 시스템 추천 ${merged.length}개 반영 (낮은 포화도 우선 정렬)`;
    }
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(
        goldenCnt > 0
          ? `🔍 황금·블루오션 키워드 ${goldenCnt}개 포함 ${merged.length}개 자동 반영 완료!`
          : `🔍 네이버 키워드 시스템 추천 반영 완료 (${merged.length}개)`,
        "green"
      );
    }
  } catch (_) {}
}

async function fetchAiGoldenKeywords(force = false) {
  const kwEl = document.getElementById("aiStudioKeywords");
  if (!kwEl) return;
  if (!force && kwEl.value.trim()) return;
  const topic = (document.getElementById("aiStudioTopic")?.value || "").trim();
  const region = (document.getElementById("aiStudioRegion")?.value || "").trim();
  const pyeong = (document.getElementById("aiStudioPyeong")?.value || "").trim();
  if (!topic && !region && !pyeong) {
    if (force && typeof showGlobalBanner === "function") {
      showGlobalBanner("주제·지역·평형 중 하나 이상을 먼저 입력해 주세요.", "yellow");
    }
    return;
  }
  const baseKws = _buildAutoKeywords(topic, region, pyeong);
  if (!baseKws.length) return;
  if (force || !kwEl.value.trim()) kwEl.value = baseKws.join(", ");
  const metaEl = document.getElementById("aiStudioKwMeta");
  if (metaEl) metaEl.textContent = "⏳ 네이버 키워드 시스템에서 황금키워드 조회 중...";
  await _enrichKeywordsFromKeywordSystem(baseKws.slice(0, 2), baseKws);
}

function onAiFreeTopicChanged() {
  const slug = (document.getElementById("aiStudioProjectSelect")?.value || "").trim();
  if (slug) return; // Project dropdown already handles enrichment
  fetchAiGoldenKeywords(false);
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
  const kwEl = document.getElementById("aiStudioKeywords");
  const notesEl = document.getElementById("aiStudioFieldNotes");
  const titleVal = proj.siteName || proj.title || "";
  const regVal = proj.location || "";
  const pyVal = proj.area || "";
  if (topicEl) topicEl.value = titleVal;
  if (regEl) regEl.value = regVal;
  if (pyEl) pyEl.value = pyVal;
  const baseKws = _buildAutoKeywords(titleVal, regVal, pyVal, proj.category || "");
  if (kwEl) {
    kwEl.value = baseKws.join(", ");
    // Immediately enrich with live Naver SearchAd keyword system (/api/keywords/analyze, 24h cached)
    _enrichKeywordsFromKeywordSystem(baseKws.slice(0, 2), baseKws);
  }
  if (notesEl && !notesEl.value.trim()) {
    const bits = [];
    if (Array.isArray(proj.materials) && proj.materials.length) bits.push(`주요 자재: ${proj.materials.slice(0, 4).join(", ")}`);
    if (Array.isArray(proj.highlights) && proj.highlights.length) bits.push(`시공 포인트: ${proj.highlights.slice(0, 3).join(" / ")}`);
    if (proj.summary) bits.push(proj.summary);
    if (bits.length) notesEl.value = bits.join("\n");
  }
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
  const kwEl = document.getElementById("aiStudioKeywords");
  let kwRaw = (kwEl?.value || "").trim();
  let main_keywords = kwRaw ? kwRaw.split(/[,\n]+/).map((s) => s.trim()).filter(Boolean) : [];
  if (!main_keywords.length && (topic || region || pyeong)) {
    main_keywords = _buildAutoKeywords(topic, region, pyeong);
    if (kwEl) kwEl.value = main_keywords.join(", ");
  }
  const field_notes = (document.getElementById("aiStudioFieldNotes")?.value || "").trim();
  const photo_count = Number(document.getElementById("aiStudioPhotoCount")?.value || 25);
  const style_mode = (document.getElementById("aiStudioStyleMode")?.value || "woojin_exact").trim();
  const reference_log_no = (document.getElementById("aiStudioRefPostSelect")?.value || "").trim();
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
    style_mode,
    reference_log_no,
    channels,
    facebook_post_type: aiStudioState.fbPostType || "case_story",
  };
}

// ---------- MULTI-CHANNEL & SINGLE-CHANNEL GENERATION ----------
async function runAiMultiChannelDraft() {
  const kwEl = document.getElementById("aiStudioKeywords");
  if (kwEl && !kwEl.value.trim()) {
    await fetchAiGoldenKeywords(true);
  }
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
    aiStudioState.originalGeneratedBodies = aiStudioState.originalGeneratedBodies || {};
    for (const ch of Object.keys(drafts)) {
      aiStudioState.drafts[ch] = drafts[ch];
      aiStudioState.originalGeneratedBodies[ch] = (drafts[ch] && (drafts[ch].body || drafts[ch].full_copy)) || "";
    }
    const firstCh = payload.channels[0] || "blog";
    switchAiResultTab(firstCh);
    renderAiChannelSignalBadges(data.signals || {});

    // If "내일 최적 골든타임으로 자동 예약 등록" is checked, auto-save overflow channels as tomorrow scheduled!
    const schedTomorrow = Boolean(document.getElementById("aiStudioScheduleTomorrow")?.checked);
    const platforms = aiStudioState.liveLimits || {};
    const scheduledTodayList = [];
    if (schedTomorrow) {
      for (const ch of Object.keys(drafts)) {
        const limKey = _STUDIO_CH_TO_LIMIT_KEY[ch];
        const p = limKey ? platforms[limKey] : null;
        if (p && Number(p.remaining || 0) <= 0) {
          const dItem = drafts[ch] || {};
          const slotStr = _TOMORROW_SLOTS[ch] || "내일 10:30 KST";
          try {
            await fetch("/api/ai/drafts", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                channel: ch,
                project_slug: payload.project_slug || "",
                topic: payload.topic || "",
                title: (dItem.title_candidates && dItem.title_candidates[0]) || dItem.title || payload.topic || ch,
                body: dItem.body || "",
                tags: dItem.tags || dItem.hashtags || [],
                mode: dItem.mode || "gemini",
                meta: { autoPublish: true, scheduledAt: slotStr, overflowScheduled: true },
              }),
            });
            scheduledTodayList.push(`${ch}→${slotStr}`);
          } catch (_) {}
        }
      }
    }

    if (typeof showGlobalBanner === "function") {
      const schedNote = scheduledTodayList.length ? ` · 📅 내일 자동예약: ${scheduledTodayList.join(", ")}` : "";
      showGlobalBanner(`✔ ${data.channelsGenerated.length}개 채널 원고 생성 및 품질 게이트 검증 완료!${schedNote}`, "green");
    }
    if (document.getElementById("aiStudioIncludeAiImages")?.checked) {
      await runAiGenerateImages();
    }
    // Flush any queued AI images and auto-match Google Drive uploaded site photos for blog
    if (aiStudioState.drafts.blog) {
      if (Array.isArray(aiStudioState.pendingImages) && aiStudioState.pendingImages.length) {
        const queued = aiStudioState.pendingImages.slice();
        aiStudioState.pendingImages = [];
        queued.forEach((im) => _insertPhotoIntoBlogEditor(im, { silent: true }));
      }
      await runAiMatchDrivePhotos(true);
    }
    await refreshAiStudioLiveSchedule();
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

async function runOneStopNaverBlog() {
  const btn = document.getElementById("btnAiOneStopBlog");
  const panel = document.getElementById("aiStudioResultBody");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ 1/3 블로그 원고 + AI사진 + 구글드라이브 실사 생성 중...";
  }
  if (panel) {
    panel.innerHTML = '<div class="alert">🚀 <strong>블로그 원스톱 모드</strong> 실행 중입니다 — ① 원고 생성 → ② AI 참고 시안 + 구글드라이브 실사 자동 삽입 → ③ 1분 품질 검사까지 한 번에 완료합니다. (약 30~60초 소요)</div>';
  }
  try {
    // 1) Generate blog draft + AI reference images in parallel for speed!
    await runAiSingleChannelDraft("blog");
    if (btn) btn.textContent = "⏳ 2/3 AI 참고 시안 생성 및 본문 자동 삽입 중...";
    await runAiGenerateImages();
    if (Array.isArray(aiStudioState.generatedImages) && aiStudioState.generatedImages.length) {
      aiStudioState.generatedImages.slice(0, 2).forEach((im) => _insertPhotoIntoBlogEditor(im, { silent: true }));
    }
    if (btn) btn.textContent = "⏳ 3/3 초안 보관함 저장 및 준비 완료!";
    await saveAiStudioCurrent("blog");
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(
        "🎉 블로그 원스톱 완료! 아래 [📌 제목만 복사] → [🚀 사진+서식 복사 & 네이버 글쓰기 열기]만 누르시면 됩니다.",
        "green"
      );
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🚀 블로그 원스톱 (글작성 + AI사진 + 드라이브실사 + 1분검사 한 번에)";
    }
  }
}

async function runAiSingleChannelDraft(ch) {
  const inp = _getAiStudioInputs();
  const sBtn = document.getElementById(`btnAiSingle_${ch}`);
  const origLabel = sBtn ? sBtn.textContent : "";
  const panel = document.getElementById("aiStudioResultBody");
  if (sBtn) {
    sBtn.disabled = true;
    sBtn.textContent = "⏳ 생성 중...";
  }
  if (panel) {
    panel.innerHTML = `<div class="alert">⏳ <strong>${escapeHtml(ch)}</strong> 원고를 생성 중입니다... (약 20~50초 소요, 잠시만 기다려 주세요)</div>`;
  }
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
        style_mode: inp.style_mode || "woojin_exact",
        reference_log_no: inp.reference_log_no || "",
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
    aiStudioState.originalGeneratedBodies = aiStudioState.originalGeneratedBodies || {};
    aiStudioState.originalGeneratedBodies[ch] = data.body || data.full_copy || "";
    switchAiResultTab(ch);
    if (ch === "blog") {
      if (Array.isArray(aiStudioState.pendingImages) && aiStudioState.pendingImages.length) {
        const queued = aiStudioState.pendingImages.slice();
        aiStudioState.pendingImages = [];
        queued.forEach((im) => _insertPhotoIntoBlogEditor(im, { silent: true }));
      }
      await runAiMatchDrivePhotos(true);
    }
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✔ ${ch} 채널 원고 생성 완료 (${data.mode || "local_fallback"})`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ ${ch} 생성 오류: ${err.message || err}`, "red");
    }
  } finally {
    if (sBtn) {
      sBtn.disabled = false;
      sBtn.textContent = origLabel || `${ch}만`;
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
    const sm = qr.styleMatch || null;
    const styleLine = sm
      ? `<div style="margin-top:4px; font-size:12px;">🎯 <strong>우리 블로그 양식 일치율: ${Number(sm.score || 0)}/100</strong> (${escapeHtml(sm.grade || "")}) · 짧은호흡 ${Number(sm.shortParagraphRatioPct || 0)}% · AI상투어 ${(sm.aiClichesFound || []).length}건${(sm.missing || []).length ? ` · 보완: ${escapeHtml((sm.missing || []).slice(0, 2).join(", "))}` : ""}</div>`
      : "";
    panel.innerHTML = `
      <div class="alert" style="margin-bottom:10px;">
        <strong>${sigIcon} 블로그 품질 리포트</strong> (${escapeHtml(d.mode || "")} · 서명 ${escapeHtml(d.signature_variant || "A")}형) —
        공백제외 <strong>${Number(qr.charCountNoSpace || 0).toLocaleString("ko-KR")}자</strong> ·
        사진마커 <strong>${Number(qr.photoMarkersCount || 0)}곳</strong> ·
        내부유사도 <strong>${Number(qr.maxInternalSimPct || 0)}%</strong> ·
        홈페이지유사도 <strong>${Number(qr.maxHomepageSimPct || 0)}%</strong> ·
        오타 <strong>${(qr.typos || []).length}건</strong>
        ${styleLine}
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
        <button class="btn btn-primary btn-sm" onclick="copyAiStudioCurrent('blog', true)">🚀 사진+서식 복사 & 네이버 글쓰기 열기</button>
        <button class="btn btn-sm" onclick="copyAiBlogTitleOnly()">📌 제목만 복사</button>
        <button class="btn btn-sm" onclick="copyAiStudioCurrent('blog', false)">📋 사진+서식만 복사</button>
        <button class="btn btn-sm" onclick="sendAiBlogToChecker()">🔍 1분 검사기로 보내기</button>
        <button class="btn btn-sm" onclick="polishActiveAiDraft('blog')">✨ Gemini 다시 다듬기</button>
        <button class="btn btn-sm" onclick="saveAiStudioCurrent('blog')">💾 보관함 저장</button>
      </div>
    `;
    _renderInsertedBlogImagesPreview();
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
  if (!ta || !ta.value.trim()) {
    if (typeof showGlobalBanner === "function") showGlobalBanner("다듬을 원고 본문이 비어 있습니다.", "yellow");
    return;
  }
  const polishCh = ch.startsWith("youtube") ? "youtube" : ch;
  const engine = typeof getSelectedAiEngine === "function" ? getSelectedAiEngine() : "auto";
  const selectedTitle =
    ch === "blog"
      ? (document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || "")
      : "";
  if (typeof showGlobalBanner === "function") showGlobalBanner("✨ AI로 문장 흐름·모바일 줄바꿈·7대 표기를 다듬고 있습니다...", "yellow");
  try {
    const res = await fetch("/api/ai/polish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel: polishCh, title: selectedTitle, body: ta.value, engine }),
    });
    const data = await res.json();
    let polished = data?.result?.polishedBody || data?.result?.polished_body || "";
    if (res.ok && data && data.ok && polished) {
      if (ch === "blog" && typeof formatForNaverSmartEditor === "function") {
        polished = formatForNaverSmartEditor(polished).plain.replace(/\r\n/g, "\n");
      }
      ta.value = polished;
      ta.dispatchEvent(new Event("input", { bubbles: true }));
      if (aiStudioState?.drafts?.[ch]) {
        aiStudioState.drafts[ch].body = polished;
      }
      if (ch === "blog") {
        const pureNoSpace = polished
          .replace(/\[사진\s*삽입\s*가이드[^\]]*\]/g, "")
          .replace(/\s+/g, "").length;
        const badge = document.querySelector("#aiStudioResultArea .text-muted, #aiBlogStatsLine");
        if (badge && badge.textContent && badge.textContent.includes("공백제외")) {
          badge.textContent = badge.textContent.replace(/공백제외\s*[\d,]+자/, `공백제외 ${pureNoSpace.toLocaleString()}자`);
        }
      }
      const engLabel = data.used_engine ? ` (${data.used_engine})` : "";
      if (typeof showGlobalBanner === "function") {
        showGlobalBanner(`✔ 원고 다듬기 및 문단 정리 완료${engLabel} — 되돌리려면 Ctrl+Z`, "green");
      }
    } else {
      const msg = data?.detail || data?.fallback_reason || data?.notice || `HTTP ${res.status}`;
      if (typeof showGlobalBanner === "function") showGlobalBanner(`⚠ 다듬기 반영 실패: ${msg}`, "red");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") showGlobalBanner(`✖ 다듬기 오류: ${err.message || err}`, "red");
  }
}

function sendAiBlogToChecker() {
  const selectedTitle = document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || "";
  let rawBody = document.getElementById("aiBlogBodyEditor")?.value || "";
  // Strip trailing studio signature block (with or without `---` divider) so tab3 doesn't append a duplicate closing CTA
  rawBody = rawBody.replace(/\n{1,3}---\s*\n[\s\S]*$/m, "").trim();
  rawBody = rawBody.replace(/\n*\s*상호:\s*우진토탈하우징[\s\S]*$/m, "").trim();
  rawBody = rawBody.replace(/\n*\s*▶\s*관련\s*상세\s*안내\s*바로가기:\s*https?:\/\/\S+\s*$/m, "").trim();

  // If no photos are embedded yet, automatically carry over generated AI images + matched Google Drive photos
  const hasEmbeddedImg = /^!\[[^\]]*\]\([^)\s]+\)$/m.test(rawBody);
  if (!hasEmbeddedImg) {
    const carryList = [
      ...((aiStudioState.drivePhotos || []).slice(0, 4)),
      ...((aiStudioState.generatedImages || []).slice(0, 4)),
    ];
    carryList.forEach((im) => {
      if (!im || !im.url) return;
      const absUrl = _resolveAbsoluteImgUrl(im.url);
      if (rawBody.includes(absUrl)) return;
      const label = String(im.label || "시공 사진").replace(/[\[\]]/g, "");
      const cap = String(im.caption || "").trim();
      const block = cap ? `![${label}](${absUrl})\n${cap}` : `![${label}](${absUrl})`;
      const phRe = /^\[사진[^\]]*\]$/m;
      if (phRe.test(rawBody)) {
        rawBody = rawBody.replace(phRe, block);
      } else {
        rawBody = `${block}\n\n${rawBody}`.trim();
      }
    });
  }

  const body =
    typeof formatForNaverSmartEditor === "function" && rawBody
      ? formatForNaverSmartEditor(rawBody).plain.replace(/\r\n/g, "\n")
      : rawBody;
  const embeddedCount = (body.match(/^!\[[^\]]*\]\([^)\s]+\)$/gm) || []).length;
  const tags = document.getElementById("aiBlogTagsText")?.textContent || "";
  const kwRaw = (document.getElementById("aiStudioKeywords")?.value || "").trim();
  const primaryKw = kwRaw ? kwRaw.split(/[,\n]+/).map((s) => s.trim()).filter(Boolean)[0] || "" : "";
  const photoCnt = Math.max(Number(document.getElementById("aiStudioPhotoCount")?.value || 25), embeddedCount);
  if (typeof switchMenu === "function") switchMenu("menu-marketing", "tab3");
  setTimeout(() => {
    const tEl = document.getElementById("draftTitle");
    const kEl = document.getElementById("draftKeyword");
    const imgEl = document.getElementById("draftImages");
    const bEl = document.getElementById("draftBody");
    const tagEl = document.getElementById("draftTags");
    if (tEl) tEl.value = selectedTitle;
    if (kEl && primaryKw) kEl.value = primaryKw;
    if (imgEl && photoCnt > 0) imgEl.value = String(photoCnt);
    if (bEl) bEl.value = body;
    if (tagEl && tags) tagEl.value = tags;
    if (typeof onDraftInputChanged === "function") onDraftInputChanged();
    if (typeof renderTab3PhotosPreview === "function") renderTab3PhotosPreview();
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

function formatForNaverSmartEditor(rawText) {
  let t = String(rawText || "").replace(/\r\n/g, "\n").trim();
  if (!t) return { plain: "", html: "" };
  // 1) Separate [사진 삽입 가이드: ...] and [BUSAN ... | ...] onto their own blocks
  t = t.replace(/\s*(\[사진\s*삽입\s*가이드[^\]]*\])\s*/g, "\n\n$1\n\n");
  t = t.replace(/\s*(\[[A-Z0-9\s]+[\|｜][^\]]+\])\s*/g, "$1\n\n");
  // 2) Separate section headings (■ 01. ... / 1. ... / 2. ...) so numbers never stick to the previous sentence
  t = t.replace(/\s*(■\s*\d+\.\s+[^\n■\[]{2,45})/g, "\n\n$1\n\n");
  t = t.replace(/(^|[\n.!?]\s*)([1-9]\.\s+[^\n:]{2,40}:)/g, "$1\n\n$2\n\n");
  t = t.replace(/([.!?])\s+([1-9]\.\s+(?=[가-힣]))/g, "$1\n\n$2");
  // 3) Break dense paragraphs into mobile-friendly 1~2 sentence chunks (never split after bare `1.`)
  const blocks = t.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);
  const spacedBlocks = [];
  for (const b of blocks) {
    if (b.startsWith("[사진") || b.startsWith("#") || b.length <= 95) {
      spacedBlocks.push(b);
      continue;
    }
    const sentences = b.split(/(?<!\b\d)(?<=[.!?])\s+(?=[가-힣A-Za-z0-9\[\(])/);
    let buf = [];
    for (const s of sentences) {
      buf.push(s.trim());
      if (buf.length >= 2 || buf.join(" ").length >= 90) {
        spacedBlocks.push(buf.join(" "));
        buf = [];
      }
    }
    if (buf.length) spacedBlocks.push(buf.join(" "));
  }
  const plain = spacedBlocks.join("\r\n\r\n");
  const imgLineRe = /^!\[([^\]]*)\]\(([^)\s]+)\)$/;
  const html = spacedBlocks
    .map((b) => {
      const lines = b.split("\n").map((l) => l.trim()).filter(Boolean);
      const imgMatch = lines.length ? lines[0].match(imgLineRe) : null;
      if (imgMatch) {
        const alt = imgMatch[1]
          .replace(/&/g, "&amp;")
          .replace(/"/g, "&quot;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;");
        let src = imgMatch[2].trim();
        if (src.startsWith("/")) {
          src = `${window.location.origin}${src}`;
        }
        const safeSrc = src.replace(/"/g, "&quot;");
        const capLines = lines.slice(1).map((l) =>
          l.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        );
        const capHtml = capLines.length
          ? `<p style="text-align:center;color:#666;font-size:13px;margin:6px 0 18px 0;">${capLines.join("<br>")}</p>`
          : "";
        return `<p style="text-align:center;margin:18px 0 6px 0;"><img src="${safeSrc}" alt="${alt}" style="max-width:100%;height:auto;display:block;margin:0 auto;" /></p>${capHtml}<p><br></p>`;
      }
      const esc = b
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\n/g, "<br>");
      if (b.startsWith("[사진")) {
        return `<p style="color:#888;margin:16px 0;">${esc}</p><p><br></p>`;
      }
      if (/^woojin design interior$/i.test(b.trim())) {
        return `<p style="text-align:center;color:#999;letter-spacing:2px;font-size:12px;margin:26px 0 6px 0;">${esc}</p>`;
      }
      if (b.startsWith("│") || b.startsWith("▶개요") || /^[1-9]\.\s+/.test(b)) {
        return `<p style="font-weight:700;font-size:17px;margin:14px 0 10px 0;color:#181818;">${esc}</p><p><br></p>`;
      }
      return `<p style="margin:0 0 12px 0;line-height:1.8;">${esc}</p><p><br></p>`;
    })
    .join("");
  return { plain, html };
}

async function _copyRichOrPlain(plain, html) {
  // 1) Modern ClipboardItem (HTTPS / localhost)
  if (html && navigator.clipboard && typeof ClipboardItem !== "undefined" && navigator.clipboard.write) {
    try {
      await navigator.clipboard.write([
        new ClipboardItem({
          "text/html": new Blob([html], { type: "text/html" }),
          "text/plain": new Blob([plain], { type: "text/plain" }),
        }),
      ]);
      return true;
    } catch (_) {}
  }
  // 2) LAN HTTP fallback: temporary contenteditable selection copy (preserves HTML <p> for Naver SmartEditor ONE!)
  if (html) {
    try {
      const div = document.createElement("div");
      div.contentEditable = "true";
      div.style.position = "fixed";
      div.style.left = "-9999px";
      div.innerHTML = html;
      document.body.appendChild(div);
      const range = document.createRange();
      range.selectNodeContents(div);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      const ok = document.execCommand("copy");
      sel.removeAllRanges();
      document.body.removeChild(div);
      if (ok) return true;
    } catch (_) {}
  }
  // 3) Plain text fallback
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(plain);
      return true;
    }
  } catch (_) {}
  const ta = document.createElement("textarea");
  ta.value = plain;
  ta.style.position = "fixed";
  ta.style.left = "-9999px";
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(ta);
  return ok;
}

async function _imageUrlToInlineDataUrl(url) {
  // Only convert localhost/relative images to inline JPEG data URLs so Naver SmartEditor ONE can paste them without fetching localhost
  const s = String(url || "").trim();
  const isLocal = s.startsWith("/") || /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//i.test(s);
  if (!isLocal) return s;
  try {
    const abs = s.startsWith("/") ? `${window.location.origin}${s}` : s;
    const resp = await fetch(abs);
    if (!resp.ok) return abs;
    const blob = await resp.blob();
    const imgUrl = URL.createObjectURL(blob);
    try {
      const img = await new Promise((resolve, reject) => {
        const el = new Image();
        el.onload = () => resolve(el);
        el.onerror = reject;
        el.src = imgUrl;
      });
      const maxW = 900;
      const scale = img.naturalWidth > maxW ? maxW / img.naturalWidth : 1;
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL("image/jpeg", 0.86);
    } finally {
      URL.revokeObjectURL(imgUrl);
    }
  } catch (_) {
    return s;
  }
}

async function formatForNaverSmartEditorAsync(raw) {
  const base = formatForNaverSmartEditor(raw);
  const imgSrcMatches = Array.from(base.html.matchAll(/<img src="([^"]+)"/g));
  let html = base.html;
  for (const m of imgSrcMatches) {
    const orig = m[1];
    if (/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//i.test(orig) || orig.startsWith("/")) {
      const dataUrl = await _imageUrlToInlineDataUrl(orig);
      if (dataUrl && dataUrl !== orig) {
        html = html.split(`src="${orig}"`).join(`src="${dataUrl}"`);
      }
    }
  }
  return { plain: base.plain, html };
}

async function copyAiBlogTitleOnly() {
  const title = (document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || "").trim();
  if (!title) return;
  const ok = await _copyRichOrPlain(title, "");
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(ok ? `📌 제목 복사 완료! 스마트에디터 [제목] 칸에 Ctrl+V 하세요: "${title}"` : "⚠ 제목 복사 실패", ok ? "green" : "red");
  }
}

async function copyAiStudioCurrent(ch, openNaver = false) {
  let text = "";
  let html = "";
  if (ch === "blog") {
    const body = document.getElementById("aiBlogBodyEditor")?.value || "";
    const tags = document.getElementById("aiBlogTagsText")?.textContent || "";
    const raw = `${body}\n\n${tags}`.trim();
    const formatted = await formatForNaverSmartEditorAsync(raw);
    text = formatted.plain;
    html = formatted.html;
  } else if (ch === "facebook") {
    text = document.getElementById("aiFbBodyEditor")?.value || "";
  } else {
    text = document.getElementById("aiChannelBodyEditor")?.value || "";
  }
  if (!text) return;
  const inp = _getAiStudioInputs();
  captureAiEditFeedbackSilently(ch, ch === "blog" ? (document.getElementById("aiBlogBodyEditor")?.value || "") : text, inp.project_slug || "");
  const ok = await _copyRichOrPlain(text, html);
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(
      ok
        ? "📋 사진(실제 이미지) + 스마트에디터 서식 복사 완료! 본문에 Ctrl+V 하세요. (제목은 [📌 제목만 복사] 이용)"
        : "⚠ 복사에 실패했습니다. 브라우저 권한을 확인해 주세요.",
      ok ? "green" : "red"
    );
  }
  if (ok && ch === "blog") {
    // Record used photo URLs so they are automatically excluded from future blog recommendations (1-cut 1-use)
    const bodyNow = document.getElementById("aiBlogBodyEditor")?.value || "";
    const usedUrls = Array.from(bodyNow.matchAll(/^!\[[^\]]*\]\(([^)\s]+)\)$/gm)).map((m) => m[1]);
    if (usedUrls.length) {
      const inp = _getAiStudioInputs();
      fetch("/api/ai/mark-photos-used", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          urls: usedUrls,
          project_slug: inp.project_slug || "",
          title: document.querySelector('input[name="aiBlogTitleChoice"]:checked')?.value || inp.topic || "",
        }),
      }).catch(() => {});
    }
    if (openNaver) {
      window.open("https://blog.naver.com/GoBlogWrite.naver?blogId=woojin0141", "_blank", "noopener");
    }
  }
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
      captureAiEditFeedbackSilently(ch, body, inp.project_slug || "");
      if (typeof showGlobalBanner === "function") showGlobalBanner("💾 로컬 초안 보관함에 저장했습니다 (수정 내용은 자기학습에 자동 반영됨).", "green");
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

// ---------- FREE-TOPIC AI REFERENCE IMAGE GENERATION ----------
function toggleAiImageOptions() {
  const chk = document.getElementById("aiStudioIncludeAiImages");
  const row = document.getElementById("aiStudioImageOptionsRow");
  if (row) row.style.display = chk && chk.checked ? "grid" : "none";
}

async function runAiGenerateImages() {
  const topic = (document.getElementById("aiStudioTopic")?.value || "").trim();
  const region = (document.getElementById("aiStudioRegion")?.value || "").trim();
  const pyeong = (document.getElementById("aiStudioPyeong")?.value || "").trim();
  const field_notes = (document.getElementById("aiStudioFieldNotes")?.value || "").trim();
  const count = Number(document.getElementById("aiStudioAiImageCount")?.value || 2);
  const style = (document.getElementById("aiStudioAiImageStyle")?.value || "interior_concept").trim();
  const custom_prompt = (document.getElementById("aiStudioCustomImagePrompt")?.value || "").trim();
  const box = document.getElementById("aiStudioGeneratedImagesBox");
  const btn = document.getElementById("btnAiGenImagesOnly");

  if (!topic) {
    if (typeof showGlobalBanner === "function") showGlobalBanner("AI 참고 시안 이미지를 만들 '주제 / 현장명'을 먼저 입력해 주세요.", "yellow");
    return;
  }
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ 생성 중...";
  }
  if (box) {
    box.innerHTML = '<div class="alert">🖼️ Gemini 이미지 모델로 자유 주제 AI 참고 시안 이미지를 생성 중입니다... (10~25초 소요)</div>';
  }
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(`🖼️ AI 참고 시안 이미지 ${count}장을 생성 중입니다...`, "yellow");
  }
  try {
    const res = await fetch("/api/ai/generate-images", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic, region, pyeong, style, count, field_notes, custom_prompt }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      throw new Error(data.error || data.detail || "AI 이미지 생성 실패");
    }
    aiStudioState.generatedImages = data.images || [];
    renderAiGeneratedImages(data);
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✔ ${data.notice || "AI 참고 시안 이미지 생성 완료!"}`, "green");
    }
  } catch (err) {
    if (box) {
      box.innerHTML = `<div class="alert alert-red">⚠ AI 이미지 생성 실패: ${escapeHtml(err.message || String(err))}</div>`;
    }
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ AI 이미지 생성 오류: ${err.message || err}`, "red");
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "이미지만 생성";
    }
  }
}

function renderAiGeneratedImages(data) {
  const box = document.getElementById("aiStudioGeneratedImagesBox");
  if (!box) return;
  const imgs = (data && data.images) || aiStudioState.generatedImages || [];
  if (!imgs.length) {
    box.innerHTML = "";
    return;
  }
  const cards = imgs
    .map(
      (im, i) => `
      <div style="border:1px solid #e5e3dd; padding:8px; background:#fff;">
        <img src="${escapeHtml(im.url)}" alt="${escapeHtml(im.label)}" style="width:100%; height:140px; object-fit:cover; display:block; margin-bottom:6px;" />
        <div style="font-size:12px; font-weight:600; margin-bottom:4px;">${Number(im.index || i + 1)}. ${escapeHtml(im.label)}</div>
        <div class="text-muted" style="font-size:11px; margin-bottom:6px;">${escapeHtml(im.caption)}</div>
        <div style="display:flex; gap:4px; flex-wrap:wrap;">
          <a class="btn btn-sm" href="${safeUrl(im.url)}" download="${escapeHtml(im.filename)}">⬇ 저장</a>
          <button type="button" class="btn btn-sm" onclick="copyAiImageCaption(${i})">📋 캡션 복사</button>
          <button type="button" class="btn btn-sm" onclick="insertAiImageMarkerToBlog(${i})">📌 본문 삽입</button>
        </div>
      </div>`
    )
    .join("");
  box.innerHTML = `
    <div style="border:1px solid #d4d4d8; padding:12px; background:#faf9f6;">
      <div class="flex-between" style="margin-bottom:8px; gap:8px; flex-wrap:wrap;">
        <strong>🖼️ 생성된 AI 참고 시안 (${imgs.length}장 · ${escapeHtml(data?.modelUsed || "Gemini Image")})</strong>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary btn-sm" onclick="insertAllAiImagesToBlog()">📌 ${imgs.length}장 본문 일괄 삽입</button>
          <button type="button" class="btn btn-sm" onclick="runAiMatchDrivePhotos(false)">📂 구글드라이브 관련 실사 불러오기</button>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(210px, 1fr)); gap:10px;">
        ${cards}
      </div>
    </div>
    <div id="aiStudioDrivePhotosBox" style="margin-top:10px;"></div>
  `;
  if (Array.isArray(aiStudioState.drivePhotos) && aiStudioState.drivePhotos.length) {
    renderAiDrivePhotos({ images: aiStudioState.drivePhotos, matchedTitle: aiStudioState.driveMatchedTitle || "" });
  }
}

function _resolveAbsoluteImgUrl(url) {
  const s = String(url || "").trim();
  if (!s) return "";
  if (/^https?:\/\//i.test(s)) return s;
  if (s.startsWith("/")) return `${window.location.origin}${s}`;
  return `${window.location.origin}/${s}`;
}

function _renderInsertedBlogImagesPreview() {
  const ta = document.getElementById("aiBlogBodyEditor");
  if (!ta) return;
  let strip = document.getElementById("aiBlogInsertedPhotosPreview");
  if (!strip) {
    strip = document.createElement("div");
    strip.id = "aiBlogInsertedPhotosPreview";
    strip.style.marginTop = "8px";
    ta.parentNode && ta.parentNode.insertBefore(strip, ta.nextSibling);
  }
  const matches = Array.from(String(ta.value || "").matchAll(/^!\[([^\]]*)\]\(([^)\s]+)\)$/gm));
  if (!matches.length) {
    strip.innerHTML = "";
    return;
  }
  strip.innerHTML = `
    <div style="border:1px solid #d4d4d8; background:#faf9f6; padding:8px;">
      <div style="font-size:12px; font-weight:700; margin-bottom:6px;">🖼️ 본문에 삽입된 사진 (${matches.length}장 · 복사 시 실제 이미지로 붙여넣기됨)</div>
      <div style="display:flex; gap:8px; overflow-x:auto; padding-bottom:4px;">
        ${matches
          .map(
            (m, i) => `
            <div style="flex:0 0 120px; width:120px; max-width:120px; overflow:hidden; border:1px solid #e5e3dd; background:#fff; padding:4px; text-align:center;">
              <img src="${escapeHtml(m[2])}" alt="${escapeHtml(m[1])}" style="width:110px; height:72px; object-fit:cover; display:block; margin:0 auto;" />
              <div style="font-size:10px; color:#555; margin-top:3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${escapeHtml(m[1])}">${i + 1}. ${escapeHtml(m[1])}</div>
            </div>`
          )
          .join("")}
      </div>
    </div>
  `;
}

function _insertPhotoIntoBlogEditor(im, opts = {}) {
  if (!im || !im.url) return false;
  let ta = document.getElementById("aiBlogBodyEditor");
  // If blog draft exists but user is viewing another channel tab, auto-switch to blog tab first!
  if (!ta && aiStudioState.drafts && aiStudioState.drafts.blog && typeof switchAiResultTab === "function") {
    switchAiResultTab("blog");
    ta = document.getElementById("aiBlogBodyEditor");
  }
  if (!ta) {
    // Queue for automatic insertion as soon as blog draft is generated
    aiStudioState.pendingImages = aiStudioState.pendingImages || [];
    if (!aiStudioState.pendingImages.some((x) => x.url === im.url)) {
      aiStudioState.pendingImages.push(im);
    }
    if (!opts.silent && typeof showGlobalBanner === "function") {
      showGlobalBanner(
        `📌 '${im.label}' 삽입 예약됨! [✨ 선택 채널 한 번에 글작성]을 누르면 본문에 자동 삽입됩니다.`,
        "green"
      );
    }
    return true;
  }

  const absUrl = _resolveAbsoluteImgUrl(im.url);
  if (String(ta.value || "").includes(absUrl)) {
    if (!opts.silent && typeof showGlobalBanner === "function") {
      showGlobalBanner(`ℹ '${im.label}' 사진은 이미 본문에 삽입되어 있습니다.`, "yellow");
    }
    _renderInsertedBlogImagesPreview();
    return true;
  }

  const label = String(im.label || "시공 사진").replace(/[\[\]]/g, "");
  const cap = String(im.caption || "").trim();
  const block = cap ? `![${label}](${absUrl})\n${cap}` : `![${label}](${absUrl})`;

  // Smart placement: replace first [사진...] placeholder if present, else insert at cursor or top
  const placeholderRe = /^\[사진[^\]]*\]$/m;
  if (placeholderRe.test(ta.value)) {
    ta.value = ta.value.replace(placeholderRe, block);
  } else if (typeof ta.selectionStart === "number" && ta.selectionStart > 0 && ta.selectionStart < ta.value.length) {
    const pos = ta.selectionStart;
    ta.value = `${ta.value.slice(0, pos)}\n\n${block}\n\n${ta.value.slice(pos)}`.trim();
  } else {
    ta.value = `${block}\n\n${ta.value}`.trim();
  }

  if (aiStudioState.drafts && aiStudioState.drafts.blog) {
    aiStudioState.drafts.blog.body = ta.value;
  }
  ta.dispatchEvent(new Event("input", { bubbles: true }));
  _renderInsertedBlogImagesPreview();
  if (!opts.silent && typeof showGlobalBanner === "function") {
    showGlobalBanner(`📌 '${im.label}' 사진을 본문에 삽입했습니다! (복사 시 실제 이미지 포함)`, "green");
  }
  return true;
}

async function copyAiImageCaption(idx) {
  const im = (aiStudioState.generatedImages || [])[idx];
  if (!im || !im.caption) return;
  const ok = typeof _copyRichOrPlain === "function" ? await _copyRichOrPlain(im.caption, "") : false;
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(ok ? "📋 AI 참고 시안 캡션을 복사했습니다." : "⚠ 캡션 복사 실패", ok ? "green" : "red");
  }
}

function insertAiImageMarkerToBlog(idx) {
  const im = (aiStudioState.generatedImages || [])[idx];
  if (!im) return;
  _insertPhotoIntoBlogEditor(im);
}

function insertAllAiImagesToBlog() {
  const imgs = aiStudioState.generatedImages || [];
  if (!imgs.length) return;
  let count = 0;
  imgs.forEach((im) => {
    if (_insertPhotoIntoBlogEditor(im, { silent: true })) count += 1;
  });
  if (typeof showGlobalBanner === "function") {
    const hasEditor = Boolean(document.getElementById("aiBlogBodyEditor"));
    showGlobalBanner(
      hasEditor
        ? `📌 AI 참고 시안 ${count}장을 본문에 일괄 삽입했습니다! ([🚀 사진+서식 복사 & 네이버 글쓰기 열기] 시 이미지 포함)`
        : `📌 AI 참고 시안 ${count}장이 본문 자동 삽입 대기열에 등록되었습니다!`,
      "green"
    );
  }
}

async function runAiMatchDrivePhotos(autoInsert = false) {
  const inp = _getAiStudioInputs();
  const payload = {
    topic: inp.topic || "",
    region: inp.region || "",
    pyeong: inp.pyeong || "",
    project_slug: inp.project_slug || "",
    max_photos: 6,
  };
  try {
    const res = await fetch("/api/ai/match-drive-photos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) return;
    aiStudioState.drivePhotos = data.images || [];
    aiStudioState.driveMatchedTitle = data.matchedTitle || "";
    renderAiDrivePhotos(data);
    if (autoInsert && aiStudioState.drivePhotos.length && document.getElementById("aiBlogBodyEditor")) {
      let inserted = 0;
      aiStudioState.drivePhotos.slice(0, 4).forEach((im) => {
        if (_insertPhotoIntoBlogEditor(im, { silent: true })) inserted += 1;
      });
      if (inserted > 0 && typeof showGlobalBanner === "function") {
        showGlobalBanner(
          `📂 구글드라이브 관련 실사 ${inserted}장(${data.matchedTitle || "연관 현장"})을 본문에 자동 삽입했습니다!`,
          "green"
        );
      }
    }
  } catch (_) {}
}

function renderAiDrivePhotos(data) {
  let box = document.getElementById("aiStudioDrivePhotosBox");
  if (!box) {
    const parent = document.getElementById("aiStudioGeneratedImagesBox");
    if (!parent) return;
    box = document.createElement("div");
    box.id = "aiStudioDrivePhotosBox";
    box.style.marginTop = "10px";
    parent.appendChild(box);
  }
  const imgs = (data && data.images) || aiStudioState.drivePhotos || [];
  if (!imgs.length) {
    box.innerHTML = "";
    return;
  }
  const cards = imgs
    .map(
      (im, i) => `
      <div style="border:1px solid #cbd5e1; padding:8px; background:#fff;">
        <img src="${escapeHtml(im.url)}" alt="${escapeHtml(im.label)}" style="width:100%; height:130px; object-fit:cover; display:block; margin-bottom:6px;" />
        <div style="font-size:12px; font-weight:600; margin-bottom:4px;">${i + 1}. ${escapeHtml(im.label)}</div>
        <div class="text-muted" style="font-size:11px; margin-bottom:6px;">${escapeHtml(im.caption)}</div>
        <div style="display:flex; gap:4px; flex-wrap:wrap;">
          <button type="button" class="btn btn-sm" onclick="insertDrivePhotoToBlog(${i})">📌 삽입</button>
          <button type="button" class="btn btn-sm" onclick="runAiRemixDrivePhoto(${i}, 'ai')">✨ AI요소+해시</button>
          <button type="button" class="btn btn-sm" onclick="runAiRemixDrivePhoto(${i}, 'hash')">🔐 해시변경</button>
        </div>
      </div>`
    )
    .join("");
  box.innerHTML = `
    <div style="border:1px solid #93c5fd; padding:12px; background:#f0f7ff;">
      <div class="flex-between" style="margin-bottom:8px; gap:8px; flex-wrap:wrap;">
        <div>
          <strong>📂 구글드라이브 미사용 실사 (${imgs.length}장 · ${escapeHtml(data?.matchedTitle || "연관 현장")})</strong>
          <div class="text-muted" style="font-size:11px; margin-top:2px;">${escapeHtml(data?.notice || "기존 사용 사진 자동 제외 · 1컷 1사용 원칙 적용")}</div>
        </div>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn btn-sm" onclick="runAiBatchRehashDrivePhotos('hash_only_pro')">🔐 전체 해시값 일괄 변경</button>
          <button type="button" class="btn btn-sm" onclick="generateAndInsertInfoTableCard()">📊 시공 기준표 카드</button>
          <button type="button" class="btn btn-primary btn-sm" onclick="insertAllDrivePhotosToBlog()">📌 미사용 실사 일괄 삽입</button>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(200px, 1fr)); gap:10px;">
        ${cards}
      </div>
    </div>
    <div id="aiStudioRemixedPhotosBox" style="margin-top:10px;"></div>
  `;
  if (Array.isArray(aiStudioState.remixedPhotos) && aiStudioState.remixedPhotos.length) {
    renderAiRemixedPhotos();
  }
}

function renderAiRemixedPhotos() {
  let box = document.getElementById("aiStudioRemixedPhotosBox");
  if (!box) {
    const parent = document.getElementById("aiStudioGeneratedImagesBox");
    if (!parent) return;
    box = document.createElement("div");
    box.id = "aiStudioRemixedPhotosBox";
    box.style.marginTop = "10px";
    parent.appendChild(box);
  }
  const list = aiStudioState.remixedPhotos || [];
  if (!list.length) {
    box.innerHTML = "";
    return;
  }
  const cards = list
    .map((im, i) => {
      const hc = im.hashChange || {};
      const badge = im.aiApplied ? "✨ AI요소 추가 + 해시변경" : "🔐 실사 해시값 리셋";
      return `
        <div style="border:1px solid #181818; padding:8px; background:#fff;">
          <img src="${escapeHtml(im.url)}" alt="${escapeHtml(im.label || "변환 사진")}" style="width:100%; height:135px; object-fit:cover; display:block; margin-bottom:6px;" />
          <div style="font-size:12px; font-weight:700; margin-bottom:3px;">${escapeHtml(badge)}</div>
          <div class="text-muted" style="font-size:11px; margin-bottom:4px;">SHA: ${escapeHtml(hc.origSha256 || "")} → <strong>${escapeHtml(hc.newSha256 || "")}</strong> · pHash 거리 <strong>${Number(hc.dhashDistance || 0)}</strong></div>
          <div style="display:flex; gap:4px; flex-wrap:wrap;">
            <button type="button" class="btn btn-primary btn-sm" onclick="insertRemixedPhotoToBlog(${i})">📌 본문 삽입</button>
            <a class="btn btn-sm" href="${safeUrl(im.url)}" download="${escapeHtml(im.filename || "remix.webp")}">⬇ 저장</a>
          </div>
        </div>
      `;
    })
    .join("");
  box.innerHTML = `
    <div style="border:1px solid #181818; padding:12px; background:#f8f7f4;">
      <div class="flex-between" style="margin-bottom:8px; gap:6px; flex-wrap:wrap;">
        <strong>✨ AI 요소 추가 · 해시값 변경 완료 (${list.length}장 · EXIF 제거됨)</strong>
        <button type="button" class="btn btn-primary btn-sm" onclick="insertAllRemixedPhotosToBlog()">📌 ${list.length}장 본문 일괄 삽입</button>
      </div>
      <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(210px, 1fr)); gap:10px;">
        ${cards}
      </div>
    </div>
  `;
}

function insertRemixedPhotoToBlog(idx) {
  const im = (aiStudioState.remixedPhotos || [])[idx];
  if (!im) return;
  _insertPhotoIntoBlogEditor(im);
}

function insertAllRemixedPhotosToBlog() {
  const list = aiStudioState.remixedPhotos || [];
  if (!list.length) return;
  let cnt = 0;
  list.forEach((im) => {
    if (_insertPhotoIntoBlogEditor(im, { silent: true })) cnt += 1;
  });
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(`📌 해시 변경·AI 보정 사진 ${cnt}장을 본문에 일괄 삽입했습니다!`, "green");
  }
}

async function runAiRemixUploadedPhoto() {
  const fileInp = document.getElementById("aiRemixFileInput");
  const file = fileInp && fileInp.files && fileInp.files[0];
  if (!file) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner("먼저 파일 선택에서 기존 시공 사진을 선택하거나, 아래 구글드라이브 실사 카드의 [✨ AI요소+해시] 버튼을 눌러주세요.", "yellow");
    }
    return;
  }
  const preset = (document.getElementById("aiRemixPresetSelect")?.value || "plants_staging").trim();
  const customInst = (document.getElementById("aiRemixCustomInput")?.value || "").trim();
  const topic = (document.getElementById("aiStudioTopic")?.value || "").trim();
  const btn = document.getElementById("btnAiRemixUpload");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ 처리 중...";
  }
  try {
    const b64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(new Error("파일 읽기 실패"));
      reader.readAsDataURL(file);
    });
    const res = await fetch("/api/ai/remix-photo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_base64: b64,
        element_preset: preset,
        custom_instruction: customInst,
        topic,
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.detail || data.error || "변환 실패");
    aiStudioState.remixedPhotos = aiStudioState.remixedPhotos || [];
    aiStudioState.remixedPhotos.unshift(data);
    renderAiRemixedPhotos();
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(data.notice || "✨ AI 요소 추가 및 해시값 변경 완료!", "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 사진 변환 오류: ${err.message || err}`, "red");
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "✨ 업로드 사진 AI 요소 추가 + 해시 변경";
    }
  }
}

async function runAiRemixDrivePhoto(idx, mode) {
  const im = (aiStudioState.drivePhotos || [])[idx];
  if (!im) return;
  const preset =
    mode === "hash"
      ? "hash_only_pro"
      : (document.getElementById("aiRemixPresetSelect")?.value || "plants_staging").trim();
  const customInst = (document.getElementById("aiRemixCustomInput")?.value || "").trim();
  const topic = (document.getElementById("aiStudioTopic")?.value || "").trim();
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(
      preset === "hash_only_pro"
        ? `🔐 '${im.label}' 실사 해시값(SHA-256·pHash)·EXIF 변경 중...`
        : `✨ '${im.label}' 실사에 AI 요소 추가 + 해시값 변경 중... (10~20초 소요)`,
      "yellow"
    );
  }
  try {
    const res = await fetch("/api/ai/remix-photo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        local_path: im.localPath || "",
        photo_url: im.url || "",
        element_preset: preset,
        custom_instruction: customInst,
        topic: topic || im.label || "",
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.detail || data.error || "변환 실패");
    aiStudioState.remixedPhotos = aiStudioState.remixedPhotos || [];
    aiStudioState.remixedPhotos.unshift(data);
    renderAiRemixedPhotos();
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(data.notice || "✔ 변환 완료!", "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 사진 변환 오류: ${err.message || err}`, "red");
    }
  }
}

async function runAiBatchRehashDrivePhotos(preset = "hash_only_pro") {
  const imgs = aiStudioState.drivePhotos || [];
  if (!imgs.length) return;
  const topic = (document.getElementById("aiStudioTopic")?.value || "").trim();
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(`🔐 드라이브 실사 ${imgs.length}장 해시값(SHA-256·pHash)·EXIF 일괄 변경 중...`, "yellow");
  }
  try {
    const res = await fetch("/api/ai/batch-rehash-photos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        items: imgs.map((x) => ({ localPath: x.localPath || "", url: x.url || "", label: x.label || "" })),
        element_preset: preset,
        topic,
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.detail || "일괄 변경 실패");
    aiStudioState.remixedPhotos = (data.images || []).concat(aiStudioState.remixedPhotos || []).slice(0, 12);
    renderAiRemixedPhotos();
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✔ ${data.notice}`, "green");
    }
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 일괄 해시 변경 오류: ${err.message || err}`, "red");
    }
  }
}

async function generateAndInsertInfoTableCard() {
  const inp = _getAiStudioInputs();
  const topic = inp.topic || "우진토탈하우징 시공 기준표";
  const low = `${topic} ${inp.region || ""} ${inp.field_notes || ""}`.toLowerCase();

  let headers = ["공정 항목", "우진 직영 표준 스펙", "핵심 체크포인트"];
  let rows = [
    ["상담·실측", "2층 예약제 쇼룸 실물 비교", "1층 건자재 직영 단가 확정 견적"],
    ["마감 자재", "LX하우시스 · 현대L&C · 현대리바트", "정품 자재 시험성적서·A/S 보증"],
    ["시공 관리", "전담 소장 직접 감리", "공정별 사진 공유 및 하자 즉시 대응"],
    ["매장·문의", "부산 사상구 강변대로 570 D동 7호", "051-311-0141 (평일 08:30~18:00)"],
  ];
  let cardTitle = `${topic} — 우진토탈하우징 시공 기준표`;

  if (/신축|입주|디아이엘|리오몬트|에코델타|우미린|무옵션/.test(low)) {
    headers = ["신축 입주 공정", "추천 자재 · 스펙", "시공 기간 · 포인트"];
    rows = [
      ["현관 중문", "초슬림 3연동 / 원슬라이딩", "반나절 · 방풍·방음·프라이버시"],
      ["조명 · 실링팬", "우물천장 3000K 간접등 + COB + 실링팬", "1일 · 천장 보강 및 눈부심 최소화"],
      ["냉장고장 · 필름", "키친핏 리폼 + 현대L&C 보닥필름", "1일 · 1층 경남 총판 직공급 단가"],
      ["탄성 · 줄눈", "바이오 탄성코트 + 에폭시 줄눈", "1일 · 결로·곰팡이·오염 사전 차단"],
    ];
  } else if (/욕실|화장실|휴젠뜨|포세린/.test(low)) {
    headers = ["욕실 공정", "우진 호텔식 표준 스펙", "핵심 체크포인트"];
    rows = [
      ["타일 · 코너", "600×600 포세린 + 45도 졸리컷", "독일 아덱스 방수·줄눈재 정석 시공"],
      ["도기 · 수전", "아메리칸스탠다드 / 대림바스", "무광 니켈·매립 수전 맞춤 선택"],
      ["환기 · 보온", "힘펠 휴젠뜨 복합환풍기", "제습·온풍·환기 사계절 쾌적 유지"],
      ["거주 중 시공", "이중 보양 + 압축 공정 (2~5일)", "안방·공용 욕실 1곳씩 순차 시공 가능"],
    ];
  }

  try {
    const res = await fetch("/api/v5/blog/table-webp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        headers,
        rows,
        title: cardTitle,
        subtitle: "우진토탈하우징 (우진인테리어디자인) · 부산건축자재판매단지 D동 7호 · 051-311-0141",
        width: 1080,
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.downloadUrl) {
      throw new Error(data.detail || "기준표 이미지 카드 생성 실패");
    }
    _insertPhotoIntoBlogEditor({
      label: `${topic} 우진 시공 기준표`,
      caption: `※ 우진토탈하우징 자체 제작 시공·자재 기준표 (${topic})`,
      url: data.downloadUrl,
    });
  } catch (err) {
    if (typeof showGlobalBanner === "function") {
      showGlobalBanner(`✖ 기준표 카드 생성 오류: ${err.message || err}`, "red");
    }
  }
}

function insertDrivePhotoToBlog(idx) {
  const im = (aiStudioState.drivePhotos || [])[idx];
  if (!im) return;
  _insertPhotoIntoBlogEditor(im);
}

function insertAllDrivePhotosToBlog() {
  const imgs = aiStudioState.drivePhotos || [];
  if (!imgs.length) return;
  let count = 0;
  imgs.forEach((im) => {
    if (_insertPhotoIntoBlogEditor(im, { silent: true })) count += 1;
  });
  if (typeof showGlobalBanner === "function") {
    showGlobalBanner(`📂 구글드라이브 관련 실사 ${count}장을 본문에 일괄 삽입했습니다!`, "green");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  refreshGeminiStatusBadge();
});
