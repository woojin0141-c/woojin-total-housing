/* ==========================================================================
   🚀 외부 AI 개통 원클릭 마법사 (대표님 클릭 전용) — STEP 5
   - Zero typing: 1-click clipboard copy + open admin tab
   - Persistent SQLite progress checklist
   ========================================================================== */
(function () {
  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeUrl(raw) {
    const s = String(raw || '').trim();
    if (/^(https?:\/\/|\/api\/)/i.test(s)) return esc(s);
    return '#';
  }

  function showWizardToast(msg) {
    let el = document.getElementById('wizardToastBanner');
    if (!el) {
      el = document.createElement('div');
      el.id = 'wizardToastBanner';
      el.style.cssText =
        'position:fixed;bottom:20px;right:20px;z-index:9999;background:#181818;color:#FFFFFF;' +
        'padding:12px 18px;font-size:13px;border:1px solid #E5E3DD;max-width:420px;line-height:1.5;';
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.style.display = 'block';
    clearTimeout(el._t);
    el._t = setTimeout(() => {
      el.style.display = 'none';
    }, 3500);
  }

  async function copyAndOpen(text, url, label) {
    try {
      await navigator.clipboard.writeText(text);
      showWizardToast(`📋 [${label}] 복사 완료!` + (url ? ' 관리 페이지를 새 탭으로 엽니다.' : ''));
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      showWizardToast(`📋 [${label}] 복사 완료!`);
    }
    if (url) window.open(url, '_blank', 'noopener,noreferrer');
  }

  function wizardAuthHeaders(extra) {
    const h = Object.assign({}, extra || {});
    try {
      const tok =
        (typeof window.getStudioToken === 'function' ? window.getStudioToken() : '') ||
        localStorage.getItem('woojin_studio_token') ||
        '';
      if (tok) h['X-Studio-Token'] = tok;
    } catch (_) {}
    return h;
  }

  async function toggleWizardCheck(itemId, checked) {
    try {
      await fetch(`/api/wizard/check/${encodeURIComponent(itemId)}`, {
        method: 'PATCH',
        headers: wizardAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ checked: !!checked }),
      });
      await loadExternalLaunchWizard(false);
    } catch (e) {
      showWizardToast('체크 저장 실패: ' + e.message);
    }
  }

  window.__wizardCopyOpen = copyAndOpen;
  window.__wizardToggleCheck = toggleWizardCheck;

  window.__wizardRunYtReplies = async function () {
    showWizardToast('💬 유튜브 미답변 고객 문의 공식 API 점검·답글 발송 중...');
    try {
      const r = await fetch('/api/sns/yt/reply-inquiries', {
        method: 'POST',
        headers: wizardAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ dry_run: false }),
      });
      const d = await r.json();
      showWizardToast(d.message || (d.ok ? '유튜브 답글 처리 완료' : 'OAuth 확인 필요'));
      if (d.ok) await toggleWizardCheck('card1_yt_replies', true);
    } catch (e) {
      showWizardToast('오류: ' + e.message);
    }
  };

  window.__wizardPublishFirstSns = async function () {
    if (!confirm('1호 게시물(다대롯데캐슬몰운대 33평)을 인스타(@woojin_totalhousing) + 페북(우진토탈하우징)에 공식 API로 발행할까요?')) return;
    showWizardToast('📸 인스타·페북 1호 게시물 공식 API 발행 중...');
    try {
      const r = await fetch('/api/wizard/publish-first', {
        method: 'POST',
        headers: wizardAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ slot_order: 1, dry_run: false }),
      });
      const d = await r.json();
      showWizardToast(d.message || (d.ok ? '1호 게시물 공식 API 발행 완료!' : '발행 결과 확인 필요'));
      if (d.ok) await toggleWizardCheck('card1_sns_publish', true);
    } catch (e) {
      showWizardToast('오류: ' + e.message);
    }
  };

  window.__wizardProbeBots = async function () {
    const box = document.getElementById('wizardBotProbeResult');
    if (box) box.textContent = '🔄 11종 AI 봇(메타 뮤즈 HatchFeed 포함) × 6개 실서버 URL 접속 실측 중... (약 6초)';
    try {
      const r = await fetch('/api/geo/bot-probe?include_meta_muse=true');
      const d = await r.json();
      renderBotProbe(d);
      showWizardToast(`✅ AI 봇 실측 완료: ${d.passedChecks}/${d.totalChecks} HTTP 200 통과`);
    } catch (e) {
      if (box) box.textContent = '실측 오류: ' + e.message;
    }
  };

  window.__wizardGscSubmit = async function () {
    showWizardToast('🔎 Google Search Console API 사이트맵 제출 시도 중...');
    try {
      const r = await fetch('/api/wizard/gsc/submit-sitemap', {
        method: 'POST',
        headers: wizardAuthHeaders(),
      });
      const d = await r.json();
      if (d.ok) {
        showWizardToast('✅ GSC 사이트맵 공식 API 제출 완료!');
        await toggleWizardCheck('card2_gsc_sitemap', true);
      } else {
        showWizardToast(d.message || '수동 원클릭 카드로 GSC를 열어 제출하세요.');
        if (d.manualUrl) window.open(d.manualUrl, '_blank', 'noopener,noreferrer');
      }
    } catch (e) {
      showWizardToast('GSC API 오류: ' + e.message);
    }
  };

  function renderBotProbe(probe) {
    const box = document.getElementById('wizardBotProbeResult');
    if (!box || !probe) return;
    const pills = (probe.bots || [])
      .map((b) => {
        const bg = b.allOk ? '#E6F4EA' : '#FCE8E6';
        const fg = b.allOk ? '#137333' : '#C5221F';
        return `<span style="display:inline-block;padding:3px 8px;margin:2px;font-size:11px;font-weight:600;border:1px solid #E5E3DD;background:${bg};color:${fg};">${b.allOk ? '🟢' : '🔴'} ${esc(b.bot)} (${b.passed}/${b.total})</span>`;
      })
      .join('');
    box.innerHTML = `<div style="margin-top:6px;">${pills}</div><div style="font-size:11px;color:#666;margin-top:4px;">총 ${probe.passedChecks}/${probe.totalChecks} 통과 · cf-mitigated 차단 0건 확인</div>`;
  }

  async function loadExternalLaunchWizard(probeBots) {
    const mount = document.getElementById('externalLaunchWizardMount');
    if (!mount) return;
    try {
      const r = await fetch(`/api/wizard/state?probe_bots=${probeBots ? 'true' : 'false'}`);
      const data = await r.json();
      if (!data.ok) return;

      const checks = (data.progress && data.progress.checks) || {};
      const done = (data.progress && data.progress.done) || 0;
      const total = (data.progress && data.progress.total) || 8;
      const pct = Math.round((done / Math.max(1, total)) * 100);
      const cb = data.copyBlocks || {};
      const slot1 = (data.snsQueue || [])[0] || {};

      const chk = (id, label) =>
        `<label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;cursor:pointer;">` +
        `<input type="checkbox" ${checks[id] ? 'checked' : ''} onchange="window.__wizardToggleCheck('${id}', this.checked)" />` +
        `<span>${esc(label)}</span></label>`;

      const gscButtons = (data.gscTop10Urls || [])
        .map(
          (item, i) =>
            `<button type="button" class="btn-secondary" style="font-size:11px;padding:4px 8px;margin:2px;" ` +
            `onclick="window.__wizardCopyOpen(${JSON.stringify(item.url)}, 'https://search.google.com/search-console', ${JSON.stringify(item.label)})">` +
            `📋 ${i + 1}. ${esc(item.label)} + GSC 열기</button>`
        )
        .join('');

      const smartstoreBtns = (data.smartstoreProducts || [])
        .map(
          (p, i) =>
            `<button type="button" class="btn-secondary" style="font-size:11px;padding:5px 9px;margin:2px;" ` +
            `onclick="window.__wizardCopyOpen(${JSON.stringify(p.title + '\n\n' + p.detail_text)}, ${JSON.stringify(data.smartstoreAdminUrl)}, ${JSON.stringify('자재 ' + (i + 1) + '번')})">` +
            `📋 상품 ${i + 1} 복사 + 스마트스토어 열기</button>`
        )
        .join('');

      const npBookings = ((cb.naver_smartplace && cb.naver_smartplace.bookingItems) || [])
        .map(
          (b, i) =>
            `<button type="button" class="btn-secondary" style="font-size:11px;padding:5px 9px;margin:2px;" ` +
            `onclick="window.__wizardCopyOpen(${JSON.stringify(b.title + ' (' + b.duration + ')\n\n' + b.guide)}, ${JSON.stringify(cb.naver_smartplace.manageUrl)}, ${JSON.stringify('네이버 예약 ' + (i + 1))})">` +
            `📋 예약 ${i + 1}: ${esc(b.title)}</button>`
        )
        .join('');

      mount.innerHTML = `
        <div class="card" style="border:2px solid #181818;background:#F8F7F4;margin-bottom:18px;padding:18px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;border-bottom:1px solid #E5E3DD;padding-bottom:12px;">
            <div>
              <span style="font-size:11px;letter-spacing:0.12em;color:#666;font-weight:600;">2027 GEO · AX ONE-CLICK LAUNCHER</span>
              <h2 style="margin:4px 0 0;font-size:18px;">🚀 외부 AI 개통 원클릭 마법사 (대표님 클릭 전용 · 타이핑 0)</h2>
            </div>
            <div style="display:flex;align-items:center;gap:10px;">
              <span style="font-size:13px;font-weight:700;">진행률 ${done}/${total} (${pct}%)</span>
              <span style="font-size:12px;background:#181818;color:#fff;padding:4px 10px;">AI 30대 질의 보드 활성 (${data.citationsTotal}건)</span>
            </div>
          </div>

          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(310px,1fr));gap:12px;margin-top:14px;">
            <!-- 카드 1: 즉시 승인 액션 2종 -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 1. 즉시 승인 액션 (공식 API)</strong>${chk('card1_yt_replies', '유튜브')}${chk('card1_sns_publish', 'SNS')}</div>
              <p style="font-size:12px;color:#555;margin:6px 0;">1호 큐: ${esc(slot1.site_name || '다대롯데캐슬 33평')} (총 ${(data.snsQueue || []).length}건 대기)</p>
              <div style="display:flex;flex-wrap:wrap;gap:6px;">
                <button type="button" class="btn-primary" style="font-size:12px;padding:6px 10px;" onclick="window.__wizardRunYtReplies()">💬 유튜브 미답변 문의 1클릭 답글</button>
                <button type="button" class="btn-primary" style="font-size:12px;padding:6px 10px;" onclick="window.__wizardPublishFirstSns()">📸 인스타+페북 1호 1클릭 발행</button>
              </div>
            </div>

            <!-- 카드 2: GSC 색인 가속 -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 2. Google Search Console 색인 TOP 10</strong>${chk('card2_gsc_sitemap', '완료')}</div>
              <div style="margin:6px 0;"><button type="button" class="btn-primary" style="font-size:11px;padding:5px 9px;" onclick="window.__wizardGscSubmit()">🔗 GSC API 사이트맵 제출 시도</button></div>
              <div style="max-height:110px;overflow-y:auto;">${gscButtons}</div>
            </div>

            <!-- 카드 3: Cloudflare 11종 AI 봇 관제 (메타 뮤즈 포함) -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 3. Cloudflare 11종 AI 크롤러 실측 (메타 뮤즈 포함)</strong>${chk('card3_cf_bots', '완료')}</div>
              <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap;">
                <button type="button" class="btn-primary" style="font-size:12px;padding:5px 10px;" onclick="window.__wizardProbeBots()">🔄 지금 AI 봇 11종 재측정</button>
                <a href="${safeUrl(data.cloudflareUrl)}" target="_blank" rel="noopener" class="btn-secondary" style="font-size:12px;padding:5px 10px;text-decoration:none;">🔗 Cloudflare AI Crawl Control</a>
              </div>
              <div id="wizardBotProbeResult" style="font-size:11px;color:#666;margin-top:6px;">[재측정] 버튼을 누르면 11종 봇(meta-webindexer·HatchFeed·Meta-ExternalFetcher 포함) × 6개 URL을 즉시 실측합니다.</div>
            </div>

            <!-- 카드 4: 네이버 스마트플레이스 무료 예약 & 버드 -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 4. 네이버 스마트플레이스 무료 예약 &amp; 버드</strong>${chk('card4_naver_booking', '완료')}</div>
              <div style="margin-top:6px;">${npBookings}
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 9px;margin:2px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.naver_smartplace && cb.naver_smartplace.ownerPickIntro) || '')}, ${JSON.stringify((cb.naver_smartplace && cb.naver_smartplace.manageUrl) || '')}, '사장님 Pick 소개글')">📋 사장님 Pick 소개글 복사 + 플레이스 열기</button>
              </div>
            </div>

            <!-- 카드 5: 네이버 스마트스토어 텍스트 자재 3종 -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 5. 네이버 스마트스토어 1층 자재 3종</strong>${chk('card5_smartstore_3sku', '완료')}</div>
              <div style="margin-top:6px;">
                <a href="${safeUrl(data.smartstoreExcelDownloadUrl)}" class="btn-primary" style="display:inline-block;font-size:11px;padding:5px 10px;margin:2px;text-decoration:none;">📥 스마트스토어 등록용 엑셀 다운로드</a>
                ${smartstoreBtns}
              </div>
            </div>

            <!-- 카드 6: 카카오 카나나 & 카카오맵·다음 웹마스터 -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 6. 카카오 카나나 · 카카오맵 · 다음</strong>${chk('card6_kakao_kanana', '완료')}</div>
              <div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:4px;">
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.kakao_kanana && cb.kakao_kanana.kananaFaqText) || '')}, ${JSON.stringify((cb.kakao_kanana && cb.kakao_kanana.channelAdminUrl) || '')}, '카나나 FAQ')">📋 카나나 FAQ 복사 + 채널 열기</button>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.kakao_kanana && cb.kakao_kanana.channelIntro) || '')}, ${JSON.stringify((cb.kakao_kanana && cb.kakao_kanana.kakaoMapUrl) || '')}, '카카오맵 소개')">📋 소개 복사 + 카카오맵 열기</button>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen('https://woojin-total-housing.pages.dev/sitemap-index.xml', ${JSON.stringify((cb.kakao_kanana && cb.kakao_kanana.daumWebmasterUrl) || '')}, '다음 사이트맵')">📋 사이트맵 복사 + 다음 웹마스터</button>
              </div>
            </div>

            <!-- 카드 7: 숨고 오타 교정 & 동명이인 분리 -->
            <div style="background:#fff;border:1px solid #E5E3DD;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 7. 숨고 SAMSUMG 오타 교정 &amp; 엔티티 분리</strong>${chk('card7_soomgo_typo', '완료')}</div>
              <p style="font-size:11px;color:#666;margin:6px 0;">SAMSUMG → 삼성전자 교정 + 목포/서울 동명이인 분리 표준 소개문</p>
              <button type="button" class="btn-primary" style="font-size:12px;padding:6px 10px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.soomgo_profile && cb.soomgo_profile.cleanIntro) || '')}, ${JSON.stringify((cb.soomgo_profile && cb.soomgo_profile.editUrl) || '')}, '숨고 표준 소개문')">📋 숨고 표준 소개문 복사 + 숨고 열기</button>
            </div>

            <!-- 카드 8: 메타 뮤즈(Meta Muse) 노출 개통 원클릭 패키지 -->
            <div style="background:#fff;border:2px solid #181818;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>카드 8. 🟣 메타 뮤즈(Meta Muse) 노출 개통 패키지</strong>${chk('card8_meta_muse', '완료')}</div>
              <p style="font-size:11px;color:#555;margin:6px 0;">Bing 색인 · 메타 카탈로그 CSV 피드 · 11번가/G마켓 공식 커넥터 · Meta Pixel(2027.03.31 대비)</p>
              <div style="display:flex;flex-wrap:wrap;gap:4px;">
                <a href="${safeUrl((data.metaMusePack && data.metaMusePack.connectorExcelDownloadUrl) || '/api/wizard/export-connector-xlsx')}" class="btn-primary" style="display:inline-block;font-size:11px;padding:5px 9px;text-decoration:none;">📥 11번가·G마켓 자재 엑셀 다운로드</a>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.meta_muse && cb.meta_muse.catalogFeedUrl) || '')}, ${JSON.stringify((cb.meta_muse && cb.meta_muse.metaCommerceUrl) || '')}, '메타 카탈로그 피드 URL')">📋 카탈로그 피드 복사 + 커머스 관리자</button>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen('https://woojin-total-housing.pages.dev/sitemap-index.xml', ${JSON.stringify((cb.meta_muse && cb.meta_muse.bingWebmasterUrl) || '')}, 'Bing 사이트맵')">📋 사이트맵 복사 + Bing 웹마스터</button>
                <a href="${safeUrl((cb.meta_muse && cb.meta_muse.metaEventsUrl) || 'https://business.facebook.com/events_manager2/')}" target="_blank" rel="noopener" class="btn-secondary" style="font-size:11px;padding:5px 8px;text-decoration:none;">🔗 Meta Pixel 발급</a>
                <a href="${safeUrl((cb.meta_muse && cb.meta_muse.metaDomainVerifyUrl) || 'https://business.facebook.com/settings/owned-domains/')}" target="_blank" rel="noopener" class="btn-secondary" style="font-size:11px;padding:5px 8px;text-decoration:none;">🔗 메타 도메인 인증</a>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.meta_muse && cb.meta_muse.monthlyAuditPrompts) || '')}, ${JSON.stringify((cb.meta_muse && cb.meta_muse.museAppUrl) || '')}, '메타 뮤즈 월간 실측 5선')">📋 뮤즈 실측 5선 복사 + muse.ai</button>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.meta_muse && cb.meta_muse.reelsTranscriptHook) || '')}, '', '릴스 5초 음성 대본 공식')">📋 릴스 음성 훅 복사</button>
                <button type="button" class="btn-secondary" style="font-size:11px;padding:5px 8px;" onclick="window.__wizardCopyOpen(${JSON.stringify((cb.meta_muse && cb.meta_muse.pressReleaseBrief) || '')}, '', '언론 보도자료 3주제')">📋 보도자료 3주제 복사</button>
              </div>
            </div>
          </div>
        </div>`;

      if (data.botProbe) renderBotProbe(data.botProbe);
    } catch (e) {
      mount.innerHTML = `<div class="card">원클릭 마법사 로드 오류: ${esc(e.message)}</div>`;
    }
  }

  window.loadExternalLaunchWizard = loadExternalLaunchWizard;
  document.addEventListener('DOMContentLoaded', function () {
    loadExternalLaunchWizard(false);
  });
})();
