/* Prometheus Live Hugging Face ZeroGPU Quota UI & Free Account Notifications */
(function () {
  'use strict';

  const HF_TOKENS_URL = 'https://huggingface.co/settings/tokens';
  const BANNER_DISMISS_KEY = 'studio01_hf_banner_dismissed';

  const hfState = {
    lastQuota: null,
    loading: false,
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function api() {
    const ctx = S();
    return ctx && ctx.state ? ctx.state.api : null;
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function goToTab(tabName) {
    const ctx = S();
    if (ctx && typeof ctx.switchTab === 'function') ctx.switchTab(tabName);
  }

  function formatResetEta(isoStr) {
    if (!isoStr) return isEn() ? 'rolling 24h window' : '24 saatlik pencere';
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return isEn() ? 'rolling 24h window' : '24 saatlik pencere';
    const diffMin = Math.max(0, Math.round((dt.getTime() - Date.now()) / 60000));
    const hrs = Math.floor(diffMin / 60);
    const mins = diffMin % 60;
    const hh = String(dt.getHours()).padStart(2, '0');
    const mm = String(dt.getMinutes()).padStart(2, '0');
    if (isEn()) {
      return hrs > 0 ? `resets in ${hrs}h ${mins}m (${hh}:${mm})` : `resets in ${mins}m (${hh}:${mm})`;
    }
    return hrs > 0 ? `${hrs}s ${mins}dk sonra sıfırlanır (${hh}:${mm})` : `${mins}dk sonra sıfırlanır (${hh}:${mm})`;
  }

  function syncBanner(data) {
    const banner = $('hf-free-banner');
    if (!banner) return;
    const configured = Boolean(data && data.configured);
    let dismissed = false;
    try {
      dismissed = sessionStorage.getItem(BANNER_DISMISS_KEY) === '1';
    } catch {}
    const shouldShow = !configured && !dismissed;
    banner.classList.toggle('hidden', !shouldShow);
    banner.classList.toggle('flex', shouldShow);
  }

  function render(data) {
    const q = data || hfState.lastQuota;
    if (!q) return;

    const en = isEn();
    const configured = Boolean(q.configured);
    const curSec = Math.round(Number(q.current_sec || 0));
    const baseSec = Math.round(Number(q.base_sec || 300));
    const usedSec = Math.round(Number(q.used_sec || 0));
    const pctUsed = Math.max(0, Math.min(100, Number(q.pct_used || 0)));
    const pctRem = Math.max(0, Math.min(100, Number(q.pct_remaining || 0)));
    const runsRem = Number(q.runs_remaining || 0);
    const runsLim = Number(q.runs_limit || 0);
    const userLabel = q.username ? `@${q.username}` : 'HuggingFace';
    const planText = q.is_pro ? 'PRO' : (en ? 'Free' : 'Ücretsiz');

    // 1. Header Pill
    const pillLbl = $('header-hf-label');
    const pillDot = $('header-hf-dot');
    const pillBtn = $('header-hf-pill');
    if (pillLbl) {
      if (!configured) {
        pillLbl.textContent = en ? 'HF FREE TOKEN' : 'HF TOKEN YOK';
      } else if (runsLim > 0) {
        pillLbl.textContent = `HF ${runsRem}/${runsLim} · ${curSec}s`;
      } else {
        pillLbl.textContent = `HF ${curSec}/${baseSec}s`;
      }
    }
    if (pillDot) {
      if (!configured) {
        pillDot.className = 'w-1.5 h-1.5 bg-accent';
      } else if (runsLim > 0 && runsRem === 0) {
        pillDot.className = 'w-1.5 h-1.5 bg-[#EF4444]';
      } else if ((runsLim > 0 && runsRem <= 2) || pctRem < 25) {
        pillDot.className = 'w-1.5 h-1.5 bg-[#F59E0B]';
      } else {
        pillDot.className = 'w-1.5 h-1.5 bg-[#22C55E]';
      }
    }
    if (pillBtn) {
      pillBtn.title = !configured
        ? (en
            ? 'Free Hugging Face Read token unlocks 4 AI Video + Voice Cloning + Music + SFX engines. Click to set up.'
            : 'Ücretsiz Hugging Face Read token ile 4 AI Video + Türkçe Ses Klonlama + AI Müzik + SFX motorlarını açın. Kurulum için tıklayın.')
        : `${userLabel} (${planText}) · ${curSec}/${baseSec}s GPU · ${runsRem}/${runsLim} ${en ? 'runs left' : 'hak kaldı'} · ${formatResetEta(q.runs_resets_at || q.resets_at)}`;
    }

    // 2. Settings Usage Dashboard Block
    const tierEl = $('usage-hf-tier');
    if (tierEl) {
      tierEl.textContent = configured
        ? `${userLabel} · ${planText}`
        : (en ? 'Token Not Linked' : 'Token Bağlı Değil');
    }
    const numsEl = $('usage-hf-nums');
    if (numsEl) {
      if (!configured) {
        numsEl.textContent = en ? '0 / 300s · Free Token Needed' : '0 / 300 sn · Ücretsiz Token Gerekli';
      } else if (q.error && runsLim === 0 && curSec === 0) {
        numsEl.textContent = en ? 'Quota unavailable' : 'Kota alınamadı';
      } else if (runsLim > 0) {
        numsEl.textContent = `${curSec} / ${baseSec} ${en ? 's left' : 'sn kaldı'} · ${runsRem}/${runsLim} ${en ? 'runs' : 'hak'}`;
      } else {
        numsEl.textContent = `${usedSec} / ${baseSec} ${en ? 's used' : 'sn kullanıldı'} (${pctUsed}%)`;
      }
    }
    const barEl = $('usage-hf-bar');
    if (barEl) {
      barEl.style.width = `${configured ? pctUsed : 0}%`;
      barEl.className = 'h-full transition-[width] duration-300 ' + (
        !configured
          ? 'bg-muted/40'
          : (pctUsed >= 90 || (runsLim > 0 && runsRem === 0) ? 'bg-[#EF4444]' : (pctUsed >= 70 ? 'bg-[#F59E0B]' : 'bg-[#60A5FA]'))
      );
    }
    const remEl = $('usage-hf-rem');
    if (remEl) {
      if (!configured) {
        remEl.textContent = en
          ? 'Create a free Hugging Face Read token (no card) to unlock ~5 min GPU & 8 AI runs/day across Video, Voice, Music & SFX.'
          : 'Kredi kartı gerekmeden ücretsiz Hugging Face Read token ekleyerek Video, Ses, Müzik ve SFX için günlük ~5 dk GPU (8 çalıştırma) kişisel kotasını açın.';
      } else if (q.error) {
        remEl.textContent = q.error;
      } else {
        const resetTxt = formatResetEta(q.runs_resets_at || q.resets_at);
        remEl.textContent = en
          ? `${curSec}s GPU left · ${runsRem}/${runsLim} daily runs left · ${resetTxt}`
          : `${curSec} sn GPU kaldı · ${runsRem}/${runsLim} günlük çalıştırma hakkı · ${resetTxt}`;
      }
    }

    // 3. Settings Free Hugging Face Card
    const badgeEl = $('hf-settings-status-badge');
    if (badgeEl) {
      if (configured) {
        badgeEl.textContent = en ? `LINKED · ${userLabel}` : `BAĞLI · ${userLabel}`;
        badgeEl.className = 'font-mono text-[9px] uppercase tracking-wider px-2 py-0.5 border border-[#22C55E]/50 bg-[#22C55E]/10 text-[#4ADE80] shrink-0';
      } else {
        badgeEl.textContent = en ? 'FREE · NO TOKEN' : 'ÜCRETSİZ · TOKEN YOK';
        badgeEl.className = 'font-mono text-[9px] uppercase tracking-wider px-2 py-0.5 border border-[#60A5FA]/50 bg-[#60A5FA]/10 text-[#93C5FD] shrink-0';
      }
    }
    const descEl = $('hf-settings-desc');
    if (descEl) {
      if (configured) {
        descEl.textContent = en
          ? `Your personal ${planText} Hugging Face account (${userLabel}) is active for Video (LTX-2.5, Hunyuan 1.5, MiniMax H3, Wan 2.2), Audio (Chatterbox TR, Qwen3-TTS, ACE-Music, MusicGen, MMAudio), and FLUX. Remaining: ${curSec}/${baseSec}s GPU · ${runsRem}/${runsLim} runs.`
          : `Kişisel ${planText} Hugging Face hesabınız (${userLabel}) Video (LTX-2.5, Hunyuan 1.5, MiniMax H3, Wan 2.2), Ses (Chatterbox TR, Qwen3-TTS, ACE-Music, MusicGen, MMAudio) ve FLUX için aktif. Kalan: ${curSec}/${baseSec} sn GPU · ${runsRem}/${runsLim} hak.`;
      } else {
        descEl.textContent = en
          ? 'Hugging Face is completely free (no credit card). Create a Read token (Settings → Access Tokens → Read) and paste it below under HuggingFace to unlock personal daily GPU quota (~5 min/day) for Video, Turkish Voice Cloning, AI Music, and Foley/SFX.'
          : 'Hugging Face tamamen ücretsizdir (kredi kartı gerekmez). Ücretsiz hesap açıp Settings → Access Tokens → Read yolundan bir token oluşturarak aşağıdaki HuggingFace kartına yapıştırdığınızda Video, Türkçe Ses Klonlama, AI Müzik ve SFX için günlük kişisel GPU kotanız (~5 dk/gün) açılır.';
      }
    }

    syncBanner(q);
    const ctx = S();
    if (ctx && ctx.bus && typeof ctx.bus.emit === 'function') {
      ctx.bus.emit('hf:quota', q);
    }
  }

  async function refresh(force) {
    const bridge = api();
    if (!bridge || typeof bridge.get_hf_quota !== 'function') return null;
    if (hfState.loading && !force) return hfState.lastQuota;
    hfState.loading = true;
    const btn = $('btn-hf-quota-refresh');
    if (btn) btn.disabled = true;
    try {
      const data = await bridge.get_hf_quota(Boolean(force));
      if (data && data.ok) {
        hfState.lastQuota = data;
        render(data);
        return data;
      }
    } catch (e) {
      console.warn('get_hf_quota:', e);
    } finally {
      hfState.loading = false;
      if (btn) btn.disabled = false;
    }
    return hfState.lastQuota;
  }

  function openTokenPage() {
    if (window.StudioAccountNudge && typeof window.StudioAccountNudge.openHFWizard === 'function') {
      window.StudioAccountNudge.openHFWizard(1);
      return;
    }
    const bridge = api();
    if (bridge && typeof bridge.open_external_url === 'function') {
      bridge.open_external_url(HF_TOKENS_URL);
    }
    const dlg = $('welcome-modal');
    if (dlg && dlg.open && typeof dlg.close === 'function') dlg.close();
    goToTab('settings');
    setTimeout(() => {
      const target = $('providers-list') || $('hf-free-settings-card');
      if (target && typeof target.scrollIntoView === 'function') {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }, 120);
    toast(
      isEn()
        ? 'Create a free Read token on Hugging Face and paste it under HuggingFace in Settings.'
        : 'Hugging Face üzerinde ücretsiz bir Read token oluşturup Ayarlar → HuggingFace alanına yapıştırın.',
      'info'
    );
  }

  function onLanguageChanged() {
    render(hfState.lastQuota || { configured: false });
  }

  function bindEvents() {
    const bind = (id, fn) => {
      const el = $(id);
      if (el) el.addEventListener('click', fn);
    };
    bind('header-hf-pill', () => {
      goToTab('settings');
      setTimeout(() => {
        const cfg = Boolean(hfState.lastQuota && hfState.lastQuota.configured);
        const card = $(cfg ? 'usage-dashboard-card' : 'hf-free-settings-card');
        if (card && typeof card.scrollIntoView === 'function') {
          card.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }, 90);
    });
    bind('btn-hf-quota-refresh', async () => {
      const res = await refresh(true);
      if (res && res.configured && !res.error) {
        toast(isEn() ? 'Hugging Face quota updated.' : 'Hugging Face kotası güncellendi.', 'ok');
      }
    });
    bind('btn-banner-hf-token', openTokenPage);
    bind('btn-settings-hf-token', openTokenPage);
    bind('btn-welcome-hf-token', openTokenPage);
    bind('btn-banner-hf-settings', () => {
      goToTab('settings');
      setTimeout(() => {
        const card = $('hf-free-settings-card');
        if (card && typeof card.scrollIntoView === 'function') {
          card.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }, 90);
    });
    bind('btn-banner-hf-close', () => {
      try {
        sessionStorage.setItem(BANNER_DISMISS_KEY, '1');
      } catch {}
      const banner = $('hf-free-banner');
      if (banner) {
        banner.classList.add('hidden');
        banner.classList.remove('flex');
      }
    });
  }

  bindEvents();
  window.StudioHFQuota = {
    refresh,
    render,
    syncBanner,
    openTokenPage,
    onLanguageChanged,
  };
})();
