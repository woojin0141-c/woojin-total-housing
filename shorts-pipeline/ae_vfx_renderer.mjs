/**
 * After Effects-Grade Motion Graphics & VFX Engine (v4.2)
 * =======================================================
 * Drives real Headless Chrome (1920x1080 @ 30fps) via Chrome DevTools Protocol (CDP)
 * with zero external npm dependencies (uses Node.js v24 native WebSocket + fetch + http).
 *
 * Renders true Ease-Out Expo cubic-bezier(0.16, 1, 0.3, 1) animations, HTML5 Canvas
 * laser scanline blueprint-to-real wipes (with alpha transparency over 4K video!),
 * interactive Before/After & 3D/Real slider wipes, 2.5D depth parallax + rack focus,
 * whip-pan / zoom-through motion blur & anamorphic light leaks, kinetic mask-reveal
 * typography, rolling numeric counters, animated SVG stroke-dashoffset architectural
 * HUD callouts, ultra-slim 01~05 chapter progress HUD, and luxury editorial subtitles.
 *
 * Usage:
 *   node ae_vfx_renderer.mjs --manifest <scenes_manifest.json> --ffmpeg <ffmpeg_exe> --workers 4
 */

import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";

const CHROME_CANDIDATES = [
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
];

function findBrowser() {
  for (const p of CHROME_CANDIDATES) {
    if (fs.existsSync(p)) return p;
  }
  throw new Error("No Chrome/Edge executable found for AE VFX renderer.");
}

function parseArgs(argv) {
  const args = { workers: 3, port: 9333 };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === "--manifest") args.manifest = argv[++i];
    else if (k === "--ffmpeg") args.ffmpeg = argv[++i];
    else if (k === "--workers") args.workers = Math.max(1, Math.min(6, parseInt(argv[++i], 10) || 3));
    else if (k === "--port") args.port = parseInt(argv[++i], 10) || 9333;
    else if (k === "--only") args.only = argv[++i];
    else if (k === "--preview-dir") args.previewDir = argv[++i];
  }
  if (!args.manifest) throw new Error("--manifest <path> is required");
  return args;
}

// Local asset HTTP server so Chrome loads Pretendard/Inter fonts & local images with 0 CORS issues
function startAssetServer(fileMap) {
  const htmlScene = buildSceneHtml();
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
      if (urlPath === "/" || urlPath === "/scene.html") {
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        res.end(htmlScene);
        return;
      }
      if (urlPath.startsWith("/font/")) {
        const fname = path.basename(urlPath);
        const brandFont = path.join(path.dirname(new URL(import.meta.url).pathname).replace(/^\/([A-Za-z]:)/, "$1"), "brand_assets", "fonts", fname);
        const fpath = fs.existsSync(brandFont) ? brandFont : path.join("C:\\Windows\\Fonts", fname);
        if (fs.existsSync(fpath)) {
          res.writeHead(200, { "Content-Type": fname.endsWith(".otf") ? "font/otf" : "font/ttf", "Cache-Control": "public, max-age=3600" });
          fs.createReadStream(fpath).pipe(res);
          return;
        }
      }
      if (urlPath.startsWith("/asset/")) {
        const key = urlPath.slice("/asset/".length);
        const fpath = fileMap.get(key);
        if (fpath && fs.existsSync(fpath)) {
          const ext = path.extname(fpath).toLowerCase();
          const mime =
            ext === ".png" ? "image/png" :
            ext === ".webp" ? "image/webp" :
            ext === ".svg" ? "image/svg+xml" :
            "image/jpeg";
          res.writeHead(200, { "Content-Type": mime, "Cache-Control": "public, max-age=3600" });
          fs.createReadStream(fpath).pipe(res);
          return;
        }
      }
      res.writeHead(404);
      res.end("Not found");
    });
    server.listen(0, "127.0.0.1", () => {
      resolve({ server, port: server.address().port });
    });
  });
}

// Minimal, bulletproof CDP WebSocket client using Node 24 native WebSocket
class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.id = 0;
    this.pending = new Map();
  }
  async connect() {
    await new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.addEventListener("open", () => resolve());
      this.ws.addEventListener("error", (e) => reject(e));
      this.ws.addEventListener("message", (ev) => {
        const msg = JSON.parse(typeof ev.data === "string" ? ev.data : ev.data.toString());
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve: res, reject: rej } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) rej(new Error(msg.error.message || JSON.stringify(msg.error)));
          else res(msg.result);
        }
      });
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() {
    try { this.ws.close(); } catch {}
  }
}

async function launchChrome(browserExe, debugPort, userDataDir) {
  fs.mkdirSync(userDataDir, { recursive: true });
  const proc = spawn(browserExe, [
    "--headless=new",
    `--remote-debugging-port=${debugPort}`,
    `--user-data-dir=${userDataDir}`,
    "--window-size=1920,1080",
    "--hide-scrollbars",
    "--mute-audio",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
    "--disable-extensions",
    "--no-first-run",
    "--no-default-browser-check",
    "--force-device-scale-factor=1",
    "--disable-dev-shm-usage",
    "about:blank",
  ], { stdio: "ignore" });

  // Wait for /json/version
  const deadline = Date.now() + 20000;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`http://127.0.0.1:${debugPort}/json/version`);
      if (r.ok) return proc;
    } catch {}
    await new Promise((r) => setTimeout(r, 200));
  }
  proc.kill();
  throw new Error("Chrome headless failed to start CDP endpoint");
}

