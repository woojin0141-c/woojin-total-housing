/**
 * Cloudflare Pages Functions — POST /api/inquiry
 *
 * 상담 예약 폼 서버리스 접수 엔드포인트
 * - 스팸 방지 Honeypot(website) 필드 검사
 * - 필수 항목 및 개인정보 수집·이용 동의 검증
 * - 환경변수 INQUIRY_WEBHOOK_URL(Slack/Discord/Make/Apps Script 등) 또는
 *   RESEND_API_KEY(+ INQUIRY_TO_EMAIL)가 설정되어 있으면 즉시 알림 전송
 * - 환경변수 미설정 또는 전송 실패 시 { ok: false, delivered: false, fallback: true } 반환 →
 *   프런트엔드에서 기존 요약문 복사 / 문자 / 전화 폴백 UI 자동 표시
 */

interface InquiryEnv {
  INQUIRY_WEBHOOK_URL?: string;
  RESEND_API_KEY?: string;
  INQUIRY_TO_EMAIL?: string;
  INQUIRY_FROM_EMAIL?: string;
}

interface PagesContext {
  request: Request;
  env: InquiryEnv;
}

interface AttributionInput {
  landingPage?: unknown;
  referrer?: unknown;
  utm_source?: unknown;
  utm_medium?: unknown;
  utm_campaign?: unknown;
  lastViewedContent?: unknown;
}

interface InquiryPayload {
  location?: unknown;
  area?: unknown;
  scope?: unknown;
  budget?: unknown;
  schedule?: unknown;
  discoveryChannel?: unknown;
  name?: unknown;
  phone?: unknown;
  message?: unknown;
  privacyAgreed?: unknown;
  website?: unknown;
  attribution?: AttributionInput;
}

const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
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

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export async function onRequestOptions(): Promise<Response> {
  return new Response(null, {
    status: 204,
    headers: {
      Allow: 'POST, OPTIONS',
      'Cache-Control': 'no-store',
    },
  });
}

