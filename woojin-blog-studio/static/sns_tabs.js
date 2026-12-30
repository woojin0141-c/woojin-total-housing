// ============================================================================
// woojin-blog-studio v3.0 — Tabs 6 (YouTube), 7 (Instagram), 8 (3-Channel ROI)
// Strict XSS policy: all dynamic text via escapeHtml() or DOM textContent.
// ============================================================================

const snsState = {
  demoMode: false,
  status: null,
  projects: [],
  projectsSource: "",
  ytOverview: null,
  igOverview: null,
  demoPayload: null,
  competitors: [],
  roiMatrix: null,
  ytFilter: "ALL",
  igFilter: "ALL",
  roiFilter: "ALL",
  loadedOnce: false,
};

// Register right-side interactive Help Guides for Tabs 6, 7, 8
if (typeof HELP_GUIDES !== "undefined") {
  HELP_GUIDES.tab6 = {
    title: "06 유튜브 지수 · 쉬운 설명서",
    cards: [
      {
        id: "h6-score",
        title: "W-YT Index 5대 영역이란?",
        html: `
          <p><strong>• 실질조회·활성도(25점):</strong> 구독자 대비 조회수와 참여조회수 효율을 봅니다.</p>
          <p><strong>• 고관여·문의참여(20점):</strong> 좋아요·댓글 및 <code>kiwipiepy</code> 견적·자재 문의 댓글 비중을 봅니다.</p>
          <p><strong>• 초반흡입·패키징(25점):</strong> 클릭률(CTR), 쇼츠/롱폼 분리 재생률(VTR), <code>engagedViews÷views</code>를 평가합니다.</p>
          <p><strong>• 발행활력(15점)·SEO전환(15점):</strong> 최근 90일 업로드 꾸준함과 홈페이지·대표전화(051-311-0141) 표기를 점검합니다.</p>
        `,
      },
      {
        id: "h6-cohort",
        title: "2026-08-24 코호트 & 3분 쇼츠 기준",
        html: `
          <p>유튜브 쇼츠 집계 정책 변화 기준일(<code>2026-08-24</code>) 전후를 자동 분리하고, 61~180초 영상도 <code>UUSH</code> 재생목록과 <code>HEAD</code> 검사로 쇼츠/롱폼을 정확히 구분합니다.</p>
        `,
      },
      {
        id: "h6-csv",
        title: "API 키가 아직 없어도 쓸 수 있나요?",
        html: `
          <p>네! YouTube Studio에서 <strong>콘텐츠 표 CSV</strong>를 내려받아 드래그&amp;드롭하거나 <strong>[샘플 미리보기]</strong>로 바로 대시보드를 확인할 수 있습니다.</p>
        `,
      },
    ],
  };
  HELP_GUIDES.tab7 = {
    title: "07 인스타 지수 · 쉬운 설명서",
    cards: [
      {
        id: "h7-skip",
        title: "릴스 3초 스킵률 신호등",
        html: `
          <p><strong>🟢 45% 미만:</strong> 초반 3초 후킹 최상 (알고리즘 추천 유리)</p>
          <p><strong>🟡 45~65%:</strong> 양호~주의 구간 (첫 컷 자막·비포애프터 전환 강화)</p>
          <p><strong>🔴 65% 초과:</strong> 경고 — 오프닝 3초 화면/카피를 즉시 교체하세요.</p>
        `,
      },
      {
        id: "h7-tag",
        title: "2026 해시태그 5개 상한 & 오타 진단",
        html: `
          <p>인스타그램은 해시태그를 <strong>최대 5개</strong>까지만 권장합니다. 발행 전 하단 진단기에 캡션을 넣으면 5개 초과·우진 오타(<code>실링펜</code>·<code>아메리칸스텐다드</code>·<code>펜트리</code>)·구 <code>동래점 쇼룸</code> 문구를 즉시 차단합니다.</p>
        `,
      },
      {
        id: "h7-hide",
        title: "좋아요 숨김 & 팔로워 100명 미만 표기",
        html: `
          <p>좋아요를 숨긴 게시물은 0이 아닌 <strong>숨김</strong>으로 표기해 불이익을 방지하며, 팔로워 100명 미만 계정의 빈 인사이트는 <strong>N/A(표본 부족)</strong>으로 구분 표시합니다.</p>
        `,
      },
    ],
  };
  HELP_GUIDES.tab8 = {
    title: "08 3채널·현장ROI · 쉬운 설명서",
    cards: [
      {
        id: "h8-auto",
        title: "홈페이지 시공 사례 자동 연동",
        html: `
          <p>공식 홈페이지(<code>woojin-total-housing</code>)의 전체 시공 사례(현재 51건+, 신규 추가 시 자동 반영)를 실시간으로 읽어 블로그·유튜브·인스타·페이스북 성과를 현장 단위로 묶어 보여줍니다.</p>
        `,
      },
      {
        id: "h8-export",
        title: "주간 엑셀 & NotebookLM 백업",
        html: `
          <p><strong>• 주간 통합 리포트 Excel:</strong> 수식 인젝션 방어가 적용된 보고용 엑셀 파일로 내려받습니다.</p>
          <p><strong>• NotebookLM 백업용 Markdown:</strong> 우진토탈하우징 NotebookLM에 바로 업로드해 AI 회의·전략 자료로 쓸 수 있습니다.</p>
        `,
      },
    ],
  };
}

// ---------- PURE-SVG RADAR & LINE CHARTS (ZERO EXTERNAL CDN) ----------
function renderRadarChart(containerId, legendId, axes, seriesList) {
  const box = document.getElementById(containerId);
  const leg = document.getElementById(legendId);
  if (!box) return;
  if (!seriesList || !seriesList.length) {
    box.textContent = "비교할 데이터가 없습니다.";
    if (leg) leg.textContent = "";
    return;
  }

  const size = 270;
  const cx = size / 2;
  const cy = size / 2;
  const radius = 92;
  const n = axes.length;
  const colors = ["#181818", "#166534", "#b45309", "#2563eb", "#7c3aed", "#991b1b"];

  const pt = (idx, pct) => {
    const angle = (-Math.PI / 2) + (idx * 2 * Math.PI) / n;
    const r = (Math.max(0, Math.min(100, Number(pct) || 0)) / 100) * radius;
    return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
  };

  let gridSvg = "";
  [25, 50, 75, 100].forEach((lvl) => {
    const pts = axes.map((_, i) => pt(i, lvl).map((v) => v.toFixed(1)).join(",")).join(" ");
    gridSvg += `<polygon points="${pts}" fill="none" stroke="#e3e1da" stroke-width="1"/>`;
  });
  axes.forEach((label, i) => {
    const [x2, y2] = pt(i, 100);
    const [lx, ly] = pt(i, 121);
    gridSvg += `<line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#e3e1da" stroke-width="1"/>`;
    gridSvg += `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="middle" dominant-baseline="middle" font-size="10.5" font-weight="600" fill="#181818">${escapeHtml(label)}</text>`;
  });

  let polySvg = "";
  seriesList.forEach((s, idx) => {
    const col = colors[idx % colors.length];
    const isOwn = idx === 0;
    const pts = axes.map((_, i) => pt(i, (s.values || [])[i] || 0).map((v) => v.toFixed(1)).join(",")).join(" ");
    polySvg += `<polygon points="${pts}" fill="${col}" fill-opacity="${isOwn ? "0.18" : "0.06"}" stroke="${col}" stroke-width="${isOwn ? "2.2" : "1.3"}" stroke-dasharray="${isOwn ? "" : "4 2"}"/>`;
  });

  box.innerHTML = `<svg class="radar-svg" viewBox="0 0 ${size} ${size}" role="img" aria-label="5대 영역 레이더 차트">${gridSvg}${polySvg}</svg>`;

  if (leg) {
    leg.innerHTML = seriesList
      .map((s, idx) => {
        const col = colors[idx % colors.length];
        return `<span class="radar-legend-item"><span class="radar-swatch" style="background:${col};"></span>${escapeHtml(s.label)}</span>`;
      })
      .join("");
  }
}

function renderTrendLineChart(containerId, points) {
  const box = document.getElementById(containerId);
  if (!box) return;
  if (!points || !points.length) {
    box.textContent = "";
    const p = document.createElement("div");
    p.className = "text-muted";
    p.style.padding = "22px 0";
    p.textContent = "주간 스냅샷이 쌓이거나 샘플 미리보기를 켜면 W-YT 추세선이 표시됩니다.";
    box.appendChild(p);
    return;
  }
  const W = 460;
  const H = 155;
  const padL = 28, padR = 18, padT = 18, padB = 28;
  const step = points.length > 1 ? (W - padL - padR) / (points.length - 1) : 0;

  const coords = points.map((p, i) => {
    const x = points.length > 1 ? padL + i * step : W / 2;
    const val = Math.max(0, Math.min(100, Number(p.score) || 0));
    const y = padT + ((100 - val) / 100) * (H - padT - padB);
    return { x, y, val, label: String(p.week || "") };
  });

  const poly = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
  let dots = "";
  coords.forEach((c) => {
    dots += `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="3.5" fill="#181818"/>`;
    dots += `<text x="${c.x.toFixed(1)}" y="${(c.y - 8).toFixed(1)}" text-anchor="middle" font-size="10" font-weight="700" fill="#181818">${c.val}</text>`;
    dots += `<text x="${c.x.toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#615f5a">${escapeHtml(c.label)}</text>`;
  });

  box.innerHTML = `<svg class="chart-svg" style="height:155px;" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMinYMid meet">
    <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#e3e1da" stroke-width="1"/>
    <polyline points="${poly}" fill="none" stroke="#181818" stroke-width="2"/>
    ${dots}
  </svg>`;
}

// ---------- SHARED DEMO TOGGLE & DATA LOADER ----------
function updateDemoToggleButtons() {
  const lbl = `샘플 미리보기: ${snsState.demoMode ? "ON" : "OFF"}`;
  ["btnYtDemoToggle", "btnIgDemoToggle", "btnRoiDemoToggle"].forEach((id) => {
    const btn = document.getElementById(id);
    if (btn) {
      btn.textContent = lbl;
      btn.classList.toggle("btn-primary", snsState.demoMode);
    }
  });
}

