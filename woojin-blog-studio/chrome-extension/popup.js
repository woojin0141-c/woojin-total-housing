/**
 * Woojin Editor Bridge - Popup Controller
 */

(function () {
  "use strict";

  const PRESET_OWNER = "http://localhost:8766";
  const PRESET_STAFF = "http://100.100.215.25:8766";

  function sendBg(payload) {
    return new Promise((resolve) => {
      chrome.runtime.sendMessage(payload, (resp) => {
        if (chrome.runtime.lastError) {
          resolve({ ok: false, error: chrome.runtime.lastError.message });
        } else {
          resolve(resp || { ok: false, error: "응답 없음" });
        }
      });
    });
  }

  function setStatus(text, tone) {
    const box = document.getElementById("connStatus");
    box.textContent = text;
    box.className = "status" + (tone ? ` ${tone}` : "");
  }

  function renderPatches(items) {
    const box = document.getElementById("patchList");
    box.textContent = "";
    const active = (items || []).filter((x) => x.status === "READY" || x.status === "APPLIED");
    if (!active.length) {
      const msg = document.createElement("div");
      msg.className = "muted";
      msg.textContent = "대기 중인 패치가 없습니다. 통합관리센터 > 전체 글 관리에서 [크롬 수정패치]를 눌러 보내세요.";
      box.appendChild(msg);
      return;
    }

    for (const p of active) {
      const row = document.createElement("div");
      row.className = "patch-item";

      const title = document.createElement("div");
      title.className = "patch-title";
      title.textContent = `[${p.logNo}] ${p.newTitle || p.origTitle}`;

      const meta = document.createElement("div");
      meta.className = "patch-meta";
      meta.textContent = `${p.status === "APPLIED" ? "에디터 반영됨(발행 대기)" : "적용 대기"} · ${p.editSummary || ""}`;

      const btn = document.createElement("button");
      btn.className = "primary";
      btn.style.width = "100%";
      btn.textContent = "네이버 수정창 열기 →";
      btn.addEventListener("click", () => {
        if (p.naverEditUrl && /^https:\/\/blog\.naver\.com\//i.test(p.naverEditUrl)) {
          chrome.tabs.create({ url: p.naverEditUrl });
        }
      });

      row.append(title, meta, btn);
      box.appendChild(row);
    }
  }

  async function refreshAll() {
    setStatus("통합관리센터 연결 확인 중...", "");
    const st = await sendBg({ type: "API_REQUEST", path: "/api/editor-bridge/status", method: "GET" });
    if (!st.ok || !st.data || !st.data.ok) {
      setStatus(st.error || "통합관리센터 연결 실패 — 프로그램 실행 상태를 확인하세요.", "err");
      renderPatches([]);
      return;
    }

    const d = st.data;
    setStatus(
      `✅ 연결됨 (${st.serverUrl}) · 이번 주 남은 수정 ${d.weeklyRemaining}/${d.weeklyLimit}편 · 🔒 보호 ${d.lockedPostsCount}편`,
      "ok"
    );

    const listResp = await sendBg({ type: "API_REQUEST", path: "/api/editor-bridge/patches?limit=20", method: "GET" });
    if (listResp.ok && listResp.data && listResp.data.ok) {
      renderPatches(listResp.data.items || []);
    } else {
      renderPatches([]);
    }
  }

  async function boot() {
    const cfgResp = await sendBg({ type: "GET_CONFIG" });
    const cfg = (cfgResp && cfgResp.config) || { serverUrl: PRESET_OWNER, accessToken: "" };
    document.getElementById("serverUrlInput").value = cfg.serverUrl;
    document.getElementById("tokenInput").value = cfg.accessToken;

    document.getElementById("btnPresetOwner").addEventListener("click", () => {
      document.getElementById("serverUrlInput").value = PRESET_OWNER;
    });
    document.getElementById("btnPresetStaff").addEventListener("click", () => {
      document.getElementById("serverUrlInput").value = PRESET_STAFF;
    });
    document.getElementById("btnSaveCfg").addEventListener("click", async () => {
      await sendBg({
        type: "SAVE_CONFIG",
        config: {
          serverUrl: document.getElementById("serverUrlInput").value,
          accessToken: document.getElementById("tokenInput").value,
        },
      });
      await refreshAll();
    });
    document.getElementById("btnOpenCenter").addEventListener("click", async () => {
      const cur = (await sendBg({ type: "GET_CONFIG" })).config;
      chrome.tabs.create({ url: cur.serverUrl });
    });
    document.getElementById("btnRefreshPatches").addEventListener("click", refreshAll);

    await refreshAll();
  }

  boot();
})();