export async function onRequestPost(context: PagesContext): Promise<Response> {
  const { request, env } = context;

  let body: InquiryPayload;
  try {
    body = (await request.json()) as InquiryPayload;
  } catch {
    return jsonResponse({ ok: false, delivered: false, error: '잘못된 요청 형식입니다.' }, 400);
  }

  // 1) Honeypot 스팸 필터: 봇이 숨겨진 website 필드를 채우면 조용히 성공 응답 후 폐기
  const honeypot = cleanStr(body.website, 200);
  if (honeypot.length > 0) {
    return jsonResponse({ ok: true, delivered: true, filtered: true }, 200);
  }

  // 2) 필수 항목 및 개인정보 동의 검증
  const location = cleanStr(body.location, 200);
  const area = cleanStr(body.area, 100);
  const scope = cleanStr(body.scope, 100) || '전체 리모델링';
  const budget = cleanStr(body.budget, 100) || '협의';
  const schedule = cleanStr(body.schedule, 100) || '협의';
  const discoveryChannel = cleanStr(body.discoveryChannel, 120) || '미선택';
  const name = cleanStr(body.name, 100);
  const phone = cleanStr(body.phone, 50);
  const message = cleanStr(body.message, 2000) || '-';
  const privacyAgreed = body.privacyAgreed === true;

  const rawAttr =
    body.attribution && typeof body.attribution === 'object' ? body.attribution : {};
  const attribution = {
    referrer: cleanStr(rawAttr.referrer, 400) || '(직접 유입)',
    landingPage: cleanStr(rawAttr.landingPage, 400) || '/',
    lastViewedContent: cleanStr(rawAttr.lastViewedContent, 300) || '(메인 페이지)',
    utm_source: cleanStr(rawAttr.utm_source, 100),
    utm_medium: cleanStr(rawAttr.utm_medium, 100),
    utm_campaign: cleanStr(rawAttr.utm_campaign, 150),
  };
  const utmSummary = [
    attribution.utm_source ? `source=${attribution.utm_source}` : '',
    attribution.utm_medium ? `medium=${attribution.utm_medium}` : '',
    attribution.utm_campaign ? `campaign=${attribution.utm_campaign}` : '',
  ]
    .filter(Boolean)
    .join(' / ') || '-';

  if (!location || !area || !name || !phone) {
    return jsonResponse(
      { ok: false, delivered: false, error: '필수 입력 항목이 누락되었습니다.' },
      400
    );
  }

  if (!privacyAgreed) {
    return jsonResponse(
      { ok: false, delivered: false, error: '개인정보 수집·이용 동의가 필요합니다.' },
      400
    );
  }

  const webhookUrl = cleanStr(env.INQUIRY_WEBHOOK_URL, 1000);
  const resendApiKey = cleanStr(env.RESEND_API_KEY, 300);
  const toEmail = cleanStr(env.INQUIRY_TO_EMAIL, 300);
  const fromEmail =
    cleanStr(env.INQUIRY_FROM_EMAIL, 300) || '우진토탈하우징 홈페이지 <onboarding@resend.dev>';

  // 3) 알림 채널 미설정 시 프런트엔드 폴백 유도
  if (!webhookUrl && !(resendApiKey && toEmail)) {
    return jsonResponse(
      {
        ok: false,
        delivered: false,
        fallback: true,
        reason: 'NO_NOTIFICATION_CHANNEL_CONFIGURED',
      },
      503
    );
  }

  const submittedAtKst = new Intl.DateTimeFormat('ko-KR', {
    timeZone: 'Asia/Seoul',
    dateStyle: 'medium',
    timeStyle: 'medium',
  }).format(new Date());

  const plainText = [
    '[우진토탈하우징 홈페이지 상담 예약]',
    `• 접수 시각: ${submittedAtKst}`,
    `• 지역·단지명: ${location}`,
    `• 평형: ${area}`,
    `• 공사 범위: ${scope}`,
    `• 예산: ${budget}`,
    `• 희망 시기: ${schedule}`,
    `• 성함/기관명: ${name}`,
    `• 연락처: ${phone}`,
    `• 문의 내용: ${message}`,
    `• 개인정보 동의: 동의함`,
    '',
    '[유입 경로 분석]',
    `• 고객 선택 인지 경로: ${discoveryChannel}`,
    `• 유입 출처: ${attribution.referrer}`,
    `• 첫 랜딩 페이지: ${attribution.landingPage}`,
    `• 직전 열람 콘텐츠: ${attribution.lastViewedContent}`,
    `• UTM: ${utmSummary}`,
  ].join('\n');

  const deliveredChannels: string[] = [];

  // 4) Webhook 알림 전송 (Google Apps Script / Slack / Discord / Make 호환)
  if (webhookUrl) {
    const webhookPayload = {
      location,
      area,
      scope,
      budget,
      schedule,
      name,
      phone,
      message,
      summary: plainText,
      submittedAtKst,
      privacyAgreed,
      attribution,
      text: plainText,
      content: plainText,
      inquiry: {
        submittedAtKst,
        location,
        area,
        scope,
        budget,
        schedule,
        name,
        phone,
        message,
        summary: plainText,
        privacyAgreed,
        attribution,
      },
    };

    try {
      // Google Apps Script 웹 앱은 POST 처리 후 302 리다이렉트를 반환하므로 redirect: 'follow' 명시
      const webhookRes = await fetch(webhookUrl, {
        method: 'POST',
        redirect: 'follow',
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          Accept: 'application/json, text/plain, */*',
        },
        body: JSON.stringify(webhookPayload),
      });

      const finalUrl = String(webhookRes.url || '');
      const redirectedToGoogleLogin =
        finalUrl.includes('accounts.google.com') || finalUrl.includes('ServiceLogin');
      const isSuccessStatus =
        webhookRes.ok || (webhookRes.status >= 300 && webhookRes.status < 400);

      if (isSuccessStatus && !redirectedToGoogleLogin) {
        deliveredChannels.push('webhook');
      }
    } catch {
      // 다음 채널 또는 폴백 처리
    }
  }

  // 5) Resend 이메일 알림 전송
  if (resendApiKey && toEmail) {
    const htmlBody = `
      <div style="font-family: Pretendard, -apple-system, sans-serif; color: #181818; max-width: 600px;">
        <h2 style="margin: 0 0 16px; padding-bottom: 12px; border-bottom: 1px solid #181818; font-size: 18px;">
          우진토탈하우징 홈페이지 상담 예약
        </h2>
        <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
          <tr><td style="padding: 8px 0; color: #6B6A66; width: 120px;">접수 시각</td><td style="padding: 8px 0;">${escapeHtml(submittedAtKst)}</td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">지역·단지명</td><td style="padding: 8px 0;"><strong>${escapeHtml(location)}</strong></td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">평형</td><td style="padding: 8px 0;">${escapeHtml(area)}</td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">공사 범위</td><td style="padding: 8px 0;">${escapeHtml(scope)}</td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">예산</td><td style="padding: 8px 0;">${escapeHtml(budget)}</td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">희망 시기</td><td style="padding: 8px 0;">${escapeHtml(schedule)}</td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">성함/기관명</td><td style="padding: 8px 0;"><strong>${escapeHtml(name)}</strong></td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66;">연락처</td><td style="padding: 8px 0;"><strong>${escapeHtml(phone)}</strong></td></tr>
          <tr><td style="padding: 8px 0; color: #6B6A66; vertical-align: top;">문의 내용</td><td style="padding: 8px 0; white-space: pre-wrap;">${escapeHtml(message)}</td></tr>
        </table>
        <div style="margin-top: 20px; padding: 14px 16px; border: 1px solid #E5E3DD; background-color: #F8F7F4; font-size: 12px; color: #181818;">
          <p style="margin: 0 0 8px; font-weight: 600; letter-spacing: 0.02em;">[유입 경로 분석]</p>
          <table style="width: 100%; border-collapse: collapse; font-size: 12px;">
            <tr><td style="padding: 3px 0; color: #6B6A66; width: 120px;">고객 선택 인지 경로</td><td style="padding: 3px 0;"><strong>${escapeHtml(discoveryChannel)}</strong></td></tr>
            <tr><td style="padding: 3px 0; color: #6B6A66;">유입 출처</td><td style="padding: 3px 0; word-break: break-all;">${escapeHtml(attribution.referrer)}</td></tr>
            <tr><td style="padding: 3px 0; color: #6B6A66;">첫 랜딩 페이지</td><td style="padding: 3px 0; word-break: break-all;">${escapeHtml(attribution.landingPage)}</td></tr>
            <tr><td style="padding: 3px 0; color: #6B6A66;">직전 열람 콘텐츠</td><td style="padding: 3px 0;">${escapeHtml(attribution.lastViewedContent)}</td></tr>
            <tr><td style="padding: 3px 0; color: #6B6A66;">UTM</td><td style="padding: 3px 0;">${escapeHtml(utmSummary)}</td></tr>
          </table>
        </div>
      </div>
    `;

    try {
      const resendRes = await fetch('https://api.resend.com/emails', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${resendApiKey}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          from: fromEmail,
          to: toEmail.split(',').map((addr) => addr.trim()).filter(Boolean),
          subject: `[우진토탈하우징 상담] ${location} (${area}) - ${name}`,
          text: plainText,
          html: htmlBody,
        }),
      });
      if (resendRes.ok) {
        deliveredChannels.push('resend');
      }
    } catch {
      // 폴백 처리
    }
  }

  if (deliveredChannels.length === 0) {
    return jsonResponse(
      {
        ok: false,
        delivered: false,
        fallback: true,
        reason: 'DELIVERY_FAILED',
      },
      502
    );
  }

  return jsonResponse({
    ok: true,
    delivered: true,
    channels: deliveredChannels,
  });
}
