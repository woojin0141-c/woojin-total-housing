// Woojin Control Center v5.0 — Chrome Manifest V3 Background Service Worker
// Chrome 2026 LNA (Local Network Access) Compliant:
// - ONLY the Background Service Worker communicates with http://127.0.0.1:8766
// - Zero content-script DOM scraping / zero automated clicks / 100% Human-in-the-Loop
// - Persists state in chrome.storage.local across 30s SW idle suspension

const DEFAULT_BASE_URL = "http://127.0.0.1:8766";

chrome.action.onClicked.addListener(async (tab) => {
  try {
    if (chrome.sidePanel && tab && tab.windowId !== undefined) {
      await chrome.sidePanel.open({ windowId: tab.windowId });
    }
  } catch (err) {
    console.warn("[woojin-bridge] sidePanel.open failed:", err);
  }
});

async function getConfig() {
  const stored = await chrome.storage.local.get(["baseUrl", "studioToken"]);
  return {
    baseUrl: (stored.baseUrl || DEFAULT_BASE_URL).replace(/\/+$/, ""),
    studioToken: stored.studioToken || "",
  };
}

async function callLocalApi(path, method = "GET", body = null) {
  const { baseUrl, studioToken } = await getConfig();
  const headers = { "Content-Type": "application/json" };
  if (studioToken) {
    headers["X-Studio-Token"] = studioToken;
  }
  const res = await fetch(`${baseUrl}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({ ok: false, detail: `HTTP ${res.status}` }));
  return { ok: res.ok, status: res.status, data };
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    try {
      const type = message && message.type;
      if (type === "GET_HEALTH") {
        sendResponse(await callLocalApi("/health", "GET"));
      } else if (type === "PREFLIGHT_SOOMGO") {
        sendResponse(
          await callLocalApi("/api/v5/soomgo/preflight", "POST", {
            text: message.text || "",
            attachment_names: message.attachmentNames || [],
          })
        );
      } else if (type === "GET_TODAY_INBOX") {
        sendResponse(await callLocalApi("/api/v5/today-inbox", "GET"));
      } else if (type === "GET_OHOUSE_PROJECT") {
        const slug = encodeURIComponent(message.slug || "");
        sendResponse(await callLocalApi(`/api/v5/ohouse/project/${slug}`, "GET"));
      } else if (type === "LIST_DRAFTS") {
        sendResponse(await callLocalApi("/api/publish/drafts?limit=15", "GET"));
      } else if (type === "SAVE_CONFIG") {
        await chrome.storage.local.set({
          baseUrl: message.baseUrl || DEFAULT_BASE_URL,
          studioToken: message.studioToken || "",
        });
        sendResponse({ ok: true });
      } else {
        sendResponse({ ok: false, detail: `Unknown message type: ${type}` });
      }
    } catch (err) {
      sendResponse({ ok: false, detail: String(err && err.message ? err.message : err) });
    }
  })();
  return true; // keep async channel open
});
