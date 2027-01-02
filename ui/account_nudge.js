/* Prometheus Free Personal Account Onboarding Hub, Contextual Nudges & 3-Step HF Wizard */
(function () {
  'use strict';

  const HF_SIGNUP_URL = 'https://huggingface.co/join';
  const HF_TOKENS_URL = 'https://huggingface.co/settings/tokens';
  const PHOTO_DISMISS_KEY = 'studio01_photo_cf_nudge_dismissed';
  const VIDEO_DISMISS_KEY = 'studio01_video_hf_nudge_dismissed';

  const nState = {
    cfPersonal: false,
    hfConfigured: false,
    hfUsername: '',
    hfCurSec: 0,
    hfRunsRem: 0,
    cfUsed: 0,
    cfLimit: 10,
    photoDismissed: false,
    videoDismissed: false,
    hfStep: 1,
    hfConnecting: false,
  };

  try {
    nState.photoDismissed = sessionStorage.getItem(PHOTO_DISMISS_KEY) === '1';
    nState.videoDismissed = sessionStorage.getItem(VIDEO_DISMISS_KEY) === '1';
  } catch {}

  function S() { return window.__STUDIO01__ || null; }
  function $(id) { return document.getElementById(id); }
  function api() { const ctx = S(); return ctx && ctx.state ? ctx.state.api : null; }
  function isEn() { const ctx = S(); return Boolean(ctx && ctx.state && ctx.state.lang === 'en'); }
  function toast(msg, kind) { const ctx = S(); if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info'); }

  function syncHub() {
    const hub = $('free-setup-hub');
    if (!hub) return;
    const en = isEn();
    const linked = (nState.cfPersonal ? 1 : 0) + (nState.hfConfigured ? 1 : 0);

    hub.classList.toggle('border-[#22C55E]/45', linked === 2);
    hub.classList.toggle('border-accent/40', linked < 2);

    const badge = $('hub-progress-badge');
    if (badge) {
      badge.textContent = linked === 2 ? '2/2 ✓' : `${linked}/2`;
      badge.className = linked === 2
        ? 'font-mono text-[9.5px] font-semibold px-2 py-0.5 border border-[#22C55E]/50 bg-[#22C55E]/15 text-[#4ADE80] rounded shrink-0'
        : 'font-mono text-[9.5px] font-semibold px-2 py-0.5 border border-accent/50 bg-accent/15 text-accent rounded shrink-0';
    }

    const bar = $('hub-progress-bar');
    if (bar) {
      bar.style.width = `${linked * 50}%`;
      bar.className = linked === 2
        ? 'h-full bg-[#22C55E] transition-[width] duration-300'
        : 'h-full bg-accent transition-[width] duration-300';
    }

    const sub = $('hub-sub-text');
    if (sub) {
      sub.textContent = linked === 2
        ? (en ? 'All set! Both free personal accounts are active.' : 'Harika! İki ücretsiz kişisel hesabın da aktif.')
        : (en ? 'Link both free personal accounts in ~2 minutes to skip shared-pool bottlenecks.' : 'Ortak havuz limitine takılmadan iki ücretsiz kişisel hesabını 2 dakikada bağla.');
    }

    const cfSt = $('hub-cf-status');
    const cfBtn = $('btn-hub-cf');
    if (cfSt) {
      cfSt.textContent = nState.cfPersonal
        ? (en ? '✓ Linked · 10,000 Neurons/day' : '✓ Bağlı · 10.000 Neurons/gün')
        : (en ? 'Shared pool (10 photos/day)' : 'Ortak havuz (10 foto/gün)');
      cfSt.className = nState.cfPersonal ? 'font-mono text-[9.5px] text-[#4ADE80]' : 'font-mono text-[9.5px] text-accent';
    }
    if (cfBtn) {
      cfBtn.textContent = nState.cfPersonal
        ? (en ? 'Summary / Manage' : 'Özet / Yönet')
        : (en ? '✦ Connect Free (2 min)' : '✦ Ücretsiz Bağla (2 dk)');
    }

    const hfSt = $('hub-hf-status');
    const hfBtn = $('btn-hub-hf');
    if (hfSt) {
      if (nState.hfConfigured) {
        const u = nState.hfUsername ? `@${nState.hfUsername}` : (en ? 'Linked' : 'Bağlı');
        const extra = nState.hfCurSec > 0 ? ` · ${Math.round(nState.hfCurSec)}s GPU` : '';
        hfSt.textContent = `✓ ${u}${extra}`;
        hfSt.className = 'font-mono text-[9.5px] text-[#4ADE80]';
      } else {
        hfSt.textContent = en ? 'No token linked yet' : 'Henüz token bağlı değil';
        hfSt.className = 'font-mono text-[9.5px] text-[#93C5FD]';
      }
    }
    if (hfBtn) {
      hfBtn.textContent = nState.hfConfigured
        ? (en ? 'Update Token' : 'Token Güncelle')
        : (en ? '✦ Connect Free (30s)' : '✦ Ücretsiz Bağla (30 sn)');
    }
  }

  function syncPhotoNudge() {
    const card = $('photo-cf-nudge-card');
    if (!card) return;
    const threshold = Math.max(1, nState.cfLimit - 3);
    const shouldShow = !nState.cfPersonal && !nState.photoDismissed && nState.cfUsed >= threshold;
    card.classList.toggle('hidden', !shouldShow);
    if (!shouldShow) return;

    const rem = Math.max(0, nState.cfLimit - nState.cfUsed);
    const txt = $('photo-cf-nudge-text');
    if (txt) {
      if (rem === 0) {
        txt.textContent = isEn()
          ? `Shared pool daily limit reached (${nState.cfLimit}/${nState.cfLimit}). Link your own free Cloudflare account in 2 min to keep creating.`
          : `Ortak havuzda günlük ${nState.cfLimit}/${nState.cfLimit} fotoğraf hakkın doldu. Kendi ücretsiz Cloudflare hesabını 2 dakikada bağlayıp beklemeden devam et.`;
      } else {
        txt.textContent = isEn()
          ? `Only ${rem}/${nState.cfLimit} shared free photos left today. Link your free Cloudflare account in 2 min for ~57–170/day (no card).`
          : `Bugün ortak havuzda yalnızca ${rem}/${nState.cfLimit} fotoğraf hakkın kaldı. Kendi ücretsiz Cloudflare hesabını 2 dakikada bağla, günde ~57–170 fotoğrafa çıkar (kart gerekmez).`;
      }
    }
  }

  function syncVideoNudge() {
    const card = $('video-hf-nudge-card');
    if (!card) return;
    const sel = $('vid-model-select');
    const curVal = sel ? String(sel.value || '') : '';
    const isHfModel = curVal.startsWith('hf_');
    const shouldShow = !nState.hfConfigured && !nState.videoDismissed && isHfModel;
    card.classList.toggle('hidden', !shouldShow);
  }

  function syncAll() {
    syncHub();
    syncPhotoNudge();
    syncVideoNudge();
  }

  // --- 3-Step Interactive Hugging Face Setup Wizard ---
  function setHfError(msg) {
    const box = $('hf-wiz-error');
    if (!box) return;
    if (!msg) {
      box.classList.add('hidden');
      box.textContent = '';
      return;
    }
    box.textContent = String(msg);
    box.classList.remove('hidden');
  }

  function updateHfTokenHint() {
    const input = $('hf-wiz-token');
    const st = $('hf-wiz-token-status');
    if (!input || !st) return;
    const raw = input.value.trim();
    if (!raw) {
      st.className = 'font-mono text-[10px] text-muted min-h-[16px]';
      st.textContent = isEn()
        ? 'Stored only in your local OS encrypted keyring.'
        : 'Token yalnızca cihazınızdaki şifreli kasada (keyring) saklanır.';
      return;
    }
    if (raw.startsWith('hf_') && raw.length >= 20 && !/\s/.test(raw)) {
      st.className = 'font-mono text-[10px] text-[#4ADE80] min-h-[16px]';
      st.textContent = isEn()
        ? `✓ Valid Read token format (${raw.length} chars)`
        : `✓ Token formatı uygun (${raw.length} karakter)`;
    } else {
      st.className = 'font-mono text-[10px] text-[#F59E0B] min-h-[16px]';
      st.textContent = isEn()
        ? 'Paste a Hugging Face token starting with "hf_" (min 20 chars, no spaces).'
        : '"hf_" ile başlayan, boşluksuz en az 20 karakterlik token yapıştırın.';
    }
  }

  function goHfStep(step) {
    const next = Math.max(1, Math.min(4, Math.round(Number(step) || 1)));
    nState.hfStep = next;
    setHfError('');

    ['hf-wiz-step-1', 'hf-wiz-step-2', 'hf-wiz-step-3', 'hf-wiz-done'].forEach((id, idx) => {
      const el = $(id);
      if (el) el.classList.toggle('hidden', idx + 1 !== next);
    });

    document.querySelectorAll('#hf-wiz-stepper button[data-hfstep]').forEach((btn) => {
      const s = Number(btn.dataset.hfstep);
      btn.classList.remove('border-[#60A5FA]', 'bg-[#60A5FA]/15', 'text-[#93C5FD]', 'border-[#22C55E]/60', 'bg-[#22C55E]/10', 'text-[#4ADE80]', 'border-line', 'bg-bg', 'text-muted');
      if (s === next) {
        btn.classList.add('border-[#60A5FA]', 'bg-[#60A5FA]/15', 'text-[#93C5FD]');
      } else if (s < next || next === 4) {
        btn.classList.add('border-[#22C55E]/60', 'bg-[#22C55E]/10', 'text-[#4ADE80]');
      } else {
        btn.classList.add('border-line', 'bg-bg', 'text-muted');
      }
    });

    const backBtn = $('btn-hf-wiz-back');
    const nextBtn = $('btn-hf-wiz-next');
    const connBtn = $('btn-hf-wiz-connect');
    const finBtn = $('btn-hf-wiz-finish');
    if (backBtn) backBtn.classList.toggle('hidden', next === 1 || next === 4);
    if (nextBtn) nextBtn.classList.toggle('hidden', next >= 3);
    if (connBtn) connBtn.classList.toggle('hidden', next !== 3);
    if (finBtn) finBtn.classList.toggle('hidden', next !== 4);

    if (next === 3) updateHfTokenHint();
  }

  function openHFWizard(startStep) {
    const dlg = $('hf-wizard-modal');
    if (!dlg || typeof dlg.showModal !== 'function') return;
    const welcome = $('welcome-modal');
    if (welcome && welcome.open && typeof welcome.close === 'function') welcome.close();
    goHfStep(startStep || 1);
    if (!dlg.open) dlg.showModal();
  }

  function closeHFWizard() {
    const dlg = $('hf-wizard-modal');
    if (dlg && dlg.open) dlg.close();
  }

  async function openExternal(url) {
    const bridge = api();
    if (!bridge || typeof bridge.open_external_url !== 'function') return;
    const res = await bridge.open_external_url(url);
    if (res && res.ok) {
      toast(isEn() ? 'Opened in browser — return here after copying your token.' : 'Tarayıcıda açıldı — tokenı kopyalayıp buraya dönün.', 'info');
    }
  }

  async function connectHFToken() {
    if (nState.hfConnecting) return;
    const input = $('hf-wiz-token');
    const raw = input ? input.value.trim() : '';
    if (!raw.startsWith('hf_') || raw.length < 20 || /\s/.test(raw)) {
      setHfError(
        isEn()
          ? 'Please paste a valid Hugging Face Read token starting with "hf_" (min 20 chars).'
          : 'Lütfen "hf_" ile başlayan, en az 20 karakterlik geçerli bir Hugging Face Read token yapıştırın.'
      );
      if (input) input.focus();
      return;
    }
    const bridge = api();
    if (!bridge || typeof bridge.save_key !== 'function') {
      setHfError(isEn() ? 'Bridge not ready.' : 'Uygulama köprüsü hazır değil.');
      return;
    }

    nState.hfConnecting = true;
    setHfError('');
    const btn = $('btn-hf-wiz-connect');
    const prevTxt = btn ? btn.textContent : '';
    if (btn) {
      btn.disabled = true;
      btn.textContent = isEn() ? 'VERIFYING...' : 'DOĞRULANIYOR...';
    }
    try {
      const saveRes = await bridge.save_key('huggingface', raw);
      if (!saveRes || !saveRes.ok) {
        setHfError((saveRes && saveRes.error) || (isEn() ? 'Failed to save token.' : 'Token kaydedilemedi.'));
        return;
      }
      if (input) input.value = '';
      nState.hfConfigured = true;
      const ctx = S();
      if (ctx && typeof ctx.onCloudflareUpdated === 'function') {
        ctx.onCloudflareUpdated(saveRes);
      }
      let q = null;
      if (window.StudioHFQuota && typeof window.StudioHFQuota.refresh === 'function') {
        q = await window.StudioHFQuota.refresh(true);
      }
      const doneMeta = $('hf-wiz-done-meta');
      if (doneMeta) {
        const userTxt = q && q.username ? `@${q.username}` : 'Hugging Face';
        const secTxt = q && q.current_sec ? `${Math.round(q.current_sec)}s GPU` : '~300s GPU';
        doneMeta.textContent = `${userTxt} · ${secTxt}`;
      }
      syncAll();
      goHfStep(4);
      toast(isEn() ? 'Personal Hugging Face account linked!' : 'Kişisel Hugging Face hesabınız bağlandı!', 'ok');
    } catch (err) {
      setHfError(String(err || 'Error'));
    } finally {
      nState.hfConnecting = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = prevTxt || (isEn() ? 'Verify & Connect' : 'Doğrula ve Bağla');
      }
    }
  }

  function bindEvents() {
    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };

    on('btn-hub-cf', 'click', () => {
      if (window.StudioCFWizard && typeof window.StudioCFWizard.open === 'function') {
        window.StudioCFWizard.open(nState.cfPersonal ? 4 : 1);
      }
    });
    on('btn-hub-hf', 'click', () => openHFWizard(nState.hfConfigured ? 3 : 1));

    on('btn-photo-cf-nudge-open', 'click', () => {
      if (window.StudioCFWizard && typeof window.StudioCFWizard.open === 'function') {
        window.StudioCFWizard.open(1);
      }
    });
    on('btn-photo-cf-nudge-close', 'click', () => {
      nState.photoDismissed = true;
      try { sessionStorage.setItem(PHOTO_DISMISS_KEY, '1'); } catch {}
      syncPhotoNudge();
    });

    on('btn-video-hf-nudge-open', 'click', () => openHFWizard(1));
    on('btn-video-hf-nudge-close', 'click', () => {
      nState.videoDismissed = true;
      try { sessionStorage.setItem(VIDEO_DISMISS_KEY, '1'); } catch {}
      syncVideoNudge();
    });
    on('vid-model-select', 'change', syncVideoNudge);

    on('btn-hf-wiz-close', 'click', closeHFWizard);
    on('btn-hf-wiz-finish', 'click', closeHFWizard);
    on('btn-hf-wiz-back', 'click', () => goHfStep(nState.hfStep - 1));
    on('btn-hf-wiz-next', 'click', () => goHfStep(nState.hfStep + 1));
    on('btn-hf-wiz-connect', 'click', connectHFToken);
    on('btn-hf-wiz-signup', 'click', () => openExternal(HF_SIGNUP_URL));
    on('btn-hf-wiz-tokens', 'click', () => openExternal(HF_TOKENS_URL));
    on('hf-wiz-token', 'input', updateHfTokenHint);
    on('btn-hf-wiz-eye', 'click', () => {
      const inp = $('hf-wiz-token');
      const eye = $('btn-hf-wiz-eye');
      if (!inp || !eye) return;
      const show = inp.type === 'password';
      inp.type = show ? 'text' : 'password';
      eye.textContent = show ? (isEn() ? 'Hide' : 'Gizle') : (isEn() ? 'Show' : 'Göster');
    });

    const dlg = $('hf-wizard-modal');
    if (dlg) {
      dlg.addEventListener('click', (ev) => {
        if (ev.target === dlg) closeHFWizard();
      });
    }
    document.querySelectorAll('#hf-wiz-stepper button[data-hfstep]').forEach((btn) => {
      btn.addEventListener('click', () => goHfStep(Number(btn.dataset.hfstep)));
    });

    if (window.StudioBus && typeof window.StudioBus.on === 'function') {
      window.StudioBus.on('status:updated', (st) => {
        if (!st) return;
        nState.cfPersonal = Boolean(st.cloudflare_personal);
        nState.hfConfigured = Boolean(st.hf_configured);
        syncAll();
      });
      window.StudioBus.on('usage:updated', (u) => {
        if (!u) return;
        if (typeof u.isPersonal === 'boolean') nState.cfPersonal = u.isPersonal;
        if (Number.isFinite(Number(u.usedImgs))) nState.cfUsed = Number(u.usedImgs);
        if (Number.isFinite(Number(u.limitImgs)) && Number(u.limitImgs) > 0) nState.cfLimit = Number(u.limitImgs);
        syncAll();
      });
      window.StudioBus.on('hf:quota', (q) => {
        if (!q) return;
        nState.hfConfigured = Boolean(q.configured);
        nState.hfUsername = String(q.username || '');
        nState.hfCurSec = Number(q.current_sec || 0);
        nState.hfRunsRem = Number(q.runs_remaining || 0);
        syncAll();
      });
      window.StudioBus.on('keys:updated', (ev) => {
        if (ev && ev.status) {
          nState.cfPersonal = Boolean(ev.status.cloudflare_personal);
          nState.hfConfigured = Boolean(ev.status.hf_configured);
        }
        syncAll();
      });
      window.StudioBus.on('lang:changed', () => {
        syncAll();
        updateHfTokenHint();
      });
    }

    syncAll();
  }

  window.StudioAccountNudge = {
    openHFWizard,
    closeHFWizard,
    syncAll,
    syncHub,
    syncPhotoNudge,
    syncVideoNudge,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