async function toggleSnsDemoMode() {
  snsState.demoMode = !snsState.demoMode;
  updateDemoToggleButtons();
  await refreshAllSnsTabs();
}

async function refreshAllSnsTabs() {
  try {
    const [statusRes, projRes, compRes] = await Promise.all([
      fetch("/api/sns/status"),
      fetch("/api/sns/projects"),
      fetch("/api/sns/competitors"),
    ]);
    if (statusRes.ok) snsState.status = await statusRes.json();
    if (projRes.ok) {
      const pj = await projRes.json();
      snsState.projects = pj.projects || [];
      snsState.projectsSource = pj.source || "";
    }
    if (compRes.ok) {
      const cj = await compRes.json();
      snsState.competitors = cj.items || [];
    }

    if (snsState.demoMode) {
      const demoRes = await fetch("/api/sns/demo-preview");
      if (demoRes.ok) snsState.demoPayload = await demoRes.json();
    } else {
      const [ytRes, igRes] = await Promise.all([
        fetch("/api/sns/yt/overview"),
        fetch("/api/sns/ig/overview"),
      ]);
      if (ytRes.ok) snsState.ytOverview = await ytRes.json();
      if (igRes.ok) snsState.igOverview = await igRes.json();
    }

    await loadRoiMatrix();
    renderYoutubeTab();
    renderInstagramTab();
    await loadLowExposurePanels();
    snsState.loadedOnce = true;
  } catch (err) {
    console.error("SNS tabs load error:", err);
  }
}

function buildProjectOptionsHtml(selectedSlug) {
  const opts = [`<option value="">(미매핑 — 자동/수동 선택)</option>`];
  (snsState.projects || []).forEach((p) => {
    const sel = p.slug === selectedSlug ? "selected" : "";
    opts.push(`<option value="${escapeHtml(p.slug)}" ${sel}>${escapeHtml(p.siteName)} (${escapeHtml(p.location || p.slug)})</option>`);
  });
  return opts.join("");
}

async function onManualProjectMappingChange(platform, contentId, selectEl) {
  const slug = selectEl.value;
  try {
    const res = await fetch("/api/sns/content-mapping", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform, content_id: contentId, project_slug: slug }),
    });
    if (res.ok) {
      await loadRoiMatrix();
    }
  } catch (e) {
    alert("현장 매핑 저장 중 오류가 발생했습니다: " + e.message);
  }
}

// ---------- TAB 6: YOUTUBE W-YT INDEX ----------
function setYtContentFilter(filterCode, btn) {
  snsState.ytFilter = filterCode;
  document.querySelectorAll("[data-yt-filter]").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderYoutubeContentsTable();
}

function renderYoutubeTab() {
  const st = snsState.status;
  const bar = document.getElementById("ytStatusBar");
  const guide = document.getElementById("ytApiGuideBanner");
  if (!bar) return;

  const ytSt = (st && st.youtube) || {};
  const q = ytSt.quota || {};
  const buckets = q.buckets || {};
  const remDef = buckets.daily_default ? `${buckets.daily_default.remaining.toLocaleString()}/${buckets.daily_default.limit.toLocaleString()}` : "-";
  const remBatch = buckets.batch_get_stats ? `${buckets.batch_get_stats.remaining.toLocaleString()}/${buckets.batch_get_stats.limit.toLocaleString()}` : "-";

  bar.innerHTML = `
    <span class="badge ${ytSt.dataApiConfigured ? "badge-PASS" : "badge-WARN"}">유튜브 API 키: ${ytSt.dataApiConfigured ? "연결됨" : "미설정"}</span>
    <span class="badge ${ytSt.analyticsOAuthConfigured ? "badge-PASS" : "badge-WARN"}">상세 분석 인증: ${ytSt.analyticsOAuthConfigured ? "연결됨" : "미설정"}</span>
    <span class="badge">태평양시간(${escapeHtml(q.pacificDate || "PT")}) 잔여 사용량: 기본 ${escapeHtml(remDef)} · 통계 ${escapeHtml(remBatch)}</span>
    ${snsState.demoMode ? `<span class="badge badge-LOCK">샘플 미리보기 모드</span>` : ""}
  `;

  if (!ytSt.dataApiConfigured && !snsState.demoMode) {
    guide.style.display = "block";
    guide.innerHTML = `
      <strong>YouTube API 키가 아직 .env에 설정되지 않았습니다.</strong>
      ① <code>woojin-blog-studio/.env</code>에 <code>YOUTUBE_API_KEY</code>를 입력하거나,
      ② <strong>[Studio CSV 업로드]</strong>로 YouTube Studio 내보내기 파일을 올리거나,
      ③ 우측 상단 <strong>[샘플 미리보기]</strong> 버튼으로 전체 화면을 먼저 체험해 보세요.
    `;
  } else {
    guide.style.display = "none";
  }

  const ov = snsState.demoMode && snsState.demoPayload ? snsState.demoPayload.youtube : snsState.ytOverview;
  const m = (ov && ov.metrics) || {};
  const ss = (ov && ov.subScores) || {};

  const scoreEl = document.getElementById("ytKpiScore");
  const gradeEl = document.getElementById("ytGradeBadge");
  if (scoreEl) scoreEl.textContent = ov ? `${ov.wYtIndex}점` : "--";
  if (gradeEl) {
    const g = (ov && ov.grade) || "-";
    gradeEl.textContent = `등급 ${g}`;
    gradeEl.className = `badge grade-${escapeHtml(g)}`;
  }
  const tierKr = { NANO: "초기 성장기", MICRO: "성장기", MID: "중견 채널", MACRO: "대형 채널" };
  const tierEl = document.getElementById("ytKpiTier");
  if (tierEl) tierEl.textContent = ov ? `${tierKr[ov.subscriberTier] || ov.subscriberTier} · 총 ${m.totalVideos || 0}편` : "-";

  const deltaEl = document.getElementById("ytKpiDelta");
  if (deltaEl) {
    if (ov && typeof ov.twoWeekDelta === "number") {
      deltaEl.textContent = `${ov.twoWeekDelta >= 0 ? "+" : ""}${ov.twoWeekDelta}점`;
    } else {
      deltaEl.textContent = "축적 중";
    }
  }
  const cohortEl = document.getElementById("ytKpiCohortSplit");
  if (cohortEl && ov && ov.cohorts) {
    const preC = (ov.cohorts.PRE_20260824 && ov.cohorts.PRE_20260824.count) || 0;
    const postC = (ov.cohorts.POST_20260824 && ov.cohorts.POST_20260824.count) || 0;
    cohortEl.textContent = `기준 이전 ${preC}편 / 이후 ${postC}편 (2026-08-24)`;
  }

  const hookEl = document.getElementById("ytKpiHook");
  if (hookEl) hookEl.textContent = m.hookEfficiencyPct != null ? `${m.hookEfficiencyPct}%` : "미수집";

  const vtrEl = document.getElementById("ytKpiVtr");
  if (vtrEl) {
    const sV = m.shortsMedianVtrPct != null ? `${m.shortsMedianVtrPct}%` : "-";
    const lV = m.longMedianVtrPct != null ? `${m.longMedianVtrPct}%` : "-";
    vtrEl.textContent = `쇼츠 ${sV} / 롱폼 ${lV}`;
  }
  const ctrEl = document.getElementById("ytKpiCtr");
  if (ctrEl) ctrEl.textContent = `노출 클릭률(CTR) 중앙값: ${m.medianCtrPct != null ? m.medianCtrPct + "%" : "미수집"}`;

  // 5-Area Radar Chart
  const ownVals = [
    (ss.effectiveViewsActivity && ss.effectiveViewsActivity.pct) || 0,
    (ss.highEngagementInquiry && ss.highEngagementInquiry.pct) || 0,
    (ss.hookPackaging && ss.hookPackaging.pct != null ? ss.hookPackaging.pct : 0),
    (ss.publishingVitality && ss.publishingVitality.pct) || 0,
    (ss.seoConversion && ss.seoConversion.pct) || 0,
  ];
  const radarSeries = [{ label: "@인실반 (자사)", values: ownVals }];
  if (ov && Array.isArray(ov.competitorComparison)) {
    ov.competitorComparison.slice(0, 5).forEach((c) => {
      radarSeries.push({ label: c.displayName || c.handle, values: c.scores || [0, 0, 0, 0, 0] });
    });
  }
  renderRadarChart("ytRadarBox", "ytRadarLegend", ["실질조회", "문의참여", "초반흡입", "발행활력", "SEO전환"], radarSeries);

  // Weekly Trend Line
  renderTrendLineChart("ytTrendBox", (ov && ov.weeklyTrend) || []);

  // Table, Inquiry Comments & Competitors
  renderYoutubeContentsTable();
  renderYtInquiryComments((ov && ov.inquiryComments) || null);
  renderCompetitorTables();
}