async function createTab(debugPort, url) {
  // Chrome newer versions accept PUT /json/new?<url>
  let r = await fetch(`http://127.0.0.1:${debugPort}/json/new?${encodeURIComponent(url)}`, { method: "PUT" });
  if (!r.ok) {
    r = await fetch(`http://127.0.0.1:${debugPort}/json/new?${encodeURIComponent(url)}`);
  }
  const info = await r.json();
  const cdp = new CDPClient(info.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width: 1920,
    height: 1080,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await cdp.send("Page.navigate", { url });
  // Wait for window.__aeReady === true
  const t0 = Date.now();
  while (Date.now() - t0 < 20000) {
    const res = await cdp.send("Runtime.evaluate", { expression: "Boolean(window.__aeReady)", returnByValue: true });
    if (res?.result?.value === true) break;
    await new Promise((r) => setTimeout(r, 80));
  }
  return { cdp, targetId: info.id };
}

async function renderOneScene(cdp, scene, ffmpegExe) {
  const isOverlay = scene.renderMode === "overlay";
  const fps = scene.fps || 30;
  const totalFrames = Math.max(1, Math.round(scene.durationSec * fps));

  // Set transparent default background when rendering overlay for 4K video!
  await cdp.send("Emulation.setDefaultBackgroundColorOverride", {
    color: isOverlay ? { r: 0, g: 0, b: 0, a: 0 } : { r: 8, g: 12, b: 20, a: 1 },
  });

  // Load scene configuration & wait for all images in scene to decode
  const setupRes = await cdp.send("Runtime.evaluate", {
    expression: `window.__setupScene(${JSON.stringify(scene)})`,
    awaitPromise: true,
    returnByValue: true,
  });
  if (setupRes?.exceptionDetails) {
    throw new Error(`Scene ${scene.id} setup error: ${JSON.stringify(setupRes.exceptionDetails)}`);
  }

  // Spawn FFmpeg receiver pipe
  let ffArgs;
  let localSegPath = null;
  if (isOverlay) {
    // Pre-extract short 1080p segment from DriveFS/4K source to local SSD first to prevent DriveFS pipe stalls!
    const vStart = Number(scene.videoStartSec || 0).toFixed(3);
    const vSpeed = Number(scene.videoSpeed || 1.0);
    const vSpan = (scene.durationSec * vSpeed + 1.2).toFixed(3);
    const ptsExpr = `setpts=(PTS-STARTPTS)/${vSpeed.toFixed(4)},`;
    const grade = "eq=contrast=1.04:saturation=1.06:brightness=0.01,unsharp=5:5:0.45:3:3:0.0";
    localSegPath = scene.outMp4.replace(/\.mp4$/i, "_seg_local.mp4");
    await new Promise((resolve, reject) => {
      const p = spawn(ffmpegExe, [
        "-y", "-hide_banner", "-loglevel", "error",
        "-ss", vStart, "-t", vSpan, "-i", scene.videoPath,
        "-an", "-vf", `${ptsExpr}scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=${fps},${grade}`,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
        localSegPath,
      ], { stdio: ["ignore", "ignore", "pipe"] });
      let err = "";
      p.stderr.on("data", (d) => { err += d.toString(); });
      p.on("close", (code) => code === 0 ? resolve() : reject(new Error(`Pre-extract failed (${scene.id}): ${err}`)));
      p.on("error", reject);
    });

    const vf =
      `[0:v]setpts=PTS-STARTPTS[bg];` +
      `[1:v]format=rgba[hud];` +
      `[bg][hud]overlay=0:0:shortest=1,format=yuv420p[vout]`;

    ffArgs = [
      "-y", "-hide_banner", "-loglevel", "error",
      "-i", localSegPath,
      "-f", "image2pipe", "-vcodec", "png", "-r", String(fps), "-i", "-",
      "-filter_complex", vf,
      "-map", "[vout]", "-an",
      "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
      "-r", String(fps), "-t", scene.durationSec.toFixed(4),
      scene.outMp4,
    ];
  } else {
    // Full AE-rendered 1920x1080 frames piped directly to H.264 high-bitrate clip
    ffArgs = [
      "-y", "-hide_banner", "-loglevel", "error",
      "-f", "image2pipe", "-vcodec", "mjpeg", "-r", String(fps), "-i", "-",
      "-an",
      "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
      "-r", String(fps), "-t", scene.durationSec.toFixed(4),
      scene.outMp4,
    ];
  }

  const ff = spawn(ffmpegExe, ffArgs, { stdio: ["pipe", "ignore", "pipe"] });
  let ffStderr = "";
  let ffClosed = false;
  ff.stderr.on("data", (d) => { ffStderr += d.toString(); });
  ff.stdin.on("error", () => { ffClosed = true; });
  ff.stdin.on("close", () => { ffClosed = true; });
  const ffDone = new Promise((resolve, reject) => {
    ff.on("close", (code) => {
      ffClosed = true;
      if (code === 0) resolve();
      else reject(new Error(`FFmpeg failed (${scene.id}, code=${code}): ${ffStderr}`));
    });
    ff.on("error", (err) => { ffClosed = true; reject(err); });
  });

  const shotParams = isOverlay
    ? { format: "png", omitBackground: true, fromSurface: true }
    : { format: "jpeg", quality: 95, fromSurface: true };

  // Frame-by-frame deterministic AE stepping (deadlock-proof pipe write)
  for (let f = 0; f < totalFrames; f++) {
    if (ffClosed || ff.stdin.destroyed || ff.exitCode !== null) break;
    await cdp.send("Runtime.evaluate", {
      expression: `window.__renderFrame(${f}, ${totalFrames}, ${fps})`,
      returnByValue: true,
    });
    const shot = await cdp.send("Page.captureScreenshot", shotParams);
    if (ffClosed || ff.stdin.destroyed || ff.exitCode !== null) break;
    const buf = Buffer.from(shot.data, "base64");
    const ok = ff.stdin.write(buf);
    if (!ok) {
      await new Promise((r) => {
        const done = () => {
          ff.stdin.off("drain", done);
          ff.stdin.off("close", done);
          ff.stdin.off("error", done);
          ff.off("close", done);
          r();
        };
        ff.stdin.once("drain", done);
        ff.stdin.once("close", done);
        ff.stdin.once("error", done);
        ff.once("close", done);
      });
    }
  }
  try { if (!ff.stdin.destroyed) ff.stdin.end(); } catch {}
  await ffDone;
  if (localSegPath) { try { fs.unlinkSync(localSegPath); } catch {} }
}

// ============================================================================
// HTML5 Canvas + SVG + CSS AE Motion Graphics Scene Engine (1920x1080)
// ============================================================================
function buildSceneHtml() {
  return `<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<style>
@font-face { font-family: 'Pretendard'; src: url('/font/Pretendard-Regular.ttf') format('truetype'); font-weight: 400; }
@font-face { font-family: 'Pretendard'; src: url('/font/Pretendard-Bold.ttf') format('truetype'); font-weight: 700; }
@font-face { font-family: 'NotoKR'; src: url('/font/NotoSansKR-Black.ttf') format('truetype'); font-weight: 900; }
@font-face { font-family: 'NotoKR'; src: url('/font/NotoSansKR-ExtraBold.ttf') format('truetype'); font-weight: 800; }
@font-face { font-family: 'Inter'; src: url('/font/Inter-Bold.ttf') format('truetype'); font-weight: 700; }
@font-face { font-family: 'Inter'; src: url('/font/Inter-Black.ttf') format('truetype'); font-weight: 900; }
@font-face { font-family: 'Gmarket'; src: url('/font/GmarketSansTTFLight.ttf') format('truetype'); font-weight: 300; }
@font-face { font-family: 'Gmarket'; src: url('/font/GmarketSansTTFMedium.ttf') format('truetype'); font-weight: 500; }
@font-face { font-family: 'Gmarket'; src: url('/font/GmarketSansTTFBold.ttf') format('truetype'); font-weight: 700; }
@font-face { font-family: 'NanumPen'; src: url('/font/NanumPenScript-Regular.ttf') format('truetype'); font-weight: 400; }
@font-face { font-family: 'DoHyeon'; src: url('/font/BMDOHYEON_otf.otf') format('opentype'); font-weight: 400; }

* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1920px; height: 1080px; overflow: hidden;
  background: transparent;
  font-family: 'Pretendard', 'NotoKR', 'Inter', sans-serif;
  -webkit-font-smoothing: antialiased;
}
#stage { position: relative; width: 1920px; height: 1080px; overflow: hidden; }
canvas#fxCanvas { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; }
svg#hudSvg { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; pointer-events: none; }
#domLayer { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; pointer-events: none; }
</style>
</head>
<body>
<div id="stage">
  <canvas id="fxCanvas" width="1920" height="1080"></canvas>
  <svg id="hudSvg" viewBox="0 0 1920 1080" xmlns="http://www.w3.org/2000/svg"></svg>
  <div id="domLayer"></div>
</div>
<script>
// ---- AE Graph Editor Easing Functions ----
const clamp01 = (x) => Math.max(0, Math.min(1, x));
// True cubic-bezier(0.16, 1, 0.3, 1) Ease-Out Expo approximation
const easeOutExpo = (t) => {
  t = clamp01(t);
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
};
const easeInOutCubic = (t) => {
  t = clamp01(t);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};
const easeOutCubic = (t) => 1 - Math.pow(1 - clamp01(t), 3);
const easeOutBack = (t) => {
  t = clamp01(t);
  const c1 = 1.35, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};

// Deterministic pseudo-random for laser particles
function prand(seed) {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

const canvas = document.getElementById('fxCanvas');
const ctx = canvas.getContext('2d', { alpha: true });
const svg = document.getElementById('hudSvg');
const dom = document.getElementById('domLayer');

let S = null;
let IMGS = {};

function loadImg(url) {
  return new Promise((resolve, reject) => {
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = (e) => reject(new Error('Image load failed: ' + url));
    im.src = url;
  });
}

function drawCover(ctx, img, x, y, w, h, scale = 1, panX = 0, panY = 0, rotDeg = 0) {
  if (!img) return;
  const ir = img.width / img.height;
  const tr = w / h;
  let dw, dh;
  if (ir > tr) { dh = h * scale; dw = dh * ir; }
  else { dw = w * scale; dh = dw / ir; }
  ctx.save();
  ctx.beginPath();
  ctx.rect(x, y, w, h);
  ctx.clip();
  ctx.translate(x + w / 2 + panX, y + h / 2 + panY);
  if (rotDeg) ctx.rotate((rotDeg * Math.PI) / 180);
  ctx.drawImage(img, -dw / 2, -dh / 2, dw, dh);
  ctx.restore();
}

window.__setupScene = async (scene) => {
  S = scene;
  IMGS = {};
  const keys = ['imageUrl', 'blueprintUrl', 'leftImageUrl', 'rightImageUrl', 'logoUrl', 'extraImageUrl'];
  const jobs = [];
  for (const k of keys) {
    if (scene[k]) {
      jobs.push(loadImg(scene[k]).then((im) => { IMGS[k] = im; }));
    }
  }
  await Promise.all(jobs);
  // Make sure broadcast caption fonts are decoded before the first frame
  try {
    await Promise.all([
      document.fonts.load("700 80px Gmarket"), document.fonts.load("500 80px Gmarket"), document.fonts.load("300 80px Gmarket"),
      document.fonts.load("400 80px NanumPen"), document.fonts.load("400 80px DoHyeon"),
    ]);
  } catch (e) {}
  return true;
};

// ============================================================================
// EBS 「나의 두 번째 교과서」-style broadcast caption system (no glass boxes)
// ============================================================================
const EBS = {
  white: '#FFFFFF',
  coral: '#F0553C',      // keyword accent in main captions
  orange: '#FFA41B',     // big title accent
  tagOrange: '#E8742A',  // tag label / chapter box
  blue: '#5AA9FF',
  stroke: 'rgba(18,18,18,0.92)',
  glowBlue: '#6B5CFF',
  glowOrange: '#FF7A1A',
};

// Rich text: [accent] {small particle} <blue>
function parseRich(str) {
  const segs = [];
  const re = new RegExp('\\\\[([^\\\\]]+)\\\\]|\\\\{([^}]+)\\\\}|<([^>]+)>|([^\\\\[{<]+)', 'g');
  let m;
  while ((m = re.exec(str)) !== null) {
    if (m[1]) segs.push({ t: m[1], k: 'accent' });
    else if (m[2]) segs.push({ t: m[2], k: 'small' });
    else if (m[3]) segs.push({ t: m[3], k: 'blue' });
    else if (m[4]) segs.push({ t: m[4], k: 'norm' });
  }
  return segs;
}

function segFont(k, size, base) {
  if (k === 'small') return '300 ' + Math.round(size * 0.8) + 'px Gmarket';
  return base || ('700 ' + size + 'px Gmarket');
}

function measureRich(ctx, segs, size, base) {
  let w = 0;
  for (const s of segs) { ctx.font = segFont(s.k, size, base); s.w = ctx.measureText(s.t).width; w += s.w; }
  return w;
}

// Draw one rich line with broadcast outline + soft drop shadow. align: 'center' | 'left'
function drawRichLine(ctx, segs, x, y, size, opts = {}) {
  const base = opts.font;
  let total = measureRich(ctx, segs, size, base);
  let scale = 1;
  const maxW = opts.maxW || 1760;
  if (total > maxW) { scale = maxW / total; }
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  let cx = opts.align === 'left' ? 0 : -total / 2;
  ctx.textBaseline = 'alphabetic';
  ctx.lineJoin = 'round';
  for (const s of segs) {
    ctx.font = segFont(s.k, size, base);
    const col = s.k === 'accent' ? (opts.accent || EBS.coral) : s.k === 'blue' ? EBS.blue : (opts.color || EBS.white);
    // soft shadow pass
    ctx.shadowColor = 'rgba(0,0,0,0.55)';
    ctx.shadowBlur = 10; ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 3;
    ctx.lineWidth = opts.strokeW || Math.max(4, size * 0.07);
    ctx.strokeStyle = opts.stroke || EBS.stroke;
    ctx.strokeText(s.t, cx, 0);
    ctx.shadowColor = 'transparent';
    ctx.fillStyle = col;
    ctx.fillText(s.t, cx, 0);
    s.x0 = x + (cx) * scale; s.x1 = x + (cx + s.w) * scale;
    cx += s.w;
  }
  ctx.restore();
  return { w: total * scale, scale };
}

// Yellow hand-drawn highlighter scribble under [accent] segments
function drawHighlighter(ctx, segs, y, p) {
  ctx.save();
  ctx.strokeStyle = 'rgba(244, 224, 77, 0.92)';
  ctx.lineCap = 'round';
  for (const s of segs) {
    if (s.k !== 'accent' || s.x0 === undefined) continue;
    const len = (s.x1 - s.x0) * p;
    for (let pass = 0; pass < 2; pass++) {
      ctx.lineWidth = pass === 0 ? 5 : 3;
      ctx.beginPath();
      const yy = y + 16 + pass * 7;
      ctx.moveTo(s.x0 - 6, yy + 2);
      const steps = 14;
      for (let i = 1; i <= steps; i++) {
        const xx = s.x0 - 6 + (len + 12) * (i / steps);
        ctx.lineTo(xx, yy + Math.sin(i * 1.7 + pass) * 2.2 - (i / steps) * 3);
      }
      ctx.stroke();
    }
  }
  ctx.restore();
}

// Handwritten neon-glow caption (NanumPen), slight italic, staggered 2 lines, left->right write-on
function drawHandCaption(ctx, lines, t, opts = {}) {
  const size = opts.size || 86;
  const glow = opts.glow === 'orange' ? EBS.glowOrange : EBS.glowBlue;
  const baseY = opts.y || (lines.length > 1 ? 905 : 975);
  const reveal = easeOutCubic(t / 0.6);
  ctx.save();
  ctx.font = '400 ' + size + 'px NanumPen';
  ctx.textBaseline = 'alphabetic';
  lines.forEach((ln, i) => {
    const w = ctx.measureText(ln).width;
    const stagger = lines.length > 1 ? (i === 0 ? -70 : 90) : 0;
    const x = (opts.x || 960) - w / 2 + stagger;
    const y = baseY + i * (size * 0.98);
    const lineReveal = clamp01((reveal * lines.length) - i);
    if (lineReveal <= 0) return;
    ctx.save();
    ctx.beginPath();
    ctx.rect(x - 30, y - size, (w + 60) * lineReveal, size * 1.4);
    ctx.clip();
    ctx.translate(x, y);
    ctx.transform(1, 0, -0.10, 1, 0, 0);
    ctx.shadowColor = glow; ctx.shadowBlur = 22;
    ctx.fillStyle = '#F4F2FF';
    ctx.fillText(ln, 0, 0);
    ctx.shadowBlur = 10;
    ctx.fillText(ln, 0, 0);
    ctx.shadowBlur = 0;
    ctx.lineWidth = 1.2; ctx.strokeStyle = 'rgba(40,30,120,0.55)';
    ctx.strokeText(ln, 0, 0);
    ctx.restore();
  });
  ctx.restore();
}

function drawTagLabel(ctx, text, x, y, opts = {}) {
  // EBS small label: white box + orange text (or inverse)
  ctx.save();
  ctx.font = '700 ' + (opts.size || 44) + 'px Gmarket';
  const w = ctx.measureText(text).width;
  const padX = 16, h = (opts.size || 44) + 22;
  const bx = opts.align === 'left' ? x : x - (w + padX * 2) / 2;
  ctx.fillStyle = opts.inverse ? EBS.tagOrange : '#FFFFFF';
  ctx.fillRect(bx, y - h + 10, w + padX * 2, h);
  ctx.fillStyle = opts.inverse ? '#FFFFFF' : EBS.tagOrange;
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(text, bx + padX, y - 4);
  ctx.restore();
  return { x: bx, w: w + padX * 2, h };
}

function drawEbsCaption(ctx, cap, t, dur) {
  if (!cap) return;
  const tIn = t - (cap.delay || 0);
  if (tIn < 0) return;
  const outA = (dur - t) < 0.12 ? clamp01((dur - t) / 0.12) : 1;
  ctx.save();
  ctx.globalAlpha = outA;
  const type = cap.type || 'main';
  if (type === 'main') {
    // Quick broadcast pop (0.14s fade + 3% settle)
    const p = easeOutCubic(tIn / 0.14);
    ctx.globalAlpha = outA * p;
    const lines = Array.isArray(cap.text) ? cap.text : [cap.text];
    const size = cap.size || (lines.length > 1 ? 80 : 90);
    const lh = size * 1.18;
    const y0 = 1000 - (lines.length - 1) * lh;
    let lastSegs = null, lastY = 0;
    lines.forEach((ln, i) => {
      const segs = parseRich(ln);
      const y = y0 + i * lh;
      ctx.save();
      const sc = 1.03 - 0.03 * p;
      ctx.translate(960, y); ctx.scale(sc, sc); ctx.translate(-960, -y);
      drawRichLine(ctx, segs, cap.align === 'left' ? 110 : 960, y, size, { align: cap.align });
      ctx.restore();
      lastSegs = segs; lastY = y;
      if (i === 0 && cap.tag) {
        const tw = measureRich(ctx, segs, size);
        const left = cap.align === 'left' ? 110 : 960 - Math.min(tw, 1760) / 2;
        drawTagLabel(ctx, cap.tag, left, y - size - 10, { align: 'left', size: Math.round(size * 0.5), inverse: cap.tagInverse });
      }
    });
    if (cap.highlight && lastSegs) drawHighlighter(ctx, lastSegs, lastY, easeOutCubic((tIn - 0.25) / 0.4));
  } else if (type === 'hand') {
    drawHandCaption(ctx, Array.isArray(cap.text) ? cap.text : [cap.text], tIn, { glow: cap.glow, size: cap.size, y: cap.y });
  } else if (type === 'q') {
    const p = easeOutCubic(tIn / 0.16);
    ctx.globalAlpha = outA * p;
    const y = 1000, x = 70, size = cap.size || 64;
    // Q badge
    ctx.save();
    ctx.lineWidth = 5; ctx.strokeStyle = '#FFFFFF'; ctx.fillStyle = 'rgba(20,20,20,0.75)';
    ctx.beginPath(); ctx.roundRect(x, y - size - 4, size + 14, size + 14, 14); ctx.fill(); ctx.stroke();
    ctx.font = '700 ' + size + 'px Gmarket'; ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center';
    ctx.fillText('Q', x + (size + 14) / 2, y + 2);
    ctx.restore();
    drawRichLine(ctx, parseRich(cap.text), x + size + 40, y, size, { align: 'left' });
  } else if (type === 'aside') {
    const p = easeOutCubic(tIn / 0.14);
    ctx.globalAlpha = outA * p;
    drawRichLine(ctx, parseRich(cap.text), 960, 1000, cap.size || 70, { font: '500 ' + (cap.size || 70) + 'px Gmarket', strokeW: 6.5 });
  } else if (type === 'quote') {
    const lines = Array.isArray(cap.text) ? cap.text : [cap.text];
    drawHandCaption(ctx, lines, tIn, { glow: cap.glow || 'none', size: cap.size || 80, y: cap.y });
    if (cap.source) {
      const p = easeOutCubic((tIn - 0.5) / 0.3);
      ctx.globalAlpha = outA * p;
      ctx.font = '400 40px NanumPen'; ctx.fillStyle = '#FFFFFF';
      ctx.shadowColor = 'rgba(0,0,0,0.8)'; ctx.shadowBlur = 8;
      ctx.textAlign = 'right';
      ctx.fillText('- ' + cap.source, 1500, (cap.y || 905) + lines.length * 80 + 10);
    }
  } else if (type === 'title2') {
    // line1 white medium, line2 huge orange heavy (「지구와 뗄 수 없는 / 태양계」)
    const p1 = easeOutCubic(tIn / 0.18);
    const p2 = easeOutBack((tIn - 0.12) / 0.32);
    const s1 = cap.size1 || 84, s2 = cap.size2 || 150;
    const cx = cap.x || 960;
    ctx.globalAlpha = outA * p1;
    drawRichLine(ctx, parseRich(cap.line1), cx, 1000 - s2 - 6, s1, { font: '500 ' + s1 + 'px Gmarket', strokeW: 5 });
    if (tIn > 0.12) {
      ctx.globalAlpha = outA;
      ctx.save();
      const sc = 0.7 + 0.3 * clamp01(p2) + (p2 > 1 ? (p2 - 1) : 0);
      ctx.translate(cx, 1000 - s2 * 0.35); ctx.scale(sc, sc); ctx.translate(-cx, -(1000 - s2 * 0.35));
      drawRichLine(ctx, parseRich(cap.line2), cx, 1000, s2, { font: '400 ' + s2 + 'px DoHyeon', color: cap.color2 || EBS.orange, accent: EBS.white, strokeW: 3, stroke: 'rgba(60,30,0,0.55)' });
      ctx.restore();
    }
  } else if (type === 'big') {
    // Heavy broadcast punch words with thick dark outline (「화산 활동 지진」)
    const p = easeOutBack(tIn / 0.28);
    const size = cap.size || 128;
    const x = cap.align === 'left' ? 90 : 960;
    ctx.save();
    const sc = 0.75 + 0.25 * clamp01(p) + (p > 1 ? (p - 1) * 0.6 : 0);
    ctx.translate(x, 990); ctx.scale(sc, sc); ctx.translate(-x, -990);
    drawRichLine(ctx, parseRich(cap.text), x, 990, size, { font: '400 ' + size + 'px DoHyeon', accent: EBS.orange, align: cap.align, strokeW: 10 });
    ctx.restore();
  }
  ctx.restore();
}

// Persistent program badge (top-left) + channel logo (top-right) + source credit (bottom-right)
function drawEbsChrome(ctx, t) {
  if (S.hideChrome) return;
  ctx.save();
  const x = 80, y = 70, h = 46;
  ctx.font = '700 28px Gmarket';
  const a = '우진토탈하우징', b = '설계·시공', c = S.program || '아이방';
  const wa = ctx.measureText(a).width + 36;
  const wb = ctx.measureText(b).width + 32;
  ctx.font = '500 22px Gmarket';
  const wc = ctx.measureText(c).width + 26;
  // thin orange bar above (book spine motif)
  ctx.fillStyle = EBS.tagOrange; ctx.fillRect(x + 70, y - 14, wa + wb - 90, 5);
  ctx.fillStyle = 'rgba(255,255,255,0.85)'; ctx.fillRect(x + 70, y - 14, 60, 5);
  // dark pill
  ctx.fillStyle = 'rgba(28,28,28,0.88)';
  ctx.beginPath(); ctx.roundRect(x, y, wa + 20, h, 23); ctx.fill();
  ctx.font = '700 28px Gmarket'; ctx.fillStyle = '#FFFFFF'; ctx.textBaseline = 'middle';
  ctx.fillText(a, x + 18, y + h / 2 + 2);
  // white pill overlapped
  ctx.fillStyle = '#FFFFFF';
  ctx.beginPath(); ctx.roundRect(x + wa, y + 2, wb, h - 4, 21); ctx.fill();
  ctx.fillStyle = '#1C1C1C';
  ctx.fillText(b, x + wa + 16, y + h / 2 + 2);
  // small gray pill
  ctx.fillStyle = 'rgba(110,110,110,0.92)';
  ctx.beginPath(); ctx.roundRect(x + wa + wb + 6, y + 7, wc, h - 14, 16); ctx.fill();
  ctx.font = '500 22px Gmarket'; ctx.fillStyle = '#FFFFFF';
  ctx.fillText(c, x + wa + wb + 19, y + h / 2 + 2);
  // chapter box (orange) under the badge
  if (S.chBadge) {
    ctx.font = '500 26px Gmarket';
    const wch = ctx.measureText(S.chBadge).width + 26;
    ctx.fillStyle = EBS.tagOrange;
    ctx.fillRect(x + 20, y + h + 6, wch, 40);
    ctx.fillStyle = '#FFFFFF';
    ctx.fillText(S.chBadge, x + 33, y + h + 28);
  }
  ctx.restore();
  // channel logo (top-right broadcast bug — 2026-12-28 new woojin interior design white/black logo, +50% larger!)
  if (IMGS.logoUrl) {
    const aspect = IMGS.logoUrl.width / Math.max(1, IMGS.logoUrl.height);
    const lh = Number(S.logoHeightPx || 104);
    const lw = lh * aspect;
    ctx.save();
    ctx.globalAlpha = 0.96;
    if (S.logoTone === 'black' || S.logoInvertWhite === false) {
      ctx.filter = 'drop-shadow(0px 1px 2px rgba(255,255,255,0.45))';
    } else {
      ctx.filter = 'drop-shadow(0px 2px 7px rgba(0,0,0,0.68))';
    }
    ctx.drawImage(IMGS.logoUrl, 1920 - 76 - lw, 32, lw, lh);
    ctx.restore();
  }
  // source credit
  if (S.source) {
    ctx.save();
    ctx.font = '500 20px Gmarket';
    const txt = '출처 : ' + S.source;
    const w = ctx.measureText(txt).width + 24;
    ctx.fillStyle = 'rgba(28,28,28,0.68)';
    ctx.beginPath(); ctx.roundRect(1920 - 70 - w, 1080 - 64, w, 34, 4); ctx.fill();
    ctx.fillStyle = '#EAEAEA'; ctx.textBaseline = 'middle';
    ctx.fillText(txt, 1920 - 70 - w + 12, 1080 - 46);
    ctx.restore();
  }
}

// EBS Picture-in-Picture reference frame (like sheet_15 @ 815s: rounded warm-orange border!)
function drawEbsPip(ctx, t) {
  if (!S.ebsPip || !IMGS.extraImageUrl) return;
  const pip = S.ebsPip;
  const t0 = pip.delaySec ?? 0.35;
  if (t < t0) return;
  const p = easeOutBack((t - t0) / 0.32);
  const w = pip.w || 520, h = pip.h || 320;
  const x = pip.x ?? 1300, y = pip.y ?? 175;
  ctx.save();
  ctx.globalAlpha = clamp01((t - t0) / 0.20);
  const sc = 0.88 + 0.12 * clamp01(p);
  ctx.translate(x + w / 2, y + h / 2); ctx.scale(sc, sc); ctx.translate(-(x + w / 2), -(y + h / 2));
  ctx.shadowColor = 'rgba(0,0,0,0.45)'; ctx.shadowBlur = 22; ctx.shadowOffsetY = 8;
  ctx.fillStyle = '#FFFFFF';
  ctx.beginPath(); ctx.roundRect(x - 6, y - 6, w + 12, h + 12, 18); ctx.fill();
  ctx.shadowColor = 'transparent';
  ctx.save();
  ctx.beginPath(); ctx.roundRect(x, y, w, h, 14); ctx.clip();
  drawCover(ctx, IMGS.extraImageUrl, x, y, w, h, 1.02, 0, 0, 0);
  ctx.restore();
  ctx.lineWidth = 6; ctx.strokeStyle = EBS.tagOrange;
  ctx.beginPath(); ctx.roundRect(x, y, w, h, 14); ctx.stroke();
  if (pip.label) {
    drawTagLabel(ctx, pip.label, x + 16, y + 48, { align: 'left', size: 24, inverse: true });
  }
  ctx.restore();
}

// AE Center Part-Title Overlay with Mask-Reveal In + Cinematic Dissolve Out (0.0s ~ 2.45s)
function drawEbsPartTitle(ctx, t, dur) {
  if (!S.ebsPartTitle) return;
  try {
    const pt = S.ebsPartTitle;
    const holdEnd = pt.holdEnd ?? 1.80;
    const outDur = pt.outDur ?? 0.65;
    const endT = holdEnd + outDur;
    if (t < 0 || t > endT) return;

    const inP = easeOutExpo(clamp01(t / 0.42));
    const outP = t > holdEnd ? easeInOutCubic(clamp01((t - holdEnd) / outDur)) : 0;
    const alpha = clamp01(inP) * (1 - outP);
    if (alpha <= 0.005) return;

    ctx.save();
    // 1) Soft cinematic radial scrim behind center title (dissolves out smoothly)
    ctx.globalAlpha = alpha * 0.68;
    const rad = ctx.createRadialGradient(960, 520, 120, 960, 520, 960);
    rad.addColorStop(0.0, 'rgba(12, 16, 24, 0.88)');
    rad.addColorStop(0.65, 'rgba(12, 16, 24, 0.56)');
    rad.addColorStop(1.0, 'rgba(12, 16, 24, 0.12)');
    ctx.fillStyle = rad;
    ctx.fillRect(0, 0, 1920, 1080);

    // 2) Dissolve zoom-out + slight vertical drift on exit
    const sc = (0.92 + 0.08 * inP) * (1.0 + 0.055 * outP);
    const shiftY = (1 - inP) * 28 - outP * 14;
    ctx.globalAlpha = alpha;
    ctx.translate(960, 520 + shiftY);
    ctx.scale(sc, sc);
    ctx.translate(-960, -520);

    // 3) Kicker orange pill badge (e.g. "신축 입주 후회 ①")
    if (pt.kicker) {
      ctx.font = '700 34px Gmarket';
      const kw = ctx.measureText(pt.kicker).width + 48;
      const kx = 960 - kw / 2;
      const ky = 398;
      ctx.fillStyle = EBS.tagOrange;
      ctx.beginPath();
      ctx.roundRect(kx, ky, kw, 56, 6);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pt.kicker, 960, ky + 29);
    }

    // 4) Main title with AE Slide-Up Clip Mask Reveal + crisp broadcast shadow
    const mainTxt = String(pt.title || '');
    ctx.save();
    ctx.beginPath();
    ctx.rect(120, 470, 1680, 108);
    ctx.clip();
    const maskOffset = (1 - easeOutExpo(clamp01((t - 0.06) / 0.38))) * 88;
    ctx.font = '700 72px Gmarket';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.shadowColor = 'rgba(0,0,0,0.65)';
    ctx.shadowBlur = 18;
    ctx.fillStyle = '#FFFFFF';
    ctx.fillText(mainTxt, 960, 524 + maskOffset);
    ctx.restore();

    // 5) Animated AE accent bar draw-on (center-out expansion)
    const barP = easeOutExpo(clamp01((t - 0.14) / 0.40));
    const barW = 460 * barP;
    ctx.fillStyle = '#FFA41B';
    ctx.fillRect(960 - barW / 2, 586, barW, 6);

    // 6) Subtitle line
    if (pt.sub) {
      const subP = clamp01((t - 0.22) / 0.28);
      ctx.globalAlpha = alpha * subP;
      ctx.font = '500 32px Gmarket';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = '#F2F0EB';
      ctx.shadowColor = 'rgba(0,0,0,0.65)';
      ctx.shadowBlur = 10;
      ctx.fillText(pt.sub, 960, 636);
    }

    ctx.restore();
  } catch (e) {
    try { ctx.restore(); } catch (_) {}
  }
}

// EBS Broadcast Callout (warm flat white/orange tag + clean pointer line — ZERO AI neon glass!)
function drawEbsCallout(ctx, t) {
  if (!S.ebsCallout) return;
  try {
    const c = S.ebsCallout;
    const t0 = c.delaySec ?? 0.42;
    if (t < t0) return;
    const lt = t - t0;
    const pLine = easeOutExpo(lt / 0.32);
    const pBox = easeOutBack((lt - 0.14) / 0.28);
    // Permanent fallback: never throw if target/labelPos/title are passed as x/y/label!
    const target = Array.isArray(c.target) ? c.target : [Number(c.x ?? 50) * 19.2, Number(c.y ?? 35) * 10.8];
    const [tx, ty] = target;
    const labelPos = Array.isArray(c.labelPos)
      ? c.labelPos
      : [tx > 960 ? Math.max(160, tx - 180) : Math.min(1760, tx + 180), Math.max(200, Math.min(760, ty - 70))];
    const [lx, ly] = labelPos;
    const title = String(c.title || c.label || '').trim();
    if (!title) return;
    const cx = tx + (lx - tx) * pLine;
    const cy = ty + (ly - ty) * pLine;
    ctx.save();
    // Clean white pointer line + warm orange target dot
    ctx.shadowColor = 'rgba(0,0,0,0.55)'; ctx.shadowBlur = 6;
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3.5;
    ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(cx, cy); ctx.stroke();
    ctx.fillStyle = EBS.tagOrange;
    ctx.beginPath(); ctx.arc(tx, ty, 8, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3; ctx.stroke();
    if (lt > 0.14) {
      ctx.globalAlpha = clamp01((lt - 0.14) / 0.16);
      const sc = 0.88 + 0.12 * clamp01(pBox);
      ctx.translate(lx, ly); ctx.scale(sc, sc); ctx.translate(-lx, -ly);
      const align = lx >= tx ? 'left' : 'right';
      ctx.font = '700 30px Gmarket';
      const tw = ctx.measureText(title).width + 36;
      const bx = align === 'left' ? lx : lx - tw;
      const by = ly - 28;
      ctx.fillStyle = c.inverse ? EBS.tagOrange : '#FFFFFF';
      ctx.beginPath(); ctx.roundRect(bx, by, tw, 54, 6); ctx.fill();
      ctx.shadowColor = 'transparent';
      ctx.fillStyle = c.inverse ? '#FFFFFF' : '#1E1E1E';
      ctx.textBaseline = 'middle';
      ctx.fillText(title, bx + 18, by + 29);
      if (c.sub) {
        ctx.font = '500 20px Gmarket';
        const sw = ctx.measureText(c.sub).width + 24;
        const sbx = align === 'left' ? bx : bx + tw - sw;
        ctx.fillStyle = 'rgba(28,28,28,0.82)';
        ctx.beginPath(); ctx.roundRect(sbx, by + 58, sw, 34, 4); ctx.fill();
        ctx.fillStyle = '#FFFFFF';
        ctx.fillText(c.sub, sbx + 12, by + 76);
      }
    }
    ctx.restore();
  } catch (e) {
    // Never allow a callout error to suppress drawEbsCaption!
    try { ctx.restore(); } catch (_) {}
  }
}

// Draw glowing cyan/warm-white architectural laser beam + particles
function drawLaserBeam(ctx, x, tiltDx, t, intensity = 1.0) {
  if (intensity <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = intensity;
  // Wide soft cyan aura
  const grad = ctx.createLinearGradient(x - 75, 0, x + 75, 0);
  grad.addColorStop(0.0, 'rgba(56, 189, 248, 0)');
  grad.addColorStop(0.35, 'rgba(56, 189, 248, 0.22)');
  grad.addColorStop(0.49, 'rgba(224, 247, 255, 0.92)');
  grad.addColorStop(0.51, 'rgba(255, 250, 235, 0.98)');
  grad.addColorStop(0.65, 'rgba(245, 158, 11, 0.18)');
  grad.addColorStop(1.0, 'rgba(245, 158, 11, 0)');

  ctx.beginPath();
  ctx.moveTo(x + tiltDx - 75, 0);
  ctx.lineTo(x + tiltDx + 75, 0);
  ctx.lineTo(x - tiltDx + 75, 1080);
  ctx.lineTo(x - tiltDx - 75, 1080);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  // Razor-sharp core line
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.96)';
  ctx.lineWidth = 3.2;
  ctx.shadowColor = '#38BDF8';
  ctx.shadowBlur = 18;
  ctx.beginPath();
  ctx.moveTo(x + tiltDx, 0);
  ctx.lineTo(x - tiltDx, 1080);
  ctx.stroke();

  // Micro architectural scan particles trailing behind the beam
  ctx.shadowBlur = 8;
  for (let i = 0; i < 28; i++) {
    const py = prand(i * 3.1 + 1) * 1080;
    const frac = py / 1080;
    const bx = x + tiltDx * (1 - 2 * frac);
    const drift = (prand(i * 7.3 + Math.floor(t * 15) * 0.05) - 0.15) * 65;
    const px = bx - Math.abs(drift) * 0.9;
    const rad = 1.2 + prand(i * 5.7) * 2.6;
    ctx.fillStyle = i % 3 === 0 ? 'rgba(245, 158, 11, 0.85)' : 'rgba(186, 230, 253, 0.85)';
    ctx.beginPath();
    ctx.arc(px, py, rad, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

// Cinematic Whip-Pan / Zoom-Through Motion Blur + Anamorphic Light Leak transitions
function drawTransitionFX(ctx, t, dur) {
  // Transition IN (first 0.30s)
  if (S.transIn && t < 0.32) {
    const p = 1 - easeOutExpo(t / 0.32); // 1 -> 0
    if (S.transIn === 'whip_left' || S.transIn === 'whip_right') {
      const dir = S.transIn === 'whip_left' ? -1 : 1;
      // Subtle directional light streak + speed lines
      ctx.save();
      ctx.globalAlpha = p * 0.55;
      const g = ctx.createLinearGradient(0, 0, 1920, 0);
      g.addColorStop(0, 'rgba(15, 23, 42, 0.7)');
      g.addColorStop(0.5, 'rgba(255, 255, 255, 0.25)');
      g.addColorStop(1, 'rgba(15, 23, 42, 0.7)');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 1920, 1080);
      ctx.strokeStyle = 'rgba(226, 242, 255, 0.38)';
      for (let i = 0; i < 16; i++) {
        const y = (i + 0.5) * 68;
        ctx.lineWidth = 2 + (i % 3) * 2;
        ctx.beginPath();
        ctx.moveTo(960 + dir * (1 - p) * 600 - 420, y);
        ctx.lineTo(960 + dir * (1 - p) * 600 + 420, y);
        ctx.stroke();
      }
      ctx.restore();
    } else if (S.transIn === 'zoom_blur') {
      ctx.save();
      ctx.globalAlpha = p * 0.38;
      const rg = ctx.createRadialGradient(960, 540, 220, 960, 540, 1100);
      rg.addColorStop(0, 'rgba(255,255,255,0)');
      rg.addColorStop(1, 'rgba(10, 16, 28, 0.85)');
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, 1920, 1080);
      ctx.restore();
    } else if (S.transIn === 'light_leak') {
      ctx.save();
      const leakAlpha = Math.sin(clamp01(t / 0.32) * Math.PI) * 0.42;
      const lg = ctx.createRadialGradient(1520 - t * 900, 320, 40, 1400 - t * 900, 420, 950);
      lg.addColorStop(0, 'rgba(255, 214, 153, ' + leakAlpha.toFixed(3) + ')');
      lg.addColorStop(0.45, 'rgba(245, 158, 11, ' + (leakAlpha * 0.45).toFixed(3) + ')');
      lg.addColorStop(1, 'rgba(245, 158, 11, 0)');
      ctx.globalCompositeOperation = 'screen';
      ctx.fillStyle = lg;
      ctx.fillRect(0, 0, 1920, 1080);
      ctx.restore();
    }
  }

  // Transition OUT (last 0.28s)
  const rem = dur - t;
  if (S.transOut && rem < 0.28) {
    const p = 1 - clamp01(rem / 0.28); // 0 -> 1
    if (S.transOut === 'light_leak') {
      ctx.save();
      ctx.globalCompositeOperation = 'screen';
      const a = Math.sin(p * Math.PI) * 0.38;
      const lg = ctx.createLinearGradient(0, 0, 1920, 1080);
      lg.addColorStop(0, 'rgba(255, 220, 160, 0)');
      lg.addColorStop(0.55, 'rgba(255, 200, 120, ' + a.toFixed(3) + ')');
      lg.addColorStop(1, 'rgba(56, 189, 248, ' + (a * 0.5).toFixed(3) + ')');
      ctx.fillStyle = lg;
      ctx.fillRect(0, 0, 1920, 1080);
      ctx.restore();
    } else if (S.transOut === 'fade_dark') {
      ctx.save();
      ctx.fillStyle = 'rgba(8, 12, 20, ' + (easeInOutCubic(p) * 0.92).toFixed(3) + ')';
      ctx.fillRect(0, 0, 1920, 1080);
      ctx.restore();
    }
  }
}

function escapeXml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// Build SVG Architectural HUD (Callouts, Dimension Lines, Chapter Progress Bar, Subtitles)
function renderSvgHud(t, dur) {
  const parts = [];
  const defs = [];
  defs.push(\`
    <filter id="softGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="textShadow" x="-10%" y="-20%" width="120%" height="140%">
      <feDropShadow dx="0" dy="3" stdDeviation="6" flood-color="#000000" flood-opacity="0.72"/>
    </filter>
  \`);

  // 1) Ultra-slim Chapter Progress HUD (01~05) — top-right luxury minimal bar (skip on bumper/endcard)
  if (!S.hideChrome) {
    const chNum = parseInt(S.ch || '1', 10);
    const globalProg = clamp01(((S.sceneStartGlobal || 0) + t) / (S.totalVideoSec || 180));
    const chapters = ['01', '02', '03', '04', '05'];
    // Top-left minimal subtle architectural watermark
    parts.push(\`
      <g opacity="0.88" filter="url(#textShadow)">
        <rect x="44" y="34" width="3" height="22" fill="#38BDF8"/>
        <text x="58" y="51" font-family="Inter, Pretendard" font-weight="700" font-size="16" letter-spacing="2.2" fill="#F8FAFC">WOOJIN</text>
        <text x="140" y="51" font-family="Pretendard" font-weight="400" font-size="14" letter-spacing="0.8" fill="rgba(226,232,240,0.78)">\${escapeXml(S.chLabel || '')}</text>
      </g>
    \`);
    // Top-right 01~05 slim chapter progress indicator
    const px = 1580, py = 36, pw = 296;
    parts.push(\`<g opacity="0.92">\`);
    parts.push(\`<rect x="\${px}" y="\${py - 10}" width="\${pw}" height="40" rx="4" fill="rgba(11,15,25,0.52)" stroke="rgba(255,255,255,0.14)" stroke-width="1"/>\`);
    chapters.forEach((lbl, idx) => {
      const cx = px + 28 + idx * 60;
      const active = (idx + 1) === chNum;
      const past = (idx + 1) < chNum;
      const col = active ? '#38BDF8' : (past ? 'rgba(248,250,252,0.75)' : 'rgba(148,163,184,0.45)');
      parts.push(\`<text x="\${cx}" y="\${py + 12}" text-anchor="middle" font-family="Inter" font-weight="\${active ? 900 : 700}" font-size="13" letter-spacing="1" fill="\${col}">\${lbl}</text>\`);
    });
    // Bottom hairline progress track inside HUD pill
    parts.push(\`<rect x="\${px + 14}" y="\${py + 21}" width="\${pw - 28}" height="2.5" rx="1" fill="rgba(255,255,255,0.16)"/>\`);
    parts.push(\`<rect x="\${px + 14}" y="\${py + 21}" width="\${((pw - 28) * globalProg).toFixed(1)}" height="2.5" rx="1" fill="#38BDF8"/>\`);
    parts.push(\`</g>\`);
  }

  // 2) Animated Architectural SVG Draw-On Callout (ONLY on 7~9 designated scenes, 0.40s Ease-Out Expo)
  if (S.hudCallout) {
    const c = S.hudCallout;
    const t0 = c.delaySec ?? 0.42;
    if (t >= t0) {
      const lt = t - t0;
      const pDot = easeOutBack(lt / 0.16);
      const pLine = easeOutExpo((lt - 0.08) / 0.34);
      const pBox = easeOutExpo((lt - 0.24) / 0.26);
      const pulseR = 11 + Math.sin(lt * 7.0) * 3.5;
      const accent = c.accent || '#38BDF8';
      const [tx, ty] = c.target;
      const [mx, my] = c.elbow;
      const [lx, ly] = c.labelPos;
      const len1 = Math.hypot(mx - tx, my - ty);
      const len2 = Math.hypot(lx - mx, ly - my);
      const totalLen = len1 + len2;
      const dashOff = Math.max(0, totalLen * (1 - pLine));
      const boxW = c.boxW || 310;
      const boxH = c.sub ? 66 : 44;
      const boxX = lx >= mx ? lx : lx - boxW;
      const boxY = ly - boxH / 2;

      parts.push(\`
        <g>
          <circle cx="\${tx}" cy="\${ty}" r="\${(pulseR * clamp01(pDot)).toFixed(1)}" fill="none" stroke="\${accent}" stroke-width="2" opacity="\${(0.55 * clamp01(pDot)).toFixed(2)}" filter="url(#softGlow)"/>
          <circle cx="\${tx}" cy="\${ty}" r="\${(5.5 * clamp01(pDot)).toFixed(1)}" fill="#FFFFFF" stroke="\${accent}" stroke-width="2.5"/>
          <polyline points="\${tx},\${ty} \${mx},\${my} \${lx},\${ly}" fill="none" stroke="\${accent}" stroke-width="2.2"
            stroke-dasharray="\${totalLen.toFixed(1)}" stroke-dashoffset="\${dashOff.toFixed(1)}" filter="url(#softGlow)"/>
          <g opacity="\${pBox.toFixed(3)}" transform="translate(\${((1 - pBox) * (lx >= mx ? 18 : -18)).toFixed(1)}, 0)">
            <rect x="\${boxX}" y="\${boxY}" width="\${boxW}" height="\${boxH}" rx="4" fill="rgba(11,15,25,0.84)" stroke="\${accent}" stroke-width="1.3"/>
            <rect x="\${boxX}" y="\${boxY}" width="4" height="\${boxH}" fill="\${accent}"/>
            <text x="\${boxX + 18}" y="\${boxY + (c.sub ? 28 : 28)}" font-family="Pretendard" font-weight="700" font-size="21" fill="#FFFFFF">\${escapeXml(c.title)}</text>
            \${c.sub ? \`<text x="\${boxX + 18}" y="\${boxY + 52}" font-family="Pretendard" font-weight="400" font-size="15" fill="#CBD5E1">\${escapeXml(c.sub)}</text>\` : ''}
          </g>
        </g>
      \`);
    }
  }

  // 3) AE Laser 1mm Architectural Dimension Line Overlay (CH 02 STEP 2 & CH 04 0mm gap)
  if (S.dimensionLines && S.dimensionLines.length) {
    S.dimensionLines.forEach((d, idx) => {
      const dt0 = (d.delaySec ?? 0.35) + idx * 0.22;
      if (t < dt0) return;
      const p = easeOutExpo((t - dt0) / 0.45);
      const [x1, y1] = d.p1;
      const [x2, y2] = d.p2;
      const curX = x1 + (x2 - x1) * p;
      const curY = y1 + (y2 - y1) * p;
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      const ang = Math.atan2(y2 - y1, x2 - x1);
      const nx = -Math.sin(ang) * 14, ny = Math.cos(ang) * 14;
      const accent = d.accent || '#38BDF8';
      parts.push(\`
        <g filter="url(#softGlow)">
          <line x1="\${x1}" y1="\${y1}" x2="\${curX.toFixed(1)}" y2="\${curY.toFixed(1)}" stroke="\${accent}" stroke-width="2.2" stroke-dasharray="6 4"/>
          <line x1="\${(x1-nx).toFixed(1)}" y1="\${(y1-ny).toFixed(1)}" x2="\${(x1+nx).toFixed(1)}" y2="\${(y1+ny).toFixed(1)}" stroke="#FFFFFF" stroke-width="2.2"/>
          \${p > 0.85 ? \`<line x1="\${(x2-nx).toFixed(1)}" y1="\${(y2-ny).toFixed(1)}" x2="\${(x2+nx).toFixed(1)}" y2="\${(y2+ny).toFixed(1)}" stroke="#FFFFFF" stroke-width="2.2"/>\` : ''}
          <g opacity="\${easeOutExpo((p - 0.35) / 0.65).toFixed(3)}">
            <rect x="\${mx - 92}" y="\${my - 20}" width="184" height="36" rx="3" fill="rgba(11,15,25,0.88)" stroke="\${accent}" stroke-width="1.2"/>
            <text x="\${mx}" y="\${my + 5}" text-anchor="middle" font-family="Inter, Pretendard" font-weight="700" font-size="18" fill="#FFFFFF">\${escapeXml(d.label)}</text>
          </g>
        </g>
      \`);
    });
  }

  // 4) Rolling Numeric HUD Counter (e.g., 1mm / 100% / 3년 A/S / STEP badge)
  if (S.stepBadge) {
    const sb = S.stepBadge;
    const p = easeOutExpo(t / 0.45);
    const clipY = (1 - p) * 56;
    parts.push(\`
      <g transform="translate(64, 118)" opacity="\${p.toFixed(3)}">
        <rect x="0" y="0" width="\${sb.w || 390}" height="74" rx="4" fill="rgba(11,15,25,0.82)" stroke="rgba(56,189,248,0.65)" stroke-width="1.2"/>
        <rect x="0" y="0" width="5" height="74" fill="#38BDF8"/>
        <text x="22" y="\${29 + clipY * 0.3}" font-family="Inter" font-weight="900" font-size="14" letter-spacing="2.4" fill="#38BDF8">\${escapeXml(sb.kicker)}</text>
        <text x="22" y="\${58 + clipY * 0.4}" font-family="Pretendard" font-weight="700" font-size="24" fill="#FFFFFF">\${escapeXml(sb.title)}</text>
      </g>
    \`);
  }

  // 5) Rolling Counter Strip (CH 03 E0 / 3년 A/S)
  if (S.rollingMetrics) {
    const p = easeOutExpo((t - 0.25) / 0.75);
    const items = S.rollingMetrics;
    const cardW = 300, gap = 28;
    const totalW = items.length * cardW + (items.length - 1) * gap;
    const sx = (1920 - totalW) / 2;
    const sy = 152;
    items.forEach((m, idx) => {
      const mp = easeOutExpo((t - 0.22 - idx * 0.14) / 0.60);
      const x = sx + idx * (cardW + gap);
      const dy = (1 - mp) * 32;
      let valStr = m.staticVal || '';
      if (typeof m.targetNum === 'number') {
        const cur = Math.round(m.targetNum * mp);
        valStr = (m.prefix || '') + cur + (m.suffix || '');
      }
      parts.push(\`
        <g transform="translate(\${x}, \${(sy + dy).toFixed(1)})" opacity="\${mp.toFixed(3)}">
          <rect x="0" y="0" width="\${cardW}" height="128" rx="6" fill="rgba(11,15,25,0.86)" stroke="rgba(255,255,255,0.18)" stroke-width="1.2"/>
          <rect x="0" y="0" width="\${cardW}" height="3" fill="\${m.accent || '#38BDF8'}"/>
          <text x="\${cardW/2}" y="68" text-anchor="middle" font-family="Inter, Pretendard" font-weight="900" font-size="44" fill="\${m.accent || '#38BDF8'}">\${escapeXml(valStr)}</text>
          <text x="\${cardW/2}" y="104" text-anchor="middle" font-family="Pretendard" font-weight="700" font-size="18" fill="#E2E8F0">\${escapeXml(m.label)}</text>
        </g>
      \`);
    });
  }

  // 6) Luxury Editorial Subtitle Bar (Bottom center, Pretendard Bold 1~2 lines, ~22 chars/line, zero overlap!)
  if (S.subtitle && !S.hideSubtitle) {
    const lines = Array.isArray(S.subtitle) ? S.subtitle : String(S.subtitle).split('\\n');
    const subIn = easeOutExpo(t / 0.22);
    const subOut = (dur - t) < 0.14 ? clamp01((dur - t) / 0.14) : 1;
    const alpha = subIn * subOut;
    const dy = (1 - subIn) * 14;
    const fontSize = 35;
    const lineH = 48;
    const maxChars = Math.max(...lines.map((l) => l.length));
    const boxW = Math.min(1480, Math.max(420, maxChars * 31 + 88));
    const boxH = lines.length * lineH + 28;
    const boxX = (1920 - boxW) / 2;
    const boxY = 1080 - boxH - 46;

    parts.push(\`
      <g opacity="\${alpha.toFixed(3)}" transform="translate(0, \${dy.toFixed(1)})">
        <rect x="\${boxX.toFixed(1)}" y="\${boxY.toFixed(1)}" width="\${boxW.toFixed(1)}" height="\${boxH.toFixed(1)}" rx="6"
          fill="rgba(10, 14, 22, 0.78)" stroke="rgba(255, 255, 255, 0.13)" stroke-width="1"/>
        \${lines.map((ln, idx) => \`
          <text x="960" y="\${(boxY + 14 + fontSize + idx * lineH).toFixed(1)}" text-anchor="middle"
            font-family="Pretendard" font-weight="700" font-size="\${fontSize}" letter-spacing="-0.3" fill="#FFFFFF" filter="url(#textShadow)">\${escapeXml(ln)}</text>
        \`).join('')}
      </g>
    \`);
  }

  svg.innerHTML = '<defs>' + defs.join('') + '</defs>' + parts.join('');
}

// ============================================================================
// Main Per-Frame AE Render Dispatcher
// ============================================================================
window.__renderFrame = (frameIdx, totalFrames, fps) => {
  const t = frameIdx / fps;
  const dur = totalFrames / fps;
  const u = clamp01(t / Math.max(0.001, dur));
  ctx.clearRect(0, 0, 1920, 1080);
  dom.innerHTML = '';

  const mode = S.fxType || 'parallax';

  if (mode === 'overlay_video') {
    // Transparent canvas over 4K video — only render optional light leak / whip edge & SVG HUD
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'scan_wipe_video') {
    // AE Laser Scanline Blueprint-to-Real 4K VIDEO Wipe!
    // Draws blueprint matte on left/unscanned side, clears to ALPHA=0 behind laser so real 4K video shines through!
    const scanStart = S.scanStartSec ?? 0.25;
    const scanDur = S.scanDurSec ?? 1.95;
    const sp = easeInOutCubic((t - scanStart) / scanDur);
    const tilt = 110;
    const scanX = -140 + (1920 + 280) * sp;

    if (sp < 0.999 && IMGS.blueprintUrl) {
      ctx.save();
      // Keep blueprint ONLY to the RIGHT of the sweeping laser (revealing real 4K video left->right)
      ctx.beginPath();
      ctx.moveTo(scanX + tilt, 0);
      ctx.lineTo(1920, 0);
      ctx.lineTo(1920, 1080);
      ctx.lineTo(scanX - tilt, 1080);
      ctx.closePath();
      ctx.clip();
      drawCover(ctx, IMGS.blueprintUrl, 0, 0, 1920, 1080, 1.0, 0, 0, 0);
      // Subtle scanning CAD horizontal micro-grid shimmer over blueprint
      ctx.fillStyle = 'rgba(56, 189, 248, 0.045)';
      for (let gy = 0; gy < 1080; gy += 48) {
        ctx.fillRect(0, gy, 1920, 1);
      }
      ctx.restore();
    }
    const beamIntensity = t < scanStart ? clamp01(t / scanStart) : (sp < 0.98 ? 1.0 : Math.max(0, (1.0 - sp) * 50));
    drawLaserBeam(ctx, scanX, tilt, t, beamIntensity);
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'scan_wipe_image') {
    // AE Laser Scanline Blueprint-to-Real IMAGE Wipe (e.g. Changwon Full-Wall!)
    const scale = 1.0 + 0.045 * easeOutCubic(u);
    const panX = -16 * u;
    drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, scale, panX, 0, 0);

    const scanStart = S.scanStartSec ?? 0.30;
    const scanDur = S.scanDurSec ?? 2.20;
    const sp = easeInOutCubic((t - scanStart) / scanDur);
    const tilt = 100;
    const scanX = -140 + (1920 + 280) * sp;
    if (sp < 0.999 && IMGS.blueprintUrl) {
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(scanX + tilt, 0);
      ctx.lineTo(1920, 0);
      ctx.lineTo(1920, 1080);
      ctx.lineTo(scanX - tilt, 1080);
      ctx.closePath();
      ctx.clip();
      drawCover(ctx, IMGS.blueprintUrl, 0, 0, 1920, 1080, scale, panX, 0, 0);
      ctx.restore();
    }
    const beamIntensity = sp < 0.98 ? 1.0 : Math.max(0, (1.0 - sp) * 50);
    drawLaserBeam(ctx, scanX, tilt, t, beamIntensity);
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'slider_wipe') {
    // Interactive AE Slider Wipe (Before<->After / 3D<->Real)
    const scale = 1.0 + 0.035 * u;
    // Draw RIGHT (After / Real) full canvas
    drawCover(ctx, IMGS.rightImageUrl, 0, 0, 1920, 1080, scale, 0, 0, 0);
    // Sweep handle smoothly from 82% -> 18% -> settle around 34% (or sweep 85% -> 12%)
    let splitFrac;
    if (u < 0.14) splitFrac = 0.80;
    else if (u < 0.72) splitFrac = 0.80 - 0.66 * easeInOutCubic((u - 0.14) / 0.58);
    else splitFrac = 0.14 + 0.12 * easeInOutCubic((u - 0.72) / 0.28);
    const sx = Math.round(1920 * splitFrac);

    // Draw LEFT (Before / 3D) clipped to [0, sx]
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, sx, 1080);
    ctx.clip();
    drawCover(ctx, IMGS.leftImageUrl, 0, 0, 1920, 1080, scale, 0, 0, 0);
    ctx.restore();

    // Sleek architectural vertical handle bar + glowing center knob
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,0.65)';
    ctx.shadowBlur = 16;
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(sx - 2, 0, 4, 1080);
    // Center circular drag handle
    ctx.beginPath();
    ctx.arc(sx, 500, 30, 0, Math.PI * 2);
    ctx.fillStyle = '#0F172A';
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = '#38BDF8';
    ctx.stroke();
    // Left/Right chevron arrows inside knob
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '900 22px Inter';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('◀ ▶', sx, 501);
    ctx.restore();

    // Minimal glass corner labels (Left vs Right)
    const drawTag = (x, text, accent) => {
      ctx.save();
      ctx.font = '700 20px Pretendard';
      const tw = ctx.measureText(text).width + 44;
      const rx = x < 960 ? x : x - tw;
      ctx.fillStyle = 'rgba(11,15,25,0.82)';
      ctx.strokeStyle = accent;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(rx, 114, tw, 44, 4);
      ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, rx + tw / 2, 137);
      ctx.restore();
    };
    if (sx > 280) drawTag(56, S.leftLabel || 'BEFORE', '#F59E0B');
    if (sx < 1640) drawTag(1864, S.rightLabel || 'AFTER', '#38BDF8');
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'kinetic_hook') {
    // 1.2s high-impact Cold-Open Hook: real photo with punch zoom-blur + mask-reveal giant kinetic type
    const p = easeOutExpo(u);
    const scale = 1.18 - 0.12 * p;
    ctx.save();
    if (u < 0.25) ctx.filter = 'blur(' + ((1 - u / 0.25) * 6).toFixed(1) + 'px) brightness(0.68)';
    else ctx.filter = 'brightness(0.62)';
    drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, scale, 0, 0, (1 - p) * (S.tiltDir || 1.4));
    ctx.restore();
    // Architectural vignette
    const vg = ctx.createRadialGradient(960, 540, 200, 960, 540, 1100);
    vg.addColorStop(0, 'rgba(8,12,20,0.18)');
    vg.addColorStop(1, 'rgba(8,12,20,0.82)');
    ctx.fillStyle = vg;
    ctx.fillRect(0, 0, 1920, 1080);

    // Mask-reveal slide-up giant kinetic title
    const tp = easeOutExpo(t / 0.34);
    const track = 2 + 10 * p;
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 410, 1920, 210);
    ctx.clip();
    ctx.font = '900 132px NotoKR, Pretendard';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#FFFFFF';
    ctx.shadowColor = 'rgba(0,0,0,0.65)';
    ctx.shadowBlur = 24;
    ctx.fillText(S.hookWord || '', 960, 520 + (1 - tp) * 140);
    ctx.restore();
    // Accent hairline draw-on beneath word
    const lw = 220 * easeOutExpo((t - 0.12) / 0.35);
    ctx.fillStyle = '#F59E0B';
    ctx.fillRect(960 - lw / 2, 622, lw, 5);
  }
  else if (mode === 'title_bumper') {
    // 1.8s Luxury Architectural Brand Bumper: 우진토탈하우징 · DESIGN SYSTEM
    ctx.fillStyle = '#090D16';
    ctx.fillRect(0, 0, 1920, 1080);
    // Animated subtle CAD architectural grid drawing in
    const gp = easeOutExpo(t / 0.75);
    ctx.save();
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.10)';
    ctx.lineWidth = 1;
    for (let x = 120; x < 1920; x += 120) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1080 * gp); ctx.stroke();
    }
    for (let y = 120; y < 1080; y += 120) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1920 * gp, y); ctx.stroke();
    }
    // Center precision architectural frame draw-on
    const fp = easeOutExpo((t - 0.08) / 0.55);
    ctx.strokeStyle = 'rgba(255,255,255,0.22)';
    ctx.lineWidth = 1.5;
    ctx.strokeRect(960 - 520 * fp, 540 - 150 * fp, 1040 * fp, 300 * fp);
    ctx.restore();

    // Slide-up mask reveal: Kicker + Main Title + Sub
    const p1 = easeOutExpo((t - 0.10) / 0.45);
    const p2 = easeOutExpo((t - 0.24) / 0.50);
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 420, 1920, 110); ctx.clip();
    ctx.font = '900 72px NotoKR, Pretendard';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#FFFFFF';
    ctx.fillText('우진토탈하우징', 960, 478 + (1 - p1) * 90);
    ctx.restore();

    ctx.save();
    ctx.beginPath(); ctx.rect(0, 535, 1920, 80); ctx.clip();
    ctx.font = '700 32px Inter, Pretendard';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#38BDF8';
    ctx.fillText('WOOJIN DESIGN · BUILD SYSTEM', 960, 574 + (1 - p2) * 70);
    ctx.restore();

    // Thin center horizontal line sweep
    const sw = 360 * p2;
    ctx.fillStyle = '#F59E0B';
    ctx.fillRect(960 - sw / 2, 532, sw, 2.5);
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'checkcard_3') {
    // CH 04 AE Motion Graphic Checkcard (3 architectural checklist items snapping in sequentially)
    // Soft darkened background of real site photo
    ctx.save();
    ctx.filter = 'blur(12px) brightness(0.32)';
    drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, 1.08 + 0.03 * u, 0, 0, 0);
    ctx.restore();
    // Subtle dark blueprint grid
    ctx.strokeStyle = 'rgba(56,189,248,0.08)';
    for (let x = 0; x < 1920; x += 96) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1080); ctx.stroke(); }

    const headP = easeOutExpo(t / 0.45);
    ctx.save();
    ctx.globalAlpha = headP;
    ctx.font = '700 18px Inter'; ctx.fillStyle = '#38BDF8'; ctx.textAlign = 'center';
    ctx.fillText('PRE-CONSTRUCTION CHECKLIST', 960, 178 + (1 - headP) * 20);
    ctx.font = '900 46px NotoKR, Pretendard'; ctx.fillStyle = '#FFFFFF';
    ctx.fillText('착공 전 반드시 확인해야 할 3가지 기준', 960, 236 + (1 - headP) * 24);
    ctx.restore();

    const cards = S.checkItems || [
      { num: '01', title: '도배 · 마루 · 가구 공정 순서', desc: '선후 공정이 꼬이면 몰딩·벽지 손상과 틈새가 발생합니다' },
      { num: '02', title: '창문 · 에어컨 배관 간섭 체크', desc: '개폐 반경과 배관 라인을 착공 전 3D 도면에 선반영합니다' },
      { num: '03', title: '벽체 수직·수평 오차 정밀 보정', desc: '구축 아파트 벽 기울기까지 1mm 단위로 맞춰 0mm 밀착 마감합니다' },
    ];
    cards.forEach((c, i) => {
      const cp = easeOutExpo((t - 0.35 - i * 1.15) / 0.55);
      const cx = 180 + i * 535;
      const cy = 320 + (1 - cp) * 48;
      ctx.save();
      ctx.globalAlpha = cp;
      ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
      ctx.strokeStyle = i === 0 ? '#38BDF8' : (i === 1 ? '#F59E0B' : '#34D399');
      ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.roundRect(cx, cy, 490, 410, 8); ctx.fill(); ctx.stroke();
      // Top accent strip
      ctx.fillStyle = ctx.strokeStyle;
      ctx.fillRect(cx, cy, 490, 5);
      // Number badge
      ctx.font = '900 62px Inter'; ctx.fillStyle = ctx.strokeStyle; ctx.textAlign = 'left';
      ctx.fillText(c.num, cx + 36, cy + 94);
      // Title
      ctx.font = '700 28px Pretendard'; ctx.fillStyle = '#FFFFFF';
      ctx.fillText(c.title, cx + 36, cy + 168);
      // Divider
      ctx.fillStyle = 'rgba(255,255,255,0.16)';
      ctx.fillRect(cx + 36, cy + 198, 418, 1.5);
      // Desc (wrap manually at ~22 chars)
      ctx.font = '400 22px Pretendard'; ctx.fillStyle = '#CBD5E1';
      const words = c.desc.split(' ');
      let line = '', ly = cy + 244;
      for (const w of words) {
        if ((line + ' ' + w).trim().length > 22) {
          ctx.fillText(line.trim(), cx + 36, ly);
          line = w; ly += 36;
        } else line = (line + ' ' + w).trim();
      }
      if (line) ctx.fillText(line, cx + 36, ly);
      ctx.restore();
    });
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'infra_4split') {
    // CH 05 4-Split Motion Infographic (One-Stop Infra)
    ctx.save();
    ctx.filter = 'blur(10px) brightness(0.28)';
    drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, 1.05 + 0.03 * u, 0, 0, 0);
    ctx.restore();

    const hp = easeOutExpo(t / 0.45);
    ctx.save();
    ctx.globalAlpha = hp;
    ctx.font = '700 18px Inter'; ctx.fillStyle = '#F59E0B'; ctx.textAlign = 'center';
    ctx.fillText('ONE-STOP INFRASTRUCTURE', 960, 138);
    ctx.font = '900 44px NotoKR, Pretendard'; ctx.fillStyle = '#FFFFFF';
    ctx.fillText('우진토탈하우징 (우진인테리어디자인) 원스톱 시스템', 960, 194);
    ctx.restore();

    const quads = [
      { k: '01 · DIRECT SUPPLY', t: '1층 건자재 도소매 직공급', d: 'LX하우시스 · 현대L&C · 정품 자재 직영 유통', col: '#38BDF8' },
      { k: '02 · CONSULTING SHOWROOM', t: '2층 인테리어 상담 쇼룸', d: '벽지 · 필름 · 가구 컬러를 한 자리에서 실물 매칭', col: '#F59E0B' },
      { k: '03 · VERIFIED RECORD', t: '여성기업 · 관공서 시공 실적', d: '해양수산부 국립수산물품질관리원 등 공공 기준 검증', col: '#34D399' },
      { k: '04 · DEDICATED TEAM', t: '전담팀 책임 시공 & A/S', d: '실측 · 3D 설계 · 목공 · 필름 · 도배 · 가구 일괄 관리', col: '#A78BFA' },
    ];
    quads.forEach((q, idx) => {
      const r = Math.floor(idx / 2), c = idx % 2;
      const qp = easeOutExpo((t - 0.25 - idx * 0.28) / 0.50);
      const qx = 200 + c * 780;
      const qy = 260 + r * 300 + (1 - qp) * 32;
      ctx.save();
      ctx.globalAlpha = qp;
      ctx.fillStyle = 'rgba(13, 19, 32, 0.88)';
      ctx.strokeStyle = 'rgba(255,255,255,0.16)';
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.roundRect(qx, qy, 740, 260, 8); ctx.fill(); ctx.stroke();
      ctx.fillStyle = q.col;
      ctx.fillRect(qx, qy, 6, 260);
      ctx.font = '700 16px Inter'; ctx.fillStyle = q.col; ctx.textAlign = 'left';
      ctx.fillText(q.k, qx + 38, qy + 56);
      ctx.font = '700 32px Pretendard'; ctx.fillStyle = '#FFFFFF';
      ctx.fillText(q.t, qx + 38, qy + 114);
      ctx.font = '400 22px Pretendard'; ctx.fillStyle = '#CBD5E1';
      ctx.fillText(q.d, qx + 38, qy + 172);
      ctx.restore();
    });
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'endcard') {
    // Official Architectural Brand Endcard (exact 5.0s, Logo Mask Reveal)
    ctx.fillStyle = '#090D16';
    ctx.fillRect(0, 0, 1920, 1080);
    // Faint warm architectural background photo
    if (IMGS.imageUrl) {
      ctx.save();
      ctx.globalAlpha = 0.16;
      ctx.filter = 'blur(8px)';
      drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, 1.04 + 0.02 * u, 0, 0, 0);
      ctx.restore();
    }
    const p1 = easeOutExpo(t / 0.65);
    const p2 = easeOutExpo((t - 0.22) / 0.65);
    const p3 = easeOutExpo((t - 0.45) / 0.65);

    // Hairline architectural frame draw-on
    ctx.save();
    ctx.strokeStyle = 'rgba(255,255,255,0.22)';
    ctx.lineWidth = 1.5;
    ctx.strokeRect(180, 130, 1560 * p1, 820 * p1);
    ctx.restore();

    // Brand Name Mask Reveal
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 290, 1920, 130); ctx.clip();
    ctx.font = '900 78px NotoKR, Pretendard';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#FFFFFF';
    ctx.fillText('우진토탈하우징', 960, 355 + (1 - p1) * 110);
    ctx.restore();

    ctx.save();
    ctx.globalAlpha = p2;
    ctx.font = '700 30px Pretendard'; ctx.fillStyle = '#38BDF8'; ctx.textAlign = 'center';
    ctx.fillText('(우진인테리어디자인)  ·  1층 건자재 도소매 · 2층 인테리어 상담 쇼룸', 960, 444 + (1 - p2) * 20);
    // Hairline divider
    ctx.fillStyle = '#F59E0B';
    ctx.fillRect(960 - 240 * p2, 494, 480 * p2, 3);
    ctx.restore();

    // Contact & Location
    ctx.save();
    ctx.globalAlpha = p3;
    ctx.font = '900 56px Inter'; ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center';
    ctx.fillText('051-311-0141', 960, 588 + (1 - p3) * 22);
    ctx.font = '700 28px Pretendard'; ctx.fillStyle = '#E2E8F0';
    ctx.fillText('부산 사상구 강변대로 570, D동 7호  (평일 08:30~18:00 / 토 08:30~16:00)', 960, 666 + (1 - p3) * 22);
    ctx.font = '400 22px Pretendard'; ctx.fillStyle = '#94A3B8';
    ctx.fillText('부산 · 경남 · 울산 무료 실측 및 3D 사전 설계 상담  |  고정 댓글 · 설명란 예약 링크', 960, 742 + (1 - p3) * 22);
    ctx.restore();

    // Subtle fade out in last 0.45s
    if (dur - t < 0.45) {
      ctx.fillStyle = 'rgba(9,13,22,' + (1 - clamp01((dur - t) / 0.45)).toFixed(3) + ')';
      ctx.fillRect(0, 0, 1920, 1080);
    }
  }
  else if (mode === 'ebs_slider') {
    // EBS Broadcast Clean Before/After or 3D/Real Slider Wipe (ZERO dark neon glass!)
    const scale = 1.0 + 0.03 * u;
    drawCover(ctx, IMGS.rightImageUrl, 0, 0, 1920, 1080, scale, 0, 0, 0);
    let splitFrac;
    if (u < 0.14) splitFrac = 0.80;
    else if (u < 0.72) splitFrac = 0.80 - 0.66 * easeInOutCubic((u - 0.14) / 0.58);
    else splitFrac = 0.14 + 0.12 * easeInOutCubic((u - 0.72) / 0.28);
    const sx = Math.round(1920 * splitFrac);
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 0, sx, 1080); ctx.clip();
    drawCover(ctx, IMGS.leftImageUrl, 0, 0, 1920, 1080, scale, 0, 0, 0);
    ctx.restore();
    // Clean white divider + warm orange handle
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,0.45)'; ctx.shadowBlur = 12;
    ctx.fillStyle = '#FFFFFF'; ctx.fillRect(sx - 2.5, 0, 5, 1080);
    ctx.beginPath(); ctx.arc(sx, 500, 28, 0, Math.PI * 2);
    ctx.fillStyle = EBS.tagOrange; ctx.fill();
    ctx.lineWidth = 3.5; ctx.strokeStyle = '#FFFFFF'; ctx.stroke();
    ctx.fillStyle = '#FFFFFF'; ctx.font = '700 20px Gmarket'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('◀ ▶', sx, 501);
    ctx.restore();
    if (sx > 300) drawTagLabel(ctx, S.leftLabel || 'BEFORE', 80, 248, { align: 'left', size: 28, inverse: false });
    if (sx < 1620) {
      ctx.font = '700 28px Gmarket';
      const rw = ctx.measureText(S.rightLabel || 'AFTER').width + 32;
      drawTagLabel(ctx, S.rightLabel || 'AFTER', 1840 - rw, 248, { align: 'left', size: 28, inverse: true });
    }
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'ebs_bumper') {
    // Authentic TV Documentary Title Card over real room footage (NO dark AI neon grid!)
    ctx.save();
    ctx.filter = 'brightness(0.42)';
    drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, 1.04 + 0.04 * u, 0, 0, 0);
    ctx.restore();
    const p1 = easeOutCubic(t / 0.42);
    const p2 = easeOutBack((t - 0.16) / 0.36);
    ctx.save();
    ctx.globalAlpha = p1;
    // Small white/orange pill above title
    drawTagLabel(ctx, S.bumperKicker || '우리 아이 2~3평 작은 방 해결법', 960, 415, { size: 32, inverse: true });
    // Bold white broadcast title
    drawRichLine(ctx, parseRich(S.bumperTitle || '우진토탈하우징 [맞춤 설계]'), 960, 560, 108, {
      font: '400 108px DoHyeon', accent: EBS.orange, strokeW: 8,
    });
    if (t > 0.20) {
      ctx.globalAlpha = clamp01((t - 0.20) / 0.30);
      drawRichLine(ctx, parseRich(S.bumperSub || '실측부터 3D 설계, 1mm 마감까지'), 960, 645, 42, {
        font: '500 42px Gmarket', strokeW: 4,
      });
    }
    ctx.restore();
    drawTransitionFX(ctx, t, dur);
  }
  else if (mode === 'ebs_endcard') {
    // Warm Clean Studio Brand Endcard using REAL Woojin logo_transparent.png (ZERO AI obsidian box!)
    ctx.fillStyle = '#F8F7F4';
    ctx.fillRect(0, 0, 1920, 1080);
    if (IMGS.imageUrl) {
      ctx.save();
      ctx.globalAlpha = 0.14;
      drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, 1.03 + 0.02 * u, 0, 0, 0);
      ctx.restore();
    }
    const p1 = easeOutCubic(t / 0.50);
    const p2 = easeOutCubic((t - 0.22) / 0.50);
    const p3 = easeOutCubic((t - 0.42) / 0.50);
    // Thin warm architectural border
    ctx.strokeStyle = '#DDD9D0'; ctx.lineWidth = 2;
    ctx.strokeRect(120, 96, 1680, 888);
    // REAL Woojin Logo centered cleanly in original crisp black (+50% larger 2026-12-28 standard!)
    if (IMGS.logoUrl) {
      const aspect = IMGS.logoUrl.width / Math.max(1, IMGS.logoUrl.height);
      const lh = 290;
      const lw = lh * aspect;
      ctx.save();
      ctx.globalAlpha = p1;
      ctx.drawImage(IMGS.logoUrl, 960 - lw / 2, 192 + (1 - p1) * 18, lw, lh);
      ctx.restore();
    }
    ctx.save();
    ctx.globalAlpha = p2;
    ctx.fillStyle = EBS.tagOrange;
    ctx.fillRect(960 - 160 * p2, 515, 320 * p2, 4);
    ctx.font = '700 38px Gmarket'; ctx.fillStyle = '#181818'; ctx.textAlign = 'center';
    ctx.fillText('우진토탈하우징 (우진인테리어디자인)', 960, 588 + (1 - p2) * 14);
    ctx.font = '500 26px Gmarket'; ctx.fillStyle = '#555555';
    ctx.fillText('1층 건자재 도소매  ·  2층 인테리어 상담 쇼룸', 960, 642 + (1 - p2) * 14);
    ctx.restore();
    ctx.save();
    ctx.globalAlpha = p3;
    ctx.font = '700 54px Gmarket'; ctx.fillStyle = EBS.tagOrange; ctx.textAlign = 'center';
    ctx.fillText('051-311-0141', 960, 738 + (1 - p3) * 16);
    ctx.font = '500 26px Gmarket'; ctx.fillStyle = '#2B2B2B';
    ctx.fillText('부산 사상구 강변대로 570, D동 7호  (평일 08:30~18:00 / 토 08:30~16:00)', 960, 804 + (1 - p3) * 16);
    ctx.font = '300 22px Gmarket'; ctx.fillStyle = '#666666';
    ctx.fillText('부산 · 경남 · 울산 무료 실측 & 3D 사전 설계  |  고정 댓글 · 설명란 예약 링크', 960, 862 + (1 - p3) * 16);
    ctx.restore();
    if (dur - t < 0.45) {
      ctx.fillStyle = 'rgba(248,247,244,' + (1 - clamp01((dur - t) / 0.45)).toFixed(3) + ')';
      ctx.fillRect(0, 0, 1920, 1080);
    }
  }
  else {
    // Default: 2.5D Depth Parallax + Subtle Rack-Focus Depth-of-Field Blur
    const dir = S.panDir || 1;
    const baseZoom = S.zoomBase || 1.03;
    const scale = baseZoom + 0.055 * easeOutCubic(u);
    const panX = dir * (u - 0.5) * 44;
    const panY = (S.panYOffset || 0) + (S.panY || -10) * u;
    const rot = dir * 0.45 * (u - 0.5);

    ctx.save();
    if (S.rackFocus && t < 0.35) {
      const blurPx = (1 - easeOutExpo(t / 0.35)) * 4.5;
      ctx.filter = 'blur(' + blurPx.toFixed(2) + 'px)';
    }
    drawCover(ctx, IMGS.imageUrl, 0, 0, 1920, 1080, scale, panX, panY, rot);
    ctx.restore();

    // Subtle bottom readability vignette ONLY (no dark AI top bar)
    const grad = ctx.createLinearGradient(0, 0, 0, 1080);
    grad.addColorStop(0.0, 'rgba(0,0,0,0.16)');
    grad.addColorStop(0.14, 'rgba(0,0,0,0.0)');
    grad.addColorStop(0.74, 'rgba(0,0,0,0.0)');
    grad.addColorStop(1.0, 'rgba(0,0,0,0.42)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 1920, 1080);

    drawTransitionFX(ctx, t, dur);
  }

  if (S.styleMode === 'ebs') {
    svg.innerHTML = '';
    drawEbsChrome(ctx, t);
    drawEbsPip(ctx, t);
    drawEbsCallout(ctx, t);
    drawEbsCaption(ctx, S.ebsCaption, t, dur);
    drawEbsPartTitle(ctx, t, dur);
  } else {
    renderSvgHud(t, dur);
  }
  return true;
};

window.__aeReady = true;
</script>
</body>
</html>`;
}

async function renderPreviewFrame(cdp, scene, previewDir, ffmpegExe) {
  const isOverlay = scene.renderMode === "overlay";
  const fps = scene.fps || 30;
  const dur = scene.durationSec || 4.5;
  const totalFrames = Math.max(1, Math.round(dur * fps));
  const sampleF = Math.min(totalFrames - 2, Math.max(1, Math.round(totalFrames * 0.55)));
  const outJpg = path.join(previewDir, `${scene.id}.jpg`);

  await cdp.send("Emulation.setDefaultBackgroundColorOverride", {
    color: isOverlay ? { r: 0, g: 0, b: 0, a: 0 } : { r: 8, g: 12, b: 20, a: 1 },
  });
  await cdp.send("Runtime.evaluate", {
    expression: `window.__setupScene(${JSON.stringify(scene)})`,
    awaitPromise: true,
    returnByValue: true,
  });
  await cdp.send("Runtime.evaluate", {
    expression: `window.__renderFrame(${sampleF}, ${totalFrames}, ${fps})`,
    returnByValue: true,
  });
  if (!isOverlay) {
    const shot = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 90, fromSurface: true });
    fs.writeFileSync(outJpg, Buffer.from(shot.data, "base64"));
    return;
  }
  // For 4K video overlay scenes: grab 1 frame from the real video at videoStartSec + sampleTime and composite HUD PNG!
  const shot = await cdp.send("Page.captureScreenshot", { format: "png", omitBackground: true, fromSurface: true });
  const hudPng = path.join(previewDir, `${scene.id}_hud.png`);
  fs.writeFileSync(hudPng, Buffer.from(shot.data, "base64"));
  const vSeek = (Number(scene.videoStartSec || 0) + (sampleF / fps) * Number(scene.videoSpeed || 1.0)).toFixed(2);
  await new Promise((resolve, reject) => {
    const p = spawn(ffmpegExe, [
      "-y", "-hide_banner", "-loglevel", "error",
      "-ss", vSeek, "-i", scene.videoPath,
      "-i", hudPng,
      "-filter_complex", "[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080[bg];[1:v]format=rgba[hud];[bg][hud]overlay=0:0[v]",
      "-map", "[v]", "-frames:v", "1", "-q:v", "2", outJpg,
    ], { stdio: "ignore" });
    p.on("close", (code) => {
      try { fs.unlinkSync(hudPng); } catch {}
      code === 0 ? resolve() : reject(new Error(`Preview FFmpeg failed ${scene.id} (${code})`));
    });
  });
}

