#!/usr/bin/env node
/**
 * 우진토탈하우징 NotebookLM 실시간 마스터 생성 + Google Drive 자동 덮어쓰기 스크립트
 * - docs/우진토탈하우징_실시간_마스터.md 재생성
 * - gdrive CLI가 사용 가능한 환경(안티그래비티 세션 등)에서는 즉시 Google Doc 덮어쓰기
 * - 실패해도 Git 커밋 흐름을 절대 막지 않음 (exit 0)
 */
import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = process.cwd();
const BUILD_SCRIPT = path.join(ROOT, "scripts", "build-notebooklm-live-master.mjs");
const MD_PATH = path.join(ROOT, "docs", "우진토탈하우징_실시간_마스터.md");
const DOC_ID = "1IkqNNF7khm12GiT8PLp8IzL87wEibdbCZKC4J9hoNrg";
const LOG_PATH = path.join(ROOT, ".git", "notebooklm-sync.log");

function appendLog(msg) {
  try {
    const ts = new Date().toISOString();
    fs.appendFileSync(LOG_PATH, `[${ts}] ${msg}\n`, "utf-8");
  } catch {
    // ignore logging failure
  }
}

try {
  execFileSync(process.execPath, [BUILD_SCRIPT], { cwd: ROOT, stdio: "pipe", timeout: 15000 });
  appendLog("MD_BUILD_OK");
} catch (err) {
  appendLog(`MD_BUILD_ERR ${err.message}`);
  process.exit(0);
}

try {
  const isWin = process.platform === "win32";
  const res = isWin
    ? spawnSync(
        "cmd.exe",
        ["/d", "/s", "/c", `gdrive mutate update ${DOC_ID} "${MD_PATH}"`],
        { cwd: ROOT, encoding: "utf-8", timeout: 25000, windowsVerbatimArguments: true }
      )
    : spawnSync(
        "gdrive",
        ["mutate", "update", DOC_ID, MD_PATH],
        { cwd: ROOT, encoding: "utf-8", timeout: 25000 }
      );
  if (res.status === 0) {
    appendLog("GDRIVE_UPDATE_OK");
  } else {
    const errTxt = (res.stderr || res.stdout || "").trim().slice(0, 200);
    appendLog(`GDRIVE_UPDATE_SKIPPED status=${res.status} detail=${errTxt}`);
  }
} catch (err) {
  appendLog(`GDRIVE_UPDATE_SKIPPED ${err.message}`);
}