function renderYoutubeContentsTable() {
  const tbody = document.getElementById("ytContentsTbody");
  const cntLbl = document.getElementById("ytVideoCountLbl");
  if (!tbody) return;

  const roiYt = (snsState.roiMatrix && snsState.roiMatrix.youtubeContents) || [];
  const ov = snsState.demoMode && snsState.demoPayload ? snsState.demoPayload.youtube : snsState.ytOverview;
  const items = roiYt.length ? roiYt : ((ov && ov.contents) || []);

  const filtered = items
    .filter((x) => snsState.ytFilter === "ALL" || x.health_tag === snsState.ytFilter)
    .slice(0, 30);

  if (cntLbl) cntLbl.textContent = `${filtered.length}편 (전체 ${items.length}편)`;
  if (!filtered.length) {
    setEmptyTableRow(tbody, 6, "표시할 유튜브 영상이 없습니다. [Studio CSV 업로드] 또는 [샘플 미리보기]를 사용해 보세요.");
    return;
  }

  tbody.innerHTML = filtered
    .map((v) => {
      const tag = v.health_tag || "YELLOW";
      const tagLbl = tag === "GREEN" ? "🟢 효자" : tag === "RED" ? "🔴 저조" : "🟡 보완";
      const hasHpLink = String(v.caption || "").includes("woojin-total-housing.pages.dev");
      const hpWarn = hasHpLink ? "" : `<span class="badge badge-RED" style="margin-left:4px;">홈페이지 링크 누락</span>`;
      const ctypeLbl = v.content_type === "YT_SHORTS" ? "쇼츠" : "롱폼";
      const cohortCls = v.cohort === "PRE_20260824" ? "badge-WHITE" : "badge-PASS";
      const cohortKr = v.cohort === "PRE_20260824" ? "기준 이전" : v.cohort === "POST_20260824" ? "최신 기준" : "일반";
      const mappedSlug = v.mappedProjectSlug || v.project_slug || "";
      return `
        <tr>
          <td><span class="badge badge-${escapeHtml(tag)}">${escapeHtml(tagLbl)}</span></td>
          <td>
            <span class="badge">${escapeHtml(ctypeLbl)}</span>
            <div class="mt-12" style="margin-top:4px;"><span class="badge ${cohortCls}">${escapeHtml(cohortKr)}</span></div>
          </td>
          <td>
            <div style="font-weight:600;">${escapeHtml(v.title || v.content_id)}</div>
            <div class="text-muted">${escapeHtml(v.published_at || "-")} ${hpWarn}</div>
          </td>
          <td>
            <div><strong>${Number(v.views || 0).toLocaleString()}</strong></div>
            <div class="text-muted">실질 ${v.engaged_views != null ? Number(v.engaged_views).toLocaleString() : "-"}</div>
          </td>
          <td>
            <div>시청률 ${v.avg_view_pct != null ? v.avg_view_pct + "%" : "-"}</div>
            <div class="text-muted">클릭률 ${v.ctr_pct != null ? v.ctr_pct + "%" : "-"}</div>
          </td>
          <td>
            <select class="proj-map-select" onchange="onManualProjectMappingChange('YOUTUBE', '${escapeHtml(v.content_id)}', this)">
              ${buildProjectOptionsHtml(mappedSlug)}
            </select>
          </td>
        </tr>
      `;
    })
    .join("");
}

function renderYtInquiryComments(data) {
  const box = document.getElementById("ytInquiryList");
  const badge = document.getElementById("ytInquiryCountBadge");
  if (!box) return;
  const matched = (data && data.matchedComments) || [];
  if (badge) badge.textContent = `${matched.length}건`;
  if (!matched.length) {
    setPlainAlert(box, "감지된 견적·자재 문의 댓글이 없습니다. 아래에서 댓글을 붙여넣거나 샘플 미리보기를 켜서 확인해 보세요.", "alert");
    return;
  }
  box.innerHTML = matched
    .map((m) => `
      <div class="inquiry-item">
        <div class="flex-between" style="margin-bottom:4px;">
          <strong>${escapeHtml(m.author || "시청자")}</strong>
          <span class="badge ${m.confidence === "HIGH" ? "badge-GREEN" : "badge-WARN"}">${escapeHtml(m.confidence)}</span>
        </div>
        <div>${escapeHtml(m.text)}</div>
        <div class="chip-list" style="margin-top:6px;">
          ${(m.matchedKeywords || []).map((k) => `<span class="chip chip-good">${escapeHtml(k)}</span>`).join("")}
        </div>
      </div>
    `)
    .join("");
}

async function runManualCommentClassify() {
  const raw = (document.getElementById("ytCommentTestInput").value || "").trim();
  const lines = raw.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  if (!lines.length) {
    alert("분류할 댓글을 한 줄 이상 입력하세요.");
    return;
  }
  const res = await fetch("/api/sns/comments/classify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ comments: lines }),
  });
  if (res.ok) {
    const data = await res.json();
    renderYtInquiryComments(data);
  }
}

async function syncYoutubeNow() {
  const banner = document.getElementById("ytActionBanner");
  banner.style.display = "block";
  setPlainAlert(banner, "YouTube 채널(@인실반) 동기화 중...", "alert");
  const res = await fetch("/api/sns/yt/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ handle: "@인실반" }),
  });
  const d = await res.json();
  setPlainAlert(
    banner,
    d.ok ? `✔ YouTube 동기화 완료 (${Number(d.syncedVideos || 0)}편 갱신)` : `안내: ${d.message || "API 키 미설정"}`,
    d.ok ? "alert alert-green" : "alert alert-yellow"
  );
  await refreshAllSnsTabs();
}

async function uploadYoutubeCsv(file) {
  const banner = document.getElementById("ytActionBanner");
  banner.style.display = "block";
  setPlainAlert(banner, `YouTube Studio CSV(${file.name})를 분석·저장 중입니다...`, "alert");
  const form = new FormData();
  form.append("file", file);
  form.append("handle", "@인실반");
  const res = await fetch("/api/sns/yt/import-csv", { method: "POST", body: form });
  const d = await res.json();
  if (res.ok && d.ok) {
    snsState.demoMode = false;
    updateDemoToggleButtons();
    setPlainAlert(
      banner,
      `✔ Studio CSV ${Number(d.importedCount || 0)}편 저장 완료 (PRE ${Number(d.preCohortCount || 0)}편 / POST ${Number(d.postCohortCount || 0)}편)`,
      "alert alert-green"
    );
    await refreshAllSnsTabs();
  } else {
    setPlainAlert(banner, `✖ CSV 업로드 실패: ${d.detail || "형식을 확인하세요."}`, "alert alert-red");
  }
}

// ---------- TAB 7: INSTAGRAM W-IG INDEX ----------
function setIgContentFilter(filterCode, btn) {
  snsState.igFilter = filterCode;
  document.querySelectorAll("[data-ig-filter]").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderInstagramContentsTable();
}

function tokenStatusUi(status) {
  const map = {
    OK: { label: "정상", cls: "badge-PASS" },
    EXPIRING_SOON: { label: "만료 임박 (10일 이내)", cls: "badge-WARN" },
    REAUTH_REQUIRED: { label: "재인증 필요 (Error 190/460)", cls: "badge-FAIL" },
    UNCONFIGURED: { label: "미설정 (CSV/샘플 모드)", cls: "badge-WHITE" },
  };
  return map[status] || { label: status || "미설정", cls: "badge-WHITE" };
}

function renderInstagramTab() {
  const st = snsState.status;
  const bar = document.getElementById("igStatusBar");
  const guide = document.getElementById("igApiGuideBanner");
  if (!bar) return;

  const igSt = (st && st.instagram) || {};
  const ownIg = ((st && st.accounts) || []).find((a) => a.platform === "INSTAGRAM" && a.is_own) || {};
  const tokUi = tokenStatusUi(ownIg.token_status);

  bar.innerHTML = `
    <span class="badge ${tokUi.cls}">Meta Graph 토큰: ${escapeHtml(tokUi.label)}</span>
    <span class="badge">Graph API ${escapeHtml(igSt.graphApiVersion || "v26.0")}</span>
    <span class="badge">폐지 메트릭 ${Number(igSt.forbiddenMetricsCount || 11)}종 자동 차단</span>
    <span class="badge">해시태그 상한 ${Number(igSt.maxHashtags || 5)}개</span>
    ${snsState.demoMode ? `<span class="badge badge-LOCK">샘플 미리보기 모드</span>` : ""}
  `;

  if (!igSt.graphApiConfigured && !snsState.demoMode) {
    guide.style.display = "block";
    guide.innerHTML = `
      <strong>Meta Graph API 토큰이 아직 .env에 설정되지 않았습니다.</strong>
      ① <code>woojin-blog-studio/.env</code>에 <code>META_GRAPH_ACCESS_TOKEN</code>과 <code>META_IG_BUSINESS_ID</code>를 입력하거나,
      ② <strong>[Meta CSV 업로드]</strong> 또는 <strong>[샘플 미리보기]</strong>로 바로 진단 화면을 확인하세요.
    `;
  } else {
    guide.style.display = "none";
  }

  const ov = snsState.demoMode && snsState.demoPayload ? snsState.demoPayload.instagram : snsState.igOverview;
  const m = (ov && ov.metrics) || {};
  const ss = (ov && ov.subScores) || {};

  const scoreEl = document.getElementById("igKpiScore");
  const gradeEl = document.getElementById("igGradeBadge");
  if (scoreEl) scoreEl.textContent = ov ? `${ov.wIgIndex}점` : "--";
  if (gradeEl) {
    const g = (ov && ov.grade) || "-";
    gradeEl.textContent = `등급 ${g}`;
    gradeEl.className = `badge grade-${escapeHtml(g)}`;
  }
  const sampleEl = document.getElementById("igKpiSampleMeta");
  if (sampleEl) {
    if (ov && ov.sampleInsufficient) {
      sampleEl.textContent = "표본 부족 (팔로워 100명 미만)";
    } else {
      sampleEl.textContent = `게시물 ${m.totalMedia || 0}건 · 계정 진정성 ${m.aqs ? m.aqs.aqsScore : "-"}점`;
    }
  }

  // Skip-rate traffic light (<45% green, 45~65% yellow, >65% red)
  const skipEl = document.getElementById("igKpiSkipRate");
  const skipBadge = document.getElementById("igSkipLightBadge");
  if (skipEl && skipBadge) {
    const sr = m.medianSkipRatePct;
    if (sr == null) {
      skipEl.textContent = "미수집";
      skipBadge.textContent = "데이터 없음";
      skipBadge.className = "badge badge-WHITE";
    } else {
      skipEl.textContent = `${sr}%`;
      if (sr < 45) {
        skipBadge.textContent = "🟢 최상 (<45%)";
        skipBadge.className = "badge badge-GREEN";
      } else if (sr <= 65) {
        skipBadge.textContent = "🟡 보통 (45~65%)";
        skipBadge.className = "badge badge-WARN";
      } else {
        skipBadge.textContent = "🔴 경고 (>65%)";
        skipBadge.className = "badge badge-RED";
      }
    }
  }

  const rewEl = document.getElementById("igKpiRewatch");
  if (rewEl) rewEl.textContent = m.medianRewatchFactor != null ? `${m.medianRewatchFactor}x` : "-";
  const werEl = document.getElementById("igKpiWer");
  if (werEl) werEl.textContent = `저장·공유 참여율 중앙값: ${m.medianWerPct != null ? m.medianWerPct + "%" : "-"}`;

  // Conversion taps breakdown (call / directions / reservation)
  const convTotals = m.conversionTotals || {};
  const breakdown = (ov && ov.conversionBreakdown) || null;
  const totalTaps = breakdown ? breakdown.totalProfileLinksTaps : Number(convTotals.profileLinksTaps || 0);
  const tapsEl = document.getElementById("igKpiTaps");
  const tapsBreakEl = document.getElementById("igKpiTapsBreak");
  if (tapsEl) tapsEl.textContent = `${totalTaps.toLocaleString()}회`;
  if (tapsBreakEl) {
    if (breakdown) {
      tapsBreakEl.textContent = `전화 ${breakdown.callTaps} · 길찾기 ${breakdown.directionsTaps} · 예약 ${breakdown.reservationTaps}`;
    } else {
      tapsBreakEl.textContent = `팔로우 +${Number(convTotals.followsGained || 0)} · 스토리 클릭 ${Number(convTotals.storyLinkClicks || 0)}`;
    }
  }

  // 5-Area Radar Chart
  const ownVals = [
    (ss.wer && ss.wer.pct) || 0,
    (ss.reelsHookRewatch && ss.reelsHookRewatch.pct) || 0,
    (ss.nonFollowerAqs && ss.nonFollowerAqs.pct) || 0,
    (ss.businessConversion && ss.businessConversion.pct) || 0,
    (ss.hygieneSeo2026 && ss.hygieneSeo2026.pct) || 0,
  ];
  const radarSeries = [{ label: "@insil_van (자사)", values: ownVals }];
  if (ov && Array.isArray(ov.competitorComparison)) {
    ov.competitorComparison.slice(0, 5).forEach((c) => {
      radarSeries.push({ label: c.displayName || c.handle, values: c.scores || [0, 0, 0, 0, 0] });
    });
  }
  renderRadarChart("igRadarBox", "igRadarLegend", ["저장·공유", "릴스 흡입", "비팔로워 확산", "상담 전환", "태그·오타 위생"], radarSeries);

  renderInstagramContentsTable();
  renderCompetitorTables();
}

