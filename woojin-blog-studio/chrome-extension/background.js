/**
 * Woojin Editor Bridge - Background Service Worker (Manifest V3)
 * Proxies local Control Center API calls so https://blog.naver.com frames
 * never hit mixed-content or CORS errors.
 */

const DEFAULT_CONFIG = {
  serverUrl: "http://localhost:8766",
  accessToken: "",
};

function sanitizeServerUrl(raw) {
  const s = String(raw || "").trim().replace(/\/+$/, "");
  if (!s) return DEFAULT_CONFIG.serverUrl;
  if (/^https?:\/\/(localhost|127\.0\.0\.1|100\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})(:\d+)?$/i.test(s)) {
    return s;
  }
  return DEFAULT_CONFIG.serverUrl;
}

async function loadConfig() {
  const stored = await chrome.storage.local.get(["serverUrl", "accessToken"]);
  return {
    serverUrl: sanitizeServerUrl(stored.serverUrl || DEFAULT_CONFIG.serverUrl),
    accessToken: String(stored.accessToken || "").trim(),
  };
}

async function saveConfig(next) {
  const clean = {
    serverUrl: sanitizeServerUrl(next && next.serverUrl),
    accessToken: String((next && next.accessToken) || "").trim(),
  };
  await chrome.storage.local.set(clean);
  return clean;
}

async function callStudioApi(path, method = "GET", body = null) {
  const cfg = await loadConfig();
  const cleanPath = String(path || "").startsWith("/") ? path : `/${path}`;
  const url = `${cfg.serverUrl}${cleanPath}`;
  const headers = { Accept: "application/json" };
  if (cfg.accessToken) {
    headers["X-Studio-Token"] = cfg.accessToken;
  }
  const opts = { method: method || "GET", headers };
  if (body !== null && body !== undefined && method !== "GET") {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }

  try {
    const res = await fetch(url, opts);
    const text = await res.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch (_) {
      data = { raw: text };
    }
    return {
      ok: res.ok,
      status: res.status,
      data,
      serverUrl: cfg.serverUrl,
    };
  } catch (err) {
    return {
      ok: false,
      status: 0,
      error: `통합관리센터(${cfg.serverUrl})에 연결할 수 없습니다. 프로그램이 켜져 있는지 확인해 주세요.`,
      detail: String(err && err.message ? err.message : err),
      serverUrl: cfg.serverUrl,
    };
  }
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || typeof msg !== "object") return false;

  if (msg.type === "GET_CONFIG") {
    loadConfig().then((cfg) => sendResponse({ ok: true, config: cfg }));
    return true;
  }
  if (msg.type === "SAVE_CONFIG") {
    saveConfig(msg.config).then((cfg) => sendResponse({ ok: true, config: cfg }));
    return true;
  }
  if (msg.type === "API_REQUEST") {
    callStudioApi(msg.path, msg.method || "GET", msg.body ?? null).then((res) =>
      sendResponse(res)
    );
    return true;
  }
  return false;
});