async function main() {
  const args = parseArgs(process.argv);
  const manifest = JSON.parse(fs.readFileSync(args.manifest, "utf-8"));
  const ffmpegExe = args.ffmpeg || manifest.ffmpegExe || "ffmpeg";
  const browserExe = findBrowser();

  // Map every local image path referenced in scenes to a clean asset URL
  const fileMap = new Map();
  let assetCounter = 0;
  const regAsset = (localPath) => {
    if (!localPath) return null;
    const key = `img_${++assetCounter}${path.extname(localPath).toLowerCase()}`;
    fileMap.set(key, localPath);
    return `/asset/${key}`;
  };

  let scenes = manifest.scenes;
  if (args.only) {
    const onlySet = new Set(args.only.split(",").map((s) => s.trim()));
    scenes = scenes.filter((s) => onlySet.has(s.id));
  }

  const prepared = scenes.map((sc) => ({
    ...sc,
    imageUrl: regAsset(sc.imagePath),
    blueprintUrl: regAsset(sc.blueprintPath),
    leftImageUrl: regAsset(sc.leftImagePath),
    rightImageUrl: regAsset(sc.rightImagePath),
    logoUrl: regAsset(sc.logoPath),
    extraImageUrl: regAsset(sc.extraImagePath),
  }));

  if (args.previewDir) fs.mkdirSync(args.previewDir, { recursive: true });

  const { server, port: httpPort } = await startAssetServer(fileMap);
  const userDataDir = path.join(manifest.tmpDir, "chrome_cdp_profile");
  const chromeProc = await launchChrome(browserExe, args.port, userDataDir);

  const tStart = Date.now();
  let completed = 0;
  const queue = [...prepared];
  const sceneUrl = `http://127.0.0.1:${httpPort}/scene.html`;

  try {
    const numWorkers = Math.min(args.workers, Math.max(1, prepared.length));
    const tabs = [];
    for (let i = 0; i < numWorkers; i++) {
      tabs.push(await createTab(args.port, sceneUrl));
    }

    await Promise.all(
      tabs.map(async (tab) => {
        let countOnTab = 0;
        let curTab = tab;
        while (queue.length > 0) {
          const sc = queue.shift();
          const st = Date.now();
          if (args.previewDir) {
            await renderPreviewFrame(curTab.cdp, sc, args.previewDir, ffmpegExe);
          } else {
            // Recycle Chrome tab every 10 full scenes to prevent GPU compositor stall!
            if (countOnTab >= 10) {
              try { curTab.cdp.close(); } catch {}
              try { await fetch(`http://127.0.0.1:${args.port}/json/close/${curTab.targetId}`); } catch {}
              curTab = await createTab(args.port, sceneUrl);
              countOnTab = 0;
            }
            await renderOneScene(curTab.cdp, sc, ffmpegExe);
            countOnTab++;
          }
          completed++;
          const dtSec = ((Date.now() - st) / 1000).toFixed(1);
          if (!args.previewDir) {
            console.log(
              `  [AE-VFX ${String(completed).padStart(2, "0")}/${prepared.length}] ${sc.id} (${sc.fxType} · ${sc.durationSec.toFixed(2)}s) -> ${dtSec}s`
            );
          }
        }
        try { curTab.cdp.close(); } catch {}
      })
    );
    console.log(`[AE-VFX ${args.previewDir ? "PREVIEW" : "DONE"}] Rendered ${completed} scenes in ${((Date.now() - tStart) / 1000).toFixed(1)}s`);
  } finally {
    try { chromeProc.kill(); } catch {}
    server.close();
  }
}

main().catch((err) => {
  console.error("[AE-VFX FATAL]", err);
  process.exit(1);
});
