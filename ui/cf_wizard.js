/* Prometheus Interactive Cloudflare Personal-Pool Setup Wizard (classic script for file:// WebView2) */
(function () {
  'use strict';

  const CF_SIGNUP_URL = 'https://dash.cloudflare.com/sign-up/workers-and-pages';
  const CF_DASH_URL = 'https://dash.cloudflare.com/';
  const CF_TOKENS_URL = 'https://dash.cloudflare.com/profile/api-tokens';

  const wState = {
    step: 1,
    isPersonal: false,
    bannerDismissed: false,
    connecting: false,
    extractedAccount: '',
    accountValid: false,
    tokenValid: false,
    lastMaskedAcct: '',
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function tr(key, fallback) {
    const ctx = S();
    if (ctx && typeof ctx.t === 'function') {
      const val = ctx.t(key);
      if (val && val !== key) return val;
    }
    return fallback !== undefined ? fallback : key;
  }

  function api() {
    const ctx = S();
    return ctx && ctx.state ? ctx.state.api : null;
  }

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function extractAccountIdClient(raw) {
    const cleaned = String(raw || '').trim();
    if (!cleaned) return '';
    const m = cleaned.match(/(?<![0-9a-fA-F])([0-9a-fA-F]{32})(?![0-9a-fA-F])/);
    return m ? m[1].toLowerCase() : '';
  }

  function maskAccount(acct) {
    if (!acct || acct.length < 8) return acct || '—';
    return `${acct.slice(0, 4)}••••${acct.slice(-4)}`;
  }

  function setError(msg) {
    const box = $('cf-wiz-error');
    if (!box) return;
    if (!msg) {
      box.classList.add('hidden');
      box.textContent = '';
      return;
    }
    box.textContent = String(msg);
    box.classList.remove('hidden');
  }

  function updateAccountStatus() {
    const input = $('cf-wiz-account');
    const st = $('cf-wiz-account-status');
    const raw = input ? input.value.trim() : '';
    const acct = extractAccountIdClient(raw);
    wState.extractedAccount = acct;
    wState.accountValid = Boolean(acct);
    if (!st) return;

    if (!raw) {
      st.className = 'font-mono text-[10px] text-muted min-h-[16px]';
      st.textContent = tr(
        'cfWiz.acctHintIdle',
        '32 karakterlik Account ID veya dash.cloudflare.com/... adresinin tamamını yapıştırabilirsiniz.'
      );
      return;
    }
    if (acct) {
      st.className = 'font-mono text-[10px] text-[#22C55E] min-h-[16px]';
      st.textContent = isEn()
        ? `✓ Account ID detected (${maskAccount(acct)})`
        : `✓ Account ID algılandı (${maskAccount(acct)})`;
    } else {
      st.className = 'font-mono text-[10px] text-[#F59E0B] min-h-[16px]';
      st.textContent = tr(
        'cfWiz.acctHintBad',
        '32 karakterlik hex Account ID bulunamadı. Cloudflare panelindeki tarayıcı adresini kopyalayıp buraya yapıştırın.'
      );
    }
  }

  function updateTokenStatus() {
    const input = $('cf-wiz-token');
    const st = $('cf-wiz-token-status');
    const raw = input ? input.value.trim() : '';
    const bad = !raw || raw.length < 20 || /\s/.test(raw) || /^https?:\/\//i.test(raw);
    wState.tokenValid = !bad;
    if (!st) return;

    if (!raw) {
      st.className = 'font-mono text-[10px] text-muted min-h-[16px]';
      st.textContent = tr(
        'cfWiz.tokHintIdle',
        'Token yalnızca cihazınızdaki şifreli kasada (keyring) saklanır.'
      );
      return;
    }
    if (!bad) {
      st.className = 'font-mono text-[10px] text-[#22C55E] min-h-[16px]';
      st.textContent = isEn()
        ? `✓ Token format looks valid (${raw.length} chars)`
        : `✓ Token formatı uygun (${raw.length} karakter)`;
    } else {
      st.className = 'font-mono text-[10px] text-[#F59E0B] min-h-[16px]';
      st.textContent = tr(
        'cfWiz.tokHintBad',
        'URL değil, boşluksuz en az 20 karakterlik API Token yapıştırın.'
      );
    }
  }

  function updateSimulator() {
    const slider = $('cf-wiz-sim-users');
    const valEl = $('cf-wiz-sim-users-val');
    const sharedEl = $('cf-wiz-sim-shared');
    const sharedBar = $('cf-wiz-sim-shared-bar');
    const personalEl = $('cf-wiz-sim-personal');
    if (!slider) return;
    const users = Math.max(1, Math.min(50, Math.round(Number(slider.value) || 30)));
    const perUserExact = 57 / users;
    const perUserTxt = perUserExact >= 2
      ? Math.round(perUserExact).toString()
      : perUserExact.toFixed(1);
    if (valEl) valEl.textContent = isEn() ? `${users} users` : `${users} kişi`;
    if (sharedEl) {
      sharedEl.textContent = isEn()
        ? `~${perUserTxt} images / user / day`
        : `~${perUserTxt} görsel / kişi / gün`;
    }
    if (sharedBar) {
      const pct = Math.max(3, Math.min(100, Math.round((perUserExact / 57) * 100)));
      sharedBar.style.width = `${pct}%`;
      sharedBar.className = users >= 15
        ? 'h-full bg-[#EF4444] transition-[width] duration-200'
        : (users >= 5 ? 'h-full bg-accent transition-[width] duration-200' : 'h-full bg-[#22C55E] transition-[width] duration-200');
    }
    if (personalEl) {
      personalEl.textContent = isEn()
        ? '~57 images / user / day (fixed)'
        : '~57 görsel / kişi / gün (sabit)';
    }
  }

  function goStep(n) {
    const next = Math.max(1, Math.min(4, Math.round(Number(n) || 1)));
    wState.step = next;
    setError('');

    for (let i = 1; i <= 4; i++) {
      const panel = $(`cf-wiz-step-${i}`);
      if (panel) panel.classList.toggle('hidden', i !== next);
    }

    document.querySelectorAll('#cf-wiz-stepper button[data-cfstep]').forEach((btn) => {
      const s = Number(btn.dataset.cfstep);
      btn.classList.remove('border-accent', 'bg-accent/15', 'text-accent', 'border-[#22C55E]/60', 'bg-[#22C55E]/10', 'text-[#22C55E]', 'border-line', 'bg-bg', 'text-muted');
      if (s === next) {
        btn.classList.add('border-accent', 'bg-accent/15', 'text-accent');
      } else if (s < next || (s === 4 && wState.isPersonal)) {
        btn.classList.add('border-[#22C55E]/60', 'bg-[#22C55E]/10', 'text-[#22C55E]');
      } else {
        btn.classList.add('border-line', 'bg-bg', 'text-muted');
      }
    });

    const backBtn = $('cf-wiz-back-btn');
    const nextBtn = $('cf-wiz-next-btn');
    const connBtn = $('cf-wiz-connect-btn');
    const finBtn = $('cf-wiz-finish-btn');

    if (backBtn) backBtn.classList.toggle('hidden', next === 1 || next === 4);
    if (nextBtn) nextBtn.classList.toggle('hidden', next >= 3);
    if (connBtn) connBtn.classList.toggle('hidden', next !== 3);
    if (finBtn) finBtn.classList.toggle('hidden', next !== 4);

    if (next === 1) updateSimulator();
    if (next === 2) updateAccountStatus();
    if (next === 3) updateTokenStatus();
  }

  function syncPersonalState(status) {
    const personal = Boolean(status && status.cloudflare_personal);
    wState.isPersonal = personal;
    const ctx = S();
    if (ctx && ctx.state) ctx.state.cfPersonal = personal;

    const banner = $('shared-pool-banner');
    if (banner) {
      const show = !personal && !wState.bannerDismissed;
      banner.classList.toggle('hidden', !show);
      banner.classList.toggle('flex', show);
    }

    const wizPill = $('cf-wiz-header-pill');
    if (wizPill) {
      wizPill.className = personal
        ? 'font-mono text-[9px] uppercase tracking-wider px-2 py-0.5 border border-[#22C55E]/50 bg-[#22C55E]/10 text-[#22C55E] shrink-0'
        : 'font-mono text-[9px] uppercase tracking-wider px-2 py-0.5 border border-accent/50 bg-accent/10 text-accent shrink-0';
      wizPill.textContent = personal
        ? tr('cfWiz.pillPersonal', 'KİŞİSEL KOTA AKTİF')
        : tr('cfWiz.pillShared', 'ORTAK HAVUZ');
    }

    const settingsBadge = $('cf-settings-status-badge');
    if (settingsBadge) {
      settingsBadge.className = personal
        ? 'font-mono text-[9px] uppercase tracking-wider px-2 py-0.5 border border-[#22C55E]/50 bg-[#22C55E]/10 text-[#22C55E] shrink-0'
        : 'font-mono text-[9px] uppercase tracking-wider px-2 py-0.5 border border-accent/50 bg-accent/10 text-accent shrink-0';
      settingsBadge.textContent = personal
        ? tr('cfWiz.pillPersonal', 'KİŞİSEL KOTA AKTİF')
        : tr('cfWiz.pillShared', 'ORTAK HAVUZ');
    }

    const settingsDesc = $('cf-settings-desc');
    if (settingsDesc) {
      settingsDesc.textContent = personal
        ? tr('cfWiz.settingsDescPersonal', 'Kendi ücretsiz Cloudflare hesabınız bağlı. Günlük 10.000 Neurons kotanız tamamen size özeldir.')
        : tr('cfWiz.settingsDescShared', 'Şu an tüm kullanıcılarla paylaşılan ortak ücretsiz havuzu kullanıyorsunuz (30 kişi kullanırsa hızla biter). 2 dakikada ücretsiz kendi hesabınızı bağlayabilirsiniz.');
    }

    const settingsBtn = $('btn-settings-cf-wizard');
    if (settingsBtn) {
      settingsBtn.textContent = personal
        ? tr('cfWiz.settingsBtnManage', 'Kurulum Özeti / Yenile')
        : tr('cfWiz.settingsBtnSetup', '✦ Adım Adım Kurulum Sihirbazı (2 dk)');
    }

    if (window.StudioPro && typeof window.StudioPro.refreshUsage === 'function') {
      window.StudioPro.refreshUsage();
    }
  }

  async function openExternal(url) {
    const bridge = api();
    if (!bridge || typeof bridge.open_external_url !== 'function') {
      toast(tr('cfWiz.openFail', 'Tarayıcı bağlantısı hazır değil.'), 'info');
      return;
    }
    const res = await bridge.open_external_url(url);
    if (res && res.ok) {
      toast(tr('cfWiz.openedBrowser', 'Tarayıcıda açıldı — işlemi bitirip buraya dönün.'), 'info');
    } else {
      toast((res && res.error) || tr('cfWiz.openFail', 'Bağlantı açılamadı.'), 'info');
    }
  }

  async function handleConnect() {
    if (wState.connecting) return;
    updateAccountStatus();
    updateTokenStatus();
    if (!wState.accountValid) {
      goStep(2);
      return;
    }
    const rawAcct = $('cf-wiz-account') ? $('cf-wiz-account').value.trim() : '';
    const rawTok = $('cf-wiz-token') ? $('cf-wiz-token').value.trim() : '';
    if (!wState.tokenValid) {
      setError(tr('cfWiz.tokHintBad', 'URL değil, boşluksuz en az 20 karakterlik API Token yapıştırın.'));
      if ($('cf-wiz-token')) $('cf-wiz-token').focus();
      return;
    }

    const bridge = api();
    if (!bridge || typeof bridge.connect_cloudflare_wizard !== 'function') {
      setError(tr('cfWiz.bridgeMissing', 'Uygulama bağlantısı hazır değil.'));
      return;
    }

    wState.connecting = true;
    setError('');
    const btn = $('cf-wiz-connect-btn');
    const prevLbl = btn ? btn.textContent : '';
    if (btn) {
      btn.disabled = true;
      btn.textContent = tr('cfWiz.verifying', 'DOĞRULANIYOR...');
    }

    try {
      const res = await bridge.connect_cloudflare_wizard(rawAcct, rawTok);
      if (!res || !res.ok) {
        setError((res && res.error) || tr('cfWiz.verifyFail', 'Cloudflare doğrulaması başarısız.'));
        return;
      }
      if ($('cf-wiz-token')) $('cf-wiz-token').value = '';
      wState.lastMaskedAcct = res.account_id_masked || maskAccount(wState.extractedAccount);
      if ($('cf-wiz-done-acct')) $('cf-wiz-done-acct').textContent = wState.lastMaskedAcct;

      const ctx = S();
      if (ctx && typeof ctx.onCloudflareUpdated === 'function') {
        ctx.onCloudflareUpdated(res);
      }
      syncPersonalState(res.status);
      goStep(4);
      toast(tr('cfWiz.connectedToast', 'Kişisel ücretsiz Cloudflare kotanız aktif!'), 'ok');
    } catch (err) {
      setError(String(err && err.message ? err.message : err));
    } finally {
      wState.connecting = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = prevLbl || tr('cfWiz.connectBtn', 'Doğrula ve Kaydet');
      }
    }
  }

  function open(startStep) {
    const dlg = $('cf-wizard-modal');
    if (!dlg || typeof dlg.showModal !== 'function') return;
    setError('');
    let target = Number(startStep) || 0;
    if (!target) {
      target = wState.isPersonal ? 4 : 1;
    }
    goStep(target);
    if (!dlg.open) dlg.showModal();
  }

  function close() {
    const dlg = $('cf-wizard-modal');
    if (dlg && dlg.open) dlg.close();
  }

  function bindEvents() {
    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };

    on('btn-banner-cf-wizard', 'click', () => open(1));
    on('btn-banner-cf-close', 'click', () => {
      wState.bannerDismissed = true;
      const banner = $('shared-pool-banner');
      if (banner) {
        banner.classList.add('hidden');
        banner.classList.remove('flex');
      }
    });
    on('btn-welcome-cf-wizard', 'click', () => {
      const welcome = $('welcome-modal');
      if (welcome && welcome.open) welcome.close();
      open(1);
    });
    on('btn-settings-cf-wizard', 'click', () => open(wState.isPersonal ? 4 : 1));
    on('cf-wiz-close', 'click', close);
    on('cf-wiz-finish-btn', 'click', close);
    on('cf-wiz-reconfig-btn', 'click', () => goStep(2));

    const dlg = $('cf-wizard-modal');
    if (dlg) {
      dlg.addEventListener('click', (ev) => {
        if (ev.target === dlg) close();
      });
    }

    document.querySelectorAll('#cf-wiz-stepper button[data-cfstep]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const s = Number(btn.dataset.cfstep);
        if (s === 4 && !wState.isPersonal) return;
        goStep(s);
      });
    });

    on('cf-wiz-back-btn', 'click', () => goStep(wState.step - 1));
    on('cf-wiz-next-btn', 'click', () => {
      if (wState.step === 2 && !wState.accountValid) {
        updateAccountStatus();
        if ($('cf-wiz-account')) $('cf-wiz-account').focus();
        return;
      }
      goStep(wState.step + 1);
    });
    on('cf-wiz-connect-btn', 'click', handleConnect);

    on('cf-wiz-sim-users', 'input', updateSimulator);
    on('cf-wiz-account', 'input', updateAccountStatus);
    on('cf-wiz-token', 'input', updateTokenStatus);
    on('cf-wiz-token-eye', 'click', () => {
      const tok = $('cf-wiz-token');
      const eye = $('cf-wiz-token-eye');
      if (!tok || !eye) return;
      const show = tok.type === 'password';
      tok.type = show ? 'text' : 'password';
      eye.textContent = show ? tr('cfWiz.hideTok', 'Gizle') : tr('cfWiz.showTok', 'Göster');
    });

    on('btn-cf-open-signup', 'click', () => openExternal(CF_SIGNUP_URL));
    on('btn-cf-open-dash', 'click', () => openExternal(CF_DASH_URL));
    on('btn-cf-open-tokens', 'click', () => openExternal(CF_TOKENS_URL));
  }

  window.StudioCFWizard = {
    open,
    close,
    goStep,
    syncPersonalState,
    onLanguageChange() {
      const ctx = S();
      syncPersonalState(ctx && ctx.state ? ctx.state.lastStatus : null);
      updateSimulator();
      updateAccountStatus();
      updateTokenStatus();
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
