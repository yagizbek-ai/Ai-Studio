/* STUDIO-01 Pro Upgrade Suite Controller (classic script for file:// WebView2) */
(function () {
  'use strict';

  const proState = {
    poseRef: null,
    batchItems: [],
    outpaintDir: 'all',
    outpaintPct: 25,
    rmbgPreview: 'transparent',
    proTimerId: null,
    vidUpscaleTarget: '4k',
    vidUpscaleFps: 'keep',
    lipsyncAudioPath: '',
    lipsyncAudioName: '',
    tlClips: [],
    tlOverlays: [],
    tlCaptions: [],
    tlMusicPath: '',
    tlMusicName: '',
    tlTransitions: [
      { id: 'cut', label: 'Kesme' },
      { id: 'fade', label: 'Kararma' },
      { id: 'dissolve', label: 'Eritme' },
      { id: 'wipeleft', label: 'Sola Silme' },
      { id: 'wiperight', label: 'Sağa Silme' },
      { id: 'slideleft', label: 'Kaydırma' },
      { id: 'smoothup', label: 'Yukarı Akış' },
      { id: 'zoomin', label: 'Yakınlaşma' },
    ],
    tlWaveformUrl: '',
    tlAspect: '16:9',
    tlRes: '1080p',
    tlMediaBin: [],
    tlBinTab: 'videos',
    tlAudioBin: [],
    tlAudioTracks: [],
    tlPreviewAudioId: '',
    tlRenderedVideo: null,
    tlRendering: false,
    tlTimerId: null,
    tlDragIdx: -1,
    activeProjectId: '',
    activeProjectKind: '',
    usageSummary: null,
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function tr(key, fallback) {
    const ctx = S();
    if (ctx && typeof ctx.t === 'function') {
      const val = ctx.t(key);
      if (val && val !== key) return val;
    }
    return fallback !== undefined ? fallback : key;
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function api() {
    const ctx = S();
    return ctx && ctx.state ? ctx.state.api : null;
  }

  function startProLoading(label, spec) {
    stopProLoading();
    const specEl = $('photo-loading-spec');
    const timerEl = $('loading-timer');
    const fillEl = $('photo-progress-fill');
    if (specEl) specEl.textContent = spec || label || '—';
    if (fillEl) fillEl.style.width = '28%';
    const t0 = performance.now();
    if (timerEl) timerEl.textContent = '0.0s';
    $('telemetry-state').textContent = label || 'İŞLENİYOR';
    proState.proTimerId = setInterval(() => {
      const s = ((performance.now() - t0) / 1000).toFixed(1);
      if (timerEl) timerEl.textContent = `${s}s`;
      $('telemetry-time').textContent = `${s}s`;
      if (fillEl) {
        const pct = Math.min(92, 28 + Math.floor((performance.now() - t0) / 280));
        fillEl.style.width = `${pct}%`;
      }
    }, 120);
  }

  function stopProLoading() {
    if (proState.proTimerId) {
      clearInterval(proState.proTimerId);
      proState.proTimerId = null;
    }
  }

  function applyBackdropPreview(mode) {
    proState.rmbgPreview = mode || 'transparent';
    const frame = $('result-img-frame');
    if (frame) {
      frame.classList.remove('checkerboard-bg', 'backdrop-white', 'backdrop-dark', 'backdrop-studio', 'backdrop-green');
      if (proState.rmbgPreview === 'transparent') frame.classList.add('checkerboard-bg');
      else if (proState.rmbgPreview === 'white') frame.classList.add('backdrop-white');
      else if (proState.rmbgPreview === 'dark') frame.classList.add('backdrop-dark');
      else if (proState.rmbgPreview === 'studio_grad') frame.classList.add('backdrop-studio');
      else if (proState.rmbgPreview === 'green') frame.classList.add('backdrop-green');
    }
    const grp = $('rmbg-bg-group');
    if (grp) {
      grp.querySelectorAll('button[data-bgmode]').forEach((b) => {
        b.classList.toggle('active', b.dataset.bgmode === proState.rmbgPreview);
      });
    }
  }

  /* ================= USAGE & QUOTA DASHBOARD ================= */

  async function refreshUsage() {
    const bridge = api();
    if (!bridge || typeof bridge.get_usage_summary !== 'function') return;
    try {
      const sum = await bridge.get_usage_summary();
      if (sum && sum.ok) {
        proState.usageSummary = sum;
        renderUsageDashboard(sum);
      }
      if (window.StudioHFQuota && typeof window.StudioHFQuota.refresh === 'function') {
        window.StudioHFQuota.refresh(false);
      }
    } catch (e) {
      console.warn('usage_summary:', e);
    }
  }

  function renderUsageDashboard(sum) {
    const data = sum || proState.usageSummary;
    if (!data) return;

    const ctx = S();
    const isPersonal = Boolean(ctx && ctx.state && ctx.state.cfPersonal);
    const usedImgs = Number(data.cf_images_today || 0);
    const limitImgs = Number(data.cf_images_limit || 10);
    const remImgs = Number(data.cf_images_remaining !== undefined ? data.cf_images_remaining : Math.max(0, limitImgs - usedImgs));
    const imgPct = Number(data.cf_images_pct !== undefined ? data.cf_images_pct : Math.min(100, Math.round((usedImgs / Math.max(1, limitImgs)) * 100)));
    const pillLbl = $('header-cf-label');
    if (pillLbl) {
      if (isPersonal) {
        const usedK = data.cf_neurons_today >= 1000
          ? `${(data.cf_neurons_today / 1000).toFixed(1)}K`
          : `${data.cf_neurons_today}`;
        pillLbl.textContent = `CF ${isEn() ? 'OWN' : 'KİŞİSEL'} ${usedK}/10K`;
      } else {
        pillLbl.textContent = `${isEn() ? 'FREE' : 'ÜCRETSİZ'} ${usedImgs}/${limitImgs}`;
      }
    }
    const pillBtn = $('header-cf-pill');
    if (pillBtn) {
      pillBtn.title = isPersonal
        ? (isEn() ? 'Personal Cloudflare free quota (10,000 Neurons/day) · Click for usage details' : 'Kişisel Cloudflare ücretsiz kotanız (10.000 Neurons/gün) · Detay için tıklayın')
        : (isEn() ? `Shared free tier (${limitImgs} photos/day) — click to connect your own free Cloudflare account` : `Ortak ücretsiz katman (günlük ${limitImgs} fotoğraf) — kendi ücretsiz Cloudflare hesabınızı bağlamak için tıklayın`);
    }
    const pillDot = $('header-cf-dot');
    if (pillDot) {
      if (isPersonal) {
        pillDot.className = data.cf_neurons_pct >= 90
          ? 'w-1.5 h-1.5 bg-[#EF4444]'
          : (data.cf_neurons_pct >= 65 ? 'w-1.5 h-1.5 bg-accent' : 'w-1.5 h-1.5 bg-[#22C55E]');
      } else {
        pillDot.className = usedImgs >= limitImgs
          ? 'w-1.5 h-1.5 bg-[#EF4444]'
          : (usedImgs >= Math.max(1, limitImgs - 3) ? 'w-1.5 h-1.5 bg-accent' : 'w-1.5 h-1.5 bg-[#22C55E]');
      }
    }

    const cfNums = $('usage-cf-nums');
    if (cfNums) {
      cfNums.textContent = isPersonal
        ? `${data.cf_neurons_today.toLocaleString()} / ${data.cf_neurons_limit.toLocaleString()} Neurons (${data.cf_neurons_pct}%)`
        : `${usedImgs} / ${limitImgs} ${isEn() ? 'Photos' : 'Fotoğraf'} (${imgPct}%)`;
    }
    const cfBar = $('usage-cf-bar');
    if (cfBar) cfBar.style.width = `${Math.min(100, Math.max(0, isPersonal ? data.cf_neurons_pct : imgPct))}%`;
    const cfRem = $('usage-cf-rem');
    if (cfRem) {
      cfRem.textContent = isPersonal
        ? (isEn()
            ? `~${data.cf_images_remaining_est} FLUX.1 images left · resets 00:00 UTC (${data.utc_day})`
            : `~${data.cf_images_remaining_est} FLUX.1 görsel kaldı · 00:00 UTC sıfırlanır (${data.utc_day})`)
        : (isEn()
            ? `${remImgs} free photos left today · resets 00:00 UTC (${data.utc_day})`
            : `${remImgs} ücretsiz fotoğraf hakkı kaldı · 00:00 UTC sıfırlanır (${data.utc_day})`);
    }
    if (window.StudioBus && typeof window.StudioBus.emit === 'function') {
      window.StudioBus.emit('usage:updated', { usedImgs, limitImgs, isPersonal });
    }
    const todayUsd = $('usage-today-usd');
    if (todayUsd) todayUsd.textContent = `$${Number(data.today_usd || 0).toFixed(2)}`;
    const monthUsd = $('usage-month-usd');
    if (monthUsd) monthUsd.textContent = `$${Number(data.month_usd || 0).toFixed(2)}`;
    const totalOps = $('usage-total-ops');
    if (totalOps) totalOps.textContent = String(data.total_ops || 0);

    const provWrap = $('usage-providers-row');
    if (provWrap) {
      while (provWrap.firstChild) provWrap.removeChild(provWrap.firstChild);
      const entries = Object.entries(data.by_provider || {});
      if (!entries.length) {
        const empty = document.createElement('span');
        empty.className = 'font-mono text-[10px] text-muted';
        empty.textContent = isEn() ? 'No operations recorded yet.' : 'Henüz kayıtlı işlem yok.';
        provWrap.appendChild(empty);
      } else {
        entries.sort((a, b) => (b[1].ops || 0) - (a[1].ops || 0)).forEach(([name, info]) => {
          const chip = document.createElement('span');
          chip.className = 'font-mono text-[9px] uppercase tracking-wider border border-line bg-bg px-2 py-1 text-ink';
          const costPart = info.cost_usd > 0 ? ` · ~$${info.cost_usd.toFixed(2)}` : (info.neurons > 0 ? ` · ${info.neurons} N` : '');
          chip.textContent = `${name}: ${info.ops}${costPart}`;
          provWrap.appendChild(chip);
        });
      }
    }
  }

  /* ================= PROMPT & TEMPLATE LIBRARY ================= */

  async function togglePresetsDrawer(kind) {
    const drawerId = kind === 'video' ? 'vid-presets-drawer' : 'photo-presets-drawer';
    const drawer = $(drawerId);
    if (!drawer) return;
    const isHidden = drawer.classList.contains('hidden');
    drawer.classList.toggle('hidden', !isHidden);
    if (isHidden) {
      await loadPresetsIntoDrawer(kind);
    }
  }

  async function loadPresetsIntoDrawer(kind) {
    const bridge = api();
    const listId = kind === 'video' ? 'vid-presets-list' : 'photo-presets-list';
    const list = $(listId);
    if (!bridge || !list) return;
    while (list.firstChild) list.removeChild(list.firstChild);

    let items = [];
    try {
      items = await bridge.list_prompt_presets(kind);
    } catch {
      items = [];
    }
    if (!items || !items.length) {
      const empty = document.createElement('p');
      empty.className = 'font-mono text-[10px] text-muted py-2 text-center';
      empty.textContent = tr('pro.noPresets', 'Kayıtlı şablon yok.');
      list.appendChild(empty);
      return;
    }

    items.forEach((p) => {
      const row = document.createElement('div');
      row.className = 'border border-line bg-panel hover:border-accent/60 px-2.5 py-2 flex items-start justify-between gap-2 transition-colors';

      const main = document.createElement('button');
      main.type = 'button';
      main.className = 'flex-1 min-w-0 text-left bg-transparent border-0 p-0 cursor-pointer';
      const title = document.createElement('div');
      title.className = 'font-mono text-[10px] text-ink font-medium truncate';
      title.textContent = (p.builtin ? '★ ' : '◆ ') + (p.title || '');
      const snippet = document.createElement('div');
      snippet.className = 'font-mono text-[9px] text-muted line-clamp-2 mt-0.5 leading-snug';
      snippet.textContent = p.prompt || '';
      main.appendChild(title);
      main.appendChild(snippet);
      main.addEventListener('click', () => {
        const input = $(kind === 'video' ? 'vid-prompt-input' : 'prompt-input');
        if (input) {
          input.value = p.prompt || '';
          input.dispatchEvent(new Event('input', { bubbles: true }));
          input.focus();
        }
        const ctx = S();
        if (ctx && p.style_id && p.style_id !== 'none') {
          if (kind === 'video') {
            ctx.state.videoStyle = p.style_id;
            const sel = $('vid-style-select');
            if (sel) sel.value = p.style_id;
          } else {
            ctx.state.styleId = p.style_id;
            const lbl = $('style-active-label');
            if (lbl && typeof ctx.getStyleLabel === 'function') lbl.textContent = ctx.getStyleLabel(p.style_id, p.style_id);
          }
        }
        $(kind === 'video' ? 'vid-presets-drawer' : 'photo-presets-drawer').classList.add('hidden');
        toast(tr('pro.presetApplied', 'Şablon prompt alanına yüklendi.'), 'ok');
      });

      row.appendChild(main);
      if (!p.builtin) {
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'font-mono text-[10px] text-muted hover:text-[#EF4444] bg-transparent border-0 p-0 cursor-pointer shrink-0';
        del.textContent = '×';
        del.addEventListener('click', async () => {
          await bridge.delete_prompt_preset(p.id);
          loadPresetsIntoDrawer(kind);
        });
        row.appendChild(del);
      }
      list.appendChild(row);
    });
  }

  async function saveCurrentPreset(kind) {
    const bridge = api();
    if (!bridge) return;
    const promptEl = $(kind === 'video' ? 'vid-prompt-input' : 'prompt-input');
    const titleEl = $(kind === 'video' ? 'vid-preset-title' : 'photo-preset-title');
    const prompt = (promptEl ? promptEl.value : '').trim();
    if (!prompt) {
      toast(tr('pro.presetNeedPrompt', 'Kaydetmek için önce bir prompt yazın.'), 'info');
      return;
    }
    const title = ((titleEl ? titleEl.value : '').trim()) || prompt.slice(0, 32);
    const ctx = S();
    const styleId = ctx ? (kind === 'video' ? ctx.state.videoStyle : ctx.state.styleId) : 'none';
    const res = await bridge.save_prompt_preset(title, prompt, kind, styleId || 'none', {});
    if (res && res.ok) {
      if (titleEl) titleEl.value = '';
      toast(tr('pro.presetSaved', 'Şablon favorilere kaydedildi.'), 'ok');
      await loadPresetsIntoDrawer(kind);
    } else {
      toast((res && res.error) || 'Kaydedilemedi.', 'err');
    }
  }

  /* ================= PHOTO PRO TOOLS ================= */

  function setPoseReference(item) {
    proState.poseRef = item || null;
    const empty = $('pose-ref-empty');
    const filled = $('pose-ref-filled');
    const thumb = $('pose-ref-thumb');
    const name = $('pose-ref-name');
    const badge = $('acc-pose-badge');
    const clr = $('btn-pose-clear');
    if (!empty || !filled) return;

    if (!proState.poseRef) {
      empty.classList.remove('hidden');
      filled.classList.add('hidden');
      if (clr) clr.classList.add('hidden');
      if (badge) {
        badge.textContent = isEn() ? 'OFF' : 'KAPALI';
        badge.className = 'font-mono text-[9px] text-muted uppercase border border-line bg-panel px-1.5 py-0.5';
      }
      return;
    }

    empty.classList.add('hidden');
    filled.classList.remove('hidden');
    if (clr) clr.classList.remove('hidden');
    if (thumb) thumb.src = proState.poseRef.preview_data_url || proState.poseRef.data_url || '';
    if (name) name.textContent = proState.poseRef.filename || 'pose.png';
    if (badge) {
      badge.textContent = isEn() ? 'LOCKED' : 'AKTİF';
      badge.className = 'font-mono text-[9px] text-accent uppercase border border-accent/40 bg-accent/10 px-1.5 py-0.5';
    }
  }

  async function applyPoseFromPath(absPath) {
    const bridge = api();
    if (!bridge || !absPath) return;
    const res = await bridge.extract_pose_map(absPath);
    if (res && res.ok) {
      setPoseReference(res);
      toast(tr('pro.poseReady', 'Poz / kompozisyon haritası kilitlendi.'), 'ok');
    } else {
      toast((res && res.error) || 'Poz haritası çıkarılamadı.', 'err');
    }
  }

  async function handleGenerateBatch() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || ctx.state.generating) return;
    const prompt = $('prompt-input').value.trim();
    if (!prompt) {
      ctx.setError(tr('dyn.emptyPrompt', 'Lütfen bir prompt yazın.'));
      $('prompt-input').focus();
      return;
    }
    ctx.setError('');
    ctx.state.generating = true;
    const btn = $('btn-generate-batch');
    const mainBtn = $('btn-generate');
    if (btn) btn.disabled = true;
    if (mainBtn) mainBtn.disabled = true;
    ctx.setCanvasMode('loading');
    startProLoading(isEn() ? 'BATCH 4×...' : '4× ÜRETİM...', `${$('model-select').value} · 4×`);

    try {
      const modelId = $('model-select').value;
      const res = await bridge.generate_image_batch(
        prompt,
        ctx.state.aspectRatio,
        modelId,
        4,
        $('auto-translate-toggle').checked,
        ctx.state.resolution,
        ctx.state.styleId,
        ctx.state.platformId,
        proState.poseRef ? proState.poseRef.abs_path : ''
      );
      stopProLoading();
      if (!res || !res.ok) {
        ctx.setError((res && res.error) || 'Varyasyon üretilemedi.', (res && res.error_code) || '');
        ctx.setCanvasMode(ctx.state.currentImage ? 'result' : 'empty');
        $('telemetry-state').textContent = tr('dyn.error', 'HATA');
        return;
      }
      proState.batchItems = res.items || [];
      renderBatchGrid(proState.batchItems);
      $('telemetry-state').textContent = `${proState.batchItems.length}/${res.requested} ${tr('dyn.done', 'TAMAMLANDI')}`;
      toast(
        isEn()
          ? `${proState.batchItems.length} variations generated. Click one to open.`
          : `${proState.batchItems.length} varyasyon üretildi. Açmak için birine tıklayın.`,
        'ok'
      );
      refreshUsage();
    } catch (err) {
      stopProLoading();
      ctx.setError(String(err));
      ctx.setCanvasMode(ctx.state.currentImage ? 'result' : 'empty');
    } finally {
      stopProLoading();
      ctx.state.generating = false;
      if (btn) btn.disabled = false;
      if (mainBtn) mainBtn.disabled = false;
    }
  }

  function renderBatchGrid(items) {
    const wrap = $('batch-grid-wrap');
    const grid = $('batch-grid');
    if (!wrap || !grid) return;
    while (grid.firstChild) grid.removeChild(grid.firstChild);

    if (!items || !items.length) {
      wrap.classList.add('hidden');
      wrap.classList.remove('flex');
      return;
    }

    items.forEach((it, idx) => {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'border border-line bg-panel hover:border-accent p-1.5 flex flex-col gap-1.5 cursor-pointer text-left transition-colors group';
      const box = document.createElement('div');
      box.className = 'w-full aspect-square bg-bg overflow-hidden relative';
      const img = document.createElement('img');
      img.src = it.data_url;
      img.alt = `#${idx + 1}`;
      img.className = 'w-full h-full object-cover block group-hover:scale-[1.02] transition-transform';
      const badge = document.createElement('span');
      badge.className = 'absolute top-1.5 left-1.5 bg-[#111111]/85 border border-accent/60 text-accent font-mono text-[9px] px-1.5 py-0.5';
      badge.textContent = `#${idx + 1}`;
      box.appendChild(img);
      box.appendChild(badge);
      const cap = document.createElement('div');
      cap.className = 'font-mono text-[9px] text-muted truncate w-full';
      cap.textContent = `${it.width}×${it.height} · ${(it.elapsed_ms / 1000).toFixed(1)}s`;
      card.appendChild(box);
      card.appendChild(cap);
      card.addEventListener('click', () => {
        const ctx = S();
        wrap.classList.add('hidden');
        wrap.classList.remove('flex');
        if (ctx) ctx.showImageOnCanvas(it, { pushHistory: true });
      });
      grid.appendChild(card);
    });

    $('canvas-empty').classList.add('hidden');
    $('canvas-loading').classList.add('hidden');
    $('canvas-loading').classList.remove('flex');
    $('canvas-result').classList.add('hidden');
    $('canvas-result').classList.remove('flex');
    wrap.classList.remove('hidden');
    wrap.classList.add('flex');
  }

  async function handleRemoveBackground() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || !ctx.state.currentImage || ctx.state.generating) return;
    const btn = $('btn-photo-rmbg');
    const prev = btn ? btn.textContent : '';
    if (btn) {
      btn.disabled = true;
      btn.textContent = isEn() ? 'REMOVING...' : 'SİLİNİYOR...';
    }
    ctx.state.generating = true;
    ctx.setCanvasMode('loading');
    startProLoading(isEn() ? 'REMOVING BG...' : 'ARKA PLAN SİLİNİYOR...', 'BRIA RMBG 1.4 AI');
    try {
      const res = await bridge.remove_background(ctx.state.currentImage.abs_path, true);
      stopProLoading();
      if (!res || !res.ok) {
        ctx.setError((res && res.error) || 'Arka plan silinemedi.');
        ctx.setCanvasMode('result');
        return;
      }
      ctx.showImageOnCanvas(res, { pushHistory: true });
      $('telemetry-state').textContent = tr('dyn.done', 'TAMAMLANDI');
      $('telemetry-time').textContent = `${(res.elapsed_ms / 1000).toFixed(1)}s`;
      toast(res.notice || tr('pro.rmbgDone', 'Arka plan temizlendi (şeffaf PNG).'), res.notice ? 'info' : 'ok');
      refreshUsage();
    } catch (err) {
      stopProLoading();
      ctx.setError(String(err));
      ctx.setCanvasMode('result');
    } finally {
      stopProLoading();
      ctx.state.generating = false;
      if (btn) {
        btn.disabled = !ctx.state.currentImage;
        btn.textContent = prev || tr('pro.rmbgBtn', 'Arka Plan Sil');
      }
    }
  }

  async function handleSaveBackdrop() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || !ctx.state.currentImage) return;
    if (proState.rmbgPreview === 'transparent') {
      toast(isEn() ? 'Choose a color or studio backdrop first.' : 'Önce bir arka plan rengi veya stüdyo seçin.', 'info');
      return;
    }
    const res = await bridge.apply_background_color(ctx.state.currentImage.abs_path, proState.rmbgPreview);
    if (!res || !res.ok) {
      ctx.setError((res && res.error) || 'Arka plan uygulanamadı.');
      return;
    }
    ctx.showImageOnCanvas(res, { pushHistory: true });
    toast(isEn() ? 'Backdrop applied & saved.' : 'Arka plan uygulandı ve kaydedildi.', 'ok');
  }

  async function handleUpscaleImage(scale, mode) {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || !ctx.state.currentImage || ctx.state.generating) return;
    $('upscale-toolbar').classList.add('hidden');
    $('upscale-toolbar').classList.remove('flex');
    ctx.state.generating = true;
    ctx.setCanvasMode('loading');
    startProLoading(`UPSCALE ${scale}×...`, `${scale}× ${mode.toUpperCase()}`);
    try {
      const res = await bridge.upscale_image(ctx.state.currentImage.abs_path, scale, mode);
      stopProLoading();
      if (!res || !res.ok) {
        ctx.setError((res && res.error) || 'Yükseltme başarısız.');
        ctx.setCanvasMode('result');
        return;
      }
      ctx.showImageOnCanvas(res, { pushHistory: true });
      $('telemetry-state').textContent = tr('dyn.done', 'TAMAMLANDI');
      $('telemetry-time').textContent = `${(res.elapsed_ms / 1000).toFixed(1)}s`;
      toast(res.notice || `${res.width}×${res.height} HD/4K hazır.`, res.notice ? 'info' : 'ok');
      refreshUsage();
    } catch (err) {
      stopProLoading();
      ctx.setError(String(err));
      ctx.setCanvasMode('result');
    } finally {
      stopProLoading();
      ctx.state.generating = false;
    }
  }

  async function handleOutpaintApply() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || !ctx.state.currentImage || ctx.state.generating) return;
    const prompt = ($('outpaint-prompt') ? $('outpaint-prompt').value : '').trim();
    const modelId = $('model-select').value;
    $('outpaint-toolbar').classList.add('hidden');
    $('outpaint-toolbar').classList.remove('flex');
    ctx.state.generating = true;
    ctx.setCanvasMode('loading');
    startProLoading('OUTPAINT...', `${proState.outpaintDir.toUpperCase()} · ${proState.outpaintPct}%`);
    try {
      const res = await bridge.outpaint_image(
        ctx.state.currentImage.abs_path,
        proState.outpaintDir,
        proState.outpaintPct,
        prompt,
        modelId
      );
      stopProLoading();
      if (!res || !res.ok) {
        ctx.setError((res && res.error) || 'Genişletme başarısız.');
        ctx.setCanvasMode('result');
        return;
      }
      ctx.showImageOnCanvas(res, { pushHistory: true });
      $('telemetry-state').textContent = tr('dyn.done', 'TAMAMLANDI');
      $('telemetry-time').textContent = `${(res.elapsed_ms / 1000).toFixed(1)}s`;
      toast(`${res.width}×${res.height} genişletildi.`, 'ok');
      refreshUsage();
    } catch (err) {
      stopProLoading();
      ctx.setError(String(err));
      ctx.setCanvasMode('result');
    } finally {
      stopProLoading();
      ctx.state.generating = false;
    }
  }

  /* ================= VIDEO PRO TOOLS (UPSCALE & LIP-SYNC) ================= */

  async function handleVideoUpscale() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || !ctx.state.currentVideo || ctx.state.videoGenerating) return;
    $('vid-upscale-bar').classList.add('hidden');
    $('vid-upscale-bar').classList.remove('flex');
    ctx.state.videoGenerating = true;
    $('vid-loading-status').textContent = `UPSCALE ${proState.vidUpscaleTarget.toUpperCase()}...`;
    $('vid-telemetry-state').textContent = 'UPSCALE...';
    ctx.setVideoCanvasMode('loading');
    try {
      const res = await bridge.upscale_video(
        ctx.state.currentVideo.abs_path,
        proState.vidUpscaleTarget,
        proState.vidUpscaleFps
      );
      if (!res || !res.ok) {
        ctx.setVideoError((res && res.error) || 'Video yükseltme hatası.');
        ctx.setVideoCanvasMode('result');
        return;
      }
      ctx.showVideoOnCanvas(res, { pushHistory: true });
      $('vid-telemetry-state').textContent = tr('dyn.done', 'TAMAMLANDI');
      toast(`${res.width}×${res.height} video hazır.`, 'ok');
      refreshUsage();
    } finally {
      ctx.state.videoGenerating = false;
    }
  }

  async function handleLipsyncApply() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || ctx.state.videoGenerating) return;
    const srcPath =
      (ctx.state.currentVideo && ctx.state.currentVideo.abs_path) ||
      (ctx.state.videoStartFrame && ctx.state.videoStartFrame.abs_path) ||
      '';
    if (!srcPath) {
      toast(tr('pro.lsNeedSource', 'Önce bir video açın veya başlangıç fotoğrafı seçin.'), 'info');
      return;
    }
    const text = ($('ls-text-input') ? $('ls-text-input').value : '').trim();
    const voiceId = ($('ls-voice-select') ? $('ls-voice-select').value : 'tr-TR-AhmetNeural');
    if (!text && !proState.lipsyncAudioPath) {
      toast(tr('pro.lsNeedSpeech', 'Konuşma metni yazın veya ses dosyası yükleyin.'), 'info');
      return;
    }

    $('vid-lipsync-bar').classList.add('hidden');
    $('vid-lipsync-bar').classList.remove('flex');
    ctx.state.videoGenerating = true;
    $('vid-loading-status').textContent = 'LIP-SYNC AI...';
    $('vid-telemetry-state').textContent = 'LIP-SYNC...';
    ctx.setVideoCanvasMode('loading');

    try {
      const res = await bridge.lipsync_video(
        srcPath,
        voiceId,
        text,
        proState.lipsyncAudioPath,
        true
      );
      if (!res || !res.ok) {
        ctx.setVideoError((res && res.error) || 'Dudak senkronu başarısız.', (res && res.error_code) || '');
        ctx.setVideoCanvasMode(ctx.state.currentVideo ? 'result' : 'empty');
        return;
      }
      ctx.showVideoOnCanvas(res, { pushHistory: true });
      $('vid-telemetry-state').textContent = tr('dyn.done', 'TAMAMLANDI');
      toast(res.notice || tr('pro.lsDone', 'Dudak senkronize video hazır.'), res.notice ? 'info' : 'ok');
      refreshUsage();
    } finally {
      ctx.state.videoGenerating = false;
    }
  }

  /* ================= MULTI-TRACK TIMELINE EDITOR ================= */

  function syncTimelineCountBadge() {
    const badge = $('vid-tl-count-badge');
    if (!badge) return;
    const cnt = proState.tlClips.length;
    badge.textContent = String(cnt);
    badge.classList.toggle('hidden', cnt === 0);
  }

  function setTimelineError(msg) {
    const box = $('tl-error');
    if (!box) return;
    if (!msg) {
      box.classList.add('hidden');
      box.textContent = '';
      return;
    }
    box.textContent = String(msg);
    box.classList.remove('hidden');
  }

  function setTimelineStageMode(mode) {
    const empty = $('tl-preview-empty');
    const loading = $('tl-loading-state');
    const preview = $('tl-preview-wrap');
    if (empty) {
      empty.classList.toggle('hidden', mode !== 'empty');
      empty.classList.toggle('flex', mode === 'empty');
    }
    if (loading) {
      loading.classList.toggle('hidden', mode !== 'loading');
      loading.classList.toggle('flex', mode === 'loading');
    }
    if (preview) {
      preview.classList.toggle('hidden', mode !== 'preview');
      preview.classList.toggle('flex', mode === 'preview');
    }
  }

  function previewTimelineVideo(item) {
    if (!item) return;
    const url = item.video_url || '';
    if (!url) return;
    if (window.StudioTimelineCompositor && typeof window.StudioTimelineCompositor.showStandalone === 'function') {
      window.StudioTimelineCompositor.showStandalone(item);
    } else {
      const vid = $('tl-preview-video');
      if (!vid) return;
      vid.src = url;
      vid.load();
      vid.play().catch(() => {});
    }
    if ($('tl-stage-filename')) $('tl-stage-filename').textContent = item.filename || 'video.mp4';
    if ($('tl-preview-meta')) {
      const parts = [];
      if (item.width && item.height) parts.push(`${item.width}×${item.height}`);
      if (item.duration) parts.push(`${item.duration}s`);
      if (item.size_mb) parts.push(`${item.size_mb} MB`);
      else if (item.size_kb) parts.push(`${item.size_kb} KB`);
      $('tl-preview-meta').textContent = parts.join(' · ');
    }
    setTimelineStageMode('preview');
  }

  async function refreshTimelineMediaBin() {
    const bridge = api();
    const bin = $('tl-media-bin');
    const cntEl = $('tl-bin-count');
    if (!bridge || !bin) return;
    try {
      const list = typeof bridge.list_videos === 'function'
        ? await bridge.list_videos()
        : ((await bridge.list_gallery()) || []).filter((i) => i.media_type === 'video');
      proState.tlMediaBin = Array.isArray(list) ? list : [];
      if (cntEl) cntEl.textContent = String(proState.tlMediaBin.length);
      while (bin.firstChild) bin.removeChild(bin.firstChild);

      if (!proState.tlMediaBin.length) {
        const em = document.createElement('p');
        em.className = 'col-span-2 font-mono text-[9px] text-muted text-center py-4 border border-dashed border-line';
        em.textContent = tr('tl.binEmpty', 'Henüz üretilmiş video bulunamadı.');
        bin.appendChild(em);
        return;
      }

      proState.tlMediaBin.forEach((item) => {
        const card = document.createElement('div');
        card.draggable = true;
        card.className = 'border border-line bg-panel hover:border-accent p-1 flex flex-col gap-1 cursor-grab active:cursor-grabbing select-none';
        card.addEventListener('dragstart', (ev) => {
          ev.stopPropagation();
          try {
            ev.dataTransfer.setData('application/x-studio01-video', JSON.stringify(item));
            ev.dataTransfer.effectAllowed = 'copy';
          } catch {}
        });

        const thumbWrap = document.createElement('button');
        thumbWrap.type = 'button';
        thumbWrap.className = 'relative w-full aspect-video bg-bg border border-line overflow-hidden p-0 cursor-pointer';
        thumbWrap.title = isEn() ? 'Preview' : 'Önizle';
        if (item.thumb_data_url) {
          const im = document.createElement('img');
          im.src = item.thumb_data_url;
          im.alt = item.filename || 'video';
          im.className = 'w-full h-full object-cover block pointer-events-none';
          thumbWrap.appendChild(im);
        }
        if (item.duration) {
          const dur = document.createElement('span');
          dur.className = 'absolute bottom-0.5 right-0.5 bg-[#161719]/85 text-ink font-mono text-[8px] px-1 py-0';
          dur.textContent = `${Number(item.duration).toFixed(1)}s`;
          thumbWrap.appendChild(dur);
        }
        thumbWrap.addEventListener('click', () => previewTimelineVideo(item));

        const foot = document.createElement('div');
        foot.className = 'flex items-center justify-between gap-1';
        const nm = document.createElement('span');
        nm.className = 'font-mono text-[8px] text-muted truncate flex-1';
        nm.textContent = item.filename || 'video.mp4';
        const ovBtn = document.createElement('button');
        ovBtn.type = 'button';
        ovBtn.className = 'font-mono text-[8px] bg-[#A855F7]/15 border border-[#A855F7]/60 text-[#D8B4FE] hover:bg-[#A855F7] hover:text-[#161719] px-1 py-0.5 uppercase cursor-pointer shrink-0';
        ovBtn.textContent = '◫';
        ovBtn.title = isEn() ? 'Add as Overlay (V2+)' : 'Üste Bindir (V2+)';
        ovBtn.addEventListener('click', () => {
          if (window.StudioTimelineOverlays && typeof window.StudioTimelineOverlays.addOverlay === 'function') {
            window.StudioTimelineOverlays.addOverlay(item, 'video');
          }
        });
        const addBtn = document.createElement('button');
        addBtn.type = 'button';
        addBtn.className = 'font-mono text-[8px] bg-accent/15 border border-accent/50 text-accent hover:bg-accent hover:text-[#161719] px-1.5 py-0.5 uppercase cursor-pointer shrink-0';
        addBtn.textContent = '+';
        addBtn.title = tr('tl.addBtn', '+ Ekle');
        addBtn.addEventListener('click', () => addClipToTimeline(item));

        foot.appendChild(nm);
        foot.appendChild(ovBtn);
        foot.appendChild(addBtn);
        card.appendChild(thumbWrap);
        card.appendChild(foot);
        bin.appendChild(card);
      });
    } catch {}
  }

  function addClipToTimeline(item, insertIdx, msgKey) {
    if (!item || !item.abs_path) return;
    const dur = Number(item.duration || 5);
    const clip = {
      id: `c_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      video_path: item.abs_path,
      video_url: item.video_url || '',
      filename: item.filename || 'clip.mp4',
      thumb_data_url: item.thumb_data_url || '',
      src_duration: dur > 0 ? dur : 5,
      start_sec: 0,
      end_sec: dur > 0 ? Number(dur.toFixed(1)) : 5,
      speed: 1.0,
      volume: 1.0,
      transition: 'dissolve',
      transition_dur: 0.5,
    };
    if (typeof insertIdx === 'number' && insertIdx >= 0 && insertIdx <= proState.tlClips.length) {
      proState.tlClips.splice(insertIdx, 0, clip);
    } else {
      proState.tlClips.push(clip);
    }
    renderTimelineBoard();
    if (proState.tlClips.length === 1) {
      refreshTimelineWaveform(item.abs_path);
      if (item.video_url) previewTimelineVideo(item);
    }
    toast(tr(msgKey || 'pro.tlClipAdded', 'Klip zaman çizelgesine eklendi.'), 'ok');
  }

  async function refreshTimelineWaveform(pathStr) {
    const bridge = api();
    const box = $('tl-waveform-box');
    const img = $('tl-waveform-img');
    const lbl = $('tl-waveform-empty');
    if (!bridge || !pathStr || !box || !img) return;
    try {
      const res = await bridge.generate_audio_waveform(pathStr);
      if (res && res.ok && res.has_audio && res.data_url) {
        proState.tlWaveformUrl = res.data_url;
        img.src = res.data_url;
        img.classList.remove('hidden');
        box.classList.remove('tl-wave-empty');
        if (lbl) lbl.classList.add('hidden');
      } else {
        img.classList.add('hidden');
        box.classList.add('tl-wave-empty');
        if (lbl) lbl.classList.remove('hidden');
      }
    } catch {
      img.classList.add('hidden');
      box.classList.add('tl-wave-empty');
      if (lbl) lbl.classList.remove('hidden');
    }
  }

  function calcTimelineTotalSec() {
    let total = 0;
    proState.tlClips.forEach((c, idx) => {
      const span = Math.max(0.25, (Number(c.end_sec) || c.src_duration) - (Number(c.start_sec) || 0));
      const d = span / Math.max(0.5, Number(c.speed) || 1);
      total += d;
      if (idx > 0 && proState.tlClips[idx - 1].transition !== 'cut') {
        total -= Math.min(Number(proState.tlClips[idx - 1].transition_dur) || 0.5, d * 0.4);
      }
    });
    return Math.max(0, total);
  }

  function stopTimelineAudioPreview() {
    const ap = $('tl-audio-preview');
    if (ap) {
      ap.pause();
      ap.removeAttribute('src');
      ap.load();
    }
    proState.tlPreviewAudioId = '';
  }

  function switchTimelineBinTab(tab) {
    const allowed = ['videos', 'photos', 'audio', 'transitions', 'effects'];
    proState.tlBinTab = allowed.includes(tab) ? tab : 'videos';
    const isAud = proState.tlBinTab === 'audio';
    const isImg = proState.tlBinTab === 'photos';
    const isTr = proState.tlBinTab === 'transitions';
    const isFx = proState.tlBinTab === 'effects';
    const isVid = !isAud && !isImg && !isTr && !isFx;
    if ($('btn-tl-bin-videos')) $('btn-tl-bin-videos').classList.toggle('active', isVid);
    if ($('btn-tl-bin-photos')) $('btn-tl-bin-photos').classList.toggle('active', isImg);
    if ($('btn-tl-bin-audio')) $('btn-tl-bin-audio').classList.toggle('active', isAud);
    if ($('btn-tl-bin-transitions')) $('btn-tl-bin-transitions').classList.toggle('active', isTr);
    if ($('btn-tl-bin-effects')) $('btn-tl-bin-effects').classList.toggle('active', isFx);
    if ($('tl-video-bin-body')) $('tl-video-bin-body').classList.toggle('hidden', !isVid);
    if ($('tl-photo-bin-body')) $('tl-photo-bin-body').classList.toggle('hidden', !isImg);
    if ($('tl-audio-bin-body')) $('tl-audio-bin-body').classList.toggle('hidden', !isAud);
    if ($('tl-transitions-bin-body')) $('tl-transitions-bin-body').classList.toggle('hidden', !isTr);
    if ($('tl-effects-bin-body')) $('tl-effects-bin-body').classList.toggle('hidden', !isFx);
    if ($('tl-bin-count')) {
      const fxMod = window.StudioTimelineEffects;
      const cnt = isAud
        ? proState.tlAudioBin.length
        : (isImg
            ? ((window.StudioTimelinePhotos && window.StudioTimelinePhotos.getCount()) || 0)
            : (isTr
                ? (fxMod ? fxMod.getCount('transitions') : 0)
                : (isFx ? (fxMod ? fxMod.getCount('effects') : 0) : proState.tlMediaBin.length)));
      $('tl-bin-count').textContent = String(cnt);
    }
    if (isAud) refreshTimelineAudioBin();
    if (isImg && window.StudioTimelinePhotos) window.StudioTimelinePhotos.refreshPhotoBin();
    if (isTr && window.StudioTimelineEffects) window.StudioTimelineEffects.renderTransitionsBin();
    if (isFx && window.StudioTimelineEffects) window.StudioTimelineEffects.renderEffectsBin();
  }

  async function refreshTimelineAudioBin() {
    const bridge = api();
    const bin = $('tl-audio-bin');
    if (!bridge || !bin || typeof bridge.list_audio_library !== 'function') return;
    try {
      const list = await bridge.list_audio_library();
      proState.tlAudioBin = Array.isArray(list) ? list : [];
      if (proState.tlBinTab === 'audio' && $('tl-bin-count')) {
        $('tl-bin-count').textContent = String(proState.tlAudioBin.length);
      }
      while (bin.firstChild) bin.removeChild(bin.firstChild);
      if (!proState.tlAudioBin.length) {
        const em = document.createElement('p');
        em.className = 'font-mono text-[9px] text-muted text-center py-4 border border-dashed border-line';
        em.textContent = tr('tl.audioBinEmpty', 'Henüz kaydedilmiş ses dosyası yok.');
        bin.appendChild(em);
        return;
      }
      proState.tlAudioBin.forEach((item) => {
        const row = document.createElement('div');
        row.draggable = true;
        row.className = 'border border-line bg-panel hover:border-accent px-2 py-1.5 flex items-center gap-1.5 cursor-grab active:cursor-grabbing select-none';
        row.addEventListener('dragstart', (ev) => {
          ev.stopPropagation();
          try {
            ev.dataTransfer.setData('application/x-studio01-audio', JSON.stringify(item));
            ev.dataTransfer.effectAllowed = 'copy';
          } catch {}
        });

        const playBtn = document.createElement('button');
        playBtn.type = 'button';
        playBtn.textContent = '▶';
        playBtn.className = 'font-mono text-[9px] text-muted hover:text-accent bg-transparent border-0 p-0 cursor-pointer shrink-0';
        playBtn.addEventListener('click', () => {
          const ap = $('tl-audio-preview');
          if (!ap || !item.audio_url) return;
          if (proState.tlPreviewAudioId === item.abs_path && !ap.paused) {
            stopTimelineAudioPreview();
            return;
          }
          ap.src = item.audio_url;
          ap.playbackRate = 1.0;
          ap.volume = 0.9;
          ap.play().catch(() => {});
          proState.tlPreviewAudioId = item.abs_path;
        });

        const info = document.createElement('div');
        info.className = 'min-w-0 flex-1';
        const nm = document.createElement('p');
        nm.className = 'font-mono text-[9px] text-ink truncate';
        nm.textContent = item.filename || 'audio.mp3';
        const meta = document.createElement('p');
        meta.className = 'font-mono text-[8px] text-muted';
        meta.textContent = `${String(item.kind || 'aud').toUpperCase()} · ${item.duration ? `${Number(item.duration).toFixed(1)}s` : `${item.size_kb || 0} KB`}`;
        info.appendChild(nm);
        info.appendChild(meta);

        const addBtn = document.createElement('button');
        addBtn.type = 'button';
        addBtn.textContent = '+';
        addBtn.className = 'font-mono text-[9px] bg-accent/15 border border-accent/50 text-accent hover:bg-accent hover:text-[#161719] px-1.5 py-0.5 cursor-pointer shrink-0';
        addBtn.addEventListener('click', () => addAudioTrackToTimeline(item));

        row.appendChild(playBtn);
        row.appendChild(info);
        row.appendChild(addBtn);
        bin.appendChild(row);
      });
    } catch {}
  }

  function addAudioTrackToTimeline(item, msgKey) {
    if (!item || !(item.abs_path || item.audio_path)) return;
    const apath = item.abs_path || item.audio_path;
    const dur = Number(item.duration || 5);
    const track = {
      id: `a_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      audio_path: apath,
      audio_url: item.audio_url || '',
      filename: item.filename || 'audio.mp3',
      src_duration: dur > 0 ? dur : 5,
      start_sec: 0,
      end_sec: dur > 0 ? Number(dur.toFixed(1)) : 5,
      offset_sec: 0,
      speed: 1.0,
      volume: 1.0,
      fade_in: 0,
      fade_out: 0,
      loop: false,
      muted: false,
    };
    proState.tlAudioTracks.push(track);
    renderTimelineAudioTracks();
    refreshTimelineWaveform(apath);
    toast(tr(msgKey || 'tl.audioAdded', 'Ses parçası zaman çizelgesine eklendi.'), 'ok');
  }

  function renderTimelineAudioTracks() {
    const lane = $('tl-audio-tracks');
    const cnt = $('tl-audio-track-count');
    if (cnt) cnt.textContent = String(proState.tlAudioTracks.length);
    if (!lane) return;
    while (lane.firstChild) lane.removeChild(lane.firstChild);

    if (!proState.tlAudioTracks.length) {
      const em = document.createElement('div');
      em.className = 'w-full border border-dashed border-line py-4 text-center font-mono text-[9px] text-muted';
      em.textContent = tr('tl.audioTracksEmpty', 'Sesler sekmesinden sürükleyin, + Ses Ekle seçin veya bilgisayardan MP3/WAV bırakın.');
      lane.appendChild(em);
    } else {
      proState.tlAudioTracks.forEach((trItem, idx) => {
      const card = document.createElement('div');
      card.className = `shrink-0 w-[290px] border ${trItem.muted ? 'border-line opacity-60' : 'border-accent/40'} bg-panel p-2 flex flex-col gap-1.5`;

      const top = document.createElement('div');
      top.className = 'flex items-center justify-between gap-1.5';
      const nm = document.createElement('button');
      nm.type = 'button';
      nm.className = 'font-mono text-[9px] text-ink truncate text-left bg-transparent border-0 p-0 flex-1 cursor-pointer hover:text-accent';
      nm.textContent = `A${idx + 1}. ${trItem.filename}`;
      nm.addEventListener('click', () => refreshTimelineWaveform(trItem.audio_path));

      const ctrls = document.createElement('div');
      ctrls.className = 'flex items-center gap-1 shrink-0';
      const mkBtn = (txt, active, fn, title) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = txt;
        b.title = title || '';
        b.className = active
          ? 'font-mono text-[9px] border border-accent bg-accent text-[#161719] px-1.5 py-0 cursor-pointer'
          : 'font-mono text-[9px] border border-line bg-bg hover:border-accent text-ink px-1.5 py-0 cursor-pointer';
        b.addEventListener('click', fn);
        return b;
      };

      const isPlaying = proState.tlPreviewAudioId === trItem.id;
      ctrls.appendChild(mkBtn(isPlaying ? '■' : '▶', isPlaying, () => {
        const ap = $('tl-audio-preview');
        if (!ap || !trItem.audio_url) {
          toast(isEn() ? 'Audio preview URL unavailable.' : 'Ses önizlemesi için dosyayı yeniden seçin.', 'info');
          return;
        }
        if (proState.tlPreviewAudioId === trItem.id && !ap.paused) {
          stopTimelineAudioPreview();
          renderTimelineAudioTracks();
          return;
        }
        ap.src = trItem.audio_url;
        ap.playbackRate = Math.max(0.5, Math.min(2.0, Number(trItem.speed) || 1));
        ap.volume = trItem.muted ? 0 : Math.min(1, Math.max(0, Number(trItem.volume)));
        ap.onended = () => {
          proState.tlPreviewAudioId = '';
          renderTimelineAudioTracks();
        };
        ap.play().catch(() => {});
        proState.tlPreviewAudioId = trItem.id;
        renderTimelineAudioTracks();
      }, isEn() ? 'Preview with speed' : 'Bu hızda önizle'));

      ctrls.appendChild(mkBtn('M', Boolean(trItem.muted), () => {
        trItem.muted = !trItem.muted;
        renderTimelineAudioTracks();
      }, isEn() ? 'Mute' : 'Sessiz'));

      ctrls.appendChild(mkBtn('∞', Boolean(trItem.loop), () => {
        trItem.loop = !trItem.loop;
        renderTimelineAudioTracks();
      }, isEn() ? 'Loop to video end' : 'Video sonuna kadar döngü'));

      ctrls.appendChild(mkBtn('×', false, () => {
        if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.pushUndo === 'function') {
          window.StudioTimelineCapCut.pushUndo();
        }
        if (proState.tlPreviewAudioId === trItem.id) stopTimelineAudioPreview();
        proState.tlAudioTracks.splice(idx, 1);
        if (window.StudioTimelineInspector) {
          const sel = window.StudioTimelineInspector.getSelection();
          if (sel && sel.kind === 'audio' && sel.id === trItem.id) {
            window.StudioTimelineInspector.select(null, '');
          }
        }
        renderTimelineAudioTracks();
      }, isEn() ? 'Remove' : 'Kaldır'));

      top.appendChild(nm);
      top.appendChild(ctrls);
      card.appendChild(top);

      const grid = document.createElement('div');
      grid.className = 'grid grid-cols-5 gap-1 font-mono text-[8px]';
      const mkNum = (lbl, val, step, min, max, onChange) => {
        const w = document.createElement('label');
        w.className = 'flex flex-col text-muted';
        w.textContent = lbl;
        const inp = document.createElement('input');
        inp.type = 'number';
        inp.step = String(step);
        inp.min = String(min);
        inp.max = String(max);
        inp.value = String(val);
        inp.className = 'w-full bg-bg border border-line text-ink px-1 py-0.5 text-[9px]';
        inp.addEventListener('change', () => onChange(parseFloat(inp.value)));
        w.appendChild(inp);
        return w;
      };
      grid.appendChild(mkNum(isEn() ? 'IN' : 'BAŞ', trItem.start_sec, 0.2, 0, trItem.src_duration || 300, (v) => {
        trItem.start_sec = Math.max(0, Number.isFinite(v) ? v : 0);
      }));
      grid.appendChild(mkNum(isEn() ? 'OUT' : 'SON', trItem.end_sec, 0.2, 0.2, trItem.src_duration || 300, (v) => {
        trItem.end_sec = Math.max(trItem.start_sec + 0.2, Number.isFinite(v) ? v : trItem.src_duration);
      }));
      grid.appendChild(mkNum(isEn() ? 'POS' : 'KONUM', trItem.offset_sec, 0.2, 0, 600, (v) => {
        trItem.offset_sec = Math.max(0, Number.isFinite(v) ? v : 0);
      }));
      grid.appendChild(mkNum(isEn() ? 'SPD' : 'HIZ', trItem.speed, 0.05, 0.5, 2.0, (v) => {
        trItem.speed = Math.max(0.5, Math.min(2.0, Number.isFinite(v) ? v : 1));
        const ap = $('tl-audio-preview');
        if (ap && proState.tlPreviewAudioId === trItem.id) ap.playbackRate = trItem.speed;
      }));
      grid.appendChild(mkNum(isEn() ? 'VOL%' : 'SES%', Math.round((Number(trItem.volume) || 0) * 100), 10, 0, 200, (v) => {
        trItem.volume = Math.max(0, Math.min(2.0, (Number.isFinite(v) ? v : 100) / 100));
        const ap = $('tl-audio-preview');
        if (ap && proState.tlPreviewAudioId === trItem.id) ap.volume = Math.min(1, trItem.volume);
      }));
      card.appendChild(grid);

      const fadeRow = document.createElement('div');
      fadeRow.className = 'grid grid-cols-2 gap-1 font-mono text-[8px]';
      fadeRow.appendChild(mkNum(isEn() ? 'FADE IN (s)' : 'GİRİŞ (sn)', trItem.fade_in || 0, 0.2, 0, 5, (v) => {
        trItem.fade_in = Math.max(0, Math.min(5, Number.isFinite(v) ? v : 0));
      }));
      fadeRow.appendChild(mkNum(isEn() ? 'FADE OUT (s)' : 'ÇIKIŞ (sn)', trItem.fade_out || 0, 0.2, 0, 5, (v) => {
        trItem.fade_out = Math.max(0, Math.min(5, Number.isFinite(v) ? v : 0));
      }));
      card.appendChild(fadeRow);
      lane.appendChild(card);
      });
    }
    if (typeof window.StudioTimelineCapCut === 'object' && window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.onAudioRender === 'function') {
      window.StudioTimelineCapCut.onAudioRender();
    }
  }

  function renderTimelineBoard() {
    const track = $('tl-clips-track');
    const capWrap = $('tl-captions-list');
    const totalEl = $('tl-total-dur');
    if (!track) return;

    if (totalEl) {
      const secs = calcTimelineTotalSec();
      totalEl.textContent = `${proState.tlClips.length} ${isEn() ? 'clips' : 'klip'} · ${secs.toFixed(1)}s`;
    }
    syncTimelineCountBadge();

    while (track.firstChild) track.removeChild(track.firstChild);
    if (!proState.tlClips.length) {
      const empty = document.createElement('div');
      empty.className = 'w-full border border-dashed border-line py-5 text-center font-mono text-[10px] text-muted';
      empty.textContent = tr('pro.tlEmpty', 'Sol panelden aktif videoyu, galeriden veya bilgisayarınızdan klip ekleyin.');
      track.appendChild(empty);
    } else {
      proState.tlClips.forEach((clip, idx) => {
        const card = document.createElement('div');
        card.draggable = true;
        card.className = 'shrink-0 w-[196px] border border-line bg-panel p-2 flex flex-col gap-1.5 cursor-grab active:cursor-grabbing';

        card.addEventListener('dragstart', (ev) => {
          ev.stopPropagation();
          proState.tlDragIdx = idx;
          try {
            ev.dataTransfer.setData('application/x-studio01-tl-idx', String(idx));
            ev.dataTransfer.effectAllowed = 'move';
          } catch {}
        });
        card.addEventListener('dragend', () => {
          proState.tlDragIdx = -1;
          card.classList.remove('border-accent');
        });
        card.addEventListener('dragover', (ev) => {
          const types = Array.from(ev.dataTransfer ? ev.dataTransfer.types || [] : []);
          if (types.includes('application/x-studio01-tl-idx') || types.includes('application/x-studio01-video')) {
            ev.preventDefault();
            ev.stopPropagation();
            card.classList.add('border-accent');
          }
        });
        card.addEventListener('dragleave', () => card.classList.remove('border-accent'));
        card.addEventListener('drop', (ev) => {
          const types = Array.from(ev.dataTransfer ? ev.dataTransfer.types || [] : []);
          if (types.includes('application/x-studio01-tl-idx')) {
            ev.preventDefault();
            ev.stopPropagation();
            card.classList.remove('border-accent');
            const fromIdx = parseInt(ev.dataTransfer.getData('application/x-studio01-tl-idx'), 10);
            if (Number.isFinite(fromIdx) && fromIdx >= 0 && fromIdx !== idx && fromIdx < proState.tlClips.length) {
              const moved = proState.tlClips.splice(fromIdx, 1)[0];
              proState.tlClips.splice(idx, 0, moved);
              renderTimelineBoard();
              toast(tr('tl.reordered', 'Klip sırası güncellendi.'), 'info');
            }
          } else if (types.includes('application/x-studio01-video')) {
            ev.preventDefault();
            ev.stopPropagation();
            card.classList.remove('border-accent');
            try {
              const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-video'));
              addClipToTimeline(item, idx, 'tl.addedFromDrop');
            } catch {}
          }
        });

        const top = document.createElement('div');
        top.className = 'flex items-center gap-2';
        if (clip.thumb_data_url) {
          const im = document.createElement('img');
          im.src = clip.thumb_data_url;
          im.alt = clip.filename;
          im.className = 'w-12 h-8 object-cover border border-line shrink-0 cursor-pointer';
          im.title = isEn() ? 'Preview clip' : 'Klibi önizle';
          im.addEventListener('click', () => {
            if (clip.video_url) previewTimelineVideo(clip);
          });
          top.appendChild(im);
        }
        const meta = document.createElement('div');
        meta.className = 'min-w-0 flex-1';
        const nm = document.createElement('p');
        nm.className = 'font-mono text-[9px] text-ink truncate';
        nm.textContent = `${idx + 1}. ${clip.filename}`;
        const ctrls = document.createElement('div');
        ctrls.className = 'flex items-center gap-1 mt-0.5';

        const makeMini = (txt, fn, dis) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = txt;
          b.disabled = Boolean(dis);
          b.className = 'font-mono text-[9px] border border-line bg-bg hover:border-accent px-1.5 py-0 text-ink cursor-pointer disabled:opacity-25';
          b.addEventListener('click', fn);
          return b;
        };
        ctrls.appendChild(makeMini('←', () => {
          const tmp = proState.tlClips[idx - 1];
          proState.tlClips[idx - 1] = clip;
          proState.tlClips[idx] = tmp;
          renderTimelineBoard();
        }, idx === 0));
        ctrls.appendChild(makeMini('→', () => {
          const tmp = proState.tlClips[idx + 1];
          proState.tlClips[idx + 1] = clip;
          proState.tlClips[idx] = tmp;
          renderTimelineBoard();
        }, idx === proState.tlClips.length - 1));
        ctrls.appendChild(makeMini(clip.muted ? '🔇' : 'M', () => {
          clip.muted = !clip.muted;
          if (clip.muted) {
            clip._prevVol = clip.volume !== undefined ? clip.volume : 1;
            clip.volume = 0;
          } else {
            clip.volume = clip._prevVol !== undefined ? clip._prevVol : 1;
          }
          renderTimelineBoard();
        }, false));
        ctrls.appendChild(makeMini('×', () => {
          if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.pushUndo === 'function') {
            window.StudioTimelineCapCut.pushUndo();
          }
          proState.tlClips.splice(idx, 1);
          if (window.StudioTimelineInspector) {
            const sel = window.StudioTimelineInspector.getSelection();
            if (sel && sel.kind === 'clip' && sel.id === clip.id) {
              window.StudioTimelineInspector.select(null, '');
            }
          }
          renderTimelineBoard();
        }, false));
        meta.appendChild(nm);
        meta.appendChild(ctrls);
        top.appendChild(meta);
        card.appendChild(top);

        const row = document.createElement('div');
        row.className = 'grid grid-cols-4 gap-1 font-mono text-[9px]';
        const makeNum = (label, val, step, onChange) => {
          const wrap = document.createElement('label');
          wrap.className = 'flex flex-col text-muted';
          wrap.textContent = label;
          const inp = document.createElement('input');
          inp.type = 'number';
          inp.step = String(step);
          inp.value = String(val);
          inp.className = 'w-full bg-bg border border-line text-ink px-1 py-0.5 text-[9px]';
          inp.addEventListener('change', () => onChange(parseFloat(inp.value) || 0));
          wrap.appendChild(inp);
          return wrap;
        };
        row.appendChild(makeNum(isEn() ? 'IN' : 'BAŞ', clip.start_sec, 0.5, (v) => {
          clip.start_sec = Math.max(0, v);
          renderTimelineBoard();
        }));
        row.appendChild(makeNum(isEn() ? 'OUT' : 'SON', clip.end_sec, 0.5, (v) => {
          clip.end_sec = Math.max(clip.start_sec + 0.3, v);
          renderTimelineBoard();
        }));
        row.appendChild(makeNum(isEn() ? 'SPD' : 'HIZ', clip.speed, 0.25, (v) => {
          clip.speed = Math.max(0.5, Math.min(2.0, v || 1));
          renderTimelineBoard();
        }));
        row.appendChild(makeNum(isEn() ? 'VOL%' : 'SES%', Math.round((clip.volume !== undefined ? Number(clip.volume) : 1) * 100), 10, (v) => {
          clip.volume = Math.max(0, Math.min(1.5, (Number.isFinite(v) ? v : 100) / 100));
        }));
        card.appendChild(row);
        track.appendChild(card);

        if (idx < proState.tlClips.length - 1) {
          const trSel = document.createElement('select');
          trSel.className = 'shrink-0 self-center bg-bg border border-accent/60 text-accent font-mono text-[9px] px-1 py-1 cursor-pointer';
          trSel.title = isEn() ? 'Transition' : 'Geçiş Efekti';
          proState.tlTransitions.forEach((trOpt) => {
            const o = document.createElement('option');
            o.value = trOpt.id;
            o.textContent = trOpt.label;
            trSel.appendChild(o);
          });
          trSel.value = clip.transition || 'cut';
          trSel.addEventListener('change', () => {
            clip.transition = trSel.value;
            renderTimelineBoard();
          });
          track.appendChild(trSel);
        }
      });
    }

    if (capWrap) {
      while (capWrap.firstChild) capWrap.removeChild(capWrap.firstChild);
      proState.tlCaptions.forEach((c, idx) => {
        const box = document.createElement('div');
        box.className = 'border border-line bg-panel p-1.5 space-y-1';
        const top = document.createElement('div');
        top.className = 'flex items-center gap-1';
        const mkT = (val, fn) => {
          const i = document.createElement('input');
          i.type = 'number';
          i.step = '0.5';
          i.value = String(val);
          i.className = 'w-12 bg-bg border border-line text-ink font-mono text-[9px] px-1 py-0.5';
          i.addEventListener('change', () => fn(parseFloat(i.value) || 0));
          return i;
        };
        top.appendChild(mkT(c.start_sec, (v) => { c.start_sec = Math.max(0, v); }));
        const sep = document.createElement('span');
        sep.className = 'font-mono text-[9px] text-muted';
        sep.textContent = '→';
        top.appendChild(sep);
        top.appendChild(mkT(c.end_sec, (v) => { c.end_sec = Math.max(c.start_sec + 0.3, v); }));
        const posSel = document.createElement('select');
        posSel.className = 'flex-1 bg-bg border border-line text-ink font-mono text-[9px] px-1 py-0.5';
        [['bottom', isEn() ? 'Bottom' : 'Alt'], ['center', isEn() ? 'Center' : 'Orta'], ['top', isEn() ? 'Top' : 'Üst']].forEach(([val, lbl]) => {
          const o = document.createElement('option');
          o.value = val;
          o.textContent = lbl;
          posSel.appendChild(o);
        });
        posSel.value = c.position || 'bottom';
        posSel.addEventListener('change', () => { c.position = posSel.value; });
        top.appendChild(posSel);
        const del = document.createElement('button');
        del.type = 'button';
        del.textContent = '×';
        del.className = 'font-mono text-[10px] text-muted hover:text-[#EF4444] bg-transparent border-0 px-1 cursor-pointer';
        del.addEventListener('click', () => {
          if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.pushUndo === 'function') {
            window.StudioTimelineCapCut.pushUndo();
          }
          proState.tlCaptions.splice(idx, 1);
          if (window.StudioTimelineInspector) {
            const sel = window.StudioTimelineInspector.getSelection();
            if (sel && sel.kind === 'caption' && sel.id === String(idx)) {
              window.StudioTimelineInspector.select(null, '');
            }
          }
          renderTimelineBoard();
        });
        top.appendChild(del);
        box.appendChild(top);

        const txt = document.createElement('input');
        txt.type = 'text';
        txt.value = c.text || '';
        txt.placeholder = isEn() ? 'Subtitle text...' : 'Altyazı metni...';
        txt.className = 'w-full bg-bg border border-line text-ink font-mono text-[10px] px-1.5 py-1';
        txt.addEventListener('input', () => { c.text = txt.value; });
        box.appendChild(txt);
        capWrap.appendChild(box);
      });
    }
    if (typeof window.StudioTimelineCapCut === 'object' && window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.onBoardRender === 'function') {
      window.StudioTimelineCapCut.onBoardRender();
    }
  }

  async function handleRenderTimeline() {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge || proState.tlRendering) return;
    if (!proState.tlClips.length) {
      toast(tr('pro.tlNeedClip', 'Render için zaman çizelgesine en az 1 video klip ekleyin.'), 'info');
      return;
    }
    setTimelineError('');
    proState.tlRendering = true;
    const btn = $('btn-tl-render');
    if (btn) btn.disabled = true;
    if ($('tl-progress-fill')) $('tl-progress-fill').style.width = '18%';
    if ($('tl-loading-timer')) $('tl-loading-timer').textContent = '0.0s';
    setTimelineStageMode('loading');
    const t0 = performance.now();
    if (proState.tlTimerId) clearInterval(proState.tlTimerId);
    proState.tlTimerId = setInterval(() => {
      const sec = (performance.now() - t0) / 1000;
      if ($('tl-loading-timer')) $('tl-loading-timer').textContent = `${sec.toFixed(1)}s`;
      if ($('tl-progress-fill')) $('tl-progress-fill').style.width = `${Math.min(92, 18 + Math.round(sec * 6))}%`;
    }, 180);

    const audioCfg = {
      clip_volume: (parseFloat(($('tl-clip-vol') || {}).value) || 100) / 100,
      voice_id: ($('tl-voice-select') || {}).value || 'none',
      voice_text: (($('tl-voice-text') || {}).value || '').trim(),
      voice_volume: (parseFloat(($('tl-vo-vol') || {}).value) || 100) / 100,
      voice_speed: (parseFloat(($('tl-vo-speed') || {}).value) || 100) / 100,
      ambient_id: ($('tl-ambient-select') || {}).value || 'none',
      music_path: proState.tlMusicPath,
      music_volume: (parseFloat(($('tl-music-vol') || {}).value) || 35) / 100,
      music_speed: (parseFloat(($('tl-music-speed') || {}).value) || 100) / 100,
      master_loudnorm: Boolean(($('tl-master-loudnorm') || {}).checked),
      duck_music: Boolean(($('tl-duck-music') || {}).checked),
    };
    const title = (($('tl-proj-name-input') || {}).value || 'timeline').trim();

    try {
      const res = await bridge.render_timeline(
        proState.tlClips,
        proState.tlCaptions,
        audioCfg,
        proState.tlAspect || '16:9',
        proState.tlRes || '1080p',
        title,
        proState.tlAudioTracks,
        proState.tlOverlays
      );
      if (!res || !res.ok) {
        setTimelineError((res && res.error) || 'Timeline render hatası.');
        setTimelineStageMode(proState.tlRenderedVideo ? 'preview' : 'empty');
        return;
      }
      proState.tlRenderedVideo = res;
      if ($('btn-tl-send-video')) $('btn-tl-send-video').disabled = false;
      previewTimelineVideo(res);
      toast(`${res.clip_count} ${isEn() ? 'clips rendered' : 'klip birleştirildi'} · ${res.duration}s`, 'ok');
      refreshTimelineMediaBin();
      refreshUsage();
    } catch (err) {
      setTimelineError(String(err && err.message ? err.message : err));
      setTimelineStageMode(proState.tlRenderedVideo ? 'preview' : 'empty');
    } finally {
      if (proState.tlTimerId) {
        clearInterval(proState.tlTimerId);
        proState.tlTimerId = null;
      }
      proState.tlRendering = false;
      if (btn) btn.disabled = false;
    }
  }

  /* ================= PROJECT SAVE / LOAD ================= */

  async function handleSaveProject(explicitKind) {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge) return;
    const kind = explicitKind || (ctx.state.activeTab === 'timeline' ? 'timeline' : 'youtube');
    const nameInput = $(kind === 'timeline' ? 'tl-proj-name-input' : 'proj-name-input');
    const drawer = $(kind === 'timeline' ? 'tl-proj-list-drawer' : 'proj-list-drawer');
    const name = (nameInput ? nameInput.value : '').trim();
    if (!name) {
      toast(tr('pro.projNeedName', 'Kaydetmek için bir proje adı yazın.'), 'info');
      if (nameInput) nameInput.focus();
      return;
    }
    const payload = kind === 'timeline'
      ? {
          clips: proState.tlClips,
          overlays: proState.tlOverlays,
          captions: proState.tlCaptions,
          audio_tracks: proState.tlAudioTracks,
          music_path: proState.tlMusicPath,
          music_name: proState.tlMusicName,
          voice_speed: (parseFloat(($('tl-vo-speed') || {}).value) || 100) / 100,
          music_speed: (parseFloat(($('tl-music-speed') || {}).value) || 100) / 100,
          master_loudnorm: Boolean(($('tl-master-loudnorm') || {}).checked),
          duck_music: Boolean(($('tl-duck-music') || {}).checked),
          aspect_ratio: proState.tlAspect || '16:9',
          resolution: proState.tlRes || '1080p',
        }
      : {
          topic: $('vid-prompt-input').value,
          target_duration: ctx.state.ytTargetDuration,
          scenes: ctx.state.ytScenes,
          yt_session_id: window.StudioYtScenes ? window.StudioYtScenes.getSessionId() : '',
          aspect_ratio: ctx.state.videoAspect,
          resolution: ctx.state.videoRes,
          style_id: ctx.state.videoStyle,
          model_id: $('vid-model-select').value,
        };
    const pid = proState.activeProjectKind === kind ? proState.activeProjectId : '';
    const res = await bridge.save_project(name, kind, payload, pid);
    if (res && res.ok) {
      proState.activeProjectId = res.id;
      proState.activeProjectKind = kind;
      toast(tr('pro.projSaved', 'Proje kaydedildi.'), 'ok');
      if (drawer && !drawer.classList.contains('hidden')) {
        await refreshProjectsList(kind);
      }
    } else {
      toast((res && res.error) || 'Proje kaydedilemedi.', 'err');
    }
  }

  async function refreshProjectsList(targetKind) {
    const bridge = api();
    const box = $(targetKind === 'timeline' ? 'tl-proj-list-items' : 'proj-list-items');
    if (!bridge || !box) return;
    while (box.firstChild) box.removeChild(box.firstChild);
    const items = await bridge.list_projects();
    if (!items || !items.length) {
      const em = document.createElement('p');
      em.className = 'font-mono text-[10px] text-muted py-1 text-center';
      em.textContent = tr('pro.projEmpty', 'Kayıtlı proje yok.');
      box.appendChild(em);
      return;
    }
    items.forEach((p) => {
      const row = document.createElement('div');
      row.className = 'border border-line bg-panel px-2 py-1.5 flex items-center justify-between gap-2';
      const openBtn = document.createElement('button');
      openBtn.type = 'button';
      openBtn.className = 'flex-1 min-w-0 text-left bg-transparent border-0 p-0 cursor-pointer';
      const nm = document.createElement('div');
      nm.className = 'font-mono text-[10px] text-ink truncate';
      nm.textContent = `[${p.kind === 'timeline' ? 'TL' : 'YT'}] ${p.name}`;
      const sub = document.createElement('div');
      sub.className = 'font-mono text-[8px] text-muted';
      sub.textContent = `${p.scene_count} ${p.kind === 'timeline' ? 'klip' : 'sahne'} · ${p.updated_at}`;
      openBtn.appendChild(nm);
      openBtn.appendChild(sub);
      openBtn.addEventListener('click', () => loadProjectById(p.id));
      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.textContent = '×';
      delBtn.className = 'font-mono text-[11px] text-muted hover:text-[#EF4444] bg-transparent border-0 cursor-pointer';
      delBtn.addEventListener('click', async () => {
        await bridge.delete_project(p.id);
        refreshProjectsList(targetKind);
      });
      row.appendChild(openBtn);
      row.appendChild(delBtn);
      box.appendChild(row);
    });
  }

  async function loadProjectById(pid) {
    const ctx = S();
    const bridge = api();
    if (!ctx || !bridge) return;
    const res = await bridge.load_project(pid);
    if (!res || !res.ok || !res.project) {
      toast((res && res.error) || 'Proje açılamadı.', 'err');
      return;
    }
    const proj = res.project;
    const pl = proj.payload || {};
    proState.activeProjectId = proj.id;
    proState.activeProjectKind = proj.kind;
    if (proj.kind === 'timeline') {
      if ($('tl-proj-name-input')) $('tl-proj-name-input').value = proj.name || '';
      proState.tlClips = Array.isArray(pl.clips) ? pl.clips : [];
      proState.tlOverlays = Array.isArray(pl.overlays) ? pl.overlays : [];
      proState.tlCaptions = Array.isArray(pl.captions) ? pl.captions : [];
      proState.tlAudioTracks = Array.isArray(pl.audio_tracks) ? pl.audio_tracks : [];
      proState.tlMusicPath = pl.music_path || '';
      proState.tlMusicName = pl.music_name || '';
      if ($('tl-vo-speed') && pl.voice_speed) {
        $('tl-vo-speed').value = String(Math.round(Number(pl.voice_speed) * 100));
        if ($('tl-vo-speed-val')) $('tl-vo-speed-val').textContent = `${Number(pl.voice_speed).toFixed(2)}×`;
      }
      if ($('tl-music-speed') && pl.music_speed) {
        $('tl-music-speed').value = String(Math.round(Number(pl.music_speed) * 100));
        if ($('tl-music-speed-val')) $('tl-music-speed-val').textContent = `${Number(pl.music_speed).toFixed(2)}×`;
      }
      if ($('tl-master-loudnorm')) $('tl-master-loudnorm').checked = Boolean(pl.master_loudnorm);
      if ($('tl-duck-music')) $('tl-duck-music').checked = Boolean(pl.duck_music);
      if ($('tl-music-name')) $('tl-music-name').textContent = proState.tlMusicName;
      if (pl.aspect_ratio) proState.tlAspect = pl.aspect_ratio;
      if (pl.resolution) proState.tlRes = pl.resolution;
      ctx.switchTab('timeline');
      renderTimelineBoard();
      renderTimelineAudioTracks();
      if (proState.tlClips[0]) refreshTimelineWaveform(proState.tlClips[0].video_path);
      if ($('tl-proj-list-drawer')) $('tl-proj-list-drawer').classList.add('hidden');
    } else {
      if ($('proj-name-input')) $('proj-name-input').value = proj.name || '';
      ctx.state.ytScenes = Array.isArray(pl.scenes) ? pl.scenes : [];
      ctx.state.ytTargetDuration = pl.target_duration || 60;
      if (pl.topic) $('vid-prompt-input').value = pl.topic;
      ctx.state.videoMode = 'youtube';
      ctx.switchTab('video');
      ctx.syncVideoModeUI();
      if (window.StudioYtScenes) {
        if (pl.yt_session_id && typeof bridge.get_youtube_session === 'function') {
          try {
            const sres = await bridge.get_youtube_session(pl.yt_session_id);
            if (sres && sres.ok) {
              window.StudioYtScenes.setSession(sres.session_id, sres.scene_clips || []);
            } else {
              window.StudioYtScenes.clearSession();
            }
          } catch {
            window.StudioYtScenes.clearSession();
          }
        } else {
          window.StudioYtScenes.clearSession();
        }
      }
      ctx.renderYtScenes();
      if ($('proj-list-drawer')) $('proj-list-drawer').classList.add('hidden');
    }
    toast(tr('pro.projLoaded', 'Proje yüklendi.'), 'ok');
  }

  function wireTimelineDropZones() {
    const board = $('vid-timeline-board');
    const stage = document.querySelector('#tab-timeline .canvas-stage');
    const overlay = $('tl-drop-overlay');
    const ctx = S();
    const bridge = api;

    const hasType = (ev, name) => {
      try {
        return Array.from((ev.dataTransfer && ev.dataTransfer.types) || []).includes(name);
      } catch {
        return false;
      }
    };

    const importDroppedFiles = async (files) => {
      const b = bridge();
      const c = S();
      if (!b || !c || !files || !files.length) return;
      let addedVid = 0;
      let addedImg = 0;
      let addedAud = 0;
      for (let i = 0; i < files.length; i += 1) {
        const f = files[i];
        const ext = (f.name.split('.').pop() || '').toLowerCase();
        const isVid = ['mp4', 'webm', 'mov'].includes(ext) || (f.type || '').startsWith('video/');
        const isImg = ['png', 'jpg', 'jpeg', 'webp'].includes(ext) || (f.type || '').startsWith('image/');
        const isAud = ['mp3', 'wav', 'm4a', 'ogg', 'aac', 'flac'].includes(ext) || (f.type || '').startsWith('audio/');
        if (isVid) {
          if (f.size > 35 * 1024 * 1024) {
            toast(tr('toast.dropTooLarge', 'Video 35 MB sınırını aşıyor.'), 'warn');
            continue;
          }
          const dataUrl = await c.readFileAsDataUrl(f);
          const res = await b.import_dropped_video(f.name, dataUrl);
          if (res && res.ok) {
            addClipToTimeline(res, undefined, 'tl.addedFromDrop');
            addedVid += 1;
          }
        } else if (isImg) {
          if (f.size > 25 * 1024 * 1024) {
            toast(isEn() ? 'Image exceeds 25 MB limit.' : 'Fotoğraf 25 MB sınırını aşıyor.', 'warn');
            continue;
          }
          const dataUrl = await c.readFileAsDataUrl(f);
          const res = await b.import_dropped_image(f.name, dataUrl);
          if (res && res.ok && window.StudioTimelinePhotos) {
            window.StudioTimelinePhotos.addPhotoToTimeline(res, undefined, 'tl.photoAdded');
            addedImg += 1;
          }
        } else if (isAud) {
          if (f.size > 25 * 1024 * 1024) {
            toast(isEn() ? 'Audio exceeds 25 MB limit.' : 'Ses dosyası 25 MB sınırını aşıyor.', 'warn');
            continue;
          }
          const dataUrl = await c.readFileAsDataUrl(f);
          const res = await b.import_dropped_audio(f.name, dataUrl);
          if (res && res.ok) {
            addAudioTrackToTimeline(res, 'tl.audioAdded');
            addedAud += 1;
          }
        }
      }
      if (addedVid > 0) refreshTimelineMediaBin();
      if (addedImg > 0 && window.StudioTimelinePhotos) window.StudioTimelinePhotos.refreshPhotoBin();
      if (addedAud > 0) refreshTimelineAudioBin();
      if (!addedVid && !addedImg && !addedAud) toast(tr('toast.dropUnsupported', 'MP4/WEBM/MOV, PNG/JPG/WEBP veya MP3/WAV bırakın.'), 'warn');
    };

    const audioLane = $('tl-audio-tracks');
    if (audioLane) {
      audioLane.addEventListener('dragover', (ev) => {
        if (hasType(ev, 'application/x-studio01-audio') || hasType(ev, 'Files')) {
          ev.preventDefault();
          ev.stopPropagation();
          audioLane.classList.add('bg-accent/10');
        }
      });
      audioLane.addEventListener('dragleave', () => audioLane.classList.remove('bg-accent/10'));
      audioLane.addEventListener('drop', async (ev) => {
        ev.preventDefault();
        audioLane.classList.remove('bg-accent/10');
        if (hasType(ev, 'application/x-studio01-audio')) {
          ev.stopPropagation();
          try {
            const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-audio'));
            addAudioTrackToTimeline(item, 'tl.audioAdded');
          } catch {}
          return;
        }
        if (hasType(ev, 'Files') && ev.dataTransfer.files && ev.dataTransfer.files.length) {
          ev.stopPropagation();
          if (overlay) overlay.classList.remove('active');
          await importDroppedFiles(ev.dataTransfer.files);
        }
      });
    }

    if (board) {
      board.addEventListener('dragover', (ev) => {
        if (
          hasType(ev, 'application/x-studio01-video') ||
          hasType(ev, 'application/x-studio01-image') ||
          hasType(ev, 'application/x-studio01-audio') ||
          hasType(ev, 'application/x-studio01-tl-idx') ||
          hasType(ev, 'Files')
        ) {
          ev.preventDefault();
          board.classList.add('bg-accent/10');
        }
      });
      board.addEventListener('dragleave', (ev) => {
        if (!board.contains(ev.relatedTarget)) {
          board.classList.remove('bg-accent/10');
        }
      });
      board.addEventListener('drop', async (ev) => {
        ev.preventDefault();
        board.classList.remove('bg-accent/10');
        if (hasType(ev, 'application/x-studio01-audio')) {
          ev.stopPropagation();
          try {
            const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-audio'));
            addAudioTrackToTimeline(item, 'tl.audioAdded');
          } catch {}
          return;
        }
        if (hasType(ev, 'application/x-studio01-image')) {
          ev.stopPropagation();
          try {
            const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-image'));
            if (window.StudioTimelinePhotos) window.StudioTimelinePhotos.addPhotoToTimeline(item, undefined, 'tl.photoAdded');
          } catch {}
          return;
        }
        if (hasType(ev, 'application/x-studio01-video')) {
          ev.stopPropagation();
          try {
            const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-video'));
            addClipToTimeline(item, undefined, 'tl.addedFromDrop');
          } catch {}
          return;
        }
        if (hasType(ev, 'Files') && ev.dataTransfer.files && ev.dataTransfer.files.length) {
          ev.stopPropagation();
          if (overlay) overlay.classList.remove('active');
          await importDroppedFiles(ev.dataTransfer.files);
        }
      });
    }

    if (stage && overlay) {
      let depth = 0;
      stage.addEventListener('dragenter', (ev) => {
        if (hasType(ev, 'Files')) {
          ev.preventDefault();
          depth += 1;
          overlay.classList.add('active');
        }
      });
      stage.addEventListener('dragover', (ev) => {
        if (hasType(ev, 'Files')) {
          ev.preventDefault();
          ev.dataTransfer.dropEffect = 'copy';
        }
      });
      stage.addEventListener('dragleave', () => {
        depth = Math.max(0, depth - 1);
        if (depth === 0) overlay.classList.remove('active');
      });
      stage.addEventListener('drop', async (ev) => {
        if (!hasType(ev, 'Files')) return;
        ev.preventDefault();
        depth = 0;
        overlay.classList.remove('active');
        await importDroppedFiles(ev.dataTransfer.files);
      });
    }
    void ctx;
  }

  /* ================= BINDING & LIFECYCLE ================= */

  function bindEvents() {
    const on = (id, evt, fn) => {
      const el = $(id);
      if (el) el.addEventListener(evt, fn);
    };

    // Header CF quota pill → open interactive wizard if on shared pool, else usage dashboard
    on('header-cf-pill', 'click', () => {
      const ctx = S();
      if (!(ctx && ctx.state && ctx.state.cfPersonal) && window.StudioCFWizard && typeof window.StudioCFWizard.open === 'function') {
        window.StudioCFWizard.open(1);
        return;
      }
      if (ctx) ctx.switchTab('settings');
      setTimeout(() => {
        const card = $('usage-dashboard-card');
        if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
    });
    on('btn-usage-reset', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const sum = await bridge.reset_usage();
      if (sum && sum.ok) {
        proState.usageSummary = sum;
        renderUsageDashboard(sum);
        toast(isEn() ? 'Usage counter reset.' : 'Kullanım sayacı sıfırlandı.', 'info');
      }
    });

    // Prompt Preset Drawers
    on('btn-photo-presets', 'click', () => togglePresetsDrawer('photo'));
    on('btn-photo-preset-save', 'click', () => saveCurrentPreset('photo'));
    on('btn-vid-presets', 'click', () => togglePresetsDrawer('video'));
    on('btn-vid-preset-save', 'click', () => saveCurrentPreset('video'));

    // Photo Pose Reference
    on('btn-pose-upload', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_image();
      if (res && res.ok) applyPoseFromPath(res.abs_path);
    });
    on('btn-pose-gallery', 'click', () => {
      const ctx = S();
      if (ctx) ctx.openFramePicker('pose');
    });
    on('btn-pose-clear', 'click', () => setPoseReference(null));

    // Photo 4x Batch & Pro Toolbar
    on('btn-generate-batch', 'click', handleGenerateBatch);
    on('btn-batch-close', 'click', () => {
      $('batch-grid-wrap').classList.add('hidden');
      $('batch-grid-wrap').classList.remove('flex');
      const ctx = S();
      if (ctx) ctx.setCanvasMode(ctx.state.currentImage ? 'result' : 'empty');
    });
    on('btn-photo-rmbg', 'click', handleRemoveBackground);
    on('btn-rmbg-save-bg', 'click', handleSaveBackdrop);
    on('btn-rmbg-close', 'click', () => {
      $('rmbg-bg-toolbar').classList.add('hidden');
      $('rmbg-bg-toolbar').classList.remove('flex');
    });
    if ($('rmbg-bg-group')) {
      $('rmbg-bg-group').querySelectorAll('button[data-bgmode]').forEach((b) => {
        b.addEventListener('click', () => applyBackdropPreview(b.dataset.bgmode));
      });
    }
    on('btn-photo-upscale', 'click', () => {
      const tb = $('upscale-toolbar');
      const show = tb.classList.contains('hidden');
      $('outpaint-toolbar').classList.add('hidden');
      $('outpaint-toolbar').classList.remove('flex');
      tb.classList.toggle('hidden', !show);
      tb.classList.toggle('flex', show);
    });
    on('btn-upscale-close', 'click', () => {
      $('upscale-toolbar').classList.add('hidden');
      $('upscale-toolbar').classList.remove('flex');
    });
    on('btn-up-2x-studio', 'click', () => handleUpscaleImage(2, 'studio'));
    on('btn-up-4x-studio', 'click', () => handleUpscaleImage(4, 'studio'));
    on('btn-up-2x-ai', 'click', () => handleUpscaleImage(2, 'ai'));

    on('btn-photo-outpaint', 'click', () => {
      const tb = $('outpaint-toolbar');
      const show = tb.classList.contains('hidden');
      $('upscale-toolbar').classList.add('hidden');
      $('upscale-toolbar').classList.remove('flex');
      tb.classList.toggle('hidden', !show);
      tb.classList.toggle('flex', show);
    });
    on('btn-op-close', 'click', () => {
      $('outpaint-toolbar').classList.add('hidden');
      $('outpaint-toolbar').classList.remove('flex');
    });
    on('btn-op-apply', 'click', handleOutpaintApply);
    if ($('op-pct-slider')) {
      $('op-pct-slider').addEventListener('input', () => {
        proState.outpaintPct = parseInt($('op-pct-slider').value, 10) || 25;
        $('op-pct-val').textContent = `${proState.outpaintPct}%`;
      });
    }
    if ($('op-dir-group')) {
      $('op-dir-group').querySelectorAll('button[data-opdir]').forEach((b) => {
        b.addEventListener('click', () => {
          proState.outpaintDir = b.dataset.opdir;
          $('op-dir-group').querySelectorAll('button[data-opdir]').forEach((x) => {
            x.classList.toggle('active', x === b);
          });
        });
      });
    }

    // Video Pro Toolbar & Independent Timeline Launcher
    on('btn-vid-open-timeline', 'click', () => {
      const ctx = S();
      if (ctx) ctx.switchTab('timeline');
    });
    on('btn-vid-add-tl', 'click', () => {
      const ctx = S();
      if (!ctx || !ctx.state.currentVideo) return;
      addClipToTimeline(ctx.state.currentVideo);
      ctx.switchTab('timeline');
    });
    on('btn-vid-upscale', 'click', () => {
      const bar = $('vid-upscale-bar');
      const show = bar.classList.contains('hidden');
      $('vid-lipsync-bar').classList.add('hidden');
      $('vid-lipsync-bar').classList.remove('flex');
      bar.classList.toggle('hidden', !show);
      bar.classList.toggle('flex', show);
    });
    on('btn-vup-close', 'click', () => {
      $('vid-upscale-bar').classList.add('hidden');
      $('vid-upscale-bar').classList.remove('flex');
    });
    on('btn-vup-apply', 'click', handleVideoUpscale);
    if ($('vup-target-group')) {
      $('vup-target-group').querySelectorAll('button[data-vup]').forEach((b) => {
        b.addEventListener('click', () => {
          proState.vidUpscaleTarget = b.dataset.vup;
          $('vup-target-group').querySelectorAll('button[data-vup]').forEach((x) => x.classList.toggle('active', x === b));
        });
      });
    }
    if ($('vup-fps-group')) {
      $('vup-fps-group').querySelectorAll('button[data-vfps]').forEach((b) => {
        b.addEventListener('click', () => {
          proState.vidUpscaleFps = b.dataset.vfps;
          $('vup-fps-group').querySelectorAll('button[data-vfps]').forEach((x) => x.classList.toggle('active', x === b));
        });
      });
    }

    on('btn-vid-lipsync', 'click', () => {
      const bar = $('vid-lipsync-bar');
      const show = bar.classList.contains('hidden');
      $('vid-upscale-bar').classList.add('hidden');
      $('vid-upscale-bar').classList.remove('flex');
      bar.classList.toggle('hidden', !show);
      bar.classList.toggle('flex', show);
    });
    on('btn-ls-close', 'click', () => {
      $('vid-lipsync-bar').classList.add('hidden');
      $('vid-lipsync-bar').classList.remove('flex');
    });
    on('btn-ls-upload-audio', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_audio();
      if (res && res.ok) {
        proState.lipsyncAudioPath = res.abs_path;
        proState.lipsyncAudioName = res.filename;
        $('ls-audio-name').textContent = res.filename;
      }
    });
    on('btn-ls-apply', 'click', handleLipsyncApply);

    // Timeline controls
    on('btn-tl-add-current', 'click', () => {
      const ctx = S();
      if (!ctx || !ctx.state.currentVideo) {
        toast(isEn() ? 'Generate or open a video first.' : 'Önce bir video üretin veya yükleyin.', 'info');
        return;
      }
      addClipToTimeline(ctx.state.currentVideo);
    });
    on('btn-tl-add-gallery', 'click', () => {
      const ctx = S();
      if (ctx) ctx.openFramePicker('tl_video');
    });
    on('btn-tl-add-upload', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_video();
      if (res && res.ok) addClipToTimeline(res);
    });
    on('btn-tl-upload-music', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_audio();
      if (res && res.ok) {
        proState.tlMusicPath = res.abs_path;
        proState.tlMusicName = res.filename;
        $('tl-music-name').textContent = res.filename;
        refreshTimelineWaveform(res.abs_path);
      }
    });
    on('btn-tl-add-caption', 'click', () => {
      const endDef = Math.max(3, Number(calcTimelineTotalSec().toFixed(1)) || 5);
      const stDef = proState.tlCaptions.length
        ? Number((proState.tlCaptions[proState.tlCaptions.length - 1].end_sec).toFixed(1))
        : 0;
      proState.tlCaptions.push({
        start_sec: stDef,
        end_sec: Math.max(stDef + 2.5, Math.min(endDef, stDef + 3.5)),
        text: '',
        position: 'bottom',
      });
      renderTimelineBoard();
    });
    on('btn-tl-render', 'click', handleRenderTimeline);
    on('btn-tl-bin-videos', 'click', () => switchTimelineBinTab('videos'));
    on('btn-tl-bin-audio', 'click', () => switchTimelineBinTab('audio'));
    on('btn-tl-bin-refresh', 'click', () => {
      refreshTimelineMediaBin();
      refreshTimelineAudioBin();
      if (window.StudioTimelinePhotos) window.StudioTimelinePhotos.refreshPhotoBin();
    });
    const pickAndAddAudio = async () => {
      const bridge = api();
      if (!bridge || typeof bridge.upload_audio_file !== 'function') return;
      const res = await bridge.upload_audio_file();
      if (res && res.ok) {
        addAudioTrackToTimeline(res, 'tl.audioAdded');
        refreshTimelineAudioBin();
      }
    };
    on('btn-tl-add-audio-upload', 'click', pickAndAddAudio);
    on('btn-tl-track-add-audio', 'click', pickAndAddAudio);
    on('btn-tl-open-audio-studio', 'click', () => {
      const ctx = S();
      if (ctx) ctx.switchTab('audio');
    });
    on('tl-clip-vol', 'input', (ev) => {
      if ($('tl-clip-vol-val')) $('tl-clip-vol-val').textContent = `${ev.target.value}%`;
    });
    on('tl-vo-speed', 'input', (ev) => {
      if ($('tl-vo-speed-val')) $('tl-vo-speed-val').textContent = `${(Number(ev.target.value || 100) / 100).toFixed(2)}×`;
    });
    on('tl-music-speed', 'input', (ev) => {
      if ($('tl-music-speed-val')) $('tl-music-speed-val').textContent = `${(Number(ev.target.value || 100) / 100).toFixed(2)}×`;
    });
    on('btn-tl-clear-all', 'click', () => {
      stopTimelineAudioPreview();
      if (window.StudioTimelineAudioMix && typeof window.StudioTimelineAudioMix.releaseAll === 'function') {
        window.StudioTimelineAudioMix.releaseAll();
      }
      if (window.StudioTimelineCompositor && typeof window.StudioTimelineCompositor.releaseAll === 'function') {
        window.StudioTimelineCompositor.releaseAll();
      }
      if (window.StudioTimelineOverlays && typeof window.StudioTimelineOverlays.releaseAll === 'function') {
        window.StudioTimelineOverlays.releaseAll();
      }
      proState.tlClips = [];
      proState.tlOverlays = [];
      proState.tlCaptions = [];
      proState.tlAudioTracks = [];
      proState.tlRenderedVideo = null;
      if ($('btn-tl-send-video')) $('btn-tl-send-video').disabled = true;
      if ($('tl-stage-filename')) $('tl-stage-filename').textContent = '—';
      if ($('tl-waveform-box')) $('tl-waveform-box').classList.add('tl-wave-empty');
      if ($('tl-waveform-img')) $('tl-waveform-img').classList.add('hidden');
      setTimelineStageMode('empty');
      renderTimelineBoard();
      renderTimelineAudioTracks();
      toast(tr('tl.cleared', 'Zaman çizelgesi temizlendi.'), 'info');
    });
    on('btn-tl-open-folder', 'click', () => {
      const bridge = api();
      if (!bridge) return;
      bridge.open_in_folder(proState.tlRenderedVideo ? proState.tlRenderedVideo.abs_path : 'videos');
    });
    on('btn-tl-send-video', 'click', () => {
      const ctx = S();
      if (ctx && proState.tlRenderedVideo) {
        ctx.showVideoOnCanvas(proState.tlRenderedVideo, { pushHistory: true });
        ctx.switchTab('video');
      }
    });
    if ($('tl-ratio-group')) {
      $('tl-ratio-group').querySelectorAll('button[data-tlratio]').forEach((b) => {
        b.addEventListener('click', () => {
          proState.tlAspect = b.dataset.tlratio || '16:9';
          $('tl-ratio-group').querySelectorAll('button[data-tlratio]').forEach((x) => x.classList.toggle('active', x === b));
          if (window.StudioTimelineCompositor && typeof window.StudioTimelineCompositor.syncAspect === 'function') {
            window.StudioTimelineCompositor.syncAspect();
          }
        });
      });
    }
    if ($('tl-res-group')) {
      $('tl-res-group').querySelectorAll('button[data-tlres]').forEach((b) => {
        b.addEventListener('click', () => {
          proState.tlRes = b.dataset.tlres || '1080p';
          $('tl-res-group').querySelectorAll('button[data-tlres]').forEach((x) => x.classList.toggle('active', x === b));
        });
      });
    }

    // Project Save / Load (YouTube)
    on('btn-proj-save', 'click', () => handleSaveProject('youtube'));
    on('btn-proj-load', 'click', async () => {
      const dr = $('proj-list-drawer');
      const show = dr.classList.contains('hidden');
      dr.classList.toggle('hidden', !show);
      if (show) await refreshProjectsList('youtube');
    });
    // Project Save / Load (Timeline)
    on('btn-tl-proj-save', 'click', () => handleSaveProject('timeline'));
    on('btn-tl-proj-load', 'click', async () => {
      const dr = $('tl-proj-list-drawer');
      const show = dr.classList.contains('hidden');
      dr.classList.toggle('hidden', !show);
      if (show) await refreshProjectsList('timeline');
    });

    wireTimelineDropZones();
  }

  window.StudioPro = {
    async onBridgeReady() {
      const bridge = api();
      if (bridge && typeof bridge.get_timeline_presets === 'function') {
        try {
          const presets = await bridge.get_timeline_presets();
          if (presets && Array.isArray(presets.transitions) && presets.transitions.length) {
            proState.tlTransitions = presets.transitions;
          }
          if (window.StudioTimelineInspector && typeof window.StudioTimelineInspector.setPresets === 'function') {
            window.StudioTimelineInspector.setPresets(presets);
          }
          if (window.StudioTimelineEffects && typeof window.StudioTimelineEffects.setPresets === 'function') {
            window.StudioTimelineEffects.setPresets(presets);
          }
        } catch {}
      } else if (bridge && typeof bridge.get_timeline_transitions === 'function') {
        try {
          const trs = await bridge.get_timeline_transitions();
          if (Array.isArray(trs) && trs.length) proState.tlTransitions = trs;
        } catch {}
      }
      renderTimelineBoard();
      renderTimelineAudioTracks();
      if (window.StudioTimelineInspector && typeof window.StudioTimelineInspector.render === 'function') {
        window.StudioTimelineInspector.render();
      }
      await refreshUsage();
    },
    onLanguageChange() {
      renderUsageDashboard();
      renderTimelineBoard();
      renderTimelineAudioTracks();
      if (window.StudioTimelineEffects && typeof window.StudioTimelineEffects.onLanguageChange === 'function') {
        window.StudioTimelineEffects.onLanguageChange();
      }
    },
    onImageShown(hasImage, item) {
      const dock = $('photo-edit-dock');
      if (dock) {
        dock.classList.toggle('hidden', !hasImage);
        dock.classList.toggle('flex', Boolean(hasImage));
      }
      ['btn-photo-rmbg', 'btn-photo-upscale', 'btn-photo-outpaint'].forEach((id) => {
        const el = $(id);
        if (el) el.disabled = !hasImage;
      });
      const frame = $('result-img-frame');
      const bgBar = $('rmbg-bg-toolbar');
      const isAlpha = Boolean(
        hasImage &&
          item &&
          (item.has_alpha || String(item.filename || '').includes('_nobg_'))
      );
      if (frame) {
        frame.classList.remove('checkerboard-bg', 'backdrop-white', 'backdrop-dark', 'backdrop-studio', 'backdrop-green');
        if (isAlpha) {
          applyBackdropPreview('transparent');
        }
      }
      if (bgBar) {
        bgBar.classList.toggle('hidden', !isAlpha);
        bgBar.classList.toggle('flex', isAlpha);
      }
      if (!hasImage) {
        ['upscale-toolbar', 'outpaint-toolbar', 'rmbg-bg-toolbar', 'batch-grid-wrap'].forEach((id) => {
          const el = $(id);
          if (el) {
            el.classList.add('hidden');
            el.classList.remove('flex');
          }
        });
      }
    },
    onVideoShown(hasVideo) {
      const vdock = $('vid-edit-dock');
      if (vdock) {
        vdock.classList.toggle('hidden', !hasVideo);
        vdock.classList.toggle('flex', Boolean(hasVideo));
      }
      ['btn-vid-add-tl', 'btn-vid-upscale', 'btn-vid-lipsync'].forEach((id) => {
        const el = $(id);
        if (el) el.disabled = !hasVideo;
      });
      if (!hasVideo) {
        ['vid-upscale-bar', 'vid-lipsync-bar'].forEach((id) => {
          const el = $(id);
          if (el) {
            el.classList.add('hidden');
            el.classList.remove('flex');
          }
        });
      }
    },
    getPoseRefPath() {
      return proState.poseRef ? proState.poseRef.abs_path : '';
    },
    onVideoModeChange(mode) {
      const isYt = mode === 'youtube';
      const projBar = $('vid-project-bar');
      if (projBar) projBar.classList.toggle('hidden', !isYt);
    },
    onTimelineTabOpen() {
      refreshTimelineMediaBin();
      refreshTimelineAudioBin();
      renderTimelineBoard();
      renderTimelineAudioTracks();
      if (window.StudioTimelineInspector && typeof window.StudioTimelineInspector.render === 'function') {
        window.StudioTimelineInspector.render();
      }
    },
    addClipAndOpen(item) {
      if (!item || !item.abs_path) return;
      addClipToTimeline(item);
      const ctx = S();
      if (ctx) ctx.switchTab('timeline');
      refreshTimelineMediaBin();
    },
    onFramePicked(target, item) {
      if (target === 'pose') {
        applyPoseFromPath(item.abs_path);
        return true;
      }
      if (target === 'tl_video') {
        addClipToTimeline(item);
        return true;
      }
      if (target === 'audio_foley' && window.StudioAudio && typeof window.StudioAudio.onVideoPicked === 'function') {
        window.StudioAudio.onVideoPicked(item);
        return true;
      }
      return false;
    },
    setTimelineMusic(item) {
      if (!item || !item.abs_path) return;
      addAudioTrackToTimeline(item, 'tl.audioAdded');
      const ctx = S();
      if (ctx) {
        ctx.switchTab('timeline');
      }
      refreshTimelineWaveform(item.abs_path);
    },
    setTimelineCaptions(cues) {
      if (!Array.isArray(cues) || !cues.length) return;
      proState.tlCaptions = cues.map((c) => ({
        start_sec: Number(c.start_sec || 0),
        end_sec: Math.max(Number(c.start_sec || 0) + 0.5, Number(c.end_sec || 2.5)),
        text: String(c.text || '').trim(),
        position: c.position || 'bottom',
      })).filter((c) => c.text);
      renderTimelineBoard();
      const ctx = S();
      if (ctx) {
        ctx.switchTab('timeline');
      }
      toast(
        isEn()
          ? `${proState.tlCaptions.length} captions loaded into Timeline T1.`
          : `${proState.tlCaptions.length} altyazı satırı Timeline T1 kanalına eklendi.`,
        'ok'
      );
    },
    setLipsyncAudio(item) {
      if (!item || !item.abs_path) return;
      proState.lipsyncAudioPath = item.abs_path;
      proState.lipsyncAudioName = item.filename || 'audio.mp3';
      const lbl = $('ls-audio-name');
      if (lbl) lbl.textContent = proState.lipsyncAudioName;
      const ctx = S();
      if (ctx) {
        ctx.switchTab('video');
        const bar = $('vid-lipsync-bar');
        if (bar) {
          bar.classList.remove('hidden');
          bar.classList.add('flex');
        }
      }
      toast(isEn() ? 'Audio loaded into Lip-Sync.' : 'Ses Dudak Senkron aracına yüklendi.', 'ok');
    },
    refreshUsage,
    _tl: {
      state: proState,
      renderBoard: renderTimelineBoard,
      renderAudio: renderTimelineAudioTracks,
      calcTotalSec: calcTimelineTotalSec,
      previewVideo: previewTimelineVideo,
      refreshWaveform: refreshTimelineWaveform,
      addAudioTrack: addAudioTrackToTimeline,
      addClip: addClipToTimeline,
      stopAudioPreview: stopTimelineAudioPreview,
      refreshAudioBin: refreshTimelineAudioBin,
      switchBinTab: switchTimelineBinTab,
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
