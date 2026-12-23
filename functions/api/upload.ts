/**
 * Cloudflare Pages Functions — POST /api/upload
 *
 * 모바일 전용 현장 사진·메타데이터 업로드 서버리스 API
 * - UPLOAD_ADMIN_PIN 일치 시에만 허용
 * - Web Crypto API 기반 Google Service Account OAuth2 JWT 발급 (Workers 네이티브)
 * - Google Drive 'woojinhome' 하위에 새 현장 폴더 생성 + info.txt + WebP 사진 업로드
 * - 업로드 완료 후 GitHub Actions (.github/workflows/sync-portfolio.yml) workflow_dispatch 자동 트리거
 */

interface UploadEnv {
  UPLOAD_ADMIN_PIN?: string;
  GOOGLE_SERVICE_ACCOUNT_JSON?: string;
  GOOGLE_DRIVE_FOLDER_ID?: string;
  GITHUB_TOKEN?: string;
  GITHUB_REPO?: string;
}

interface PagesContext {
  request: Request;
  env: UploadEnv;
}

interface ServiceAccountKey {
  client_email: string;
  private_key: string;
  token_uri?: string;
}

export interface SiteMetaInput {
  siteName: string;
  category?: string;
  location?: string;
  area?: string;
  scope?: string;
  materials?: string;
  blogUrl?: string;
  completedDate?: string;
}

const DEFAULT_GITHUB_REPO = 'woojin0141-c/woojin-total-housing';
const WORKFLOW_FILE = 'sync-portfolio.yml';

const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'X-Robots-Tag': 'noindex, nofollow',
};

function jsonResponse(body: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
}

function cleanStr(value: unknown, maxLength = 500): string {
  return String(value ?? '')
    .replace(/\r/g, '')
    .trim()
    .slice(0, maxLength);
}

/**
 * 타이밍 공격 완화를 위한 상수 시간 문자열 비교
 */
