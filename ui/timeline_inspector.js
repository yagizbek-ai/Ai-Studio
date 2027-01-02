/* Prometheus MOD-02T CapCut-Level Clip/Audio/Caption Inspector (classic script for file:// WebView2) */
(function () {
  'use strict';

  const DEFAULT_FILTERS = [
    { id: 'none', label: 'Doğal', label_en: 'Original', css: '' },
    { id: 'cinematic', label: 'Sinematik', label_en: 'Cinematic', css: 'contrast(1.12) saturate(1.08) brightness(0.98) sepia(0.12)' },
    { id: 'warm', label: 'Sıcak', label_en: 'Warm', css: 'contrast(1.05) saturate(1.14) sepia(0.22)' },
    { id: 'cool', label: 'Soğuk', label_en: 'Cool', css: 'contrast(1.06) saturate(0.94) hue-rotate(10deg)' },
    { id: 'vintage', label: 'Vintage', label_en: 'Vintage', css: 'contrast(0.95) saturate(0.72) sepia(0.35)' },
    { id: 'bw', label: 'S-B', label_en: 'B&W', css: 'grayscale(1) contrast(1.18)' },
    { id: 'vivid', label: 'Canlı', label_en: 'Vivid', css: 'contrast(1.14) saturate(1.35) brightness(1.02)' },
    { id: 'noir', label: 'Noir', label_en: 'Noir', css: 'grayscale(1) contrast(1.42) brightness(0.92)' },
    { id: 'fade_film', label: 'Soluk', label_en: 'Faded', css: 'contrast(0.88) saturate(0.84) brightness(1.06)' },
  ];
  const FILTER_CSS = {};
  DEFAULT_FILTERS.forEach((f) => { FILTER_CSS[f.id] = f.css || ''; });

  const CAP_SWATCHES = ['#F3F3F3', '#EA5A1C', '#FACC15', '#38BDF8', '#3BB273', '#F472B6'];

  const iState = {
    kind: null, // 'clip' | 'audio' | 'caption' | null
    id: '',
    tab: 'basic', // 'basic' | 'transform' | 'color' | 'audio'
    collapsed: false,
    regenerating: false,
    filters: DEFAULT_FILTERS,
    reverbs: [
      { id: 'none', label: 'Yok', label_en: 'None' },
      { id: 'room', label: 'Oda', label_en: 'Room' },
      { id: 'hall', label: 'Salon', label_en: 'Hall' },
      { id: 'echo', label: 'Yankı', label_en: 'Echo' },
    ],
    captionStyles: [
      { id: 'studio_bar', label: 'Stüdyo Bant', label_en: 'Studio Bar' },
      { id: 'bold_outline', label: 'Kalın Çerçeve', label_en: 'Bold Outline' },
      { id: 'neon_accent', label: 'Turuncu Etiket', label_en: 'Signal Pill' },
      { id: 'minimal', label: 'Minimal', label_en: 'Minimal' },
    ],
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function P() {
    return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function clearEl(el) {
    if (!el) return;
    while (el.firstChild) el.removeChild(el.firstChild);
  }

  function findSelected() {
    const pro = P();
    if (!pro || !iState.kind || !iState.id) return null;
    if (iState.kind === 'clip' || iState.kind === 'transition') {
      return (pro.state.tlClips || []).find((c) => c.id === iState.id) || null;
    }
    if (iState.kind === 'overlay') {
      return (pro.state.tlOverlays || []).find((o) => o.id === iState.id) || null;
    }
    if (iState.kind === 'audio') {
      return (pro.state.tlAudioTracks || []).find((a) => a.id === iState.id) || null;
    }
    if (iState.kind === 'caption') {
      const idx = parseInt(iState.id, 10);
      return Number.isFinite(idx) ? (pro.state.tlCaptions || [])[idx] || null : null;
    }
    return null;
  }

  function pushUndo() {
    if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.pushUndo === 'function') {
      window.StudioTimelineCapCut.pushUndo();
    }
  }

  function makeSlider(label, value, min, max, step, fmt, onChange, onCommit) {
    const row = document.createElement('div');
    row.className = 'tl-insp-slider-row';
    const head = document.createElement('div');
    head.className = 'tl-insp-slider-head';
    const lEl = document.createElement('span');
    lEl.textContent = label;
    const vEl = document.createElement('span');
    vEl.textContent = fmt(value);
    head.appendChild(lEl);
    head.appendChild(vEl);

    const inp = document.createElement('input');
    inp.type = 'range';
    inp.className = 'tl-insp-range';
    inp.min = String(min);
    inp.max = String(max);
    inp.step = String(step);
    inp.value = String(value);
    inp.addEventListener('pointerdown', () => pushUndo());
    inp.addEventListener('input', () => {
      const v = parseFloat(inp.value);
      vEl.textContent = fmt(v);
      onChange(v);
    });
    if (onCommit) {
      inp.addEventListener('change', () => onCommit(parseFloat(inp.value)));
    }
    row.appendChild(head);
    row.appendChild(inp);
    return row;
  }

  function makeToggle(label, checked, onChange) {
    const lbl = document.createElement('label');
    lbl.className = 'flex items-center justify-between gap-2 border border-line bg-bg px-2 py-1.5 font-mono text-[9px] text-ink cursor-pointer select-none';
    const span = document.createElement('span');
    span.textContent = label;
    const cb = document.createElement('input');
    cb.type = 'checkbox';
    cb.className = 'w-3.5 h-3.5 accent-[#EA5A1C] cursor-pointer';
    cb.checked = Boolean(checked);
    cb.addEventListener('change', () => {
      pushUndo();
      onChange(cb.checked);
    });
    lbl.appendChild(span);
    lbl.appendChild(cb);
    return lbl;
  }

  function makeNumField(label, value, step, min, max, onChange) {
    const wrap = document.createElement('label');
    wrap.className = 'flex flex-col gap-0.5 font-mono text-[8px] uppercase text-muted';
    wrap.textContent = label;
    const inp = document.createElement('input');
    inp.type = 'number';
    inp.step = String(step);
    if (min !== undefined) inp.min = String(min);
    if (max !== undefined) inp.max = String(max);
    inp.value = String(value);
    inp.className = 'w-full bg-bg border border-line text-ink px-1.5 py-1 text-[10px] font-mono';
    inp.addEventListener('change', () => {
      pushUndo();
      onChange(parseFloat(inp.value));
    });
    wrap.appendChild(inp);
    return wrap;
  }

  function renderAudioDspSection(body, item, isClip) {
    const pro = P();
    const volPct = Math.round((item.volume !== undefined ? Number(item.volume) : 1) * 100);
    body.appendChild(makeSlider(isEn() ? 'Volume' : 'Ses Şiddeti', volPct, 0, 200, 5, (v) => `${Math.round(v)}%`, (v) => {
      item.volume = v / 100;
      item.muted = v <= 0.1;
      const pv = $('tl-preview-video');
      if (isClip && pv) pv.volume = Math.min(1, item.volume);
    }));

    body.appendChild(makeToggle(isEn() ? 'Mute Track' : 'Sesi Kapat (Mute)', Boolean(item.muted), (c) => {
      item.muted = c;
      if (c) {
        item._prevVol = item.volume !== undefined ? item.volume : 1;
        item.volume = 0;
      } else {
        item.volume = item._prevVol !== undefined ? item._prevVol : 1;
      }
      if (isClip && pro) pro.renderBoard();
      else if (pro) pro.renderAudio();
      render();
    }));

    body.appendChild(makeToggle(isEn() ? 'Noise Reduction' : 'Gürültü Azaltma (AI/DSP)', Boolean(item.denoise), (c) => {
      item.denoise = c;
      if (pro) { isClip ? pro.renderBoard() : pro.renderAudio(); }
    }));

    body.appendChild(makeToggle(isEn() ? 'Voice Clarity & Comp' : 'Konuşma Netleştir & Kompresör', Boolean(item.voice_enhance), (c) => {
      item.voice_enhance = c;
      if (pro) { isClip ? pro.renderBoard() : pro.renderAudio(); }
    }));

    body.appendChild(makeSlider(isEn() ? 'Pitch Shift' : 'Ses Tonu (Pitch)', Number(item.pitch_semitones || 0), -12, 12, 1, (v) => `${v > 0 ? '+' : ''}${Math.round(v)} st`, (v) => {
      item.pitch_semitones = v;
    }));

    body.appendChild(makeSlider(isEn() ? 'Stereo Pan (L↔R)' : 'Stereo Pan (Sol↔Sağ)', Math.round((Number(item.pan || 0)) * 100), -100, 100, 5, (v) => {
      if (v === 0) return 'C';
      return v < 0 ? `L${Math.abs(Math.round(v))}` : `R${Math.round(v)}`;
    }, (v) => {
      item.pan = v / 100;
    }));

    const eqHead = document.createElement('p');
    eqHead.className = 'font-mono text-[9px] uppercase tracking-wider text-accent pt-1 border-t border-line';
    eqHead.textContent = isEn() ? '3-Band Equalizer' : '3 Bant Ekolayzır (EQ)';
    body.appendChild(eqHead);

    body.appendChild(makeSlider('Bass (110Hz)', Number(item.eq_bass || 0), -12, 12, 1, (v) => `${v > 0 ? '+' : ''}${Math.round(v)} dB`, (v) => { item.eq_bass = v; }));
    body.appendChild(makeSlider('Mid (1kHz)', Number(item.eq_mid || 0), -12, 12, 1, (v) => `${v > 0 ? '+' : ''}${Math.round(v)} dB`, (v) => { item.eq_mid = v; }));
    body.appendChild(makeSlider('Treble (4kHz)', Number(item.eq_treble || 0), -12, 12, 1, (v) => `${v > 0 ? '+' : ''}${Math.round(v)} dB`, (v) => { item.eq_treble = v; }));

    const revWrap = document.createElement('label');
    revWrap.className = 'flex flex-col gap-1 font-mono text-[9px] uppercase text-muted pt-1 border-t border-line';
    revWrap.textContent = isEn() ? 'Reverb / Space' : 'Yankı / Mekan (Reverb)';
    const revSel = document.createElement('select');
    revSel.className = 'w-full bg-bg border border-line text-ink px-2 py-1 text-[10px] font-mono';
    iState.reverbs.forEach((r) => {
      const o = document.createElement('option');
      o.value = r.id;
      o.textContent = isEn() ? r.label_en : r.label;
      revSel.appendChild(o);
    });
    revSel.value = item.reverb || 'none';
    revSel.addEventListener('change', () => {
      pushUndo();
      item.reverb = revSel.value;
    });
    revWrap.appendChild(revSel);
    body.appendChild(revWrap);

    const fadeGrid = document.createElement('div');
    fadeGrid.className = 'grid grid-cols-2 gap-2 pt-1';
    fadeGrid.appendChild(makeNumField(isEn() ? 'Fade In (s)' : 'Giriş (sn)', item.fade_in || 0, 0.2, 0, 5, (v) => {
      item.fade_in = Math.max(0, Math.min(5, Number.isFinite(v) ? v : 0));
    }));
    fadeGrid.appendChild(makeNumField(isEn() ? 'Fade Out (s)' : 'Çıkış (sn)', item.fade_out || 0, 0.2, 0, 5, (v) => {
      item.fade_out = Math.max(0, Math.min(5, Number.isFinite(v) ? v : 0));
    }));
    body.appendChild(fadeGrid);
  }

  function renderClipInspector(body, tabs, clip) {
    const pro = P();
    const isImg = clip.media_type === 'image';
    const tabDefs = isImg
      ? [
          { id: 'basic', lbl: isEn() ? 'Photo' : 'Fotoğraf' },
          { id: 'transform', lbl: isEn() ? 'Size' : 'Boyut' },
          { id: 'color', lbl: isEn() ? 'Color' : 'Renk' },
          { id: 'effects', lbl: isEn() ? 'FX' : 'Efekt' },
        ]
      : [
          { id: 'basic', lbl: isEn() ? 'Edit' : 'Temel' },
          { id: 'transform', lbl: isEn() ? 'Size' : 'Boyut' },
          { id: 'color', lbl: isEn() ? 'Color' : 'Renk' },
          { id: 'effects', lbl: isEn() ? 'FX' : 'Efekt' },
          { id: 'audio', lbl: isEn() ? 'Audio' : 'Ses' },
        ];
    if (!tabDefs.some((t) => t.id === iState.tab)) iState.tab = 'basic';
    tabDefs.forEach((td) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = td.id === iState.tab ? 'tl-insp-tab active' : 'tl-insp-tab';
      b.textContent = td.lbl;
      b.addEventListener('click', () => {
        iState.tab = td.id;
        render();
      });
      tabs.appendChild(b);
    });

    if (iState.tab === 'basic') {
      if (isImg) {
        const curDur = Math.max(0.5, Number((clip.end_sec || 4) - (clip.start_sec || 0)));
        body.appendChild(makeNumField(isEn() ? 'Photo Duration (s)' : 'Fotoğraf Süresi (sn)', Number(curDur.toFixed(1)), 0.5, 0.5, 60, (v) => {
          const d = Math.max(0.5, Math.min(60, Number.isFinite(v) ? v : 4));
          clip.start_sec = 0;
          clip.end_sec = Number(d.toFixed(1));
          clip.src_duration = Math.max(60, clip.end_sec);
          if (pro) pro.renderBoard();
        }));

        const dRow = document.createElement('div');
        dRow.className = 'grid grid-cols-4 gap-1';
        [2, 4, 6, 10].forEach((sec) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = `${sec}s`;
          b.className = Math.abs(curDur - sec) < 0.2 ? 'tl-filter-chip active' : 'tl-filter-chip';
          b.addEventListener('click', () => {
            pushUndo();
            clip.start_sec = 0;
            clip.end_sec = sec;
            clip.src_duration = Math.max(60, sec);
            if (pro) pro.renderBoard();
            render();
          });
          dRow.appendChild(b);
        });
        body.appendChild(dRow);

        const mLbl = document.createElement('p');
        mLbl.className = 'font-mono text-[9px] uppercase text-muted pt-1 border-t border-line';
        mLbl.textContent = isEn() ? 'Photo Motion (Ken Burns)' : 'Fotoğraf Hareketi (Ken Burns)';
        body.appendChild(mLbl);

        const mGrid = document.createElement('div');
        mGrid.className = 'grid grid-cols-3 gap-1';
        [
          ['none', isEn() ? 'Static' : 'Sabit'],
          ['zoom_in', isEn() ? 'Zoom In' : 'Yakınlaş'],
          ['zoom_out', isEn() ? 'Zoom Out' : 'Uzaklaş'],
          ['pan_left', isEn() ? 'Pan L' : 'Sola'],
          ['pan_right', isEn() ? 'Pan R' : 'Sağa'],
        ].forEach(([val, lbl]) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = lbl;
          b.className = (clip.photo_motion || 'none') === val ? 'tl-filter-chip active' : 'tl-filter-chip';
          b.addEventListener('click', () => {
            pushUndo();
            clip.photo_motion = val;
            applyLivePreview();
            render();
          });
          mGrid.appendChild(b);
        });
        body.appendChild(mGrid);

        const rmbgBtn = document.createElement('button');
        rmbgBtn.type = 'button';
        rmbgBtn.className = 'tl-tool-btn w-full mt-1';
        rmbgBtn.style.borderColor = 'rgba(56, 189, 248, 0.5)';
        rmbgBtn.style.color = '#7DD3FC';
        rmbgBtn.textContent = isEn() ? '✦ Remove Background (PNG)' : '✦ Arka Planı Sil (Şeffaf PNG)';
        rmbgBtn.addEventListener('click', async () => {
          if (!window.StudioTimelinePhotos || typeof window.StudioTimelinePhotos.removePhotoBackground !== 'function') return;
          rmbgBtn.disabled = true;
          try {
            await window.StudioTimelinePhotos.removePhotoBackground(clip, 'clip');
          } finally {
            rmbgBtn.disabled = false;
          }
        });
        body.appendChild(rmbgBtn);

        if (clip.has_alpha && clip.original_video_path) {
          const restoreBtn = document.createElement('button');
          restoreBtn.type = 'button';
          restoreBtn.className = 'tl-tool-btn w-full mt-1';
          restoreBtn.textContent = isEn() ? '↶ Restore Original Photo' : '↶ Orijinal Fotoğrafa Dön';
          restoreBtn.addEventListener('click', () => {
            if (window.StudioTimelinePhotos && typeof window.StudioTimelinePhotos.restoreOriginalPhoto === 'function') {
              window.StudioTimelinePhotos.restoreOriginalPhoto(clip, 'clip');
            }
          });
          body.appendChild(restoreBtn);
        }

        const editPhotoBtn = document.createElement('button');
        editPhotoBtn.type = 'button';
        editPhotoBtn.className = 'tl-tool-btn is-primary w-full mt-1';
        editPhotoBtn.textContent = isEn() ? '✎ Edit in Photo Studio' : '✎ Fotoğraf Stüdyosunda Düzenle';
        editPhotoBtn.addEventListener('click', () => {
          const ctx = S();
          if (!ctx) return;
          if (typeof ctx.showImageOnCanvas === 'function') {
            ctx.showImageOnCanvas({
              abs_path: clip.video_path,
              filename: clip.filename || 'photo.png',
              image_url: clip.image_url || clip.thumb_data_url || '',
              data_url: clip.image_url || clip.thumb_data_url || '',
            }, { pushHistory: true });
          }
          ctx.switchTab('photo');
        });
        body.appendChild(editPhotoBtn);
      } else {
        const trimGrid = document.createElement('div');
        trimGrid.className = 'grid grid-cols-2 gap-2';
        trimGrid.appendChild(makeNumField(isEn() ? 'In (s)' : 'Baş (sn)', clip.start_sec, 0.2, 0, clip.src_duration || 300, (v) => {
          clip.start_sec = Math.max(0, Number.isFinite(v) ? v : 0);
          if (pro) pro.renderBoard();
        }));
        trimGrid.appendChild(makeNumField(isEn() ? 'Out (s)' : 'Son (sn)', clip.end_sec, 0.2, 0.3, clip.src_duration || 300, (v) => {
          clip.end_sec = Math.max(clip.start_sec + 0.3, Number.isFinite(v) ? v : clip.src_duration);
          if (pro) pro.renderBoard();
        }));
        body.appendChild(trimGrid);

        body.appendChild(makeSlider(isEn() ? 'Speed' : 'Hız', Number(clip.speed || 1), 0.25, 4.0, 0.05, (v) => `${v.toFixed(2)}×`, (v) => {
          clip.speed = v;
          const pv = $('tl-preview-video');
          if (pv) pv.playbackRate = Math.max(0.25, Math.min(4.0, v));
        }, () => { if (pro) pro.renderBoard(); }));

        const spdRow = document.createElement('div');
        spdRow.className = 'grid grid-cols-5 gap-1';
        [0.5, 0.75, 1.0, 1.5, 2.0].forEach((sp) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = `${sp}×`;
          b.className = Math.abs((clip.speed || 1) - sp) < 0.03 ? 'tl-filter-chip active' : 'tl-filter-chip';
          b.addEventListener('click', () => {
            pushUndo();
            clip.speed = sp;
            if (pro) pro.renderBoard();
            render();
          });
          spdRow.appendChild(b);
        });
        body.appendChild(spdRow);
      }

      // Transition selector
      const trWrap = document.createElement('label');
      trWrap.className = 'flex flex-col gap-1 font-mono text-[9px] uppercase text-muted pt-1 border-t border-line';
      trWrap.textContent = isEn() ? 'Transition After Clip' : 'Klip Sonrası Geçiş';
      const trSel = document.createElement('select');
      trSel.className = 'w-full bg-bg border border-line text-ink px-2 py-1 text-[10px] font-mono';
      ((pro && pro.state.tlTransitions) || []).forEach((trOpt) => {
        const o = document.createElement('option');
        o.value = trOpt.id;
        o.textContent = trOpt.label;
        trSel.appendChild(o);
      });
      trSel.value = clip.transition || 'cut';
      trSel.addEventListener('change', () => {
        pushUndo();
        clip.transition = trSel.value;
        if (pro) pro.renderBoard();
      });
      trWrap.appendChild(trSel);
      body.appendChild(trWrap);

      body.appendChild(makeSlider(isEn() ? 'Transition Dur' : 'Geçiş Süresi', Number(clip.transition_dur || 0.5), 0.2, 1.5, 0.1, (v) => `${v.toFixed(1)}s`, (v) => {
        clip.transition_dur = v;
      }, () => { if (pro) pro.renderBoard(); }));

      const fadeGrid = document.createElement('div');
      fadeGrid.className = 'grid grid-cols-2 gap-2';
      fadeGrid.appendChild(makeNumField(isEn() ? 'Fade In (s)' : 'Giriş (sn)', clip.fade_in || 0, 0.1, 0, 3, (v) => {
        clip.fade_in = Math.max(0, Math.min(3, Number.isFinite(v) ? v : 0));
      }));
      fadeGrid.appendChild(makeNumField(isEn() ? 'Fade Out (s)' : 'Çıkış (sn)', clip.fade_out || 0, 0.1, 0, 3, (v) => {
        clip.fade_out = Math.max(0, Math.min(3, Number.isFinite(v) ? v : 0));
      }));
      body.appendChild(fadeGrid);

      // Single-scene AI Regeneration Bridge when clip came from YouTube Studio
      if (clip.yt_session_id) {
        const ytBox = document.createElement('div');
        ytBox.className = 'border border-[#3BB273]/50 bg-[#3BB273]/10 p-2 space-y-1.5 mt-2';
        const ytHead = document.createElement('p');
        ytHead.className = 'font-mono text-[9px] uppercase text-[#3BB273]';
        ytHead.textContent = isEn()
          ? `YouTube Scene #${(clip.yt_scene_index || 0) + 1} · v${clip.yt_version || 1}`
          : `YouTube Sahne #${(clip.yt_scene_index || 0) + 1} · v${clip.yt_version || 1}`;
        const promptIn = document.createElement('textarea');
        promptIn.rows = 2;
        promptIn.value = clip.yt_prompt || '';
        promptIn.placeholder = isEn() ? 'Scene visual prompt...' : 'Sahne görsel komutu...';
        promptIn.className = 'w-full bg-bg border border-line text-ink font-mono text-[9px] p-1.5 resize-none';
        promptIn.addEventListener('input', () => { clip.yt_prompt = promptIn.value; });

        const narIn = document.createElement('input');
        narIn.type = 'text';
        narIn.value = clip.yt_narration || '';
        narIn.placeholder = isEn() ? 'Scene narration...' : 'Sahne seslendirme metni...';
        narIn.className = 'w-full bg-bg border border-line text-muted font-mono text-[9px] px-1.5 py-1';
        narIn.addEventListener('input', () => { clip.yt_narration = narIn.value; });

        const regenBtn = document.createElement('button');
        regenBtn.type = 'button';
        regenBtn.disabled = iState.regenerating;
        regenBtn.textContent = iState.regenerating
          ? (isEn() ? 'REGENERATING...' : 'YENİDEN ÜRETİLİYOR...')
          : (isEn() ? '↻ Regenerate This Scene (AI)' : '↻ Bu Sahneyi AI ile Yenile');
        regenBtn.className = 'w-full bg-[#3BB273]/20 hover:bg-[#3BB273] hover:text-[#111111] border border-[#3BB273]/60 text-[#3BB273] font-mono text-[9px] font-semibold uppercase py-1.5 cursor-pointer transition-colors disabled:opacity-50';
        regenBtn.addEventListener('click', async () => {
          if (!window.StudioYtScenes || iState.regenerating) return;
          iState.regenerating = true;
          render();
          try {
            const res = await window.StudioYtScenes.rerenderSceneFromTimeline(clip, {
              visual_prompt: clip.yt_prompt || '',
              narration: clip.yt_narration || '',
            });
            if (res && res.ok) {
              if (pro) {
                pro.renderBoard();
                pro.previewVideo(clip);
              }
              toast(isEn() ? 'Scene regenerated inside Timeline!' : 'Sahne kurgu içinde yenilendi!', 'ok');
            } else {
              toast((res && res.error) || (isEn() ? 'Regeneration failed.' : 'Sahne yenilenemedi.'), 'err');
            }
          } finally {
            iState.regenerating = false;
            render();
          }
        });
        ytBox.appendChild(ytHead);
        ytBox.appendChild(promptIn);
        ytBox.appendChild(narIn);
        ytBox.appendChild(regenBtn);
        body.appendChild(ytBox);
      }
      const promoBtn = document.createElement('button');
      promoBtn.type = 'button';
      promoBtn.className = 'tl-tool-btn w-full mt-2';
      promoBtn.textContent = isEn() ? '◫ Duplicate to Overlay (V2+)' : '◫ Üste Bindir (V2+ Kopyala)';
      promoBtn.addEventListener('click', () => {
        if (window.StudioTimelineOverlays && typeof window.StudioTimelineOverlays.promoteClipToOverlay === 'function') {
          window.StudioTimelineOverlays.promoteClipToOverlay(clip.id);
        }
      });
      body.appendChild(promoBtn);
      const delClipBtn = document.createElement('button');
      delClipBtn.type = 'button';
      delClipBtn.className = 'tl-tool-btn w-full mt-1';
      delClipBtn.textContent = isEn() ? '× Delete Clip' : '× Klibi Sil';
      delClipBtn.addEventListener('click', () => {
        if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.deleteItem === 'function') {
          window.StudioTimelineCapCut.deleteItem('clip', clip.id);
        }
      });
      body.appendChild(delClipBtn);
    } else if (iState.tab === 'transform') {
      const fitLbl = document.createElement('p');
      fitLbl.className = 'font-mono text-[9px] uppercase text-muted';
      fitLbl.textContent = isEn() ? 'Fit & Sizing Mode' : 'Sığdırma & Boyut Modu';
      body.appendChild(fitLbl);

      const fitRow = document.createElement('div');
      fitRow.className = 'grid grid-cols-3 gap-1';
      [
        ['cover', isEn() ? 'Fill' : 'Doldur'],
        ['contain', isEn() ? 'Fit' : 'Sığdır'],
        ['custom', isEn() ? 'Custom' : 'Özel'],
      ].forEach(([val, lbl]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = lbl;
        b.className = (clip.fit_mode || 'cover') === val ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', () => {
          pushUndo();
          clip.fit_mode = val;
          applyLivePreview();
          render();
        });
        fitRow.appendChild(b);
      });
      body.appendChild(fitRow);

      const lockAspect = clip.lock_aspect !== false;
      body.appendChild(makeToggle(isEn() ? 'Lock Aspect Ratio' : 'En-Boy Oranını Kilitle', lockAspect, (c) => {
        clip.lock_aspect = c;
        if (c) {
          const avg = Math.round((Number(clip.scale_x || 100) + Number(clip.scale_y || 100)) / 2);
          clip.scale_x = avg;
          clip.scale_y = avg;
          applyLivePreview();
        }
        render();
      }));

      body.appendChild(makeSlider(isEn() ? 'Width (%)' : 'Genişlik (%)', Number(clip.scale_x || 100), 10, 300, 2, (v) => `${Math.round(v)}%`, (v) => {
        clip.scale_x = v;
        if (clip.lock_aspect !== false) clip.scale_y = v;
        applyLivePreview();
      }, () => { if (clip.lock_aspect !== false) render(); }));

      body.appendChild(makeSlider(isEn() ? 'Height (%)' : 'Yükseklik (%)', Number(clip.scale_y || 100), 10, 300, 2, (v) => `${Math.round(v)}%`, (v) => {
        clip.scale_y = v;
        if (clip.lock_aspect !== false) clip.scale_x = v;
        applyLivePreview();
      }, () => { if (clip.lock_aspect !== false) render(); }));

      const szRow = document.createElement('div');
      szRow.className = 'grid grid-cols-6 gap-1';
      [25, 50, 75, 100, 125, 150].forEach((pct) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = `${pct}%`;
        const active = Math.abs(Number(clip.scale_x || 100) - pct) < 2 && Math.abs(Number(clip.scale_y || 100) - pct) < 2;
        b.className = active ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', () => {
          pushUndo();
          clip.scale_x = pct;
          clip.scale_y = pct;
          if (pct !== 100 && (!clip.fit_mode || clip.fit_mode === 'cover')) clip.fit_mode = 'contain';
          applyLivePreview();
          render();
        });
        szRow.appendChild(b);
      });
      body.appendChild(szRow);

      body.appendChild(makeSlider(isEn() ? 'Zoom' : 'Yakınlaştırma (Zoom)', Number(clip.zoom || 1), 0.25, 3.0, 0.05, (v) => `${Math.round(v * 100)}%`, (v) => {
        clip.zoom = v;
        applyLivePreview();
      }));

      const curPx = clip.pos_x !== undefined ? Number(clip.pos_x) : Number(clip.pan_x || 0);
      const curPy = clip.pos_y !== undefined ? Number(clip.pos_y) : Number(clip.pan_y || 0);
      body.appendChild(makeSlider(isEn() ? 'Position X' : 'Konum X', curPx, -100, 100, 2, (v) => `${Math.round(v)}%`, (v) => {
        clip.pos_x = v;
        clip.pan_x = v;
        applyLivePreview();
      }));
      body.appendChild(makeSlider(isEn() ? 'Position Y' : 'Konum Y', curPy, -100, 100, 2, (v) => `${Math.round(v)}%`, (v) => {
        clip.pos_y = v;
        clip.pan_y = v;
        applyLivePreview();
      }));

      body.appendChild(makeSlider(isEn() ? 'Opacity' : 'Opaklık', clip.opacity !== undefined ? Number(clip.opacity) : 100, 0, 100, 2, (v) => `${Math.round(v)}%`, (v) => {
        clip.opacity = v;
        applyLivePreview();
      }));

      const bgLbl = document.createElement('p');
      bgLbl.className = 'font-mono text-[9px] uppercase text-muted pt-1 border-t border-line';
      bgLbl.textContent = isEn() ? 'Frame Background' : 'Çerçeve Arka Planı';
      body.appendChild(bgLbl);

      const bgRow = document.createElement('div');
      bgRow.className = 'flex items-center gap-1.5';
      ['#111111', '#000000', '#1D1E22', '#0F172A', '#F3F3F3', '#EA5A1C'].forEach((hex) => {
        const s = document.createElement('button');
        s.type = 'button';
        s.className = (clip.bg_color || '#111111').toUpperCase() === hex.toUpperCase() ? 'tl-swatch active' : 'tl-swatch';
        s.style.background = hex;
        s.title = hex;
        s.addEventListener('click', () => {
          pushUndo();
          clip.bg_color = hex;
          applyLivePreview();
          render();
        });
        bgRow.appendChild(s);
      });
      body.appendChild(bgRow);

      const tfRow = document.createElement('div');
      tfRow.className = 'grid grid-cols-3 gap-1 pt-1';
      const mkBtn = (txt, active, fn) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = txt;
        b.className = active ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', fn);
        return b;
      };
      tfRow.appendChild(mkBtn(`↻ ${clip.rotation || 0}°`, Boolean(clip.rotation), () => {
        pushUndo();
        clip.rotation = ((Number(clip.rotation) || 0) + 90) % 360;
        applyLivePreview();
        render();
      }));
      tfRow.appendChild(mkBtn(isEn() ? 'Flip H' : 'Yatay Çevir', Boolean(clip.flip_h), () => {
        pushUndo();
        clip.flip_h = !clip.flip_h;
        applyLivePreview();
        render();
      }));
      tfRow.appendChild(mkBtn(isEn() ? 'Flip V' : 'Dikey Çevir', Boolean(clip.flip_v), () => {
        pushUndo();
        clip.flip_v = !clip.flip_v;
        applyLivePreview();
        render();
      }));
      body.appendChild(tfRow);

      const resetBtn = document.createElement('button');
      resetBtn.type = 'button';
      resetBtn.className = 'tl-tool-btn w-full mt-1';
      resetBtn.textContent = isEn() ? 'Reset Size & Position' : 'Boyut ve Konumu Sıfırla';
      resetBtn.addEventListener('click', () => {
        pushUndo();
        clip.fit_mode = 'cover';
        clip.scale_x = 100; clip.scale_y = 100; clip.lock_aspect = true;
        clip.pos_x = 0; clip.pos_y = 0; clip.pan_x = 0; clip.pan_y = 0;
        clip.zoom = 1.0; clip.opacity = 100; clip.bg_color = '#111111';
        clip.rotation = 0; clip.flip_h = false; clip.flip_v = false;
        applyLivePreview();
        render();
      });
      body.appendChild(resetBtn);
    } else if (iState.tab === 'color') {
      const fGrid = document.createElement('div');
      fGrid.className = 'tl-filter-grid';
      iState.filters.forEach((f) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = isEn() ? f.label_en : f.label;
        b.className = (clip.filter_preset || 'none') === f.id ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', () => {
          pushUndo();
          clip.filter_preset = f.id;
          applyLivePreview();
          if (pro) pro.renderBoard();
          render();
        });
        fGrid.appendChild(b);
      });
      body.appendChild(fGrid);

      body.appendChild(makeSlider(isEn() ? 'Brightness' : 'Parlaklık', Math.round((Number(clip.brightness || 0)) * 100), -50, 50, 2, (v) => `${v > 0 ? '+' : ''}${Math.round(v)}%`, (v) => {
        clip.brightness = v / 100;
        applyLivePreview();
      }));
      body.appendChild(makeSlider(isEn() ? 'Contrast' : 'Kontrast', Math.round((clip.contrast !== undefined ? Number(clip.contrast) : 1) * 100), 50, 180, 2, (v) => `${Math.round(v)}%`, (v) => {
        clip.contrast = v / 100;
        applyLivePreview();
      }));
      body.appendChild(makeSlider(isEn() ? 'Saturation' : 'Doygunluk', Math.round((clip.saturation !== undefined ? Number(clip.saturation) : 1) * 100), 0, 200, 5, (v) => `${Math.round(v)}%`, (v) => {
        clip.saturation = v / 100;
        applyLivePreview();
      }));
      body.appendChild(makeSlider(isEn() ? 'Temperature' : 'Sıcaklık', Number(clip.temperature || 0), -100, 100, 5, (v) => `${v > 0 ? '+' : ''}${Math.round(v)}`, (v) => {
        clip.temperature = v;
        applyLivePreview();
      }));
      body.appendChild(makeSlider(isEn() ? 'Sharpen' : 'Keskinlik', Number(clip.sharpen || 0), 0, 1.5, 0.1, (v) => v.toFixed(1), (v) => {
        clip.sharpen = v;
      }));
      body.appendChild(makeSlider(isEn() ? 'Blur' : 'Bulanıklık', Number(clip.blur || 0), 0, 8, 0.5, (v) => v.toFixed(1), (v) => {
        clip.blur = v;
        applyLivePreview();
      }));
      body.appendChild(makeSlider(isEn() ? 'Vignette' : 'Vinyet', Math.round((Number(clip.vignette || 0)) * 100), 0, 100, 5, (v) => `${Math.round(v)}%`, (v) => {
        clip.vignette = v / 100;
      }));

      const resetBtn = document.createElement('button');
      resetBtn.type = 'button';
      resetBtn.className = 'tl-tool-btn w-full mt-1';
      resetBtn.textContent = isEn() ? 'Reset Color & FX' : 'Renk ve Efektleri Sıfırla';
      resetBtn.addEventListener('click', () => {
        pushUndo();
        clip.filter_preset = 'none'; clip.brightness = 0; clip.contrast = 1; clip.saturation = 1;
        clip.temperature = 0; clip.sharpen = 0; clip.blur = 0; clip.vignette = 0;
        applyLivePreview();
        if (pro) pro.renderBoard();
        render();
      });
      body.appendChild(resetBtn);
    } else if (iState.tab === 'effects') {
      const fxMod = window.StudioTimelineEffects;
      const fxList = fxMod ? fxMod.getEffects() : [];
      const curFx = clip.effect_preset || 'none';
      const curInt = Math.round((clip.effect_intensity !== undefined ? Number(clip.effect_intensity) : 0.7) * 100);

      const grid = document.createElement('div');
      grid.className = 'grid grid-cols-2 gap-1';
      fxList.forEach((fx) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = curFx === fx.id ? 'tl-fx-card is-active' : 'tl-fx-card';
        b.title = isEn() ? (fx.desc_en || '') : (fx.desc_tr || '');
        const badge = document.createElement('span');
        badge.className = `tl-fx-mini-badge fx-${fx.id}`;
        badge.textContent = fx.badge || 'FX';
        const nm = document.createElement('span');
        nm.className = 'truncate';
        nm.textContent = isEn() ? (fx.label_en || fx.label) : fx.label;
        b.appendChild(badge);
        b.appendChild(nm);
        b.addEventListener('click', () => {
          pushUndo();
          clip.effect_preset = fx.id;
          if (clip.effect_intensity === undefined) clip.effect_intensity = 0.7;
          if (pro) pro.renderBoard();
          applyLivePreview();
          render();
        });
        grid.appendChild(b);
      });
      body.appendChild(grid);

      body.appendChild(makeSlider(isEn() ? 'Effect Intensity' : 'Efekt Yoğunluğu', curInt, 10, 100, 5, (v) => `${Math.round(v)}%`, (v) => {
        clip.effect_intensity = v / 100;
        applyLivePreview();
      }));

      const actRow = document.createElement('div');
      actRow.className = 'grid grid-cols-2 gap-1.5 pt-1';
      const allBtn = document.createElement('button');
      allBtn.type = 'button';
      allBtn.className = 'tl-tool-btn is-primary';
      allBtn.textContent = isEn() ? 'Apply All' : 'Tüm Kliplere';
      allBtn.addEventListener('click', () => {
        if (fxMod) fxMod.applyEffectAll(clip.effect_preset || 'none', clip.effect_intensity !== undefined ? clip.effect_intensity : 0.7);
      });
      const clrBtn = document.createElement('button');
      clrBtn.type = 'button';
      clrBtn.className = 'tl-tool-btn';
      clrBtn.textContent = isEn() ? 'Remove FX' : 'Efekti Kaldır';
      clrBtn.addEventListener('click', () => {
        pushUndo();
        clip.effect_preset = 'none';
        if (pro) pro.renderBoard();
        applyLivePreview();
        render();
      });
      actRow.appendChild(allBtn);
      actRow.appendChild(clrBtn);
      body.appendChild(actRow);
    } else if (iState.tab === 'audio') {
      renderAudioDspSection(body, clip, true);
    }
  }

  function renderTransitionInspector(body, tabs, clip) {
    const pro = P();
    const fxMod = window.StudioTimelineEffects;
    const clips = (pro && pro.state.tlClips) || [];
    const idx = clips.findIndex((c) => c.id === clip.id);
    const pairLbl = fxMod && idx >= 0 ? fxMod.seamPairLabel(idx) : '';

    const tBtn = document.createElement('button');
    tBtn.type = 'button';
    tBtn.className = 'tl-insp-tab active';
    tBtn.textContent = isEn() ? 'Transition Seam' : 'Geçiş Efekti';
    tabs.appendChild(tBtn);

    const badge = document.createElement('div');
    badge.className = 'border border-accent/50 bg-accent/10 px-2.5 py-1.5 font-mono text-[9px] text-accent flex items-center justify-between gap-2';
    const bL = document.createElement('span');
    bL.textContent = idx >= 0 ? `#${idx + 1} → #${idx + 2}` : 'V1';
    const bR = document.createElement('span');
    bR.className = 'text-ink';
    bR.textContent = pairLbl || 'Video → Video';
    badge.appendChild(bL);
    badge.appendChild(bR);
    body.appendChild(badge);

    const curDur = Number(clip.transition_dur || 0.5);
    body.appendChild(makeSlider(isEn() ? 'Duration (s)' : 'Geçiş Süresi (sn)', curDur, 0.2, 2.0, 0.1, (v) => `${v.toFixed(1)}s`, (v) => {
      clip.transition_dur = v;
    }, () => { if (pro) pro.renderBoard(); }));

    const actRow = document.createElement('div');
    actRow.className = 'grid grid-cols-2 gap-1.5';
    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'tl-tool-btn is-primary';
    prevBtn.textContent = isEn() ? '▶ Preview' : '▶ Önizle';
    prevBtn.addEventListener('click', () => {
      if (fxMod) fxMod.previewTransitionSeam(clip.id);
    });
    const allBtn = document.createElement('button');
    allBtn.type = 'button';
    allBtn.className = 'tl-tool-btn';
    allBtn.textContent = isEn() ? 'All Seams' : 'Tüm Aralara';
    allBtn.addEventListener('click', () => {
      if (fxMod) fxMod.applyTransitionAll(clip.transition || 'cut', clip.transition_dur || 0.5);
    });
    actRow.appendChild(prevBtn);
    actRow.appendChild(allBtn);
    body.appendChild(actRow);

    const curTr = clip.transition || 'cut';
    const list = fxMod ? fxMod.getTransitions() : ((pro && pro.state.tlTransitions) || []);
    const catBar = document.createElement('div');
    catBar.className = 'flex flex-wrap gap-1 pt-1 border-t border-line';
    const cats = fxMod ? fxMod.getTransitionCats() : [];
    const activeCat = iState.trCat || 'all';
    cats.forEach((cat) => {
      const cb = document.createElement('button');
      cb.type = 'button';
      cb.className = cat.id === activeCat ? 'tl-filter-chip active' : 'tl-filter-chip';
      cb.textContent = isEn() ? (cat.label_en || cat.label) : cat.label;
      cb.addEventListener('click', () => {
        iState.trCat = cat.id;
        render();
      });
      catBar.appendChild(cb);
    });
    if (cats.length) body.appendChild(catBar);

    const grid = document.createElement('div');
    grid.className = 'grid grid-cols-2 gap-1';
    const filtered = activeCat === 'all' ? list : list.filter((t) => t.category === activeCat);
    filtered.forEach((tr) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = curTr === tr.id ? 'tl-tr-card is-active' : 'tl-tr-card';
      const ic = document.createElement('span');
      ic.className = 'tl-tr-icon';
      ic.textContent = tr.icon || '◐';
      const nm = document.createElement('span');
      nm.className = 'truncate';
      nm.textContent = isEn() ? (tr.label_en || tr.label) : tr.label;
      b.appendChild(ic);
      b.appendChild(nm);
      b.addEventListener('click', () => {
        pushUndo();
        clip.transition = tr.id;
        if (!clip.transition_dur) clip.transition_dur = 0.5;
        if (pro) pro.renderBoard();
        render();
        if (fxMod && tr.id !== 'cut') fxMod.previewTransitionSeam(clip.id);
      });
      grid.appendChild(b);
    });
    body.appendChild(grid);
  }

  function renderAudioInspector(body, tabs, track) {
    const pro = P();
    const tBtn = document.createElement('button');
    tBtn.type = 'button';
    tBtn.className = 'tl-insp-tab active';
    tBtn.textContent = isEn() ? 'Audio Studio DSP' : 'Detaylı Ses Ayarları';
    tabs.appendChild(tBtn);

    const grid = document.createElement('div');
    grid.className = 'grid grid-cols-3 gap-1.5';
    grid.appendChild(makeNumField(isEn() ? 'In' : 'Baş', track.start_sec, 0.2, 0, track.src_duration || 300, (v) => {
      track.start_sec = Math.max(0, Number.isFinite(v) ? v : 0);
      if (pro) pro.renderAudio();
    }));
    grid.appendChild(makeNumField(isEn() ? 'Out' : 'Son', track.end_sec, 0.2, 0.2, track.src_duration || 300, (v) => {
      track.end_sec = Math.max(track.start_sec + 0.2, Number.isFinite(v) ? v : track.src_duration);
      if (pro) pro.renderAudio();
    }));
    grid.appendChild(makeNumField(isEn() ? 'Pos' : 'Konum', track.offset_sec, 0.2, 0, 600, (v) => {
      track.offset_sec = Math.max(0, Number.isFinite(v) ? v : 0);
      if (pro) pro.renderAudio();
    }));
    body.appendChild(grid);

    body.appendChild(makeSlider(isEn() ? 'Speed' : 'Ses Hızı', Number(track.speed || 1), 0.25, 4.0, 0.05, (v) => `${v.toFixed(2)}×`, (v) => {
      track.speed = v;
      const ap = $('tl-audio-preview');
      if (ap && pro && pro.state.tlPreviewAudioId === track.id) {
        ap.playbackRate = Math.max(0.25, Math.min(4.0, v));
      }
    }));

    body.appendChild(makeToggle(isEn() ? 'Loop to Video End' : 'Video Sonuna Kadar Döngü', Boolean(track.loop), (c) => {
      track.loop = c;
      if (pro) pro.renderAudio();
    }));

    renderAudioDspSection(body, track, false);

    const delAudioBtn = document.createElement('button');
    delAudioBtn.type = 'button';
    delAudioBtn.className = 'tl-tool-btn w-full mt-2';
    delAudioBtn.textContent = isEn() ? '× Delete Audio Track' : '× Ses Parçasını Sil';
    delAudioBtn.addEventListener('click', () => {
      if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.deleteItem === 'function') {
        window.StudioTimelineCapCut.deleteItem('audio', track.id);
      }
    });
    body.appendChild(delAudioBtn);
  }

  function renderCaptionInspector(body, tabs, cap, idx) {
    if (window.StudioTimelineCaptions && typeof window.StudioTimelineCaptions.renderCaptionInspector === 'function') {
      window.StudioTimelineCaptions.renderCaptionInspector(body, tabs, cap, idx, {
        makeSlider,
        makeNumField,
        makeToggle,
        pushUndo,
        applyLivePreview,
        render,
        select,
        isEn,
        toast,
        P,
      });
      return;
    }
    const pro = P();
    const tBtn = document.createElement('button');
    tBtn.type = 'button';
    tBtn.className = 'tl-insp-tab active';
    tBtn.textContent = isEn() ? 'Caption Style' : 'Altyazı Tasarımı';
    tabs.appendChild(tBtn);

    const ta = document.createElement('textarea');
    ta.rows = 3;
    ta.value = cap.text || '';
    ta.placeholder = isEn() ? 'Subtitle text...' : 'Altyazı metni...';
    ta.className = 'w-full bg-bg border border-line text-ink font-mono text-[10px] p-2 resize-none';
    ta.addEventListener('input', () => {
      cap.text = ta.value;
      applyLivePreview();
      if (pro) pro.renderBoard();
    });
    body.appendChild(ta);

    const timeGrid = document.createElement('div');
    timeGrid.className = 'grid grid-cols-2 gap-2';
    timeGrid.appendChild(makeNumField(isEn() ? 'Start (s)' : 'Baş (sn)', cap.start_sec, 0.2, 0, 600, (v) => {
      cap.start_sec = Math.max(0, Number.isFinite(v) ? v : 0);
      if (pro) pro.renderBoard();
      applyLivePreview();
    }));
    timeGrid.appendChild(makeNumField(isEn() ? 'End (s)' : 'Son (sn)', cap.end_sec, 0.2, 0.3, 600, (v) => {
      cap.end_sec = Math.max(cap.start_sec + 0.3, Number.isFinite(v) ? v : cap.start_sec + 2);
      if (pro) pro.renderBoard();
      applyLivePreview();
    }));
    body.appendChild(timeGrid);

    const posRow = document.createElement('div');
    posRow.className = 'grid grid-cols-3 gap-1';
    [['top', isEn() ? 'Top' : 'Üst'], ['center', isEn() ? 'Center' : 'Orta'], ['bottom', isEn() ? 'Bottom' : 'Alt']].forEach(([val, lbl]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = lbl;
      b.className = (cap.position || 'bottom') === val ? 'tl-filter-chip active' : 'tl-filter-chip';
      b.addEventListener('click', () => {
        pushUndo();
        cap.position = val;
        applyLivePreview();
        render();
      });
      posRow.appendChild(b);
    });
    body.appendChild(posRow);

    const styleGrid = document.createElement('div');
    styleGrid.className = 'grid grid-cols-2 gap-1';
    iState.captionStyles.forEach((st) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = isEn() ? st.label_en : st.label;
      b.className = (cap.style || 'studio_bar') === st.id ? 'tl-filter-chip active' : 'tl-filter-chip';
      b.addEventListener('click', () => {
        pushUndo();
        cap.style = st.id;
        applyLivePreview();
        render();
      });
      styleGrid.appendChild(b);
    });
    body.appendChild(styleGrid);

    body.appendChild(makeSlider(isEn() ? 'Font Size' : 'Yazı Boyutu', Number(cap.font_scale || 1), 0.6, 2.0, 0.05, (v) => `${Math.round(v * 100)}%`, (v) => {
      cap.font_scale = v;
      applyLivePreview();
    }));

    body.appendChild(makeSlider(isEn() ? 'Box Opacity' : 'Kutu Opaklığı', cap.bg_opacity !== undefined ? Number(cap.bg_opacity) : 82, 0, 100, 5, (v) => `${Math.round(v)}%`, (v) => {
      cap.bg_opacity = v;
      applyLivePreview();
    }));

    const swRow = document.createElement('div');
    swRow.className = 'flex items-center gap-1.5 pt-1';
    CAP_SWATCHES.forEach((hex) => {
      const s = document.createElement('button');
      s.type = 'button';
      s.className = (cap.text_color || '#F3F3F3').toUpperCase() === hex.toUpperCase() ? 'tl-swatch active' : 'tl-swatch';
      s.style.background = hex;
      s.title = hex;
      s.addEventListener('click', () => {
        pushUndo();
        cap.text_color = hex;
        applyLivePreview();
        render();
      });
      swRow.appendChild(s);
    });
    body.appendChild(swRow);

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'tl-tool-btn w-full mt-2';
    delBtn.textContent = isEn() ? '× Delete Caption' : '× Altyazıyı Sil';
    delBtn.addEventListener('click', () => {
      if (!pro) return;
      pushUndo();
      pro.state.tlCaptions.splice(idx, 1);
      select(null, '');
      pro.renderBoard();
      applyLivePreview();
    });
    body.appendChild(delBtn);
  }

  function renderOverlayInspector(body, tabs, ov) {
    const pro = P();
    const ovMod = window.StudioTimelineOverlays;
    const isImg = ov.media_type === 'image';
    const syncOv = () => {
      if (ovMod) ovMod.sync(window.StudioTimelineCapCut ? window.StudioTimelineCapCut.getPlayhead() : 0, window.StudioTimelineCapCut ? window.StudioTimelineCapCut.isPlaying() : false, false);
    };

    const tBtn = document.createElement('button');
    tBtn.type = 'button';
    tBtn.className = 'tl-insp-tab active';
    tBtn.textContent = isEn() ? (isImg ? 'Photo Overlay (V2+)' : 'Video Overlay (V2+)') : (isImg ? 'Fotoğraf Bindirme (V2+)' : 'Video Bindirme (V2+)');
    tabs.appendChild(tBtn);

    const grid = document.createElement('div');
    grid.className = 'grid grid-cols-3 gap-1.5';
    if (!isImg) {
      grid.appendChild(makeNumField(isEn() ? 'In' : 'Baş', ov.start_sec || 0, 0.2, 0, ov.src_duration || 300, (v) => {
        ov.start_sec = Math.max(0, Number.isFinite(v) ? v : 0);
        if (pro) pro.renderBoard();
        syncOv();
      }));
    } else {
      grid.appendChild(makeNumField(isEn() ? 'Dur' : 'Süre', ov.end_sec || 4, 0.5, 0.3, 60, (v) => {
        ov.start_sec = 0;
        ov.end_sec = Math.max(0.3, Math.min(60, Number.isFinite(v) ? v : 4));
        if (pro) pro.renderBoard();
        syncOv();
      }));
    }
    grid.appendChild(makeNumField(isEn() ? 'Out' : 'Son', ov.end_sec || 4, 0.2, 0.3, isImg ? 60 : (ov.src_duration || 300), (v) => {
      ov.end_sec = Math.max((isImg ? 0 : (ov.start_sec || 0)) + 0.3, Number.isFinite(v) ? v : 4);
      if (pro) pro.renderBoard();
      syncOv();
    }));
    grid.appendChild(makeNumField(isEn() ? 'Pos' : 'Konum', ov.offset_sec || 0, 0.2, 0, 600, (v) => {
      ov.offset_sec = Math.max(0, Number.isFinite(v) ? v : 0);
      if (pro) pro.renderBoard();
      syncOv();
    }));
    body.appendChild(grid);

    if (!isImg) {
      body.appendChild(makeSlider(isEn() ? 'Speed' : 'Hız', Number(ov.speed || 1), 0.25, 4.0, 0.05, (v) => `${v.toFixed(2)}×`, (v) => {
        ov.speed = v;
        syncOv();
      }, () => { if (pro) pro.renderBoard(); }));
      const volPct = Math.round((ov.volume !== undefined ? Number(ov.volume) : 0.85) * 100);
      body.appendChild(makeSlider(isEn() ? 'Audio Volume' : 'Bindirme Sesi', volPct, 0, 150, 5, (v) => `${Math.round(v)}%`, (v) => {
        ov.volume = v / 100;
        ov.muted = v <= 0.1;
        syncOv();
      }));
    }

    if (isImg) {
      const ovRmbgBtn = document.createElement('button');
      ovRmbgBtn.type = 'button';
      ovRmbgBtn.className = 'tl-tool-btn w-full mt-1';
      ovRmbgBtn.style.borderColor = 'rgba(56, 189, 248, 0.5)';
      ovRmbgBtn.style.color = '#7DD3FC';
      ovRmbgBtn.textContent = isEn() ? '✦ Remove Background (PNG)' : '✦ Arka Planı Sil (Şeffaf PNG)';
      ovRmbgBtn.addEventListener('click', async () => {
        if (!window.StudioTimelinePhotos || typeof window.StudioTimelinePhotos.removePhotoBackground !== 'function') return;
        ovRmbgBtn.disabled = true;
        try {
          await window.StudioTimelinePhotos.removePhotoBackground(ov, 'overlay');
        } finally {
          ovRmbgBtn.disabled = false;
        }
      });
      body.appendChild(ovRmbgBtn);
      if (ov.has_alpha && ov.original_video_path) {
        const ovRestoreBtn = document.createElement('button');
        ovRestoreBtn.type = 'button';
        ovRestoreBtn.className = 'tl-tool-btn w-full mt-1';
        ovRestoreBtn.textContent = isEn() ? '↶ Restore Original Photo' : '↶ Orijinal Fotoğrafa Dön';
        ovRestoreBtn.addEventListener('click', () => {
          if (window.StudioTimelinePhotos && typeof window.StudioTimelinePhotos.restoreOriginalPhoto === 'function') {
            window.StudioTimelinePhotos.restoreOriginalPhoto(ov, 'overlay');
          }
        });
        body.appendChild(ovRestoreBtn);
      }
    }

    const pipLbl = document.createElement('p');
    pipLbl.className = 'font-mono text-[9px] uppercase text-accent pt-1 border-t border-line';
    pipLbl.textContent = isEn() ? 'Quick PiP Position' : 'Hızlı PiP Konumu';
    body.appendChild(pipLbl);

    const pipGrid = document.createElement('div');
    pipGrid.className = 'grid grid-cols-3 gap-1';
    [
      [isEn() ? 'Full' : 'Tam', 50, 50, 100],
      [isEn() ? 'Top L' : 'Sol Üst', 22, 22, 32],
      [isEn() ? 'Top R' : 'Sağ Üst', 78, 22, 32],
      [isEn() ? 'Center' : 'Orta', 50, 50, 44],
      [isEn() ? 'Bot L' : 'Sol Alt', 22, 78, 32],
      [isEn() ? 'Bot R' : 'Sağ Alt', 78, 78, 32],
    ].forEach(([lbl, x, y, w]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'tl-filter-chip';
      b.textContent = lbl;
      b.addEventListener('click', () => {
        pushUndo();
        ov.x_pct = x; ov.y_pct = y; ov.width_pct = w; ov.height_pct = w; ov.lock_aspect = true;
        syncOv();
        render();
      });
      pipGrid.appendChild(b);
    });
    body.appendChild(pipGrid);

    body.appendChild(makeSlider(isEn() ? 'Width (%)' : 'Genişlik (%)', Number(ov.width_pct || 38), 10, 100, 1, (v) => `${Math.round(v)}%`, (v) => {
      ov.width_pct = v;
      if (ov.lock_aspect !== false) ov.height_pct = v;
      syncOv();
    }));
    body.appendChild(makeToggle(isEn() ? 'Lock Aspect Ratio' : 'En-Boy Kilidi', ov.lock_aspect !== false, (c) => {
      ov.lock_aspect = c;
      syncOv();
      render();
    }));
    if (ov.lock_aspect === false) {
      body.appendChild(makeSlider(isEn() ? 'Height (%)' : 'Yükseklik (%)', Number(ov.height_pct || 38), 10, 100, 1, (v) => `${Math.round(v)}%`, (v) => {
        ov.height_pct = v;
        syncOv();
      }));
    }
    body.appendChild(makeSlider('X (%)', Number(ov.x_pct !== undefined ? ov.x_pct : 50), 0, 100, 1, (v) => `${Math.round(v)}%`, (v) => {
      ov.x_pct = v; syncOv();
    }));
    body.appendChild(makeSlider('Y (%)', Number(ov.y_pct !== undefined ? ov.y_pct : 50), 0, 100, 1, (v) => `${Math.round(v)}%`, (v) => {
      ov.y_pct = v; syncOv();
    }));
    body.appendChild(makeSlider(isEn() ? 'Opacity' : 'Opaklık', ov.opacity !== undefined ? Number(ov.opacity) : 100, 0, 100, 2, (v) => `${Math.round(v)}%`, (v) => {
      ov.opacity = v; syncOv();
    }));
    body.appendChild(makeSlider(isEn() ? 'Corner Radius' : 'Köşe Yuvarlatma', Number(ov.border_radius || 0), 0, 48, 2, (v) => `${Math.round(v)}px`, (v) => {
      ov.border_radius = v; syncOv();
    }));

    const fadeGrid = document.createElement('div');
    fadeGrid.className = 'grid grid-cols-2 gap-2';
    fadeGrid.appendChild(makeNumField(isEn() ? 'Fade In (s)' : 'Giriş (sn)', ov.fade_in || 0, 0.1, 0, 3, (v) => {
      ov.fade_in = Math.max(0, Math.min(3, Number.isFinite(v) ? v : 0)); syncOv();
    }));
    fadeGrid.appendChild(makeNumField(isEn() ? 'Fade Out (s)' : 'Çıkış (sn)', ov.fade_out || 0, 0.1, 0, 3, (v) => {
      ov.fade_out = Math.max(0, Math.min(3, Number.isFinite(v) ? v : 0)); syncOv();
    }));
    body.appendChild(fadeGrid);

    const zRow = document.createElement('div');
    zRow.className = 'grid grid-cols-2 gap-1.5 pt-1';
    const upBtn = document.createElement('button');
    upBtn.type = 'button'; upBtn.className = 'tl-tool-btn';
    upBtn.textContent = isEn() ? '↑ Bring Forward' : '↑ Öne Getir';
    upBtn.addEventListener('click', () => { if (ovMod) ovMod.moveLayer(ov.id, 1); });
    const dnBtn = document.createElement('button');
    dnBtn.type = 'button'; dnBtn.className = 'tl-tool-btn';
    dnBtn.textContent = isEn() ? '↓ Send Back' : '↓ Arkaya Gönder';
    dnBtn.addEventListener('click', () => { if (ovMod) ovMod.moveLayer(ov.id, -1); });
    zRow.appendChild(upBtn); zRow.appendChild(dnBtn);
    body.appendChild(zRow);

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'tl-tool-btn w-full mt-1';
    delBtn.textContent = isEn() ? '× Delete Overlay' : '× Bindirmeyi Sil';
    delBtn.addEventListener('click', () => { if (ovMod) ovMod.deleteOverlay(ov.id); });
    body.appendChild(delBtn);
  }

  function render() {
    const panel = $('tl-inspector-panel');
    const title = $('tl-inspector-title');
    const tabs = $('tl-inspector-tabs');
    const body = $('tl-inspector-body');
    if (!panel || !body || !tabs || !title) return;

    panel.classList.toggle('is-collapsed', iState.collapsed);
    clearEl(tabs);
    clearEl(body);

    const item = findSelected();
    if (!item) {
      title.textContent = isEn() ? 'INSPECTOR' : 'DENETÇİ';
      const em = document.createElement('p');
      em.className = 'font-mono text-[10px] text-muted leading-relaxed border border-dashed border-line p-3 text-center';
      em.textContent = isEn()
        ? 'Select a V1 video clip, T1 caption, or A-TRACK audio item below to edit color, transform, speed, EQ, pitch, or AI scenes.'
        : 'Renk, yakınlaştırma, hız, EQ, pitch, gürültü azaltma veya tek sahne AI yenileme için aşağıdan bir klip, altyazı veya ses seçin.';
      body.appendChild(em);
      return;
    }

    if (iState.kind === 'clip') {
      title.textContent = `V1 · ${(item.filename || 'clip').slice(0, 22)}`;
      renderClipInspector(body, tabs, item);
    } else if (iState.kind === 'overlay') {
      title.textContent = `V2+ · ${(item.filename || 'overlay').slice(0, 20)}`;
      renderOverlayInspector(body, tabs, item);
    } else if (iState.kind === 'transition') {
      title.textContent = isEn() ? 'V1 · TRANSITION' : 'V1 · GEÇİŞ EFEKTİ';
      renderTransitionInspector(body, tabs, item);
    } else if (iState.kind === 'audio') {
      title.textContent = `A · ${(item.filename || 'audio').slice(0, 22)}`;
      renderAudioInspector(body, tabs, item);
    } else if (iState.kind === 'caption') {
      const idx = parseInt(iState.id, 10) || 0;
      title.textContent = `T1 · #${idx + 1}`;
      renderCaptionInspector(body, tabs, item, idx);
    }
  }

  function select(kind, id) {
    iState.kind = kind || null;
    iState.id = id !== undefined && id !== null ? String(id) : '';
    if (kind === 'audio') iState.tab = 'audio';
    else if (kind === 'caption') iState.tab = 'caption';
    else if (kind === 'overlay') iState.tab = 'overlay';
    else if (kind === 'clip' && (iState.tab === 'caption' || iState.tab === 'overlay')) iState.tab = 'basic';
    if (kind && window.StudioTimelineLayout && typeof window.StudioTimelineLayout.openInspector === 'function') {
      window.StudioTimelineLayout.openInspector();
    } else if (kind && iState.collapsed) {
      iState.collapsed = false;
    }
    render();
    applyLivePreview();
    if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.syncSelectionHighlight === 'function') {
      window.StudioTimelineCapCut.syncSelectionHighlight();
    }
    if (window.StudioBus && typeof window.StudioBus.emit === 'function') {
      window.StudioBus.emit('timeline:selection', { kind: iState.kind, id: iState.id });
    }
  }

  function styleClipMedia(targetEl, clip, prog, ph, localSec, dur, applyOverlay) {
    if (!targetEl) return;
    if (!clip) {
      targetEl.style.filter = '';
      targetEl.style.transform = '';
      targetEl.style.opacity = '1';
      return;
    }
    const fxMod = window.StudioTimelineEffects;
    const fxRes = fxMod && typeof fxMod.computeClipEffectStyle === 'function'
      ? fxMod.computeClipEffectStyle(ph, clip, localSec, dur, Boolean(applyOverlay))
      : { filters: [], transforms: [] };

    const filters = [];
    const baseCss = FILTER_CSS[clip.filter_preset || 'none'];
    if (baseCss) filters.push(baseCss);
    const br = Number(clip.brightness || 0);
    if (Math.abs(br) > 0.005) filters.push(`brightness(${(1 + br).toFixed(2)})`);
    const co = clip.contrast !== undefined ? Number(clip.contrast) : 1;
    if (Math.abs(co - 1) > 0.005) filters.push(`contrast(${co.toFixed(2)})`);
    const sa = clip.saturation !== undefined ? Number(clip.saturation) : 1;
    if (Math.abs(sa - 1) > 0.005) filters.push(`saturate(${sa.toFixed(2)})`);
    const temp = Number(clip.temperature || 0);
    if (temp > 5) filters.push(`sepia(${(temp / 250).toFixed(2)})`);
    else if (temp < -5) filters.push(`hue-rotate(${Math.round(temp * 0.25)}deg)`);
    const blur = Number(clip.blur || 0);
    if (blur > 0.15) filters.push(`blur(${(blur * 0.6).toFixed(1)}px)`);
    if (fxRes.filters && fxRes.filters.length) filters.push(...fxRes.filters);
    targetEl.style.filter = filters.join(' ');

    const baseOp = clip.opacity !== undefined ? Math.max(0, Math.min(100, Number(clip.opacity))) / 100 : 1;
    targetEl.style.opacity = baseOp.toFixed(2);
    if (clip.media_type === 'image') {
      targetEl.style.backgroundColor = clip.has_alpha ? (clip.bg_color || '#111111') : '';
    }
    const fit = clip.fit_mode || 'cover';
    targetEl.style.objectFit = fit === 'custom' ? 'fill' : fit;

    const transforms = [];
    const px = clip.pos_x !== undefined ? Number(clip.pos_x) : Number(clip.pan_x || 0);
    const py = clip.pos_y !== undefined ? Number(clip.pos_y) : Number(clip.pan_y || 0);
    let motionScale = 1.0;
    let motionX = 0;
    if (clip.media_type === 'image') {
      const mo = clip.photo_motion || 'none';
      if (mo === 'zoom_in') motionScale = 1 + 0.16 * prog;
      else if (mo === 'zoom_out') motionScale = 1.16 - 0.16 * prog;
      else if (mo === 'pan_left') { motionScale = 1.16; motionX = 6 - 12 * prog; }
      else if (mo === 'pan_right') { motionScale = 1.16; motionX = -6 + 12 * prog; }
    }
    const totalTx = px * 0.5 + motionX;
    const totalTy = py * 0.5;
    if (Math.abs(totalTx) > 0.2 || Math.abs(totalTy) > 0.2) {
      transforms.push(`translate(${totalTx.toFixed(1)}%, ${totalTy.toFixed(1)}%)`);
    }
    const zoom = Number(clip.zoom || 1) * motionScale;
    const sx = (Number(clip.scale_x || 100) / 100) * zoom;
    const sy = (Number(clip.scale_y || 100) / 100) * zoom;
    if (Math.abs(sx - 1) > 0.01 || Math.abs(sy - 1) > 0.01) {
      transforms.push(`scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`);
    }
    const rot = Number(clip.rotation || 0);
    if (rot) transforms.push(`rotate(${rot}deg)`);
    if (clip.flip_h) transforms.push('scaleX(-1)');
    if (clip.flip_v) transforms.push('scaleY(-1)');
    if (fxRes.transforms && fxRes.transforms.length) transforms.push(...fxRes.transforms);
    targetEl.style.transform = transforms.join(' ');
  }

  function applyLivePreview(playheadSec) {
    const ov = $('tl-live-caption-overlay');
    const pro = P();
    if (!pro) return;

    const ph = typeof playheadSec === 'number'
      ? playheadSec
      : (window.StudioTimelineCapCut ? window.StudioTimelineCapCut.getPlayhead() : 0);

    if (window.StudioTimelineCompositor && typeof window.StudioTimelineCompositor.refreshStyles === 'function') {
      window.StudioTimelineCompositor.refreshStyles(ph);
    } else {
      const pv = $('tl-preview-video');
      const imgEl = $('tl-preview-image');
      let activeClip = null;
      let activeLocalSec = 0;
      let activeDur = 0;
      let activeProg = 0;
      let cursor = 0;
      for (let i = 0; i < (pro.state.tlClips || []).length; i++) {
        const c = pro.state.tlClips[i];
        const dur = Math.max(0.25, ((Number(c.end_sec) || c.src_duration) - (Number(c.start_sec) || 0)) / Math.max(0.25, Number(c.speed) || 1));
        if (ph >= cursor && ph <= cursor + dur + 0.05) {
          activeClip = c;
          activeLocalSec = Math.max(0, ph - cursor);
          activeDur = dur;
          activeProg = Math.max(0, Math.min(1, activeLocalSec / dur));
          break;
        }
        cursor += dur;
      }
      if (!activeClip && iState.kind === 'clip') activeClip = findSelected();
      const targetEl = activeClip && activeClip.media_type === 'image' ? imgEl : pv;
      styleClipMedia(targetEl, activeClip, activeProg, ph, activeLocalSec, activeDur, true);
    }

    if (ov) {
      const cap = (pro.state.tlCaptions || []).find(
        (c) => String(c.text || '').trim() && ph >= Number(c.start_sec || 0) && ph <= Number(c.end_sec || 0)
      );
      if (window.StudioTimelineCaptions && typeof window.StudioTimelineCaptions.renderLiveCaption === 'function') {
        window.StudioTimelineCaptions.renderLiveCaption(ov, cap || null, ph);
      } else if (!cap) {
        ov.classList.remove('is-visible', 'pos-bottom', 'pos-center', 'pos-top');
        ov.textContent = '';
      } else {
        const pos = cap.position || 'bottom';
        const style = cap.style || 'studio_bar';
        ov.className = `is-visible pos-${pos}`;
        clearEl(ov);
        const span = document.createElement('span');
        span.className = `tl-cap-style-${style}`;
        span.textContent = cap.uppercase ? String(cap.text).toUpperCase() : cap.text;
        ov.appendChild(span);
      }
    }
  }

  function bindEvents() {
    const toggleBtn = $('btn-tl-toggle-inspector');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', () => {
        if (window.StudioTimelineLayout && typeof window.StudioTimelineLayout.toggleInspector === 'function') {
          window.StudioTimelineLayout.toggleInspector();
          return;
        }
        iState.collapsed = !iState.collapsed;
        render();
      });
    }
    const closeBtn = $('btn-tl-inspector-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => {
        if (window.StudioTimelineLayout && typeof window.StudioTimelineLayout.closeInspector === 'function') {
          window.StudioTimelineLayout.closeInspector();
          return;
        }
        iState.collapsed = true;
        render();
      });
    }
  }

  window.StudioTimelineInspector = {
    select,
    getSelection: () => ({ kind: iState.kind, id: iState.id }),
    findSelected,
    render,
    applyLivePreview,
    styleClipMedia,
    onLanguageChange: render,
    setPresets(presets) {
      if (!presets) return;
      if (Array.isArray(presets.filters) && presets.filters.length) {
        iState.filters = presets.filters.map((p) => ({ ...p, css: FILTER_CSS[p.id] || '' }));
      }
      if (Array.isArray(presets.reverbs) && presets.reverbs.length) iState.reverbs = presets.reverbs;
      if (Array.isArray(presets.caption_styles) && presets.caption_styles.length) iState.captionStyles = presets.caption_styles;
      if (window.StudioTimelineCaptions && typeof window.StudioTimelineCaptions.applyPresets === 'function') {
        window.StudioTimelineCaptions.applyPresets(presets);
      }
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
