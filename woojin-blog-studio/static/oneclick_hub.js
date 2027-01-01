// ============================================================================
// 우진토탈하우징 통합관리센터 v4.3.2
// 1) [⚡ 원클릭 작문·발행 허브] (tab12) — 6채널 병렬 작문·품질 게이트·원클릭 발행
// 2) [🤖 Gemini 직접 제어] 우측 슬라이드 채팅 드로어 — AUTO / 2단계 승인 분리
// Strict XSS safety: every dynamic value escaped; all href wrapped in safeUrl().
// ============================================================================

(function () {
  "use strict";

  const hubState = {
    projects: [],
    channels: {},
    cooldowns: {},
    youtubeQuota: null,
    controlLogs: [],
    pendingApprovals: [],
    drawerOpen: false,
    matchedMedia: null,
    matchedPhotoIdx: 0,
    vaultItems: [],
  };

  function hubEsc(str) {
    return String(str == null ? "" : str)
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
      return hubEsc(raw);
    }
    return "#";
  }

  function getStudioAuthHeaders() {
    const headers = { "Content-Type": "application/json" };
    try {
      const tok =
        (typeof window.STUDIO_ACCESS_TOKEN === "string" && window.STUDIO_ACCESS_TOKEN) ||
        localStorage.getItem("woojin_studio_token") ||
        "";
      if (tok) headers["X-Studio-Token"] = tok;
    } catch (_) {}
    return headers;
  }

  async function hubApi(path, method = "GET", body = null) {
    const opts = { method, headers: getStudioAuthHeaders() };
    if (body !== null && method !== "GET") {
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    let data = {};
    try {
      data = await res.json();
    } catch (_) {
      data = { ok: false, detail: `HTTP ${res.status}` };
    }
    return { status: res.status, ok: res.ok, data };
  }

  function showHubNotice(msg, kind = "info") {
    const el = document.getElementById("hubActionNotice");
    if (!el) return;
    el.style.display = "block";
    el.className = "alert mb-12 " + (kind === "error" ? "alert-danger" : kind === "ok" ? "alert-success" : "");
    el.textContent = msg;
  }

  // Synchronous Rich HTML copy (prevents browser User Activation expiry)
  function copyRichHtmlSync(richHtml, plainText) {
    const htmlStr = String(richHtml || "");
    const textStr = String(plainText || "");

    // Fallback helper using hidden contenteditable + execCommand (preserves HTML <p> for Naver SmartEditor ONE)
    const fallbackCopy = () => {
      const div = document.createElement("div");
      div.contentEditable = "true";
      div.style.position = "fixed";
      div.style.left = "-9999px";
      div.style.top = "0";
      div.style.opacity = "0";
      div.innerHTML = htmlStr || hubEsc(textStr).replace(/\n/g, "<br/>");
      document.body.appendChild(div);
      div.focus();
      const range = document.createRange();
      range.selectNodeContents(div);
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(range);
      }
      let ok = false;
      try {
        ok = document.execCommand("copy");
      } catch (_) {
        ok = false;
      }
      if (sel) sel.removeAllRanges();
      document.body.removeChild(div);
      return ok;
    };

    return fallbackCopy();
  }

  async function copyRichHtmlAsync(html, plainText) {
    const htmlStr = String(html || "");
    const textStr = String(plainText || "");

    // 1) Modern ClipboardItem (MUST be awaited BEFORE any window.open() so focus isn't stolen!)
    if (navigator.clipboard && typeof ClipboardItem !== "undefined" && navigator.clipboard.write && htmlStr) {
      try {
        const item = new ClipboardItem({
          "text/html": new Blob([htmlStr], { type: "text/html" }),
          "text/plain": new Blob([textStr], { type: "text/plain" }),
        });
        await navigator.clipboard.write([item]);
        return { ok: true, mode: "html" };
      } catch (_) {
        // fall through to execCommand fallback
      }
    }

    // 2) Synchronous contentEditable selection copy (works on HTTP LAN IPs & preserves HTML <p> tags)
    if (copyRichHtmlSync(htmlStr, textStr)) {
      return { ok: true, mode: "html_fallback" };
    }

    // 3) Plain text clipboard fallback
    if (navigator.clipboard && navigator.clipboard.writeText && textStr) {
      try {
        await navigator.clipboard.writeText(textStr);
        return { ok: true, mode: "plain" };
      } catch (_) {}
    }

    // 4) Final textarea execCommand fallback
    try {
      const ta = document.createElement("textarea");
      ta.value = textStr;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) return { ok: true, mode: "plain_fallback" };
    } catch (_) {}

    return { ok: false, mode: "failed" };
  }

  function buildNaverSmartEditorHtml(title, plainBody) {
    const blocks = String(plainBody || "")
      .replace(/\r\n/g, "\n")
      .split(/\n{2,}/)
      .map((s) => s.trim())
      .filter(Boolean);
    const titleHtml = title
      ? `<p style="font-size:20px;font-weight:700;margin:0 0 16px 0;line-height:1.5;">${hubEsc(title)}</p><p><br></p>`
      : "";
    const bodyHtml = blocks
      .map((b) => {
        const esc = hubEsc(b).replace(/\n/g, "<br>");
        if (b.startsWith("[사진")) {
          return `<p style="color:#888;margin:16px 0;">${esc}</p><p><br></p>`;
        }
        if (/^[1-9]\.\s+|^▶|^■/.test(b)) {
          return `<p style="font-weight:700;font-size:17px;margin:20px 0 8px 0;">${esc}</p><p><br></p>`;
        }
        return `<p style="margin:0 0 12px 0;line-height:1.8;">${esc}</p><p><br></p>`;
      })
      .join("");
    return titleHtml + bodyHtml;
  }

  // --------------------------------------------------------------------------
  // Load Projects & Cooldowns for [⚡ 원클릭 작문·발행 허브]
  // --------------------------------------------------------------------------
  async function loadOneClickHubInit() {
    try {
      const [projRes, cdRes] = await Promise.all([
        hubApi("/api/sns/roi-matrix?demo=false", "GET"),
        hubApi("/api/publish/cooldowns", "GET"),
      ]);
      const rows = (projRes.ok && projRes.data && (projRes.data.rows || projRes.data.items)) || [];
      if (Array.isArray(rows) && rows.length) {
        hubState.projects = rows;
        const sel = document.getElementById("hubProjectSelect");
        if (sel) {
          sel.innerHTML =
            '<option value="">-- 자유 주제 / 로컬 폴더 직접 입력 --</option>' +
            hubState.projects
              .map((p) => {
                const slug = hubEsc(p.slug || "");
                const title = hubEsc(p.siteName || p.title || p.slug || "");
                const loc = hubEsc(p.location || "");
                const area = hubEsc(p.area || "");
                const meta = [loc, area].filter(Boolean).join(" ");
                return `<option value="${slug}">${title}${meta ? " (" + meta + ")" : ""}</option>`;
              })
              .join("");
        }
      }
      if (cdRes.ok && cdRes.data) {
        hubState.cooldowns = cdRes.data.cooldowns || {};
        hubState.youtubeQuota = cdRes.data.youtubeQuota || null;
        renderHubQuotaBar();
      }
    } catch (_) {}
  }

  function renderHubQuotaBar() {
    const el = document.getElementById("hubQuotaSummary");
    if (!el) return;
    const q = hubState.youtubeQuota;
    if (!q) {
      el.textContent = "채널 쿨다운 · 쿼터 확인 중...";
      return;
    }
    const rem = q.remaining != null ? Number(q.remaining).toLocaleString() : "-";
    const badge = q.ok ? "🟢" : "🔴";
    el.textContent = `${badge} YouTube 잔여 쿼터: ${rem} units (안전 하한 2,500) · recovery_1perday 적용 중`;
  }

  async function onHubProjectChange() {
    const sel = document.getElementById("hubProjectSelect");
    const topicEl = document.getElementById("hubTopicInput");
    if (!sel || !topicEl) return;
    const found = hubState.projects.find((p) => p.slug === sel.value);
    if (found) {
      topicEl.value = found.siteName || found.title || found.slug || "";
    }
    if (sel.value) {
      const mRes = await hubApi(`/api/publish/resolve-media?query=${encodeURIComponent(sel.value)}&max_photos=6`, "GET");
      if (mRes.ok && mRes.data && mRes.data.ok) {
        hubState.matchedMedia = mRes.data;
        hubState.matchedPhotoIdx = 0;
        renderHubMatchedMediaPreview();
      }
    }
  }

  function getActiveMatchedPhoto() {
    const m = hubState.matchedMedia;
    if (!m || !Array.isArray(m.photos) || !m.photos.length) return null;
    return m.photos[hubState.matchedPhotoIdx % m.photos.length];
  }

  function renderHubMatchedMediaPreview() {
    const box = document.getElementById("hubMatchedMediaPreview");
    if (!box) return;
    const p = getActiveMatchedPhoto();
    if (!p) {
      box.style.display = "none";
      return;
    }
    const total = (hubState.matchedMedia && hubState.matchedMedia.photos ? hubState.matchedMedia.photos.length : 1);
    const idx = (hubState.matchedPhotoIdx % total) + 1;
    const igJpgUrl = (hubState.matchedMedia && hubState.matchedMedia.ig_public_image_url) || p.public_image_url;
    box.style.display = "flex";
    box.innerHTML = `
      <img src="${safeUrl(p.public_image_url)}" alt="${hubEsc(p.alt || "현장 사진")}" style="width:64px; height:64px; object-fit:cover; border:1px solid #181818;" />
      <div style="font-size:12px; flex:1;">
        <div><strong>자동 매칭 실사 사진 (${idx}/${total} · 페북 ${Math.min(total, 6)}장 일괄 첨부)</strong> — ${hubEsc(p.alt || "")}</div>
        <div class="text-muted" style="font-size:11px; word-break:break-all;">IG JPEG: ${hubEsc(igJpgUrl)}</div>
      </div>
      <button class="btn btn-sm" onclick="hubCycleMatchedPhoto()">🖼️ 다음 사진으로 교체</button>
    `;
    const igInput = document.getElementById("hubIgImageUrl");
    if (igInput && igJpgUrl) igInput.value = igJpgUrl;
  }

  async function hubOpenEnhancePreview() {
    const p = getActiveMatchedPhoto();
    if (!p || !p.local_image_path) {
      showHubNotice("먼저 현장을 선택해 실사 사진을 매칭한 뒤 [🔍 보정 전/후 비교]를 눌러주세요.");
      return;
    }
    const addWm = Boolean((document.getElementById("hubWatermarkToggle") || {}).checked);
    const modal = document.getElementById("hubEnhanceCompareModal");
    const bodyEl = document.getElementById("hubEnhanceCompareBody");
    const metaEl = document.getElementById("hubEnhanceCompareMeta");
    if (bodyEl) bodyEl.innerHTML = '<div class="text-muted">⏳ 로컬 자동 보정 미리보기 생성 중...</div>';
    if (modal) modal.style.display = "flex";

    const url = `/api/publish/enhance-preview?local_path=${encodeURIComponent(p.local_image_path)}&channel=facebook&add_watermark=${addWm ? "true" : "false"}`;
    const res = await hubApi(url, "GET");
    if (!res.ok || !res.data.ok) {
      if (bodyEl) bodyEl.innerHTML = `<div class="alert alert-danger">${hubEsc(res.data.detail || "미리보기 실패")}</div>`;
      return;
    }
    if (bodyEl) {
      bodyEl.innerHTML = `
        <div>
          <div style="font-weight:700; font-size:12px; margin-bottom:4px;">원본 사진 (무수정 보관)</div>
          <img src="${hubEsc(res.data.originalDataUrl)}" alt="원본" style="width:100%; border:1px solid #e5e3dd;" />
        </div>
        <div>
          <div style="font-weight:700; font-size:12px; margin-bottom:4px;">자동 보정본 (WB·노출·샤프닝${addWm ? "·워터마크" : ""})</div>
          <img src="${hubEsc(res.data.enhancedDataUrl)}" alt="보정본" style="width:100%; border:1px solid #181818;" />
        </div>
      `;
    }
    const m = res.data.meta || {};
    if (metaEl) {
      metaEl.textContent = `처리시간 ${m.elapsedMs || 0}ms · 밝기보정 x${m.brightnessFactor || 1.0} · 출력규격 ${(m.finalSize || []).join("x")} · 캐시경로 ${m.enhancedPath || ""}`;
    }
  }

  async function hubRefreshMetaToken() {
    const secInp = document.getElementById("hubMetaAppSecretInput");
    const inp = document.getElementById("hubMetaTokenInput");
    const badge = document.getElementById("hubMetaTokenBadge");
    const btn = document.getElementById("btnHubMetaRefresh");
    const appSecret = ((secInp || {}).value || "").trim();
    const tok = ((inp || {}).value || "").trim();
    if (!tok) {
      showHubNotice("Meta Graph API Explorer에서 발급한 새 User Token을 붙여넣어 주세요.", "error");
      return;
    }
    if (btn) btn.disabled = true;
    if (badge) badge.textContent = "⏳ 영구 페이지 토큰 교환·검증 중...";
    try {
      const payload = { user_access_token: tok };
      if (appSecret) payload.app_secret = appSecret;
      const res = await hubApi("/api/sns/meta/refresh-long-lived-token", "POST", payload);
      const d = res.data || {};
      if (d.ok) {
        if (secInp) secInp.value = "";
        if (inp) inp.value = "";
        if (badge) badge.textContent = `🟢 정상 (${d.pageName || "인테리어 실무반"})`;
        showHubNotice(d.message || "🟢 Meta 영구 페이지 토큰 갱신 완료!", "ok");
      } else {
        if (badge) badge.textContent = "🔴 갱신 실패";
        showHubNotice(`🔴 토큰 갱신 실패: ${typeof d.error === "string" ? d.error : JSON.stringify(d.error || d.detail)}`, "error");
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function loadHubStyleDna() {
    const el = document.getElementById("hubStyleDnaSummary");
    if (!el) return;
    const res = await hubApi("/api/style/dna", "GET");
    if (res.ok && res.data && res.data.ok && res.data.dna) {
      const m = res.data.dna.metrics || {};
      el.textContent = `학습됨(${res.data.dna.analyzedPostsCount || 0}편) · 구어체 ${m.colloquialEndingPct || 0}% · 평균 ${m.avgSentenceLength || 0}자`;
    } else {
      el.textContent = "문체 DNA 미학습 ([🔄 다시 학습] 클릭)";
    }
  }

  async function hubLearnAuthorStyle() {
    const btn = document.getElementById("btnHubLearnStyle");
    if (btn) btn.disabled = true;
    showHubNotice("⏳ 우진 상위노출 블로그 49편 원문에서 문체 DNA를 추출하고 있습니다...");
    try {
      const res = await hubApi("/api/style/learn", "POST", {});
      if (res.ok && res.data && res.data.ok) {
        const dna = res.data.dna || {};
        const m = dna.metrics || {};
        showHubNotice(
          `✔ 1위 블로그 ${dna.analyzedPostsCount || 0}편 학습 완료! 구어체 ${m.colloquialEndingPct || 0}% · 평균 문장 ${m.avgSentenceLength || 0}자 · 대표 표현: ${(dna.topFieldExpressions || []).slice(0, 5).join(", ")}`,
          "ok"
        );
        loadHubStyleDna();
      } else {
        showHubNotice("문체 학습에 실패했습니다.", "error");
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function hubOpenBenchmarkModal() {
    const modal = document.getElementById("hubBenchmarkModal");
    if (modal) modal.style.display = "flex";
    await loadHubBenchmarksList();
  }

  function closeHubBenchmarkModal() {
    const modal = document.getElementById("hubBenchmarkModal");
    if (modal) modal.style.display = "none";
  }

  async function loadHubBenchmarksList() {
    const box = document.getElementById("hubBmListBox");
    if (!box) return;
    const res = await hubApi("/api/style/benchmarks", "GET");
    const items = (res.ok && res.data && res.data.items) || [];
    if (!items.length) {
      box.innerHTML = '<div class="text-muted">등록된 외부 상위권 참고글이 없습니다.</div>';
      return;
    }
    box.innerHTML = items
      .map((b) => {
        const sk = ((b.structureDna || {}).skeletonOutline || []).join(" → ");
        return `
          <div style="border-bottom:1px solid #e5e3dd; padding:6px 0; display:flex; justify-content:space-between; gap:8px;">
            <div>
              <strong>[${hubEsc(b.channel)}] ${hubEsc(b.title)}</strong>
              <div class="text-muted" style="font-size:11px;">${hubEsc(sk)}</div>
            </div>
            <button class="btn btn-sm" onclick="hubDeleteBenchmark(${Number(b.id)})">삭제</button>
          </div>
        `;
      })
      .join("");
  }

  async function hubSubmitBenchmark() {
    const title = ((document.getElementById("hubBmTitle") || {}).value || "").trim() || "외부 상위권 참고글";
    const channel = ((document.getElementById("hubBmChannel") || {}).value || "blog").trim();
    const rawText = ((document.getElementById("hubBmRawText") || {}).value || "").trim();
    const stEl = document.getElementById("hubBmStatus");
    if (!rawText) {
      if (stEl) stEl.textContent = "참고글 본문을 붙여넣어 주세요.";
      return;
    }
    const res = await hubApi("/api/style/benchmarks", "POST", { title, channel, raw_text: rawText });
    if (res.ok && res.data && res.data.ok) {
      const ta = document.getElementById("hubBmRawText");
      if (ta) ta.value = "";
      if (stEl) stEl.textContent = "✔ 구조 DNA 추출 및 등록 완료!";
      loadHubBenchmarksList();
    } else {
      if (stEl) stEl.textContent = "등록 실패";
    }
  }

  async function hubDeleteBenchmark(id) {
    await hubApi(`/api/style/benchmarks/${Number(id)}`, "DELETE");
    loadHubBenchmarksList();
  }

  function closeHubEnhancePreview() {
    const modal = document.getElementById("hubEnhanceCompareModal");
    if (modal) modal.style.display = "none";
  }

  function hubCycleMatchedPhoto() {
    if (!hubState.matchedMedia || !Array.isArray(hubState.matchedMedia.photos) || !hubState.matchedMedia.photos.length) {
      showHubNotice("먼저 현장을 선택하면 해당 현장의 실사 사진이 자동 매칭됩니다.");
      return;
    }
    hubState.matchedPhotoIdx = (hubState.matchedPhotoIdx + 1) % hubState.matchedMedia.photos.length;
    renderHubMatchedMediaPreview();
  }

  async function loadHubDraftsVault() {
    const tbody = document.getElementById("hubVaultTableBody");
    if (!tbody) return;
    const res = await hubApi("/api/publish/drafts?limit=15", "GET");
    if (!res.ok || !res.data || !Array.isArray(res.data.items)) {
      tbody.innerHTML = '<tr><td colspan="5" class="text-muted">보관함을 불러오지 못했습니다.</td></tr>';
      return;
    }
    hubState.vaultItems = res.data.items;
    if (!hubState.vaultItems.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="text-muted">저장된 초안이 없습니다.</td></tr>';
      return;
    }
    tbody.innerHTML = hubState.vaultItems
      .map((d) => {
        const imgHtml = d.image_url
          ? `<img src="${safeUrl(d.image_url)}" alt="썸네일" style="width:42px; height:42px; object-fit:cover; border:1px solid #e5e3dd;" />`
          : '<span class="text-muted">-</span>';
        const canApiPub = d.channel === "facebook" || d.channel === "instagram";
        const isBlog = d.channel === "blog";
        const pubBtn = canApiPub
          ? `<button class="btn btn-primary btn-sm" onclick="hubPublishDraftNow(${Number(d.id)})">🚀 사진 포함 즉시 발행</button>`
          : isBlog
            ? `<button class="btn btn-primary btn-sm" onclick="hubLoadAndCopyVaultBlog(${Number(d.id)}, false)">📋 바로 서식 복사</button>
               <button class="btn btn-sm" onclick="hubLoadAndCopyVaultBlog(${Number(d.id)}, true)">⬆️ 편집창 불러오기</button>`
            : `<button class="btn btn-sm" onclick="hubLoadAndCopyVaultBlog(${Number(d.id)}, true)">⬆️ 불러오기</button>`;
        return `
          <tr>
            <td>#${Number(d.id)}</td>
            <td>${imgHtml}</td>
            <td><strong>${hubEsc(d.channel)}</strong></td>
            <td>${hubEsc(d.title || d.topic || d.project_slug || "")}</td>
            <td style="display:flex; gap:4px; flex-wrap:wrap;">
              <button class="btn btn-sm" onclick="hubReplaceDraftPhoto(${Number(d.id)})">🖼️ 사진 교체</button>
              ${pubBtn}
            </td>
          </tr>
        `;
      })
      .join("");
  }

  async function hubReplaceDraftPhoto(draftId) {
    const newUrl = prompt("교체할 공개 HTTPS 사진 URL을 입력하세요 (https://woojin-total-housing.pages.dev/images/...):");
    if (!newUrl || !newUrl.trim()) return;
    const res = await hubApi(`/api/publish/drafts/${Number(draftId)}/media`, "PUT", { image_url: newUrl.trim() });
    if (res.ok && res.data.ok) {
      showHubNotice(`✔ 초안 #${draftId} 첨부 사진이 교체되었습니다.`, "ok");
      loadHubDraftsVault();
    } else {
      showHubNotice(res.data.detail || "사진 교체 실패", "error");
    }
  }

  async function hubPublishDraftNow(draftId) {
    if (!confirm(`초안 #${draftId}을 첨부된 실사 사진과 함께 공식 API로 즉시 발행할까요?`)) return;
    showHubNotice(`⏳ 초안 #${draftId} 품질 게이트 · 프리플라이트 검증 및 발행 중...`);
    const res = await hubApi(`/api/publish/drafts/${Number(draftId)}/publish-now`, "POST", {});
    const d = res.data || {};
    if (d.ok) {
      showHubNotice(`✔ 초안 #${draftId} 발행 완료! ${d.permalink || ""}`, "ok");
    } else {
      showHubNotice(`🔴 발행 차단/보류: ${d.message || d.reason || d.detail || "확인 필요"}`, "error");
    }
  }

  // --------------------------------------------------------------------------
  // 1-Click 6-Channel Batch Draft Generation
  // --------------------------------------------------------------------------
  async function runHubBatchDrafts() {
    const btn = document.getElementById("btnHubGenerateAll");
    const slug = (document.getElementById("hubProjectSelect") || {}).value || "";
    const topic = (document.getElementById("hubTopicInput") || {}).value || "";
    const memo = (document.getElementById("hubMemoInput") || {}).value || "";
    const folder = (document.getElementById("hubLocalFolderInput") || {}).value || "";
    const engine = (document.getElementById("hubEngineSelect") || {}).value || "auto";

    const autoPub = Boolean((document.getElementById("hubAutoPublishToggle") || {}).checked);
    if (btn) {
      btn.disabled = true;
      btn.textContent = autoPub ? "⏳ 생성 + 인스타·페북 자동발행 중..." : "⏳ 6채널 원고 일괄 생성 중...";
    }
    showHubNotice(
      autoPub
        ? "현장 실사 사진 매칭 → 6채널 원고 생성 → 품질 게이트 검증 → 인스타·페북 자동발행을 실행 중입니다..."
        : "6개 채널(블로그·인스타·페이스북·유튜브·GBP·홈페이지 GEO) 원고를 생성하고 품질 게이트를 검증하고 있습니다..."
    );

    try {
      if (autoPub) {
        const enhOn = Boolean((document.getElementById("hubEnhancePhotoToggle") || { checked: true }).checked);
        const wmOn = Boolean((document.getElementById("hubWatermarkToggle") || {}).checked);
        const autoRes = await hubApi("/api/publish/auto-generate-and-publish", "POST", {
          project_slug_or_memo: slug || topic,
          project_title: topic,
          channels: ["instagram", "facebook", "blog", "gbp"],
          engine,
          auto_publish: true,
          enhance_photo: enhOn,
          add_watermark: wmOn,
          field_notes: memo,
        });
        const ad = autoRes.data || {};
        if (!autoRes.ok || !ad.ok) {
          showHubNotice(ad.detail || "자동 생성·발행 실패", "error");
          return;
        }
        const pubKeys = Object.keys(ad.published || {});
        const schedKeys = Object.keys(ad.scheduled || {});
        const readyKeys = Object.keys(ad.readyFor1Click || {});
        if (ad.channels && Object.keys(ad.channels).length) {
          hubState.channels = Object.assign({}, hubState.channels || {}, ad.channels);
        }
        renderHubChannelCards();
        // Annotate auto-published / scheduled status directly on each channel card
        Object.entries(ad.published || {}).forEach(([chKey, info]) => {
          const el = document.getElementById("hubCardMsg_" + chKey);
          if (el) {
            const link = (info && info.permalink) ? ` (${info.permalink})` : "";
            el.textContent = `✔ 자동 발행 완료${link}`;
          }
        });
        Object.entries(ad.scheduled || {}).forEach(([chKey, info]) => {
          const el = document.getElementById("hubCardMsg_" + chKey);
          if (el) {
            el.textContent = `⏳ 다음 슬롯 예약 (${(info && info.nextSlotAt) || "내일"})`;
          }
        });
        showHubNotice(
          `✔ 자동 생성·발행 완료! 발행=${pubKeys.join(",") || "없음"} · 예약=${schedKeys.join(",") || "없음"} · 블로그/GBP 복사 준비 완료`,
          "ok"
        );
        loadHubDraftsVault();
        return;
      }

      const res = await hubApi("/api/publish/batch-drafts", "POST", {
        engine,
        project_slug: slug,
        topic: topic || "부산 사상구 34평 아파트 리모델링",
        field_notes: memo,
        local_folder: folder,
      });
      if (!res.ok || !res.data.ok) {
        showHubNotice(res.data.detail || "원고 일괄 생성에 실패했습니다.", "error");
        return;
      }
      hubState.channels = res.data.channels || {};
      hubState.cooldowns = res.data.cooldowns || {};
      hubState.youtubeQuota = res.data.youtubeQuota || null;
      if (res.data.media && res.data.media.ok) {
        hubState.matchedMedia = res.data.media;
        hubState.matchedPhotoIdx = 0;
        renderHubMatchedMediaPreview();
      }
      renderHubQuotaBar();
      renderHubChannelCards();
      loadHubDraftsVault();
      showHubNotice("✔ 6개 채널 원고 생성, 실사 사진 자동 첨부 및 보관함 저장이 완료되었습니다.", "ok");
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "✨ 6채널 원고 1클릭 일괄 생성";
      }
    }
  }

  const CHANNEL_META = [
    { key: "blog", label: "📝 네이버 블로그 (woojin0141)", mode: "manual_rich_copy" },
    { key: "instagram", label: "📸 인스타그램 (@insil_van · 인실반 전용)", mode: "api_publish" },
    { key: "facebook", label: "📘 페이스북 (인실반 / 우진 · 중복 자동 차단)", mode: "api_publish" },
    { key: "youtube_shorts", label: "🎬 유튜브 (@인실반)", mode: "api_youtube" },
    { key: "gbp", label: "📍 구글 비즈니스 프로필 (GBP)", mode: "manual_gbp" },
    { key: "geo", label: "🌐 공식 홈페이지 GEO 배포", mode: "homepage_deploy" },
  ];

  function renderHubChannelCards() {
    const grid = document.getElementById("hubChannelCardsGrid");
    if (!grid) return;

    grid.innerHTML = CHANNEL_META.map((meta) => {
      const item = hubState.channels[meta.key] || {};
      const cd = hubState.cooldowns[meta.key] || {};
      const title = item.title || "";
      const body = item.body || "";
      const tags = Array.isArray(item.tags) ? item.tags : [];
      const quality = item.quality || item.quality_report || {};
      const passed = quality.passed !== false && body.length > 0;
      const light = !body ? "⚪ 대기" : passed ? "🟢 품질 통과" : "🔴 보완 필요";
      const aiSmell = item.aiSmell || null;
      const aiBadge = aiSmell && aiSmell.badge ? ` · ${hubEsc(aiSmell.badge)}` : "";
      const cdLabel = cd.blocked ? `⏳ 쿨다운 (${hubEsc(cd.nextSlotAt || "내일")})` : "✅ 발행 가능";

      let actionBtns = "";
      if (meta.mode === "manual_rich_copy") {
        actionBtns = `
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" onclick="hubCopyBlogAndOpen(true)">📋 본문 서식 복사 + 글쓰기 열기</button>
            <button class="btn btn-sm" onclick="hubCopyBlogTitle()">📌 제목만 복사</button>
            <button class="btn btn-sm" onclick="hubCopyBlogAndOpen(false)">📄 본문 서식만 복사</button>
          </div>
        `;
      } else if (meta.mode === "api_publish") {
        const imgInput =
          meta.key === "instagram"
            ? `<div style="font-size:11px; color:#1d4ed8; font-weight:700; margin-bottom:5px;">🔒 정책: 인스타그램은 인실반(@insil_van) 단독 발행만 허용됩니다.</div>
               <input id="hubIgImageUrl" type="text" class="mb-8" placeholder="공개 HTTPS JPEG 이미지 URL (예: https://woojin-total-housing.pages.dev/images/...)" style="width:100%; font-size:12px;" />`
            : meta.key === "facebook"
              ? `<div style="display:flex; gap:6px; align-items:center; margin-bottom:6px; flex-wrap:wrap;">
                   <label for="hubFbPageSelect" style="font-size:11px; font-weight:700;">발행 페이지:</label>
                   <select id="hubFbPageSelect" style="font-size:12px; padding:4px 8px;">
                     <option value="insilvan">📘 인테리어 실무반 (중복 자동 차단)</option>
                     <option value="woojin">🏢 우진토탈하우징 (중복 자동 차단)</option>
                   </select>
                   <span style="font-size:11px; color:#6b7280;">※ 두 페이지는 항상 서로 다른 게시물만 업로드</span>
                 </div>`
              : "";
        actionBtns = `
          ${imgInput}
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" onclick="hubExecuteChannel('${meta.key}', false)">🚀 즉시 발행</button>
            <button class="btn btn-sm" onclick="hubExecuteChannel('${meta.key}', true)">🧪 사전 검증(Dry-Run)</button>
          </div>
        `;
      } else if (meta.mode === "api_youtube") {
        actionBtns = `
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" onclick="hubExecuteChannel('youtube_shorts', false)">🚀 API 업로드 검증</button>
            <a class="btn btn-sm" href="${safeUrl("https://studio.youtube.com/")}" target="_blank" rel="noopener">🎬 YouTube Studio 열기</a>
          </div>
        `;
      } else if (meta.mode === "manual_gbp") {
        actionBtns = `
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" onclick="hubCopyGbpAndOpen()">📋 URL·전화 제거본 복사 + GBP 열기</button>
          </div>
        `;
      } else if (meta.mode === "homepage_deploy") {
        actionBtns = `
          <button id="btnHubHomepageDeploy" class="btn btn-primary btn-sm" onclick="hubRunHomepageDeploy()">🚀 audit-geo · 빌드 · IndexNow 안전 배포</button>
        `;
      }

      return `
        <div class="card">
          <div class="card-title">
            <span>${hubEsc(meta.label)}</span>
            <span style="font-size:12px;">${light}${aiBadge} · ${cdLabel}</span>
          </div>
          ${title ? `<div style="font-weight:700; font-size:13px; margin-bottom:6px;">${hubEsc(title)}</div>` : ""}
          <textarea id="hubBody_${meta.key}" rows="6" style="width:100%; font-size:12px; margin-bottom:6px; white-space:pre-wrap;">${hubEsc(body)}</textarea>
          ${body ? `<details style="margin-bottom:8px; font-size:12px;"><summary style="cursor:pointer; color:#555;">📱 SNS 줄바꿈 실제 미리보기</summary><div style="white-space:pre-wrap; border:1px solid #e5e3dd; background:#fafaf8; padding:8px; margin-top:4px; line-height:1.55;">${hubEsc(body)}</div></details>` : ""}
          ${tags.length ? `<div class="text-muted" style="font-size:11px; margin-bottom:8px;">태그(${tags.length}): ${hubEsc(tags.join(" "))}</div>` : ""}
          <div>${actionBtns}</div>
          <div id="hubCardMsg_${meta.key}" class="text-muted" style="font-size:11px; margin-top:6px;"></div>
        </div>
      `;
    }).join("");
  }

  async function hubCopyBlogTitle() {
    const blog = hubState.channels.blog || {};
    const msgEl = document.getElementById("hubCardMsg_blog");
    const title = (blog.title || (document.getElementById("hubTopicInput") || {}).value || "").trim();
    if (!title) {
      if (msgEl) msgEl.textContent = "⚠️ 복사할 블로그 제목이 없습니다. 먼저 원고를 생성해 주세요.";
      return;
    }
    const copyRes = await copyRichHtmlAsync("", title);
    if (msgEl) {
      msgEl.textContent = copyRes.ok
        ? `📌 제목 복사 완료! 스마트에디터 [제목] 칸에 Ctrl+V 하세요: "${title}"`
        : "⚠️ 제목 복사에 실패했습니다.";
    }
  }

  async function hubLoadAndCopyVaultBlog(draftId, loadOnly = false) {
    const found = (hubState.vaultItems || []).find((x) => Number(x.id) === Number(draftId));
    if (!found) {
      showHubNotice("보관함에서 해당 초안을 찾지 못했습니다.", "error");
      return;
    }
    const ch = found.channel || "blog";
    const tags = Array.isArray(found.tags) ? found.tags : [];
    hubState.channels[ch] = {
      draftId: found.id,
      title: found.title || found.topic || "",
      body: found.body || "",
      tags,
      quality: found.quality || { passed: true },
    };
    renderHubChannelCards();
    if (loadOnly) {
      showHubNotice(`✔ 보관함 #${draftId} (${ch}) 초안을 편집창으로 불러왔습니다.`, "ok");
      const el = document.getElementById("hubBody_" + ch);
      if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    await hubCopyBlogAndOpen(false);
  }

  // Naver Blog Rich HTML copy -> (await clipboard BEFORE window.open!) -> local folder -> Naver write page
  async function hubCopyBlogAndOpen(openWriteTab = true) {
    const blog = hubState.channels.blog || {};
    const bodyEl = document.getElementById("hubBody_blog");
    const msgEl = document.getElementById("hubCardMsg_blog");
    let plainBody = (bodyEl ? bodyEl.value : blog.body || "").trim();
    let title = (blog.title || (document.getElementById("hubTopicInput") || {}).value || "").trim();

    // Smart auto-recovery: if textarea is empty, automatically load the latest saved blog draft from vault!
    if (!plainBody && Array.isArray(hubState.vaultItems)) {
      const latestBlog = hubState.vaultItems.find((x) => x.channel === "blog" && String(x.body || "").trim());
      if (latestBlog) {
        plainBody = String(latestBlog.body || "").trim();
        title = title || String(latestBlog.title || latestBlog.topic || "").trim();
        hubState.channels.blog = {
          draftId: latestBlog.id,
          title,
          body: plainBody,
          tags: Array.isArray(latestBlog.tags) ? latestBlog.tags : [],
          quality: latestBlog.quality || { passed: true },
        };
        if (bodyEl) bodyEl.value = plainBody;
      }
    }

    if (!plainBody) {
      if (msgEl) {
        msgEl.textContent = "⚠️ 복사할 블로그 본문이 비어 있습니다. 먼저 위에서 [✨ 6채널 원고 1클릭 생성]을 눌러 주세요.";
      }
      return;
    }

    // Use edited textarea content so user edits are always reflected in SmartEditor ONE HTML
    const useServerRich = blog.richHtml && blog.body && plainBody === String(blog.body).trim();
    const richHtml = useServerRich ? blog.richHtml : buildNaverSmartEditorHtml("", plainBody);
    const fullPlain = plainBody;

    // 1) AWAIT clipboard write BEFORE opening any new tab (prevents Chrome NotAllowedError focus loss!)
    const copyRes = await copyRichHtmlAsync(richHtml, fullPlain);
    if (msgEl) {
      if (copyRes.ok) {
        const modeLabel = copyRes.mode.startsWith("html") ? "스마트에디터 본문 서식(HTML+텍스트)" : "텍스트";
        msgEl.textContent = `✔ ${modeLabel} 복사 완료! 글쓰기 본문에서 Ctrl+V 하세요. (제목은 [📌 제목만 복사] 이용)`;
      } else {
        msgEl.textContent = "⚠️ 클립보드 자동 복사가 차단되었습니다. 위 본문 칸을 클릭해 Ctrl+A → Ctrl+C 해주세요.";
      }
    }

    if (!openWriteTab) return;

    // 2) Open Naver Blog write tab AFTER clipboard write has completed
    window.open("https://blog.naver.com/GoBlogWrite.naver?blogId=woojin0141", "_blank", "noopener");

    // 3) Optionally open whitelisted local photo folder
    const folder = ((document.getElementById("hubLocalFolderInput") || {}).value || "").trim();
    if (folder) {
      const res = await hubApi("/api/publish/open-local-folder", "POST", { folder_path: folder });
      if (!res.ok && msgEl) {
        msgEl.textContent += ` (폴더 열기 차단: ${res.data.detail || "화이트리스트 외 경로"})`;
      }
    }
  }

  async function hubCopyGbpAndOpen() {
    const bodyEl = document.getElementById("hubBody_gbp");
    const msgEl = document.getElementById("hubCardMsg_gbp");
    const text = (bodyEl ? bodyEl.value : "").trim();
    if (!text) {
      if (msgEl) msgEl.textContent = "⚠️ 복사할 GBP 본문이 비어 있습니다. 먼저 원고를 생성해 주세요.";
      return;
    }
    const copyRes = await copyRichHtmlAsync("", text);
    if (msgEl) {
      msgEl.textContent = copyRes.ok
        ? "✔ GBP 안전 원고(URL·전화번호 자동 제거본) 복사 완료!"
        : "⚠️ 클립보드 복사 실패 — 본문을 직접 Ctrl+C 해주세요.";
    }
    window.open("https://business.google.com/", "_blank", "noopener");
  }

  async function hubExecuteChannel(channel, dryRun) {
    const bodyEl = document.getElementById("hubBody_" + channel);
    const msgEl = document.getElementById("hubCardMsg_" + channel);
    const item = hubState.channels[channel] || {};
    const m = hubState.matchedMedia || {};
    const rawIgInput = channel === "instagram" ? ((document.getElementById("hubIgImageUrl") || {}).value || "").trim() : "";
    const imageUrl = channel === "instagram" ? (rawIgInput || m.ig_public_image_url || "") : "";
    const igUrls = channel === "instagram" && Array.isArray(m.ig_public_image_urls)
      ? m.ig_public_image_urls.filter((u) => u && !String(u).toLowerCase().endsWith(".webp")).slice(0, 6)
      : [];
    const localPaths = Array.isArray(m.local_image_paths) ? m.local_image_paths.slice(0, 6) : [];
    const localPath = localPaths[0] || m.local_image_path || "";
    const slug = (document.getElementById("hubProjectSelect") || {}).value || m.matchedSlug || "";
    const enhOn = Boolean((document.getElementById("hubEnhancePhotoToggle") || { checked: true }).checked);
    const wmOn = Boolean((document.getElementById("hubWatermarkToggle") || {}).checked);

    const bodyText = (bodyEl ? bodyEl.value : item.body || "").trim();
    if ((channel === "facebook" || channel === "instagram") && bodyText.length < 10) {
      if (msgEl) {
        msgEl.textContent = "🔴 본문이 비어 있습니다. 먼저 위에서 [✨ 6채널 원고 1클릭 생성]을 누른 뒤 발행해 주세요.";
      }
      return;
    }

    const fbPage = channel === "facebook" ? ((document.getElementById("hubFbPageSelect") || {}).value || "insilvan") : undefined;
    if (msgEl) msgEl.textContent = dryRun ? "⏳ 사전 검증 중..." : "⏳ 발행 요청 중...";
    const res = await hubApi("/api/publish/execute", "POST", {
      channel,
      title: item.title || "",
      body: bodyText,
      image_url: imageUrl,
      image_urls: igUrls.length ? igUrls : undefined,
      local_image_path: localPath,
      local_image_paths: localPaths.length ? localPaths : undefined,
      hashtags: item.tags || [],
      project_slug: slug,
      ig_account: channel === "instagram" ? "insil_van" : undefined,
      fb_page: fbPage,
      dry_run: Boolean(dryRun),
      enhance_photo: enhOn,
      add_watermark: wmOn,
    });

    const d = res.data || {};
    if (msgEl) {
      if (d.ok) {
        msgEl.textContent = `✔ ${d.message || "처리 완료"}${d.permalink ? " (" + d.permalink + ")" : ""}`;
      } else {
        msgEl.textContent = `🔴 차단/오류: ${d.message || d.reason || d.detail || "확인 필요"}`;
      }
    }
  }

  async function hubBulkPublishApiChannels() {
    if (!confirm("API 연결 채널(인스타그램·페이스북·유튜브)을 사전 검증(Dry-Run) 후 안전 발행 점검할까요?")) return;
    await hubExecuteChannel("facebook", true);
    await hubExecuteChannel("instagram", true);
    await hubExecuteChannel("youtube_shorts", true);
    showHubNotice("✔ API 연결 3개 채널(페이스북·인스타·유튜브) 사전 검증을 완료했습니다. 각 카드 결과를 확인하세요.", "ok");
  }

  async function hubRunHomepageDeploy() {
    const btn = document.getElementById("btnHubHomepageDeploy");
    const msgEl = document.getElementById("hubCardMsg_geo");
    if (btn) btn.disabled = true;
    if (msgEl) msgEl.textContent = "⏳ 비동기 안전 배포(audit-geo → build → IndexNow) 실행 중...";
    try {
      const res = await hubApi("/api/publish/homepage-deploy", "POST", {});
      const d = res.data || {};
      if (msgEl) {
        msgEl.textContent = d.ok
          ? "✔ 홈페이지 GEO 점검 · 프로덕션 빌드 · IndexNow 전송 완료!"
          : `🔴 ${d.message || d.failedStep || "배포 중 오류 발생"}`;
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  // --------------------------------------------------------------------------
  // [🤖 Gemini 직접 제어] Chat Drawer + Live Publishing Board (v5.1)
  // --------------------------------------------------------------------------
  let _controlBoardTimer = null;

  function toggleGeminiControlDrawer(forceState) {
    const drawer = document.getElementById("geminiControlDrawer");
    if (!drawer) return;
    hubState.drawerOpen = typeof forceState === "boolean" ? forceState : !hubState.drawerOpen;
    drawer.style.display = hubState.drawerOpen ? "flex" : "none";
    if (_controlBoardTimer) {
      clearInterval(_controlBoardTimer);
      _controlBoardTimer = null;
    }
    if (hubState.drawerOpen) {
      loadControlLogs();
      loadControlPublishBoard(false);
      _controlBoardTimer = setInterval(() => {
        if (hubState.drawerOpen) loadControlPublishBoard(false);
      }, 15000);
    }
  }

  function _chBadge(ch) {
    const c = String(ch || "").toLowerCase();
    if (c === "facebook") return '<span style="display:inline-block;padding:1px 5px;background:#181818;color:#fff;font-size:10px;">📘 FB</span>';
    if (c === "instagram") return '<span style="display:inline-block;padding:1px 5px;background:#374151;color:#fff;font-size:10px;">📸 IG</span>';
    if (c === "youtube" || c === "youtube_shorts") return '<span style="display:inline-block;padding:1px 5px;background:#991b1b;color:#fff;font-size:10px;">▶ YT</span>';
    return '<span style="display:inline-block;padding:1px 5px;background:#166534;color:#fff;font-size:10px;">🟢 블로그</span>';
  }

  function _renderBoardCard(it) {
    const isPub = it.status === "PUBLISHED";
    const isRunning = it.status === "PUBLISHING";
    const borderColor = isRunning ? "#2563eb" : isPub ? "#16a34a" : "#d4d1c9";
    const bgColor = isRunning ? "#eff6ff" : isPub ? "#f0fdf4" : "#ffffff";

    let actionBtns = "";
    if (isPub && it.permalink) {
      actionBtns += `<a href="${safeUrl(it.permalink)}" target="_blank" rel="noopener noreferrer" class="btn btn-sm" style="text-decoration:none;">🔗 게시물 열기</a>`;
    } else if (it.isManualCopyOnly) {
      actionBtns += `<button class="btn btn-primary btn-sm" onclick="executeBoardPublish(${Number(it.id)}, true)">📋 서식 복사 + 글쓰기</button>`;
    } else if (!isRunning) {
      const dis = it.canPublishNow ? "" : "disabled";
      const btnTitle = it.canPublishNow ? "공식 API 즉시 발행" : (it.blockReason || "한도/쿨다운 대기");
      actionBtns += `<button class="btn btn-primary btn-sm" ${dis} title="${hubEsc(btnTitle)}" onclick="executeBoardPublish(${Number(it.id)}, false)">🚀 지금 발행</button>`;
    }

    if (it.canToggleAuto && !isPub) {
      const autoLabel = it.autoPublish ? "⏰ 자동발행 ON" : "⏸ 자동발행 OFF";
      const autoCls = it.autoPublish ? "btn btn-sm" : "btn btn-sm";
      actionBtns += ` <button class="${autoCls}" onclick="toggleBoardAutoPublish(${Number(it.id)}, ${it.autoPublish ? "false" : "true"})">${autoLabel}</button>`;
    }

    const reasonHtml = (!isPub && !it.canPublishNow && !it.isManualCopyOnly && it.blockReason)
      ? `<div class="text-muted" style="font-size:10px;margin-top:3px;">⏳ ${hubEsc(it.blockReason)}</div>`
      : "";

    return `
      <div style="border:1px solid ${borderColor}; background:${bgColor}; padding:8px; margin-bottom:6px; font-size:11px;">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:4px; margin-bottom:3px;">
          <div>${_chBadge(it.channel)} <span class="text-muted">${hubEsc(it.scheduledDate || "")}</span></div>
          <strong>${hubEsc(it.statusLabel || it.status)}</strong>
        </div>
        <div style="font-weight:600; margin-bottom:5px; line-height:1.35;">${hubEsc(it.title)}</div>
        <div style="display:flex; gap:4px; flex-wrap:wrap; align-items:center;">${actionBtns}</div>
        ${reasonHtml}
      </div>
    `;
  }

  async function loadControlPublishBoard(showStatusMsg) {
    const clockEl = document.getElementById("controlBoardClock");
    if (showStatusMsg && clockEl) clockEl.textContent = "갱신 중...";
    const res = await hubApi("/api/control/publish-board?limit=35", "GET");
    if (!res.ok || !res.data || !res.data.ok) {
      if (clockEl) clockEl.textContent = "불러오기 실패";
      return;
    }
    const b = res.data;
    hubState.publishBoard = b;
    if (clockEl) {
      const schedTag = b.schedulerRunning ? "자동스케줄 ON" : "스케줄 대기";
      clockEl.textContent = `${(b.nowKst || "").slice(11, 19)} · ${schedTag}`;
    }

    const limBar = document.getElementById("controlPlatformLimitsBar");
    if (limBar) {
      limBar.innerHTML = (b.platforms || [])
        .map((p) => {
          const okDot = p.canUploadNow ? "🟢" : "🟡";
          return `<div style="border:1px solid #e5e3dd; background:#fff; padding:5px 7px;">
            <div><strong>${okDot} ${hubEsc(p.label || p.platform)}</strong></div>
            <div class="text-muted">오늘 ${Number(p.todayUsed || 0)}/${Number(p.dailyLimit || 0)} · ${hubEsc(p.nextAllowedAt || "")}</div>
          </div>`;
        })
        .join("");
    }

    const progBox = document.getElementById("controlInProgressBox");
    if (progBox) {
      const prog = b.inProgress || [];
      if (!prog.length) {
        progBox.innerHTML = '<div class="text-muted" style="font-size:11px;">🔄 현재 진행 중인 발행 작업 없음</div>';
      } else {
        progBox.innerHTML = prog
          .map(
            (j) => `<div style="border:1px solid #2563eb; background:#eff6ff; padding:7px; margin-bottom:4px; font-size:11px;">
              <div><strong>🔄 발행 중:</strong> ${_chBadge(j.channel)} ${hubEsc(j.title)}</div>
              <div class="text-muted">${hubEsc(j.stage || "")} (${hubEsc(j.startedAt || "")})</div>
            </div>`
          )
          .join("");
      }
    }

    const todayBox = document.getElementById("controlTodayQueueBox");
    if (todayBox) {
      const todayList = b.todayItems || [];
      todayBox.innerHTML = todayList.length
        ? todayList.map(_renderBoardCard).join("")
        : '<div class="text-muted" style="font-size:11px;">오늘 날짜로 예약된 초안이 없습니다.</div>';
    }

    const upBox = document.getElementById("controlUpcomingQueueBox");
    if (upBox) {
      const upList = b.upcomingItems || [];
      upBox.innerHTML = upList.length
        ? upList.map(_renderBoardCard).join("")
        : '<div class="text-muted" style="font-size:11px;">예정된 다음 일정이 없습니다.</div>';
    }

    const pubBox = document.getElementById("controlTodayPublishedBox");
    if (pubBox) {
      const pubs = b.todayPublished || [];
      if (!pubs.length) {
        pubBox.innerHTML = '<div class="text-muted" style="font-size:11px;">오늘 완료된 실발행 기록이 아직 없습니다.</div>';
      } else {
        pubBox.innerHTML = pubs
          .map((lg) => {
            const linkHtml = lg.permalink
              ? ` · <a href="${safeUrl(lg.permalink)}" target="_blank" rel="noopener noreferrer">게시물 보기</a>`
              : "";
            return `<div style="border-bottom:1px solid #e5e3dd; padding:4px 0; font-size:11px;">
              ${_chBadge(lg.channel)} <strong>${hubEsc(lg.status)}</strong> · ${hubEsc((lg.created_at || "").slice(11, 16))}${linkHtml}
            </div>`;
          })
          .join("");
      }
    }
  }

  async function executeBoardPublish(draftId, isManualBlog) {
    const replyEl = document.getElementById("controlLastReply");
    if (!isManualBlog) {
      if (!confirm(`초안 #${draftId}을(를) 공식 API로 지금 즉시 발행할까요?`)) return;
    }
    if (replyEl) replyEl.textContent = isManualBlog ? "📋 네이버 스마트에디터 서식 준비 중..." : `🔄 초안 #${draftId} 사진 보정 및 공식 API 발행 진행 중...`;
    loadControlPublishBoard(false);

    const res = await hubApi(`/api/control/publish-board/publish/${Number(draftId)}`, "POST", {});
    const d = res.data || {};
    if (d.manualOnly) {
      const copyRes = await copyRichHtmlAsync(d.richHtml || "", d.plainText || "");
      if (d.writeUrl) window.open(d.writeUrl, "_blank", "noopener");
      if (replyEl) {
        replyEl.textContent = copyRes.ok
          ? `📋 복사 완료! 네이버 글쓰기 창에서 Ctrl+V 후 사진 첨부하여 직접 [발행]해 주세요.`
          : `⚠️ 클립보드 자동 복사가 차단되었습니다. 원고 미리보기에서 직접 복사해 주세요.`;
      }
    } else if (d.blocked) {
      if (replyEl) replyEl.textContent = `⏳ 발행 보류: ${d.reason || "한도 또는 쿨다운 대기 중"}`;
    } else if (res.ok && d.ok) {
      if (replyEl) replyEl.textContent = `✅ ${d.message || "공식 API 발행 완료"} (${d.postId || ""})`;
    } else {
      if (replyEl) replyEl.textContent = `⚠️ 발행 실패: ${d.error || d.detail || "오류 확인 필요"}`;
    }
    await loadControlPublishBoard(false);
    await loadControlLogs();
  }

  async function toggleBoardAutoPublish(draftId, enableBool) {
    const replyEl = document.getElementById("controlLastReply");
    const res = await hubApi(`/api/control/publish-board/toggle-auto/${Number(draftId)}`, "POST", { enabled: !!enableBool });
    const d = res.data || {};
    if (d.blocked) {
      if (replyEl) replyEl.textContent = `🛑 ${d.error || "자동 발행 불가 채널"}`;
    } else if (res.ok && d.ok) {
      if (replyEl) replyEl.textContent = `✅ 초안 #${draftId} 자동 예약 발행: ${d.autoPublish ? "ON (예약일 자동 실행)" : "OFF"}`;
    } else {
      if (replyEl) replyEl.textContent = `⚠️ 설정 변경 실패: ${d.error || d.detail || ""}`;
    }
    await loadControlPublishBoard(false);
  }

  window.loadControlPublishBoard = loadControlPublishBoard;
  window.executeBoardPublish = executeBoardPublish;
  window.toggleBoardAutoPublish = toggleBoardAutoPublish;

  async function loadControlLogs() {
    const res = await hubApi("/api/control/logs?limit=15", "GET");
    if (!res.ok || !res.data.ok) return;
    hubState.controlLogs = res.data.logs || [];
    hubState.pendingApprovals = res.data.pendingApprovals || [];
    renderControlDrawerBody();
  }

  function renderControlDrawerBody() {
    const pendingBox = document.getElementById("controlPendingBox");
    const logBox = document.getElementById("controlLogsBox");

    if (pendingBox) {
      if (!hubState.pendingApprovals.length) {
        pendingBox.innerHTML = '<div class="text-muted" style="font-size:12px;">승인 대기 중인 2단계 액션이 없습니다.</div>';
      } else {
        pendingBox.innerHTML = hubState.pendingApprovals
          .map(
            (a) => `
          <div style="border:1px solid #d97706; background:#fffbeb; padding:8px; margin-bottom:6px; font-size:12px;">
            <div><strong>⏳ ${hubEsc(a.action)}</strong> (${hubEsc(a.approval_id)})</div>
            <div class="text-muted" style="font-size:11px; margin:4px 0;">${hubEsc(a.created_at)}</div>
            <button class="btn btn-primary btn-sm" onclick="approveControlAction('${hubEsc(a.approval_id)}')">✅ 승인 및 실행</button>
          </div>
        `
          )
          .join("");
      }
    }

    if (logBox) {
      if (!hubState.controlLogs.length) {
        logBox.innerHTML = '<div class="text-muted" style="font-size:12px;">아직 제어 이력이 없습니다.</div>';
      } else {
        logBox.innerHTML = hubState.controlLogs
          .map(
            (l) => `
          <div style="border-bottom:1px solid #e5e3dd; padding:6px 0; font-size:12px;">
            <div><strong>[${hubEsc(l.permission_tier)}]</strong> ${hubEsc(l.resolved_action)} · <span>${hubEsc(l.status)}</span></div>
            <div class="text-muted" style="font-size:11px;">${hubEsc(l.command_text)}</div>
          </div>
        `
          )
          .join("");
      }
    }
  }

  async function sendGeminiControlCommand(presetText) {
    const input = document.getElementById("controlChatInput");
    const cmd = (typeof presetText === "string" ? presetText : (input || {}).value || "").trim();
    if (!cmd) return;
    if (input && typeof presetText !== "string") input.value = "";

    const replyEl = document.getElementById("controlLastReply");
    if (replyEl) replyEl.textContent = "⏳ Gemini 안전 디스패처 처리 중...";

    const res = await hubApi("/api/control/chat", "POST", { command: cmd, source: "ui_chat" });
    const d = res.data || {};
    if (replyEl) {
      if (d.blocked) {
        replyEl.textContent = `🛑 차단됨: ${d.message || "사내 안전 수칙 위반"}`;
      } else if (d.requiresApproval) {
        replyEl.textContent = `⏳ 승인 대기 등록 (${d.approvalId}): ${d.message || d.action}`;
      } else if (d.ok) {
        const okMsg = d.message || (d.data && d.data.message) || "";
        replyEl.textContent = okMsg ? `✅ ${okMsg}` : `✅ [${d.action}] 즉시 실행 완료`;
      } else {
        replyEl.textContent = `⚠️ ${d.detail || d.message || "처리 실패"}`;
      }
    }
    await loadControlLogs();
    await loadControlPublishBoard(false);
  }

  async function approveControlAction(approvalId) {
    const res = await hubApi(`/api/control/approve/${encodeURIComponent(approvalId)}`, "POST", {});
    const replyEl = document.getElementById("controlLastReply");
    if (replyEl) {
      replyEl.textContent = res.ok && res.data.ok ? `✅ 승인 완료 (${approvalId})` : `⚠️ ${res.data.detail || "승인 실패"}`;
    }
    await loadControlLogs();
  }

  // ---------- ROOM-BY-ROOM SERIES GROUPING & ENQUEUE ----------
  let hubRoomSeriesLastData = null;

  async function loadHubRoomSeriesPreview() {
    const slug = ((document.getElementById("hubProjectSelect") || {}).value || "").trim();
    const topic = ((document.getElementById("hubTopicInput") || {}).value || "").trim();
    const query = slug || topic;
    const statusEl = document.getElementById("hubRoomSeriesStatus");
    const gridEl = document.getElementById("hubRoomSeriesGrid");
    const btnEnq = document.getElementById("btnHubRoomSeriesEnqueue");
    if (!query) {
      if (statusEl) statusEl.textContent = "먼저 위에서 시공 현장을 선택하거나 현장명을 입력해 주세요.";
      return;
    }
    if (statusEl) statusEl.textContent = "공간별 사진 분류 및 중복 컷 검사를 진행 중입니다...";
    if (gridEl) gridEl.innerHTML = "";
    if (btnEnq) btnEnq.disabled = true;

    const res = await hubApi(
      `/api/publish/resolve-media-by-room?query=${encodeURIComponent(query)}&channel=facebook&max_per_room=6&min_per_room=1`,
      "GET"
    );
    const d = res.data || {};
    if (!res.ok || !d.ok || !(d.rooms || []).length) {
      hubRoomSeriesLastData = null;
      if (statusEl) statusEl.textContent = "공간별로 분류할 수 있는 시공 완료 사진을 찾지 못했습니다.";
      return;
    }
    hubRoomSeriesLastData = d;
    if (statusEl) {
      statusEl.textContent = `✔ ${d.matchedTitle} — ${d.totalRooms}개 공간 · 고유 사진 ${d.totalUniquePhotos}장 (중복 ${d.duplicatesRemoved || 0}장 자동 제외). 발행할 공간을 체크한 뒤 [선택 공간 시리즈 일별 예약]을 누르세요.`;
    }
    if (gridEl) {
      gridEl.innerHTML = d.rooms
        .map((rm) => {
          const checked = rm.photoCount >= 2 ? "checked" : "";
          const thumbs = (rm.photos || [])
            .slice(0, 4)
            .map(
              (p) =>
                `<img src="${safeUrl(p.public_image_url)}" alt="${hubEsc(p.alt || rm.room)}" style="width:46px; height:46px; object-fit:cover; border:1px solid #e5e3dd;" loading="lazy" />`
            )
            .join("");
          return `
            <label style="display:block; border:1px solid #e5e3dd; background:#ffffff; padding:10px; cursor:pointer;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span style="font-weight:700; font-size:13px;">
                  <input type="checkbox" class="hub-room-chk" value="${hubEsc(rm.room)}" ${checked} /> ${hubEsc(rm.room)}
                </span>
                <span class="badge">${Number(rm.photoCount)}장</span>
              </div>
              <div style="display:flex; gap:4px; flex-wrap:wrap;">${thumbs}</div>
            </label>
          `;
        })
        .join("");
    }
    if (btnEnq) btnEnq.disabled = false;
  }

  async function runHubRoomSeriesEnqueue() {
    if (!hubRoomSeriesLastData || !hubRoomSeriesLastData.matchedSlug) {
      await loadHubRoomSeriesPreview();
      return;
    }
    const chosen = Array.from(document.querySelectorAll(".hub-room-chk:checked")).map((el) => el.value);
    const statusEl = document.getElementById("hubRoomSeriesStatus");
    const btnEnq = document.getElementById("btnHubRoomSeriesEnqueue");
    if (!chosen.length) {
      if (statusEl) statusEl.textContent = "예약할 공간을 1개 이상 선택해 주세요.";
      return;
    }
    const enhOn = Boolean((document.getElementById("hubEnhancePhotoToggle") || { checked: true }).checked);
    const wmOn = Boolean((document.getElementById("hubWatermarkToggle") || {}).checked);
    if (btnEnq) btnEnq.disabled = true;
    if (statusEl) statusEl.textContent = `${chosen.join(", ")} 공간별 사진 보정 및 1일 1공간 시리즈 대기열 등록 중...`;

    const res = await hubApi("/api/publish/room-series", "POST", {
      project_slug_or_title: hubRoomSeriesLastData.matchedSlug,
      channels: ["facebook", "instagram"],
      rooms: chosen,
      max_per_room: 6,
      min_per_room: 1,
      enhance_photo: enhOn,
      add_watermark: wmOn,
      dry_run: false,
    });
    const d = res.data || {};
    if (btnEnq) btnEnq.disabled = false;
    if (!res.ok || !d.ok) {
      if (statusEl) statusEl.textContent = `⚠️ 시리즈 예약 실패: ${d.error || d.detail || "오류 발생"}`;
      return;
    }
    const summary = (d.schedule || [])
      .map((s) => `${s.seriesIndex}/${s.seriesTotal} ${s.room}(${s.photoCount}장 · ${String(s.scheduledAtKst || "").slice(0, 10)})`)
      .join(" → ");
    if (statusEl) {
      statusEl.textContent = `✅ ${d.enqueuedCount}개 공간 시리즈 일별 예약 완료 (자동 보정 ${enhOn ? "ON" : "OFF"}): ${summary}`;
    }
    showHubNotice(`✅ 공간별 시리즈 ${d.enqueuedCount}편이 하루 1공간씩 안전 대기열에 등록되었습니다.`, "ok");
  }

  // Expose handlers globally for inline onclick hooks
  window.loadHubRoomSeriesPreview = loadHubRoomSeriesPreview;
  window.runHubRoomSeriesEnqueue = runHubRoomSeriesEnqueue;
  window.loadOneClickHubInit = loadOneClickHubInit;
  window.onHubProjectChange = onHubProjectChange;
  window.runHubBatchDrafts = runHubBatchDrafts;
  window.hubCopyBlogAndOpen = hubCopyBlogAndOpen;
  window.hubCopyBlogTitle = hubCopyBlogTitle;
  window.hubLoadAndCopyVaultBlog = hubLoadAndCopyVaultBlog;
  window.hubCopyGbpAndOpen = hubCopyGbpAndOpen;
  window.hubExecuteChannel = hubExecuteChannel;
  window.hubBulkPublishApiChannels = hubBulkPublishApiChannels;
  window.hubRunHomepageDeploy = hubRunHomepageDeploy;
  window.hubCycleMatchedPhoto = hubCycleMatchedPhoto;
  window.hubOpenEnhancePreview = hubOpenEnhancePreview;
  window.closeHubEnhancePreview = closeHubEnhancePreview;
  window.hubRefreshMetaToken = hubRefreshMetaToken;
  window.hubLearnAuthorStyle = hubLearnAuthorStyle;
  window.hubOpenBenchmarkModal = hubOpenBenchmarkModal;
  window.closeHubBenchmarkModal = closeHubBenchmarkModal;
  window.hubSubmitBenchmark = hubSubmitBenchmark;
  window.hubDeleteBenchmark = hubDeleteBenchmark;
  window.loadHubDraftsVault = loadHubDraftsVault;
  window.hubReplaceDraftPhoto = hubReplaceDraftPhoto;
  window.hubPublishDraftNow = hubPublishDraftNow;
  window.toggleGeminiControlDrawer = toggleGeminiControlDrawer;
  window.sendGeminiControlCommand = sendGeminiControlCommand;
  window.approveControlAction = approveControlAction;

  window.quickGoOneClickHub = function () {
    if (typeof switchMenu === "function") switchMenu("menu-marketing");
    if (typeof switchTab === "function") switchTab("tab12");
    loadOneClickHubInit();
  };

  document.addEventListener("DOMContentLoaded", () => {
    renderHubChannelCards();
    loadOneClickHubInit();
    loadHubDraftsVault();
    loadHubStyleDna();

    // Support direct landing via http://localhost:8766/?tab=tab12
    try {
      const params = new URLSearchParams(window.location.search);
      const tab = params.get("tab");
      if (tab === "tab12") {
        setTimeout(() => {
          window.quickGoOneClickHub();
        }, 80);
      }
    } catch (_) {}
  });
})();
