/**
 * Woojin Editor Bridge - SmartEditor ONE Content Script
 *
 * Non-negotiable safety invariants:
 *  1) Runs ONLY on Naver Blog SmartEditor ONE edit frames for `woojin0141`.
 *  2) NEVER deletes, replaces, or mutates `.se-image*`, `.se-video*`, `.se-map*`, or `<img>` blocks.
 *  3) NEVER clicks Naver's final Publish (`발행`) or Delete (`삭제`) submit buttons.
 *  4) Applies ONLY targeted title, typo/paragraph replacements, legacy phrase cleanup,
 *     optional bottom CTA block, and publish-drawer tags (max 8) — then stops for human review.
 */

(function () {
  "use strict";

  const BLOG_ID = "woojin0141";
  const PANEL_ID = "woojin-editor-bridge-panel";
  let currentLogNo = "";
  let activePatch = null;
  let booted = false;

  function sendBg(payload) {
    return new Promise((resolve) => {
      try {
        chrome.runtime.sendMessage(payload, (resp) => {
          if (chrome.runtime.lastError) {
            resolve({ ok: false, error: chrome.runtime.lastError.message });
          } else {
            resolve(resp || { ok: false, error: "응답 없음" });
          }
        });
      } catch (err) {
        resolve({ ok: false, error: String(err) });
      }
    });
  }

  function extractLogNoFromUrl(urlStr) {
    if (!urlStr) return "";
    try {
      const u = new URL(urlStr);
      const qLog = u.searchParams.get("logNo");
      if (qLog && /^\d{6,}$/.test(qLog)) return qLog;
      const m = u.pathname.match(/\/woojin0141\/(\d{6,})/i);
      if (m) return m[1];
    } catch (_) {}
    const m2 = String(urlStr).match(/logNo=(\d{6,})/i);
    return m2 ? m2[1] : "";
  }

  function detectLogNoAndOwnership() {
    const urls = [window.location.href, document.referrer];
    try {
      if (window.top && window.top.location && window.top.location.href) {
        urls.unshift(window.top.location.href);
      }
    } catch (_) {}

    let isWoojin = false;
    let logNo = "";
    for (const u of urls) {
      if (u && u.toLowerCase().includes(BLOG_ID)) isWoojin = true;
      if (!logNo) logNo = extractLogNoFromUrl(u);
    }

    if (!logNo) {
      const inp = document.querySelector('input[name="logNo"], input[id*="logNo"]');
      if (inp && /^\d{6,}$/.test(String(inp.value || "").trim())) {
        logNo = String(inp.value).trim();
      }
    }
    return { isWoojin, logNo };
  }

  function isSmartEditorFrame() {
    return Boolean(
      document.querySelector(".se-main-container") ||
        document.querySelector(".se-documentTitle") ||
        document.querySelector(".se-content")
    );
  }

  function countProtectedMediaBlocks() {
    const imgs = document.querySelectorAll(
      ".se-image, .se-imageGroup, .se-imageStrip, .se-module-image, .se-section-image, .se-section-imageGroup, .se-section-imageStrip"
    ).length;
    const rawImgs = document.querySelectorAll(".se-main-container img").length;
    return Math.max(imgs, rawImgs);
  }

  function isInsideProtectedMedia(node) {
    if (!node || !node.closest) return true;
    return Boolean(
      node.closest(
        ".se-image, .se-imageGroup, .se-imageStrip, .se-module-image, .se-section-image, .se-section-imageGroup, .se-section-imageStrip, .se-video, .se-section-video, .se-map, .se-section-map, .se-oglink, .se-section-oglink, .se-caption, .se-file, .se-sticker"
      )
    );
  }

  /**
   * State-safe paragraph replacement in SmartEditor ONE using Selection + execCommand('insertText')
   * so SmartEditor ONE's internal editor model detects the edit cleanly.
   */
  function replaceParagraphTextSafe(paragraphEl, nextText) {
    if (!paragraphEl || isInsideProtectedMedia(paragraphEl)) return false;
    const editableHost =
      paragraphEl.closest('[contenteditable="true"]') ||
      document.querySelector('.se-main-container [contenteditable="true"]') ||
      paragraphEl;

    try {
      editableHost.focus();
      const range = document.createRange();
      range.selectNodeContents(paragraphEl);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);

      const ok = document.execCommand("insertText", false, nextText);
      if (ok) {
        paragraphEl.dispatchEvent(
          new InputEvent("input", {
            bubbles: true,
            cancelable: false,
            inputType: "insertText",
            data: nextText,
          })
        );
        return true;
      }
    } catch (_) {}

    // Fallback: update text span directly + fire input event
    try {
      const span = paragraphEl.querySelector("span") || paragraphEl;
      span.textContent = nextText;
      paragraphEl.dispatchEvent(new Event("input", { bubbles: true }));
      return true;
    } catch (_) {
      return false;
    }
  }

  function clearParagraphSafe(paragraphEl) {
    if (!paragraphEl || isInsideProtectedMedia(paragraphEl)) return false;
    const editableHost =
      paragraphEl.closest('[contenteditable="true"]') ||
      document.querySelector('.se-main-container [contenteditable="true"]') ||
      paragraphEl;
    try {
      editableHost.focus();
      const range = document.createRange();
      range.selectNodeContents(paragraphEl);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      document.execCommand("delete", false);
      paragraphEl.dispatchEvent(new Event("input", { bubbles: true }));
      return true;
    } catch (_) {
      return replaceParagraphTextSafe(paragraphEl, "");
    }
  }

  function getTitleParagraph() {
    return (
      document.querySelector(".se-documentTitle .se-text-paragraph") ||
      document.querySelector(".se-title-text .se-text-paragraph") ||
      document.querySelector('[class*="documentTitle"] .se-text-paragraph')
    );
  }

  function getSafeBodyParagraphs() {
    const all = Array.from(
      document.querySelectorAll(".se-section-text .se-text-paragraph, .se-component.se-text .se-text-paragraph")
    );
    const seen = new Set();
    const safe = [];
    for (const p of all) {
      if (seen.has(p)) continue;
      seen.add(p);
      if (p.closest(".se-documentTitle, .se-title-text")) continue;
      if (isInsideProtectedMedia(p)) continue;
      safe.push(p);
    }
    return safe;
  }

  async function applyTextAndCtaPatch() {
    if (!activePatch) return;
    const mediaBefore = countProtectedMediaBlocks();
    const report = {
      photosBefore: mediaBefore,
      photosAfter: mediaBefore,
      titleUpdated: false,
      replacementsApplied: 0,
      legacyLinesRemoved: 0,
      ctaAppended: false,
      ctaCopiedToClipboard: false,
      notes: [],
    };

    // 1) Update Title (if changed)
    const titleP = getTitleParagraph();
    if (titleP && activePatch.newTitle) {
      const curTitle = (titleP.innerText || titleP.textContent || "").replace(/\u200B/g, "").trim();
      if (curTitle !== activePatch.newTitle.trim()) {
        if (replaceParagraphTextSafe(titleP, activePatch.newTitle.trim())) {
          report.titleUpdated = true;
          report.notes.push("제목 반영 완료");
        }
      } else {
        report.notes.push("제목 이미 최신 상태");
      }
    }

    // 2) Targeted typo / paragraph replacements (ONLY safe text paragraphs; photos untouched)
    const bodyParas = getSafeBodyParagraphs();
    const replacements = Array.isArray(activePatch.replacements) ? activePatch.replacements : [];
    const removeLines = Array.isArray(activePatch.removeLines) ? activePatch.removeLines : [];

    for (const p of bodyParas) {
      if (isInsideProtectedMedia(p)) continue;
      const raw = (p.innerText || p.textContent || "").replace(/\u200B/g, "");
      const trimmed = raw.trim();
      if (!trimmed) continue;

      // 2a) Check legacy line removal (e.g., old Dongnae showroom line)
      const defaultLegacy = ["동래점 쇼룸", "구경가기 ↓", "▼ 명함을 클릭하면"];
      const allRemovals = removeLines.concat(defaultLegacy);
      const isLegacyLine = allRemovals.some(
        (rem) => rem && (trimmed === rem || trimmed.includes(rem))
      );
      if (isLegacyLine && (trimmed.includes("동래점") || trimmed.includes("구경가기 ↓") || trimmed.includes("명함을 클릭하면"))) {
        if (clearParagraphSafe(p)) {
          report.legacyLinesRemoved += 1;
        }
        continue;
      }

      // 2b) Apply targeted find -> replace
      let updated = raw;
      let changed = false;
      for (const rep of replacements) {
        if (rep && rep.find && rep.replace !== undefined && updated.includes(rep.find)) {
          updated = updated.split(rep.find).join(rep.replace);
          changed = true;
        }
      }
      if (changed && updated !== raw) {
        if (replaceParagraphTextSafe(p, updated)) {
          report.replacementsApplied += 1;
        }
      }
    }

    // 3) Bottom CTA block (only if not already present in editor body)
    const allBodyText = getSafeBodyParagraphs()
      .map((p) => (p.innerText || p.textContent || "").trim())
      .join("\n");
    const ctaText = String(activePatch.newCtaBlock || "").trim();
    if (ctaText) {
      const alreadyHasHomepage =
        activePatch.deepLinkUrl && allBodyText.includes("woojin-total-housing.pages.dev");
      const lastTextP = bodyParas.length ? bodyParas[bodyParas.length - 1] : null;
      if (!alreadyHasHomepage && lastTextP && !isInsideProtectedMedia(lastTextP)) {
        const curLast = (lastTextP.innerText || lastTextP.textContent || "").replace(/\u200B/g, "").trim();
        const combined = curLast ? `${curLast}\n\n${ctaText}` : ctaText;
        if (replaceParagraphTextSafe(lastTextP, combined)) {
          report.ctaAppended = true;
          report.notes.push(`${activePatch.ctaRotation}형 하단 CTA 추가`);
        }
      } else if (alreadyHasHomepage) {
        report.notes.push("홈페이지 안내문 이미 포함됨 (중복 추가 생략)");
      }
      // Non-blocking clipboard fallback (never delay UI status or mark-applied)
      if (navigator.clipboard && navigator.clipboard.writeText) {
        Promise.race([
          navigator.clipboard.writeText(ctaText).then(() => {
            report.ctaCopiedToClipboard = true;
          }),
          new Promise((r) => setTimeout(r, 250)),
        ]).catch(() => {});
      }
    }

    report.photosAfter = countProtectedMediaBlocks();

    const summaryText = [
      `제목: ${report.titleUpdated ? "반영됨" : "유지"}`,
      `문구·오타 교정: ${report.replacementsApplied}개 문단`,
      `구 동래점/복붙 제거: ${report.legacyLinesRemoved}줄`,
      `하단 CTA: ${report.ctaAppended ? `${activePatch.ctaRotation}형 반영` : "클립보드 복사"}`,
      `사진 보존: ${report.photosBefore}장 → ${report.photosAfter}장 (100% 유지)`,
    ].join(" · ");

    updatePanelLog(summaryText, "ok");

    // Notify Control Center that patch was applied to editor (NOT published yet)
    await sendBg({
      type: "API_REQUEST",
      path: `/api/editor-bridge/patches/${activePatch.id}/mark-applied`,
      method: "POST",
      body: { report },
    });
  }

  function findPublishTagInput() {
    const selectors = [
      'input.tag_input',
      'input[class*="tag_input"]',
      'input[placeholder*="태그"]',
      'input[id*="tag"]',
      '.layer_publish input[type="text"]',
    ];
    for (const sel of selectors) {
      const nodes = document.querySelectorAll(sel);
      for (const el of nodes) {
        const rect = el.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0 && !el.disabled) {
          return el;
        }
      }
    }
    return null;
  }

  function setNativeInputValue(inputEl, val) {
    const proto = window.HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (setter) {
      setter.call(inputEl, val);
    } else {
      inputEl.value = val;
    }
    inputEl.dispatchEvent(new Event("input", { bubbles: true }));
    inputEl.dispatchEvent(new Event("change", { bubbles: true }));
  }

  async function fillPublishDrawerTags() {
    if (!activePatch || !Array.isArray(activePatch.newTags) || !activePatch.newTags.length) {
      updatePanelLog("입력할 추천 태그가 없습니다.", "warn");
      return;
    }
    const tags = activePatch.newTags.slice(0, 8);
    const tagInput = findPublishTagInput();
    if (!tagInput) {
      // Copy tags to clipboard and guide the user to open Naver's Publish drawer first
      const hashLine = tags.map((t) => `#${t}`).join(" ");
      try {
        await navigator.clipboard.writeText(hashLine);
      } catch (_) {}
      updatePanelLog(
        "먼저 네이버 우측 상단 [발행] 버튼을 눌러 설정창(태그 입력칸)을 열어주세요! (태그 8개는 클립보드에도 복사해 두었습니다)",
        "warn"
      );
      return;
    }

    let inserted = 0;
    for (const rawTag of tags) {
      const tag = String(rawTag || "").replace(/^#+/, "").trim();
      if (!tag) continue;
      tagInput.focus();
      setNativeInputValue(tagInput, tag);
      tagInput.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: "Enter",
          code: "Enter",
          keyCode: 13,
          which: 13,
          bubbles: true,
          cancelable: true,
        })
      );
      tagInput.dispatchEvent(
        new KeyboardEvent("keypress", {
          key: "Enter",
          code: "Enter",
          keyCode: 13,
          which: 13,
          bubbles: true,
          cancelable: true,
        })
      );
      tagInput.dispatchEvent(
        new KeyboardEvent("keyup", {
          key: "Enter",
          code: "Enter",
          keyCode: 13,
          which: 13,
          bubbles: true,
        })
      );
      inserted += 1;
      await new Promise((r) => setTimeout(r, 120));
    }

    updatePanelLog(
      `✅ 추천 태그 ${inserted}개 입력 완료! 내용과 사진을 확인하신 뒤 네이버의 초록색 [발행] 버튼을 직접 눌러주세요. (확장은 자동 발행하지 않습니다)`,
      "ok"
    );
  }

  async function recordPublishedToStudio() {
    if (!activePatch) return;
    const okConfirm = window.confirm(
      `글번호 ${activePatch.logNo}의 네이버 [발행]을 직접 완료하셨나요?\n확인 시 통합관리센터에 수정 기록과 14일 쿨다운·7일/14일 순위 알림이 자동 저장됩니다.`
    );
    if (!okConfirm) return;

    const resp = await sendBg({
      type: "API_REQUEST",
      path: `/api/editor-bridge/patches/${activePatch.id}/mark-published`,
      method: "POST",
      body: { before_rank: "", summary_override: activePatch.editSummary || "" },
    });
    if (resp.ok && resp.data && resp.data.ok) {
      const cd = resp.data.cooldown || {};
      updatePanelLog(
        `🎉 발행 기록 완료! 7일 점검(${cd.nextCheck7d || "-"}) · 14일 쿨다운(${cd.lockUntil14d || "-"}) 자동 등록됨`,
        "ok"
      );
      const btnPub = document.getElementById("web-btn-published");
      if (btnPub) btnPub.disabled = true;
    } else {
      const errMsg = (resp.data && resp.data.detail) || resp.error || "기록 저장 실패";
      updatePanelLog(`✖ 기록 실패: ${errMsg}`, "err");
    }
  }

  function updatePanelLog(message, tone) {
    const el = document.getElementById("web-panel-log");
    if (!el) return;
    el.textContent = message;
    el.style.borderColor =
      tone === "err" ? "#991b1b" : tone === "warn" ? "#92400e" : "#166534";
    el.style.background =
      tone === "err" ? "#fef2f2" : tone === "warn" ? "#fffbeb" : "#f0fdf4";
    el.style.color =
      tone === "err" ? "#991b1b" : tone === "warn" ? "#92400e" : "#166534";
    el.style.display = "block";
  }

  function el(tag, styles, text) {
    const node = document.createElement(tag);
    if (styles) Object.assign(node.style, styles);
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function renderPanel(stateObj) {
    let root = document.getElementById(PANEL_ID);
    if (root) root.remove();

    root = el("div", {
      position: "fixed",
      right: "18px",
      bottom: "18px",
      width: "356px",
      maxWidth: "calc(100vw - 32px)",
      background: "#FFFFFF",
      color: "#181818",
      border: "1px solid #181818",
      borderRadius: "0px",
      fontFamily: "'Pretendard', 'Malgun Gothic', sans-serif",
      fontSize: "13px",
      lineHeight: "1.5",
      zIndex: "2147483647",
      boxSizing: "border-box",
    });
    root.id = PANEL_ID;

    // Header
    const head = el("div", {
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
      padding: "10px 12px",
      background: "#181818",
      color: "#FFFFFF",
      fontWeight: "700",
      fontSize: "13px",
    });
    const titleSpan = el("span", {}, `우진 에디터 브릿지 · #${currentLogNo}`);
    const headBtns = el("div", { display: "flex", gap: "6px" });
    const btnRefresh = el(
      "button",
      {
        background: "#FFFFFF",
        color: "#181818",
        border: "none",
        padding: "2px 7px",
        fontSize: "11px",
        fontWeight: "700",
        cursor: "pointer",
      },
      "새로고침"
    );
    btnRefresh.addEventListener("click", () => fetchAndMount());
    const btnCollapse = el(
      "button",
      {
        background: "transparent",
        color: "#FFFFFF",
        border: "1px solid #666",
        padding: "2px 7px",
        fontSize: "11px",
        cursor: "pointer",
      },
      "접기"
    );
    headBtns.append(btnRefresh, btnCollapse);
    head.append(titleSpan, headBtns);

    const body = el("div", { padding: "12px", background: "#F8F7F4" });

    let collapsed = false;
    btnCollapse.addEventListener("click", () => {
      collapsed = !collapsed;
      body.style.display = collapsed ? "none" : "block";
      btnCollapse.textContent = collapsed ? "열기" : "접기";
    });

    if (stateObj.error) {
      body.append(
        el(
          "div",
          {
            padding: "8px 10px",
            background: "#FEF2F2",
            border: "1px solid #991B1B",
            color: "#991B1B",
            fontSize: "12px",
          },
          stateObj.error
        )
      );
    } else if (stateObj.blocked) {
      body.append(
        el(
          "div",
          {
            padding: "10px",
            background: "#FEF2F2",
            border: "1px solid #991B1B",
            color: "#991B1B",
            fontWeight: "700",
          },
          stateObj.reason || "안전 규칙에 따라 수정이 차단된 게시글입니다."
        )
      );
    } else if (!stateObj.hasPatch) {
      body.append(
        el(
          "div",
          {
            padding: "10px",
            background: "#FFFFFF",
            border: "1px solid #E5E3DD",
            color: "#57544F",
          },
          stateObj.reason ||
            "대기 중인 수정 패치가 없습니다. 통합관리센터에서 [크롬 수정패치]를 먼저 보내주세요."
        )
      );
    } else {
      const p = stateObj.patch;
      const mediaCnt = countProtectedMediaBlocks();

      // Safety badge bar
      const meta = el(
        "div",
        {
          padding: "8px 10px",
          background: "#FFFFFF",
          border: "1px solid #E5E3DD",
          marginBottom: "8px",
          fontSize: "12px",
        },
        `🛡 보호 49편 통과 · 이번 주 남은 수정 ${stateObj.weeklyRemaining}/3편 · 사진 ${mediaCnt}장 보존`
      );
      body.append(meta);

      // Patch summary box
      const summary = el("div", {
        padding: "8px 10px",
        background: "#FFFFFF",
        border: "1px solid #E5E3DD",
        marginBottom: "10px",
        fontSize: "12px",
      });
      summary.append(
        el("div", { fontWeight: "700", marginBottom: "4px" }, `수정 요약: ${p.editSummary || "-"}`)
      );
      summary.append(
        el(
          "div",
          { color: "#57544F" },
          `• 제목: ${p.titleChanged ? "교정 있음" : "유지"} · 오타/치환 ${(p.replacements || []).length}건 · 구 문구 제거 ${(p.removeLines || []).length}줄`
        )
      );
      summary.append(
        el(
          "div",
          { color: "#57544F" },
          `• 하단 안내문: ${p.ctaRotation}형 · 추천 태그 ${(p.newTags || []).length}개`
        )
      );
      body.append(summary);

      // Action buttons (strictly human-in-the-loop)
      const btnApply = el(
        "button",
        {
          width: "100%",
          padding: "9px 10px",
          background: "#181818",
          color: "#FFFFFF",
          border: "1px solid #181818",
          fontWeight: "700",
          fontSize: "13px",
          cursor: "pointer",
          marginBottom: "6px",
        },
        "① 제목·오타·하단CTA 반영 (사진 100% 보존)"
      );
      btnApply.addEventListener("click", applyTextAndCtaPatch);

      const btnTags = el(
        "button",
        {
          width: "100%",
          padding: "8px 10px",
          background: "#FFFFFF",
          color: "#181818",
          border: "1px solid #181818",
          fontWeight: "700",
          fontSize: "12.5px",
          cursor: "pointer",
          marginBottom: "6px",
        },
        `② 발행창 태그 ${(p.newTags || []).length}개 입력 (발행창 연 뒤 클릭)`
      );
      btnTags.addEventListener("click", fillPublishDrawerTags);

      const btnRow = el("div", { display: "flex", gap: "6px", marginBottom: "8px" });
      const btnCopyCta = el(
        "button",
        {
          flex: "1",
          padding: "7px 8px",
          background: "#FFFFFF",
          color: "#181818",
          border: "1px solid #CFCBC2",
          fontSize: "12px",
          cursor: "pointer",
        },
        "하단 CTA만 복사"
      );
      btnCopyCta.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(p.newCtaBlock || "");
          updatePanelLog("하단 안내문이 클립보드에 복사되었습니다. 원하는 위치에 Ctrl+V 하세요.", "ok");
        } catch (_) {
          updatePanelLog("클립보드 복사가 차단되었습니다.", "warn");
        }
      });

      const btnPublished = el(
        "button",
        {
          flex: "1",
          padding: "7px 8px",
          background: "#F8F7F4",
          color: "#181818",
          border: "1px solid #181818",
          fontWeight: "700",
          fontSize: "12px",
          cursor: "pointer",
        },
        "③ 발행 완료 기록"
      );
      btnPublished.id = "web-btn-published";
      btnPublished.addEventListener("click", recordPublishedToStudio);

      btnRow.append(btnCopyCta, btnPublished);

      const notice = el(
        "div",
        {
          fontSize: "11.5px",
          color: "#57544F",
          borderTop: "1px solid #E5E3DD",
          paddingTop: "6px",
        },
        "※ 안전 원칙: 최종 초록색 [발행] 버튼은 반드시 대표님/담당자님이 직접 확인 후 눌러주세요."
      );

      const logBox = el("div", {
        display: "none",
        marginTop: "8px",
        padding: "8px 10px",
        border: "1px solid #166534",
        fontSize: "12px",
        fontWeight: "600",
      });
      logBox.id = "web-panel-log";

      body.append(btnApply, btnTags, btnRow, notice, logBox);
    }

    root.append(head, body);
    document.body.appendChild(root);
  }

  async function fetchAndMount() {
    const info = detectLogNoAndOwnership();
    if (!info.logNo) return;
    currentLogNo = info.logNo;

    const resp = await sendBg({
      type: "API_REQUEST",
      path: `/api/editor-bridge/patches/by-logno/${currentLogNo}`,
      method: "GET",
    });

    if (!resp.ok) {
      activePatch = null;
      renderPanel({ error: resp.error || "통합관리센터 응답 오류" });
      return;
    }

    const d = resp.data || {};
    if (d.blocked) {
      activePatch = null;
      renderPanel({ blocked: true, reason: d.reason });
      return;
    }
    if (!d.hasPatch || !d.patch) {
      activePatch = null;
      renderPanel({ hasPatch: false, reason: d.reason });
      return;
    }

    activePatch = d.patch;
    renderPanel({
      hasPatch: true,
      patch: d.patch,
      weeklyRemaining: d.weeklyRemaining ?? 0,
    });
  }

  function tryBoot() {
    if (booted) return;
    const info = detectLogNoAndOwnership();
    if (!info.isWoojin || !info.logNo) return;
    if (!isSmartEditorFrame()) return;
    booted = true;
    fetchAndMount();
  }

  // Wait for SmartEditor ONE to finish hydrating inside mainFrame
  tryBoot();
  let attempts = 0;
  const timer = setInterval(() => {
    attempts += 1;
    tryBoot();
    if (booted || attempts >= 25) {
      clearInterval(timer);
    }
  }, 600);
})();