function renderInstagramContentsTable() {
  const tbody = document.getElementById("igContentsTbody");
  const cntLbl = document.getElementById("igMediaCountLbl");
  if (!tbody) return;

  const roiIg = (snsState.roiMatrix && snsState.roiMatrix.instagramContents) || [];
  const ov = snsState.demoMode && snsState.demoPayload ? snsState.demoPayload.instagram : snsState.igOverview;
  const items = roiIg.length ? roiIg : ((ov && ov.contents) || []);
  const sampleInsuff = Boolean(ov && ov.sampleInsufficient);

  const filtered = items
    .filter((x) => snsState.igFilter === "ALL" || x.health_tag === snsState.igFilter)
    .slice(0, 30);

  if (cntLbl) cntLbl.textContent = `${filtered.length}건 (전체 ${items.length}건)`;
  if (!filtered.length) {
    setEmptyTableRow(tbody, 7, "표시할 인스타 게시물이 없습니다. [Meta CSV 업로드] 또는 [샘플 미리보기]를 사용해 보세요.");
    return;
  }

  tbody.innerHTML = filtered
    .map((m) => {
      const tag = m.health_tag || "YELLOW";
      const tagLbl = tag === "GREEN" ? "🟢 우수" : tag === "RED" ? "🔴 경고" : "🟡 보완";
      const likesCell = m.likes == null
        ? `<span class="badge badge-WHITE">숨김</span>`
        : `${Number(m.likes).toLocaleString()}`;
      const reachCell = sampleInsuff && m.reach == null
        ? `<span class="badge badge-WHITE">N/A (표본 부족)</span>`
        : `${m.reach != null ? Number(m.reach).toLocaleString() : "-"}`;
      const tagWarn = m.hashtag_warning
        ? `<span class="badge badge-RED" style="margin-left:4px;">태그 ${Number(m.hashtag_count || 0)}개 (5개 초과)</span>`
        : "";
      const finBadge = m.is_finalized ? `<span class="badge badge-PASS">확정</span>` : `<span class="badge badge-WARN">48h 지연중</span>`;
      const srTxt = m.reels_skip_rate != null ? `${m.reels_skip_rate}%` : "-";
      const srCls = m.reels_skip_rate != null ? (m.reels_skip_rate >= 65 ? "badge-RED" : m.reels_skip_rate <= 45 ? "badge-GREEN" : "badge-WARN") : "";
      const igTypeKr = { IG_REELS: "릴스", IG_CAROUSEL: "슬라이드", IG_FEED: "사진 피드", IG_STORY: "스토리" };
      const mappedSlug = m.mappedProjectSlug || m.project_slug || "";

      return `
        <tr>
          <td><span class="badge badge-${escapeHtml(tag)}">${escapeHtml(tagLbl)}</span></td>
          <td>
            <span class="badge">${escapeHtml(igTypeKr[m.content_type] || m.content_type || "인스타")}</span>
            <div style="margin-top:4px;">${finBadge}</div>
          </td>
          <td>
            <div style="font-weight:600;">${escapeHtml((m.title || m.caption || m.content_id).slice(0, 48))}</div>
            <div class="text-muted">${escapeHtml(m.published_at || "-")} ${tagWarn}</div>
          </td>
          <td>
            <div>조회 ${m.views != null ? Number(m.views).toLocaleString() : "-"}</div>
            <div class="text-muted">도달 ${reachCell}</div>
          </td>
          <td>
            <div>좋아요 ${likesCell}</div>
            <div class="text-muted">저장 ${Number(m.saved || 0)} · 공유 ${Number(m.shares || 0)} · 리포스트 ${Number(m.reposts || 0)}</div>
          </td>
          <td>
            <div>${srCls ? `<span class="badge ${srCls}">이탈 ${escapeHtml(srTxt)}</span>` : "이탈 -"}</div>
            <div class="text-muted">참여율 ${m.wer_pct != null ? m.wer_pct + "%" : "-"}</div>
          </td>
          <td>
            <select class="proj-map-select" onchange="onManualProjectMappingChange('INSTAGRAM', '${escapeHtml(m.content_id)}', this)">
              ${buildProjectOptionsHtml(mappedSlug)}
            </select>
          </td>
        </tr>
      `;
    })
    .join("");
}

function loadSampleIgCaption() {
  const ta = document.getElementById("igCaptionInput");
  if (ta) {
    ta.value =
      "부산 사상구 32평 거실 실링펜과 펜트리 시공 완료했습니다! 동래점 쇼룸에도 많이 방문해 주세요.\n#부산인테리어 #사상구리모델링 #보닥필름 #무몰딩인테리어 #우진토탈하우징 #초과태그6";
  }
  runIgCaptionCheck();
}

async function runIgCaptionCheck() {
  const caption = (document.getElementById("igCaptionInput").value || "").trim();
  const contentType = document.getElementById("igCaptionType").value || "IG_REELS";
  const box = document.getElementById("igCaptionResultBox");
  if (!caption) {
    setPlainAlert(box, "진단할 인스타 캡션을 입력해 주세요.", "alert alert-yellow");
    return;
  }
  const res = await fetch("/api/sns/ig/check-caption", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caption, content_type: contentType }),
  });
  const d = await res.json();
  const vCode = d.verdictCode === "PASS" ? "PASS" : d.verdictCode === "WARN" ? "WARN" : "FAIL";
  const vBadgeText = vCode === "PASS" ? "🟢 바로 발행" : vCode === "WARN" ? "🟡 1~2곳 보완" : "🔴 발행 보류";
  const rxLine =
    vCode === "PASS"
      ? "1줄 처방: 해시태그 5개 이하·오타 0건 통과! 이대로 바로 올리시면 됩니다."
      : (d.warnings || []).length
      ? `1줄 처방: [${d.warnings[0].category}] 문제를 수정하고 해시태그를 5개 이하로 줄인 뒤 발행하세요.`
      : (d.suggestions || []).length
      ? `1줄 처방: ${d.suggestions[0]}`
      : "1줄 처방: 아래 보완 항목 1~2곳만 다듬은 뒤 발행하세요.";

  const warnsHtml = (d.warnings || []).length
    ? d.warnings
        .map((w) => `<div class="alert alert-red" style="margin-bottom:8px;"><strong>[${escapeHtml(w.category)}]</strong> ${escapeHtml(w.detail)}</div>`)
        .join("")
    : `<div class="alert alert-green" style="margin-bottom:8px;">✔ 5태그 상한·우진 7대 오타·구 동래점 문구 위반 0건!</div>`;

  const recTags = (d.recommendedHashtags || []).map((t) => `#${t}`).join(" ");
  box.innerHTML = `
    <div class="verdict-banner ${vCode}">
      <div class="verdict-headline">
        <span>${vBadgeText}</span>
        <span>${Number(d.score || 0)} / 100점</span>
      </div>
      <div class="verdict-rx">${escapeHtml(rxLine)}</div>
    </div>
    <div class="text-muted mb-12">
      해시태그: <strong>${Number(d.hashtagCount || 0)} / ${Number(d.maxHashtags || 5)}개</strong> · 첫 줄 ${Number(d.firstLineLength || 0)}자 · 문의 안내 ${d.hasCta ? "포함됨" : "추가 추천"}
    </div>
    ${warnsHtml}
    <div class="card-title">추천 5태그 조합</div>
    <pre class="code-block">${escapeHtml(recTags || "해시태그 3~5개를 추가하세요.")}</pre>
    <div class="card-title mt-12">개선 제안</div>
    <ul class="help-step-list">
      ${(d.suggestions || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("")}
    </ul>
  `;
}

async function syncInstagramNow() {
  const banner = document.getElementById("igActionBanner");
  banner.style.display = "block";
  setPlainAlert(banner, "Instagram 계정(@insil_van) 동기화 중...", "alert");
  const res = await fetch("/api/sns/ig/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ handle: "@insil_van" }),
  });
  const d = await res.json();
  setPlainAlert(
    banner,
    d.ok ? `✔ Instagram 동기화 완료 (${Number(d.syncedMedia || 0)}건 갱신)` : `안내: ${d.message || "토큰 미설정"}`,
    d.ok ? "alert alert-green" : "alert alert-yellow"
  );
  await refreshAllSnsTabs();
}