export function verifyAdminPin(provided: unknown, expected: unknown): boolean {
  const a = cleanStr(provided, 128);
  const b = cleanStr(expected, 128);
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

/**
 * scripts/sync-drive.mjs의 parseInfoTxt() 규격에 100% 일치하는 info.txt 본문 생성
 */
export function buildInfoTxt(meta: SiteMetaInput): string {
  const nowKst = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const fallbackYm = `${nowKst.getUTCFullYear()}-${String(nowKst.getUTCMonth() + 1).padStart(2, '0')}`;
  const completedDate = cleanStr(meta.completedDate, 20) || fallbackYm;

  const lines = [
    '# 우진토탈하우징 모바일 업로드 현장 메타데이터 (sync-drive.mjs 자동 인식)',
    `현장명: ${cleanStr(meta.siteName, 160)}`,
    meta.category ? `카테고리: ${cleanStr(meta.category, 60)}` : null,
    meta.location ? `지역: ${cleanStr(meta.location, 120)}` : null,
    meta.area ? `평형: ${cleanStr(meta.area, 80)}` : null,
    meta.scope ? `시공범위: ${cleanStr(meta.scope, 200)}` : null,
    meta.materials ? `주요자재: ${cleanStr(meta.materials, 300)}` : null,
    `준공일: ${completedDate}`,
    meta.blogUrl ? `블로그URL: ${cleanStr(meta.blogUrl, 400)}` : null,
  ].filter(Boolean);

  return `${lines.join('\n')}\n`;
}

function sanitizeFolderName(siteName: string): string {
  const cleaned = siteName
    .replace(/[\\/:*?"<>|]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 80);
  const nowKst = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const ymd = `${nowKst.getUTCFullYear()}${String(nowKst.getUTCMonth() + 1).padStart(2, '0')}${String(
    nowKst.getUTCDate()
  ).padStart(2, '0')}`;
  return `${ymd}_${cleaned || '시공현장'}`;
}

function bytesToBase64Url(bytes: Uint8Array): string {
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

function strToBase64Url(input: string): string {
  return bytesToBase64Url(new TextEncoder().encode(input));
}

function pemToArrayBuffer(pem: string): ArrayBuffer {
  const body = pem
    .replace(/-----BEGIN PRIVATE KEY-----/g, '')
    .replace(/-----END PRIVATE KEY-----/g, '')
    .replace(/\s+/g, '');
  const binary = atob(body);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

function parseServiceAccountJson(raw: string): ServiceAccountKey {
  const normalized = String(raw || '').replace(/^\uFEFF/, '').trim();
  try {
    return JSON.parse(normalized) as ServiceAccountKey;
  } catch {
    const decoded = atob(normalized);
    return JSON.parse(decoded) as ServiceAccountKey;
  }
}

async function getGoogleDriveAccessToken(serviceAccountRaw: string): Promise<string> {
  const key = parseServiceAccountJson(serviceAccountRaw);
  const tokenUri = key.token_uri || 'https://oauth2.googleapis.com/token';
  const now = Math.floor(Date.now() / 1000);

  const header = strToBase64Url(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const payload = strToBase64Url(
    JSON.stringify({
      iss: key.client_email,
      scope: 'https://www.googleapis.com/auth/drive',
      aud: tokenUri,
      iat: now,
      exp: now + 3600,
    })
  );

  const signingInput = `${header}.${payload}`;
  const cryptoKey = await crypto.subtle.importKey(
    'pkcs8',
    pemToArrayBuffer(key.private_key),
    { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' },
    false,
    ['sign']
  );

  const signature = await crypto.subtle.sign(
    'RSASSA-PKCS1-v1_5',
    cryptoKey,
    new TextEncoder().encode(signingInput)
  );
  const assertion = `${signingInput}.${bytesToBase64Url(new Uint8Array(signature))}`;

  const tokenRes = await fetch(tokenUri, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer',
      assertion,
    }),
  });

  if (!tokenRes.ok) {
    const errText = await tokenRes.text().catch(() => '');
    throw new Error(`Google OAuth 토큰 발급 실패 (${tokenRes.status}): ${errText.slice(0, 200)}`);
  }

  const tokenData = (await tokenRes.json()) as { access_token?: string };
  if (!tokenData.access_token) {
    throw new Error('Google OAuth access_token이 비어 있습니다.');
  }
  return tokenData.access_token;
}

async function findOrCreateDriveFolder(
  accessToken: string,
  parentFolderId: string,
  folderName: string
): Promise<{ id: string; name: string }> {
  const escapedName = folderName.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
  const q = `name='${escapedName}' and '${parentFolderId}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false`;
  const searchUrl =
    `https://www.googleapis.com/drive/v3/files?q=${encodeURIComponent(q)}` +
    '&supportsAllDrives=true&includeItemsFromAllDrives=true&fields=files(id,name)&pageSize=1';

  const searchRes = await fetch(searchUrl, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (searchRes.ok) {
    const data = (await searchRes.json()) as { files?: { id: string; name: string }[] };
    if (data.files && data.files.length > 0) {
      return data.files[0];
    }
  }
  return createDriveFolder(accessToken, parentFolderId, folderName);
}

async function createDriveFolder(
  accessToken: string,
  parentFolderId: string,
  folderName: string
): Promise<{ id: string; name: string }> {
  const res = await fetch(
    'https://www.googleapis.com/drive/v3/files?supportsAllDrives=true&fields=id,name',
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        'Content-Type': 'application/json; charset=utf-8',
      },
      body: JSON.stringify({
        name: folderName,
        mimeType: 'application/vnd.google-apps.folder',
        parents: [parentFolderId],
      }),
    }
  );

  if (!res.ok) {
    const errText = await res.text().catch(() => '');
    throw new Error(`드라이브 폴더 생성 실패 (${res.status}): ${errText.slice(0, 240)}`);
  }

  return (await res.json()) as { id: string; name: string };
}

async function uploadFileToDrive(
  accessToken: string,
  parentFolderId: string,
  filename: string,
  mimeType: string,
  contentBytes: Uint8Array
): Promise<{ id: string; name: string }> {
  const boundary = `woojin_upload_${crypto.randomUUID().replace(/-/g, '')}`;
  const metadataJson = JSON.stringify({
    name: filename,
    parents: [parentFolderId],
  });

  const encoder = new TextEncoder();
  const preamble = encoder.encode(
    `--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${metadataJson}\r\n` +
      `--${boundary}\r\nContent-Type: ${mimeType}\r\n\r\n`
  );
  const epilogue = encoder.encode(`\r\n--${boundary}--\r\n`);

  const multipartBody = new Uint8Array(preamble.length + contentBytes.length + epilogue.length);
  multipartBody.set(preamble, 0);
  multipartBody.set(contentBytes, preamble.length);
  multipartBody.set(epilogue, preamble.length + contentBytes.length);

  const res = await fetch(
    'https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&supportsAllDrives=true&fields=id,name',
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        'Content-Type': `multipart/related; boundary=${boundary}`,
      },
      body: multipartBody,
    }
  );

  if (!res.ok) {
    const errText = await res.text().catch(() => '');
    throw new Error(`드라이브 파일 업로드 실패 (${filename}, ${res.status}): ${errText.slice(0, 240)}`);
  }

  return (await res.json()) as { id: string; name: string };
}

async function triggerSyncWorkflow(
  githubToken: string,
  githubRepo: string,
  folderName: string
): Promise<void> {
  const dispatchUrl = `https://api.github.com/repos/${githubRepo}/actions/workflows/${WORKFLOW_FILE}/dispatches`;
  const res = await fetch(dispatchUrl, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${githubToken}`,
      Accept: 'application/vnd.github+json',
      'User-Agent': 'WoojinTotalHousing-Upload/1.0',
      'X-GitHub-Api-Version': '2022-11-28',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      ref: 'main',
      inputs: {
        target_folder_name: folderName,
        max_projects: '1',
      },
    }),
  });

  if (!res.ok) {
    const errText = await res.text().catch(() => '');
    throw new Error(`GitHub Actions 트리거 실패 (${res.status}): ${errText.slice(0, 240)}`);
  }
}

export async function onRequestPost(context: PagesContext): Promise<Response> {
  const { request, env } = context;

  const adminPin = cleanStr(env.UPLOAD_ADMIN_PIN, 128);
  const serviceAccountJson = cleanStr(env.GOOGLE_SERVICE_ACCOUNT_JSON, 20000);
  const rootFolderId = cleanStr(env.GOOGLE_DRIVE_FOLDER_ID, 200);
  const githubToken = cleanStr(env.GITHUB_TOKEN, 300);
  const githubRepo = cleanStr(env.GITHUB_REPO, 200) || DEFAULT_GITHUB_REPO;

  if (!adminPin) {
    return jsonResponse(
      { ok: false, error: '서버에 UPLOAD_ADMIN_PIN 환경변수가 설정되지 않았습니다.' },
      503
    );
  }

  const contentType = (request.headers.get('content-type') || '').toLowerCase();

  try {
    // A) JSON 단계 요청 (init: 폴더 + info.txt 생성 / finalize: GitHub Actions 트리거)
    if (contentType.includes('application/json')) {
      const body = (await request.json()) as Record<string, unknown>;
      if (!verifyAdminPin(body.pin, adminPin)) {
        return jsonResponse({ ok: false, error: '관리자 PIN이 일치하지 않습니다.' }, 401);
      }

      const action = cleanStr(body.action, 40);

      if (action === 'init') {
        const siteName = cleanStr(body.siteName, 160);
        if (!siteName) {
          return jsonResponse({ ok: false, error: '현장명은 필수 입력 항목입니다.' }, 400);
        }
        if (!serviceAccountJson || !rootFolderId) {
          return jsonResponse(
            { ok: false, error: 'Google Drive 환경변수(GOOGLE_SERVICE_ACCOUNT_JSON / GOOGLE_DRIVE_FOLDER_ID)가 설정되지 않았습니다.' },
            503
          );
        }

        const accessToken = await getGoogleDriveAccessToken(serviceAccountJson);
        const folderName = sanitizeFolderName(siteName);
        const folder = await createDriveFolder(accessToken, rootFolderId, folderName);

        const infoTxt = buildInfoTxt({
          siteName,
          category: cleanStr(body.category, 60),
          location: cleanStr(body.location, 120),
          area: cleanStr(body.area, 80),
          scope: cleanStr(body.scope, 200),
          materials: cleanStr(body.materials, 300),
          blogUrl: cleanStr(body.blogUrl, 400),
        });

        await uploadFileToDrive(
          accessToken,
          folder.id,
          'info.txt',
          'text/plain; charset=utf-8',
          new TextEncoder().encode(infoTxt)
        );

        return jsonResponse({
          ok: true,
          folderId: folder.id,
          folderName: folder.name,
        });
      }

      if (action === 'finalize') {
        const folderName = cleanStr(body.folderName, 160);
        if (!folderName) {
          return jsonResponse({ ok: false, error: '트리거할 폴더명이 누락되었습니다.' }, 400);
        }
        if (!githubToken) {
          return jsonResponse({
            ok: true,
            workflowTriggered: false,
            warning: 'GITHUB_TOKEN이 미설정되어 드라이브 업로드만 완료되었습니다. 다음 새벽 3시 자동 동기화에서 처리됩니다.',
          });
        }

        await triggerSyncWorkflow(githubToken, githubRepo, folderName);
        return jsonResponse({
          ok: true,
          workflowTriggered: true,
          actionsUrl: `https://github.com/${githubRepo}/actions/workflows/${WORKFLOW_FILE}`,
        });
      }

      return jsonResponse({ ok: false, error: '지원하지 않는 요청 action입니다.' }, 400);
    }

    // B) Multipart 요청 (개별 WebP 사진 1장 업로드 또는 일괄 업로드)
    if (contentType.includes('multipart/form-data')) {
      const formData = await request.formData();
      if (!verifyAdminPin(formData.get('pin'), adminPin)) {
        return jsonResponse({ ok: false, error: '관리자 PIN이 일치하지 않습니다.' }, 401);
      }

      if (!serviceAccountJson || !rootFolderId) {
        return jsonResponse(
          { ok: false, error: 'Google Drive 환경변수가 설정되지 않았습니다.' },
          503
        );
      }

      const action = cleanStr(formData.get('action'), 40) || 'file';
      const accessToken = await getGoogleDriveAccessToken(serviceAccountJson);

      if (action === 'material') {
        const processId = cleanStr(formData.get('processId'), 60).replace(/[^a-z0-9-]/gi, '');
        const optionId = cleanStr(formData.get('optionId'), 80);
        const targetFilenameRaw = cleanStr(formData.get('filename'), 140);
        const fileEntry = formData.get('file');

        if (!processId || !(fileEntry instanceof File)) {
          return jsonResponse(
            { ok: false, error: '공정(processId) 또는 자재 사진 파일이 누락되었습니다.' },
            400
          );
        }

        const safeName =
          targetFilenameRaw.replace(/[\\/:*?"<>|]/g, '_') ||
          `${optionId || 'material'}.webp`;

        const materialsRoot = await findOrCreateDriveFolder(
          accessToken,
          rootFolderId,
          'woojin-materials'
        );
        const processFolder = await findOrCreateDriveFolder(
          accessToken,
          materialsRoot.id,
          processId
        );

        const mimeType = fileEntry.type || 'image/webp';
        const bytes = new Uint8Array(await fileEntry.arrayBuffer());

        const uploaded = await uploadFileToDrive(
          accessToken,
          processFolder.id,
          safeName,
          mimeType,
          bytes
        );

        return jsonResponse({
          ok: true,
          fileId: uploaded.id,
          name: uploaded.name,
          drivePath: `woojin-materials/${processId}/${uploaded.name}`,
          publicPath: `/images/materials/${processId}/${uploaded.name}`,
        });
      }

      if (action === 'file') {
        const folderId = cleanStr(formData.get('folderId'), 200);
        const fileEntry = formData.get('file');
        if (!folderId || !(fileEntry instanceof File)) {
          return jsonResponse({ ok: false, error: 'folderId 또는 사진 파일이 누락되었습니다.' }, 400);
        }

        const safeName =
          cleanStr(formData.get('filename') || fileEntry.name, 140).replace(/[\\/:*?"<>|]/g, '_') ||
          `photo-${Date.now()}.webp`;
        const mimeType = fileEntry.type || 'image/webp';
        const bytes = new Uint8Array(await fileEntry.arrayBuffer());

        const uploaded = await uploadFileToDrive(
          accessToken,
          folderId,
          safeName,
          mimeType,
          bytes
        );

        return jsonResponse({
          ok: true,
          fileId: uploaded.id,
          name: uploaded.name,
        });
      }

      // 일괄(단일 요청) 폴백 지원
      const siteName = cleanStr(formData.get('siteName'), 160);
      const files = formData.getAll('files').filter((f): f is File => f instanceof File);
      if (!siteName || files.length === 0) {
        return jsonResponse({ ok: false, error: '현장명과 최소 1장의 사진이 필요합니다.' }, 400);
      }

      const folderName = sanitizeFolderName(siteName);
      const folder = await createDriveFolder(accessToken, rootFolderId, folderName);
      const infoTxt = buildInfoTxt({
        siteName,
        category: cleanStr(formData.get('category'), 60),
        location: cleanStr(formData.get('location'), 120),
        area: cleanStr(formData.get('area'), 80),
        scope: cleanStr(formData.get('scope'), 200),
        materials: cleanStr(formData.get('materials'), 300),
        blogUrl: cleanStr(formData.get('blogUrl'), 400),
      });

      await uploadFileToDrive(
        accessToken,
        folder.id,
        'info.txt',
        'text/plain; charset=utf-8',
        new TextEncoder().encode(infoTxt)
      );

      for (let i = 0; i < files.length; i += 1) {
        const file = files[i];
        const safeName = `photo-${String(i + 1).padStart(2, '0')}.webp`;
        const bytes = new Uint8Array(await file.arrayBuffer());
        await uploadFileToDrive(
          accessToken,
          folder.id,
          safeName,
          file.type || 'image/webp',
          bytes
        );
      }

      let workflowTriggered = false;
      if (githubToken) {
        await triggerSyncWorkflow(githubToken, githubRepo, folder.name);
        workflowTriggered = true;
      }

      return jsonResponse({
        ok: true,
        folderId: folder.id,
        folderName: folder.name,
        uploadedCount: files.length,
        workflowTriggered,
      });
    }

    return jsonResponse({ ok: false, error: '지원하지 않는 Content-Type입니다.' }, 415);
  } catch (error) {
    const message = error instanceof Error ? error.message : '알 수 없는 서버 오류';
    return jsonResponse({ ok: false, error: message }, 500);
  }
}