async function uploadInstagramCsv(file) {
  const banner = document.getElementById("igActionBanner");
  banner.style.display = "block";
  setPlainAlert(banner, `Meta Business Suite CSV(${file.name})를 분석·저장 중입니다...`, "alert");
  const form = new FormData();
  form.append("file", file);
  form.append("handle", "@insil_van");
  const res = await fetch("/api/sns/ig/import-csv", { method: "POST", body: form });
  const d = await res.json();
  if (res.ok && d.ok) {
    snsState.demoMode = false;
    updateDemoToggleButtons();
    setPlainAlert(
      banner,
      `✔ Meta CSV ${Number(d.importedCount || 0)}건 저장 완료 (T+3 확정 ${Number(d.finalizedCount || 0)}건)`,
      "alert alert-green"
    );
    await refreshAllSnsTabs();
  } else {
    setPlainAlert(banner, `✖ CSV 업로드 실패: ${d.detail || "형식을 확인하세요."}`, "alert alert-red");
  }
}

// ---------- COMPETITORS CRUD (TABS 6 & 7) ----------
function renderCompetitorTables() {
  const ytComps = (snsState.competitors || []).filter((c) => c.platform === "YOUTUBE");
  const igComps = (snsState.competitors || []).filter((c) => c.platform === "INSTAGRAM");

  const ytLbl = document.getElementById("ytCompCountLbl");
  const ytTbody = document.getElementById("ytCompetitorsTbody");
  if (ytLbl) ytLbl.textContent = `${ytComps.length}곳`;
  if (ytTbody) {
    if (!ytComps.length) {
      setEmptyTableRow(ytTbody, 4, "등록된 경쟁 유튜브 채널이 없습니다. 위에서 핸들을 추가하세요.");
    } else {
      ytTbody.innerHTML = ytComps
        .map((c) => `
          <tr>
            <td><strong>${escapeHtml(c.handle)}</strong></td>
            <td>${escapeHtml(c.display_name || "-")}</td>
            <td><span class="badge badge-PASS">추적 중</span></td>
            <td class="no-print"><button class="btn btn-sm btn-ghost" onclick="deleteCompetitor(${Number(c.id)})">삭제</button></td>
          </tr>
        `)
        .join("");
    }
  }

  const igLbl = document.getElementById("igCompCountLbl");
  const igTbody = document.getElementById("igCompetitorsTbody");
  const demoIgComps = snsState.demoMode && snsState.demoPayload ? snsState.demoPayload.instagram.competitorComparison || [] : [];
  if (igLbl) igLbl.textContent = `${igComps.length || demoIgComps.length}곳`;
  if (igTbody) {
    if (igComps.length) {
      igTbody.innerHTML = igComps
        .map((c) => `
          <tr>
            <td><strong>${escapeHtml(c.handle)}</strong><div class="text-muted">${escapeHtml(c.display_name || "")}</div></td>
            <td>Business Discovery</td>
            <td>-</td>
            <td class="no-print"><button class="btn btn-sm btn-ghost" onclick="deleteCompetitor(${Number(c.id)})">삭제</button></td>
          </tr>
        `)
        .join("");
    } else if (demoIgComps.length) {
      igTbody.innerHTML = demoIgComps
        .map((c) => `
          <tr>
            <td><strong>${escapeHtml(c.handle)}</strong><div class="text-muted">${escapeHtml(c.displayName)}</div></td>
            <td>${Number(c.avgReelsViews || 0).toLocaleString()}회</td>
            <td>${Number(c.publicErPct || 0)}%</td>
            <td class="no-print"><span class="badge">샘플</span></td>
          </tr>
        `)
        .join("");
    } else {
      setEmptyTableRow(igTbody, 4, "등록된 경쟁 인스타 계정이 없습니다. 위에서 핸들을 추가하세요.");
    }
  }
}

async function addCompetitor(platform) {
  const hId = platform === "YOUTUBE" ? "ytCompHandleInput" : "igCompHandleInput";
  const nId = platform === "YOUTUBE" ? "ytCompNameInput" : "igCompNameInput";
  const handle = (document.getElementById(hId).value || "").trim();
  const displayName = (document.getElementById(nId).value || "").trim();
  if (!handle) {
    alert("경쟁 계정 핸들(예: @busan_interior)을 입력하세요.");
    return;
  }
  const res = await fetch("/api/sns/competitors", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ platform, handle, display_name: displayName }),
  });
  const d = await res.json();
  if (!res.ok) {
    alert(d.detail || "경쟁 계정 추가 실패");
    return;
  }
  document.getElementById(hId).value = "";
  document.getElementById(nId).value = "";
  await refreshAllSnsTabs();
}

async function deleteCompetitor(id) {
  if (!confirm("이 경쟁 계정을 목록에서 삭제할까요?")) return;
  const res = await fetch(`/api/sns/competitors/${id}`, { method: "DELETE" });
  if (res.ok) {
    await refreshAllSnsTabs();
  }
}

// ---------- TAB 8: 3-CHANNEL INTEGRATED ROI MATRIX ----------
function setRoiFilter(code, btn) {
  snsState.roiFilter = code;
  document.querySelectorAll("[data-roi-filter]").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderRoiTable();
  if (typeof populateAiRoiProjectSelect === "function") {
    populateAiRoiProjectSelect((snsState.roiMatrix && snsState.roiMatrix.rows) || []);
  }
}

async function loadRoiMatrix() {
  const res = await fetch(`/api/sns/roi-matrix?demo=${snsState.demoMode ? "true" : "false"}`);
  if (!res.ok) return;
  const d = await res.json();
  snsState.roiMatrix = d;

  const s = d.summary || {};
  const setT = (id, txt) => {
    const el = document.getElementById(id);
    if (el) el.textContent = txt;
  };
  setT("roiKpiProjects", `${Number(d.projectCount || 0)}건`);
  const srcLabel = d.projectSource === "local_repo" ? "공식 홈페이지 자동 연동" : d.projectSource || "공식 홈페이지 연동";
  setT("roiKpiSource", `${srcLabel} · 신규 사례 자동 반영`);
  setT("roiKpiBlog", `${s.blogWIndex || 0}점`);
  setT("roiKpiBlogMap", `블로그 연결 현장 ${Number(s.mappedBlogCount || 0)}건`);
  setT("roiKpiYt", `${s.youtubeWYtIndex || 0}점`);
  const ytViewsTotal = Number(s.totalYoutubeViews || 0).toLocaleString();
  const ytEngText = s.youtubeOauthConnected
    ? `실질 ${Number(s.totalEngagedViews || 0).toLocaleString()}회`
    : "실질 시청 OAuth 대기";
  setT("roiKpiYtEng", `연결 ${Number(s.mappedYoutubeCount || 0)}건 · 공개 조회 ${ytViewsTotal}회 (${ytEngText})`);
  setT("roiKpiIg", `${s.instagramWIgIndex || 0}점`);
  setT(
    "roiKpiInq",
    `도달 ${Number(s.totalIgReach || 0).toLocaleString()} · 저장 ${Number(s.totalIgSaved || 0)} · 문의댓글 ${Number(s.totalInquiryComments || 0)}건`
  );

  renderRoiTable();
  if (typeof populateAiRoiProjectSelect === "function") {
    populateAiRoiProjectSelect(d.rows || []);
  }
}

function renderRoiTable() {
  const tbody = document.getElementById("roiMatrixTbody");
  if (!tbody || !snsState.roiMatrix) return;

  const q = (document.getElementById("roiSearchInput")?.value || "").trim().toLowerCase();
  const rows = (snsState.roiMatrix.rows || []).filter((r) => {
    if (snsState.roiFilter === "MULTI" && r.channelsCovered < 2) return false;
    if (snsState.roiFilter === "NEED_SNS" && (r.youtube.videoCount > 0 || r.instagram.mediaCount > 0)) return false;
    if (q) {
      const hay = `${r.siteName} ${r.title} ${r.location} ${r.area} ${r.slug}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (!rows.length) {
    setEmptyTableRow(tbody, 6, "조건에 맞는 현장 시공 사례가 없습니다.");
    return;
  }

  tbody.innerHTML = rows
    .map((r) => {
      const b = r.blog || {};
      const y = r.youtube || {};
      const ig = r.instagram || {};
      const blogGradeKr = { GREEN: "인기글", YELLOW: "보완", RED: "주의", WHITE: "대기" }[b.gradeCode] || "연결";
      const blogCell = b.logNo
        ? `<span class="badge badge-${escapeHtml(b.gradeCode || "WHITE")}">${escapeHtml(blogGradeKr)}</span> <strong>${escapeHtml(b.logNo)}</strong><div class="text-muted">블로그 순위: ${escapeHtml(b.blogTabRank || "-")} · ${Number(b.wIndex || 0)}점</div>`
        : `<span class="text-muted">미연결</span>`;
      const ytSubText = y.oauthConnected
        ? `실질 시청 ${Number(y.engagedViews || 0).toLocaleString()}회`
        : "실질 시청 OAuth 대기";
      const ytCell = y.videoCount
        ? `<strong>${Number(y.views || 0).toLocaleString()}회</strong> <span class="text-muted">/ ${Number(y.videoCount)}편</span><div class="text-muted">${ytSubText}</div>`
        : `<span class="text-muted">미제작</span>`;
      const igCell = ig.mediaCount
        ? `도달 <strong>${Number(ig.reach || 0).toLocaleString()}</strong><div class="text-muted">저장 ${Number(ig.saved || 0)} · 공유 ${Number(ig.shares || 0)}</div>`
        : `<span class="text-muted">미제작</span>`;
      const covCls = r.channelsCovered >= 3 ? "badge-GREEN" : r.channelsCovered === 2 ? "badge-WARN" : "badge-WHITE";
      const shortsBtnCls = b.gradeCode === "GREEN" && !y.videoCount ? "btn-primary" : "";
      const multiWriteBtnHtml = `<button type="button" class="btn btn-sm no-print" style="min-height:30px;padding:3px 8px;font-size:12px;margin-right:4px;" onclick="openAiWritingForSlug('${escapeHtml(r.slug)}')">✨ 멀티채널 글쓰기</button>`;
      const shortsBtnHtml = multiWriteBtnHtml + (!y.videoCount
        ? `<button type="button" class="btn btn-sm ${shortsBtnCls} no-print" style="min-height:30px;padding:3px 8px;font-size:12px;" onclick="openShortsStudioForSlug('${escapeHtml(r.slug)}')">🎬 숏츠 제작</button>`
        : "");

      return `
        <tr>
          <td>
            <div style="font-weight:700;"><a href="${safeUrl(r.homepageUrl)}" target="_blank" rel="noopener noreferrer" style="color:inherit;">${escapeHtml(r.siteName)}</a></div>
            <div class="text-muted">${escapeHtml(r.location || "-")} · ${escapeHtml(r.area || "-")} · ${escapeHtml(r.completedDate || "-")}</div>
          </td>
          <td>${blogCell}</td>
          <td>${ytCell}</td>
          <td>${igCell}</td>
          <td><strong>${Number(r.totalInquiryComments || 0)}건</strong></td>
          <td>
            <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
              <span class="badge ${covCls}">${Number(r.channelsCovered || 0)} / 3 채널</span>
              ${shortsBtnHtml}
              <button type="button" class="btn btn-sm btn-ai no-print" style="min-height:30px;padding:3px 8px;font-size:12px;" onclick="quickRunRoiHybridForSlug('${escapeHtml(r.slug)}')">✨ 제안</button>
            </div>
          </td>
        </tr>
      `;
    })
    .join("");
}

function exportWeeklyRoiExcel() {
  window.location.href = `/api/sns/export/weekly-excel?demo=${snsState.demoMode ? "true" : "false"}`;
}

function exportNotebooklmMd() {
  window.location.href = `/api/sns/export/notebooklm-md?demo=${snsState.demoMode ? "true" : "false"}`;
}

// ---------- LOW-EXPOSURE YOUTUBE & INSTAGRAM OPTIMIZER ----------
snsState.ytLowExpItems = [];
snsState.igLowExpItems = [];
snsState.selectedYtOptIds = new Set();

function updateYtBatchBtn() {
  const btn = document.getElementById("btnYtBatchApply");
  if (btn) btn.textContent = `선택 영상 공식 API 반영 (${snsState.selectedYtOptIds.size}/5)`;
}

function toggleYtOptSelect(videoId, checkbox) {
  if (checkbox.checked) {
    if (snsState.selectedYtOptIds.size >= 5) {
      checkbox.checked = false;
      alert("안전 규칙상 1회 최대 5편까지만 공식 API로 반영할 수 있습니다.");
      return;
    }
    snsState.selectedYtOptIds.add(videoId);
  } else {
    snsState.selectedYtOptIds.delete(videoId);
  }
  updateYtBatchBtn();
}

async function loadLowExposurePanels() {
  try {
    const [ytRes, igRes] = await Promise.all([
      fetch("/api/sns/low-exposure?platform=YOUTUBE&limit=20"),
      fetch("/api/sns/low-exposure?platform=INSTAGRAM&limit=20"),
    ]);
    if (ytRes.ok) {
      const ytData = await ytRes.json();
      snsState.ytLowExpItems = ytData.items || [];
      renderYtLowExposureTable(ytData);
    }
    if (igRes.ok) {
      const igData = await igRes.json();
      snsState.igLowExpItems = igData.items || [];
      renderIgLowExposureTable(igData);
    }
  } catch (err) {
    console.error("Low-exposure optimizer load error:", err);
  }
}

function renderYtLowExposureTable(data) {
  const tbody = document.getElementById("ytLowExpTbody");
  const badge = document.getElementById("ytLowExpCountBadge");
  if (!tbody) return;
  const items = (data && data.items) || [];
  if (badge) {
    badge.textContent = `개선 대상 ${Number(data.needsOptimizationCount || items.length)}편 · 완료 ${Number(data.optimizedCount || 0)}편`;
    badge.className = items.length ? "badge badge-WARN" : "badge badge-PASS";
  }
  if (!items.length) {
    setEmptyTableRow(tbody, 4, "모든 유튜브 영상의 제목·설명·링크·태그가 최적화되었습니다!");
    return;
  }
  tbody.innerHTML = items.map((it, idx) => {
    const checked = snsState.selectedYtOptIds.has(it.contentId) ? "checked" : "";
    const issueBadges = (it.issues || []).map((x) => `<span class="badge badge-RED" style="margin:2px 3px 2px 0;">${escapeHtml(x)}</span>`).join("");
    const titleDiff = it.proposedTitle !== it.currentTitle
      ? `<div><strong>새 제목:</strong> ${escapeHtml(it.proposedTitle)}</div>`
      : `<div class="text-muted"><strong>제목 유지:</strong> ${escapeHtml(it.titleNote || "")}</div>`;
    const tagsStr = (it.proposedHashtags || []).map((t) => "#" + t).join(" ");
    return `
      <tr>
        <td><input type="checkbox" ${checked} onchange="toggleYtOptSelect('${escapeHtml(it.contentId)}', this)" /></td>
        <td>
          <div style="font-weight:700;">
            <a href="${safeUrl(it.permalink)}" target="_blank" rel="noopener noreferrer" style="color:inherit;">${escapeHtml(it.currentTitle || it.contentId)}</a>
          </div>
          <div class="text-muted" style="margin:3px 0;">조회 <strong>${Number(it.views || 0).toLocaleString()}회</strong> · 좋아요 ${Number(it.likes || 0)} · ${escapeHtml(it.publishedAt || "-")}</div>
          <div>${issueBadges}</div>
        </td>
        <td>
          ${titleDiff}
          <div class="text-muted" style="margin-top:4px; white-space:pre-line; max-height:84px; overflow:hidden;">${escapeHtml((it.proposedDescription || "").slice(0, 180))}...</div>
          <div style="margin-top:4px; font-size:12px; color:#166534;"><strong>${escapeHtml(tagsStr)}</strong> · 검색태그 ${Number((it.proposedYoutubeTags || []).length)}개</div>
        </td>
        <td class="no-print" style="white-space:nowrap;">
          <button type="button" class="btn btn-primary btn-sm" onclick="applySingleYoutubeOptimization('${escapeHtml(it.contentId)}')">API 즉시 반영</button>
          <button type="button" class="btn btn-sm btn-ghost" style="margin-top:4px;" onclick="copyYtOptimizedPlan(${idx})">개선안 복사</button>
        </td>
      </tr>
    `;
  }).join("");
}

function copyYtOptimizedPlan(idx) {
  const it = snsState.ytLowExpItems[idx];
  if (!it) return;
  const txt = `[제목]\n${it.proposedTitle}\n\n[설명란]\n${it.proposedDescription}\n\n[태그]\n${(it.proposedYoutubeTags || []).join(", ")}`;
  if (typeof copyTextSafe === "function") {
    copyTextSafe(txt, "유튜브 개선 제목·설명·태그가 복사되었습니다.");
  }
}

async function applySingleYoutubeOptimization(videoId) {
  if (!confirm(`영상(${videoId})의 제목·설명란·태그를 공식 YouTube Data API v3로 안전 업데이트할까요?\n(영상을 삭제하거나 재업로드하지 않고 메타데이터만 개선합니다.)`)) {
    return;
  }
  await runYoutubeOptimizationApi([videoId]);
}

async function applySelectedYoutubeOptimizations() {
  const ids = Array.from(snsState.selectedYtOptIds);
  if (!ids.length) {
    alert("개선할 유튜브 영상을 1~5개 체크해 주세요.");
    return;
  }
  if (!confirm(`체크한 ${ids.length}편의 제목·설명란·태그를 공식 YouTube Data API v3로 업데이트할까요?\n(삭제·재업로드 없이 메타데이터만 안전 개선 · 예상 사용량 ${ids.length * 51}유닛)`)) {
    return;
  }
  await runYoutubeOptimizationApi(ids);
}

async function runYoutubeOptimizationApi(videoIds) {
  const fb = document.getElementById("ytLowExpFeedback");
  if (fb) {
    fb.style.display = "block";
    setPlainAlert(fb, `공식 YouTube Data API v3로 ${videoIds.length}편 메타데이터를 안전 업데이트 중...`, "alert alert-yellow");
  }
  try {
    const res = await fetch("/api/sns/yt/optimize-metadata", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ video_ids: videoIds, dry_run: false }),
    });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      if (fb) setPlainAlert(fb, `안내: ${d.detail || d.error || d.circuitReason || "업데이트 실패"}`, "alert alert-red");
      return;
    }
    if (fb) setPlainAlert(fb, `✔ ${Number(d.updatedCount || 0)}편의 유튜브 제목·설명란·태그를 공식 API로 안전 반영했습니다!`, "alert alert-green");
    videoIds.forEach((id) => snsState.selectedYtOptIds.delete(id));
    updateYtBatchBtn();
    await refreshAllSnsTabs();
  } catch (e) {
    if (fb) setPlainAlert(fb, `요청 오류: ${e.message}`, "alert alert-red");
  }
}

function renderIgLowExposureTable(data) {
  const tbody = document.getElementById("igLowExpTbody");
  const badge = document.getElementById("igLowExpCountBadge");
  if (!tbody) return;
  const items = (data && data.items) || [];
  if (badge) {
    badge.textContent = `개선 대상 ${Number(data.needsOptimizationCount || items.length)}개 · 완료 ${Number(data.optimizedCount || 0)}개`;
    badge.className = items.length ? "badge badge-WARN" : "badge badge-PASS";
  }
  if (!items.length) {
    setEmptyTableRow(tbody, 3, "개선이 필요한 저노출 인스타 게시물이 없습니다!");
    return;
  }
  tbody.innerHTML = items.map((it, idx) => {
    const issueBadges = (it.issues || []).map((x) => `<span class="badge badge-RED" style="margin:2px 3px 2px 0;">${escapeHtml(x)}</span>`).join("");
    const notesStr = (it.fixNotes || []).join(" · ");
    return `
      <tr>
        <td>
          <div style="font-weight:700;">${escapeHtml(it.currentTitle || it.contentId)}</div>
          <div class="text-muted" style="margin:3px 0;">좋아요 <strong>${Number(it.likes || 0)}</strong> · 현재 태그 ${Number(it.currentHashtagCount || 0)}개 · ${escapeHtml(it.publishedAt || "-")}</div>
          <div>${issueBadges}</div>
        </td>
        <td>
          <div style="font-size:12px; color:#166534; font-weight:600; margin-bottom:4px;">✨ ${escapeHtml(notesStr || "5태그·키워드 최적화")}</div>
          <pre class="code-block" style="max-height:120px; overflow-y:auto; margin:0; font-size:12px;">${escapeHtml(it.proposedCaption || "")}</pre>
        </td>
        <td class="no-print" style="white-space:nowrap;">
          <button type="button" class="btn btn-primary btn-sm" onclick="copyIgOptimizedCaption(${idx})">개선 캡션 복사</button>
          ${it.permalink ? `<a class="btn btn-sm" style="margin-top:4px; display:inline-block;" href="${safeUrl(it.permalink)}" target="_blank" rel="noopener noreferrer">인스타 열기</a>` : ""}
          <button type="button" class="btn btn-sm btn-ghost" style="margin-top:4px; display:block;" onclick="markIgOptimized('${escapeHtml(it.contentId)}')">수정 완료 표시</button>
        </td>
      </tr>
    `;
  }).join("");
}

function copyIgOptimizedCaption(idx) {
  const it = snsState.igLowExpItems[idx];
  if (!it) return;
  if (typeof copyTextSafe === "function") {
    copyTextSafe(it.proposedCaption || "", "5태그 이하·초반 125자 키워드 최적화 캡션이 복사되었습니다! [인스타 열기]를 눌러 수정에 붙여넣어 주세요.");
  }
}

async function markIgOptimized(contentId) {
  const res = await fetch("/api/sns/ig/mark-optimized", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content_id: contentId }),
  });
  if (res.ok) {
    const fb = document.getElementById("igLowExpFeedback");
    if (fb) {
      fb.style.display = "block";
      setPlainAlert(fb, "✔ 해당 인스타 게시물을 수정 완료로 기록했습니다.", "alert alert-green");
    }
    await loadLowExposurePanels();
  }
}

// ---------- WIRE CSV DROPZONES & TAB SWITCH EVENTS ----------
function initSnsTabsUi() {
  // YouTube CSV input & dropzone
  const ytInput = document.getElementById("ytCsvInput");
  const ytDz = document.getElementById("ytCsvDropzone");
  if (ytInput) {
    ytInput.addEventListener("change", () => {
      if (ytInput.files && ytInput.files[0]) uploadYoutubeCsv(ytInput.files[0]);
      ytInput.value = "";
    });
  }
  if (ytDz && ytInput) {
    ytDz.addEventListener("click", () => ytInput.click());
    ytDz.addEventListener("dragover", (e) => { e.preventDefault(); ytDz.classList.add("dragover"); });
    ytDz.addEventListener("dragleave", () => ytDz.classList.remove("dragover"));
    ytDz.addEventListener("drop", (e) => {
      e.preventDefault(); ytDz.classList.remove("dragover");
      if (e.dataTransfer.files && e.dataTransfer.files[0]) uploadYoutubeCsv(e.dataTransfer.files[0]);
    });
  }

  // Instagram CSV input & dropzone
  const igInput = document.getElementById("igCsvInput");
  const igDz = document.getElementById("igCsvDropzone");
  if (igInput) {
    igInput.addEventListener("change", () => {
      if (igInput.files && igInput.files[0]) uploadInstagramCsv(igInput.files[0]);
      igInput.value = "";
    });
  }
  if (igDz && igInput) {
    igDz.addEventListener("click", () => igInput.click());
    igDz.addEventListener("dragover", (e) => { e.preventDefault(); igDz.classList.add("dragover"); });
    igDz.addEventListener("dragleave", () => igDz.classList.remove("dragover"));
    igDz.addEventListener("drop", (e) => {
      e.preventDefault(); igDz.classList.remove("dragover");
      if (e.dataTransfer.files && e.dataTransfer.files[0]) uploadInstagramCsv(e.dataTransfer.files[0]);
    });
  }

  // Refresh SNS data when user opens Tabs 6, 7, 8
  document.querySelectorAll('.nav-tab[data-tab="tab6"], .nav-tab[data-tab="tab7"], .nav-tab[data-tab="tab8"]').forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!snsState.loadedOnce) {
        refreshAllSnsTabs();
      }
    });
  });
}

initSnsTabsUi();


// ============================================================================
// TAB 10: FACEBOOK PAGE (인테리어 실무반 / insilvan.woojin)
// ============================================================================
if (typeof HELP_GUIDES !== "undefined") {
  HELP_GUIDES.tab10 = {
    title: "10 페이스북 인테리어실무반 · 쉬운 설명서",
    cards: [
      {
        id: "h10-geo",
        title: "AI 검색(GEO) 공식 연결 상태",
        html: `
          <p>공식 홈페이지 <code>sameAs</code>, <code>/llms.txt</code>, 구글 비즈니스 프로필 소셜 링크에 <code>facebook.com/insilvan.woojin</code>이 모두 연결되어 AI가 공식 채널로 인식합니다.</p>
        `,
      },
      {
        id: "h10-api",
        title: "Meta Graph API 연동 방법",
        html: `
          <p><code>.env</code>에 <code>META_GRAPH_ACCESS_TOKEN</code>(<code>pages_read_engagement</code>, <code>pages_manage_posts</code>)을 등록하면 게시물 동기화와 원클릭 발행이 공식 API로 자동 동작합니다. 토큰 없이도 1분 품질 검사와 원클릭 복사를 바로 쓸 수 있습니다.</p>
        `,
      },
    ],
  };
}

let fbLastCheckedText = "";

function renderFacebookOverview(data) {
  const page = data.page || {};
  const summary = data.summary || {};
  const cfg = data.configured || {};
  const posts = data.posts || [];

  const elFollowers = document.getElementById("fbKpiFollowers");
  const elHandle = document.getElementById("fbKpiHandle");
  const elPosts = document.getElementById("fbKpiPosts");
  const elUpdated = document.getElementById("fbKpiUpdated");
  const elEng = document.getElementById("fbKpiEngagement");
  const elEngDetail = document.getElementById("fbKpiEngDetail");
  const elGeo = document.getElementById("fbKpiGeoStatus");
  const elApiMeta = document.getElementById("fbKpiApiMeta");
  const tbody = document.getElementById("fbPostsTbody");

  if (elFollowers) elFollowers.textContent = Number(page.followers || 0).toLocaleString("ko-KR");
  if (elHandle) elHandle.textContent = `${page.name || "인테리어 실무반"} (${page.handle || "insilvan.woojin"})`;
  if (elPosts) elPosts.textContent = `${posts.length}건`;
  if (elUpdated) elUpdated.textContent = page.updatedAt ? `최근 동기화: ${String(page.updatedAt).slice(0, 16).replace("T", " ")}` : "아직 동기화 전";
  if (elEng) elEng.textContent = Number(summary.totalEngagement || 0).toLocaleString("ko-KR");
  if (elEngDetail) elEngDetail.textContent = `좋아요 ${summary.totalLikes || 0} · 댓글 ${summary.totalComments || 0} · 공유 ${summary.totalShares || 0}`;
  if (elGeo) elGeo.textContent = cfg.hasToken ? "API 활성" : "GEO 연결됨";
  if (elApiMeta) {
    elApiMeta.textContent = cfg.hasToken
      ? `Meta Graph ${cfg.graphVersion || "v22.0"} 연동됨`
      : "홈페이지·구글 연결 완료 (토큰 등록 시 자동발행)";
  }

  if (tbody) {
    if (!posts.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="text-muted">동기화된 게시물이 아직 없습니다. 상단 [Graph API 동기화] 버튼을 누르거나 .env 토큰을 확인해 주세요.</td></tr>';
    } else {
      tbody.innerHTML = posts
        .map((p) => {
          const dt = escapeHtml(String(p.published_at || "").slice(0, 10));
          const title = escapeHtml(String(p.title || "(내용 없음)"));
          const postSafeUrl = safeUrl(String(p.url || "https://www.facebook.com/insilvan.woojin"));
          return `<tr>
            <td>${dt}</td>
            <td>${title}</td>
            <td>${Number(p.likes || 0)}</td>
            <td>${Number(p.comments || 0)}</td>
            <td>${Number(p.shares || 0)}</td>
            <td><a href="${safeUrl(postSafeUrl)}" target="_blank" rel="noopener">보기 ↗</a></td>
          </tr>`;
        })
        .join("");
    }
  }
}

async function loadFacebookTab() {
  loadFacebookRecommendations();
  try {
    const res = await fetch("/api/sns/fb/status");
    const data = await res.json();
    if (data && data.ok) {
      renderFacebookOverview(data);
    }
  } catch (err) {
    const banner = document.getElementById("fbStatusBanner");
    if (banner) {
      banner.style.display = "block";
      banner.textContent = `페이스북 상태 조회 실패: ${err.message || err}`;
    }
  }
}

async function syncFacebookPage() {
  const btn = document.getElementById("btnFbSync");
  const banner = document.getElementById("fbStatusBanner");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/sns/fb/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ limit: 20 }),
    });
    const data = await res.json();
    renderFacebookOverview(data);
    if (banner) {
      banner.style.display = "block";
      banner.textContent = data.ok
        ? `공식 Meta Graph API 동기화 완료 (게시물 ${data.syncedCount || 0}건 반영)`
        : data.message || data.detail || "동기화를 위해 META_GRAPH_ACCESS_TOKEN 설정이 필요합니다.";
    }
  } catch (err) {
    if (banner) {
      banner.style.display = "block";
      banner.textContent = `동기화 오류: ${err.message || err}`;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function checkFacebookDraft() {
  const input = document.getElementById("fbDraftInput");
  const box = document.getElementById("fbDraftResult");
  if (!input || !box) return;
  const res = await fetch("/api/sns/fb/check-post", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: input.value }),
  });
  const data = await res.json();
  fbLastCheckedText = data.cleaned || input.value;
  if (data.cleaned) input.value = data.cleaned;

  box.style.display = "block";
  const badge = data.passed ? "✅ 품질 게이트 통과" : "⚠️ 수정 권장 항목 있음";
  const warns = (data.warnings || []).map((w) => `<li>${escapeHtml(w)}</li>`).join("");
  box.innerHTML = `<div class="alert"><strong>${badge}</strong> (해시태그 ${Number(data.hashtagCount || 0)}/5개)${warns ? `<ul style="margin:6px 0 0 18px;">${warns}</ul>` : ""}</div>`;
}

async function copyFacebookDraft() {
  const input = document.getElementById("fbDraftInput");
  const text = fbLastCheckedText || (input ? input.value : "");
  if (!text.trim()) return;
  try {
    await navigator.clipboard.writeText(text);
    const banner = document.getElementById("fbStatusBanner");
    if (banner) {
      banner.style.display = "block";
      banner.textContent = "검사된 페이스북 본문을 클립보드에 복사했습니다.";
    }
  } catch (_) {}
}

async function publishFacebookDraft() {
  const input = document.getElementById("fbDraftInput");
  const linkEl = document.getElementById("fbDraftLink");
  const photoEl = document.getElementById("fbDraftPhotoUrl");
  const banner = document.getElementById("fbStatusBanner");
  if (!input || !input.value.trim()) return;
  const res = await fetch("/api/sns/fb/publish", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message: input.value,
      link: linkEl ? linkEl.value.trim() : "",
      photo_url: photoEl ? photoEl.value.trim() : "",
    }),
  });
  const data = await res.json();
  if (banner) {
    banner.style.display = "block";
    banner.textContent = data.message || data.detail || (data.ok ? "발행 완료" : "발행 실패");
  }
  if (data.ok) {
    loadFacebookTab();
  }
}

function updateFbPhotoPreview() {
  const photoEl = document.getElementById("fbDraftPhotoUrl");
  const wrap = document.getElementById("fbDraftPhotoPreviewWrap");
  const img = document.getElementById("fbDraftPhotoPreview");
  if (!photoEl || !wrap || !img) return;
  const u = safeUrl(photoEl.value.trim());
  if (u && u.startsWith("http")) {
    img.src = u;
    wrap.style.display = "flex";
  } else {
    wrap.style.display = "none";
  }
}

let fbRecommendationsCache = [];

async function loadFacebookRecommendations() {
  const grid = document.getElementById("fbRecommendationsGrid");
  if (!grid) return;
  try {
    const res = await fetch("/api/sns/fb/recommendations?limit=5");
    const data = await res.json();
    fbRecommendationsCache = data.recommendations || [];
    if (!fbRecommendationsCache.length) {
      grid.innerHTML = '<div class="text-muted">추천 게시물이 없습니다.</div>';
      return;
    }
    grid.innerHTML = fbRecommendationsCache
      .map((item, idx) => {
        const badge = escapeHtml(item.badge || "추천");
        const title = escapeHtml(item.title || "");
        const preview = escapeHtml(String(item.message || "").slice(0, 85)) + "...";
        const thumb = item.photoUrl ? `<img src="${safeUrl(item.photoUrl)}" alt="" style="width:100%; height:96px; object-fit:cover; margin-bottom:6px; border:1px solid #e4e4e7;" />` : "";
        return `<div class="card card-surface" style="display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div>
            ${thumb}
            <div style="font-size:11px; font-weight:700; color:#52525b; margin-bottom:4px;">${badge} · 📷 사진 자동첨부</div>
            <div style="font-weight:700; font-size:13px; margin-bottom:6px;">${title}</div>
            <div class="text-muted" style="font-size:12px; line-height:1.45;">${preview}</div>
          </div>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" onclick="applyFacebookRecommendation(${idx})">자동 작성 + 사진 첨부</button>
          </div>
        </div>`;
      })
      .join("");
  } catch (err) {
    grid.innerHTML = `<div class="text-muted">추천안 불러오기 실패: ${escapeHtml(err.message || err)}</div>`;
  }
}

function applyFacebookRecommendation(idx) {
  const item = fbRecommendationsCache[idx];
  if (!item) return;
  const input = document.getElementById("fbDraftInput");
  const linkEl = document.getElementById("fbDraftLink");
  const photoEl = document.getElementById("fbDraftPhotoUrl");
  if (input) input.value = item.message || "";
  if (linkEl && item.link) linkEl.value = item.link;
  if (photoEl) photoEl.value = item.photoUrl || "";
  updateFbPhotoPreview();
  checkFacebookDraft();
}

async function generateFacebookDraft(theme) {
  const input = document.getElementById("fbDraftInput");
  const linkEl = document.getElementById("fbDraftLink");
  const photoEl = document.getElementById("fbDraftPhotoUrl");
  const banner = document.getElementById("fbStatusBanner");
  try {
    const res = await fetch("/api/sns/fb/generate-draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme }),
    });
    const data = await res.json();
    if (data && data.ok) {
      if (input) input.value = data.message || "";
      if (linkEl && data.link) linkEl.value = data.link;
      if (photoEl) photoEl.value = data.photoUrl || "";
      updateFbPhotoPreview();
      await checkFacebookDraft();
      if (banner) {
        banner.style.display = "block";
        banner.textContent = "선택한 테마로 페이스북 게시물 초안과 실제 시공 사진을 자동 첨부했습니다. 확인 후 [공식 API로 사진+글 발행]을 눌러주세요.";
      }
    }
  } catch (err) {
    if (banner) {
      banner.style.display = "block";
      banner.textContent = `자동 작성 실패: ${err.message || err}`;
    }
  }
}

// ============================================================================
// TAB 3: NAVER BLOG RECOMMENDATIONS + AUTO-DRAFT + AUTO-PHOTO ATTACHMENT
// ============================================================================
let blogRecommendationsCache = [];
let blogCurrentAutoPhotos = [];

function renderBlogAutoPhotos(photos) {
  blogCurrentAutoPhotos = Array.isArray(photos) ? photos : [];
  const wrap = document.getElementById("blogAutoPhotosWrap");
  const box = document.getElementById("blogAutoPhotosBox");
  const cnt = document.getElementById("blogAutoPhotoCount");
  if (!wrap || !box) return;
  if (!blogCurrentAutoPhotos.length) {
    wrap.style.display = "none";
    return;
  }
  wrap.style.display = "block";
  if (cnt) cnt.textContent = String(blogCurrentAutoPhotos.length);
  box.innerHTML = blogCurrentAutoPhotos
    .map((u) => {
      const su = safeUrl(u);
      return `<a href="${safeUrl(su)}" target="_blank" rel="noopener" style="display:inline-block;">
        <img src="${safeUrl(su)}" alt="자동 첨부 현장 사진" style="width:110px; height:76px; object-fit:cover; border:1px solid #d4d4d8;" />
      </a>`;
    })
    .join("");
}

async function copyBlogPhotoUrls() {
  if (!blogCurrentAutoPhotos.length) return;
  try {
    await navigator.clipboard.writeText(blogCurrentAutoPhotos.join("\n"));
  } catch (_) {}
}

async function loadBlogRecommendations() {
  const grid = document.getElementById("blogRecommendationsGrid");
  if (!grid) return;
  try {
    const res = await fetch("/api/sns/blog/recommendations?limit=5");
    const data = await res.json();
    blogRecommendationsCache = data.recommendations || [];
    if (!blogRecommendationsCache.length) {
      grid.innerHTML = '<div class="text-muted">블로그 추천안이 없습니다.</div>';
      return;
    }
    grid.innerHTML = blogRecommendationsCache
      .map((item, idx) => {
        const badge = escapeHtml(item.badge || "추천");
        const title = escapeHtml(item.title || "");
        const pcount = (item.photos || []).length;
        const thumb = item.photos && item.photos[0]
          ? `<img src="${safeUrl(item.photos[0])}" alt="" style="width:100%; height:92px; object-fit:cover; margin-bottom:6px; border:1px solid #e4e4e7;" />`
          : "";
        return `<div class="card card-surface" style="display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div>
            ${thumb}
            <div style="font-size:11px; font-weight:700; color:#52525b; margin-bottom:4px;">${badge} · 📷 사진 ${pcount}장 자동첨부</div>
            <div style="font-weight:700; font-size:13px;">${title}</div>
          </div>
          <button class="btn btn-primary btn-sm" onclick="applyBlogRecommendation(${idx})">자동 작성 + 사진 첨부</button>
        </div>`;
      })
      .join("");
  } catch (err) {
    grid.innerHTML = `<div class="text-muted">블로그 추천안 불러오기 실패: ${escapeHtml(err.message || err)}</div>`;
  }
}

function applyBlogRecommendation(idx) {
  const item = blogRecommendationsCache[idx];
  if (!item) return;
  const tEl = document.getElementById("draftTitle");
  const bEl = document.getElementById("draftBody");
  const tagEl = document.getElementById("draftTags");
  if (tEl) tEl.value = item.title || "";
  if (bEl) bEl.value = item.body || "";
  if (tagEl) tagEl.value = item.tags || "";
  renderBlogAutoPhotos(item.photos || []);
  if (typeof onDraftInputChanged === "function") onDraftInputChanged();
}

async function generateBlogDraft(theme) {
  try {
    const res = await fetch("/api/sns/blog/generate-draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme }),
    });
    const data = await res.json();
    if (data && data.ok) {
      const tEl = document.getElementById("draftTitle");
      const bEl = document.getElementById("draftBody");
      const tagEl = document.getElementById("draftTags");
      if (tEl) tEl.value = data.title || "";
      if (bEl) bEl.value = data.body || "";
      if (tagEl) tagEl.value = data.tags || "";
      renderBlogAutoPhotos(data.photos || []);
      if (typeof onDraftInputChanged === "function") onDraftInputChanged();
    }
  } catch (_) {}
}
