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
    if (iState.kind === 'clip') {
      return (pro.state.tlClips || []).find((c) => c.id === iState.id) || null;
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
    const tabDefs = [
      { id: 'basic', lbl: isEn() ? 'Edit' : 'Temel' },
      { id: 'transform', lbl: isEn() ? 'Move' : 'Konum' },
      { id: 'color', lbl: isEn() ? 'Color' : 'Renk' },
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
    } else if (iState.tab === 'transform') {
      body.appendChild(makeSlider(isEn() ? 'Zoom' : 'Yakınlaştırma (Zoom)', Number(clip.zoom || 1), 1.0, 2.5, 0.05, (v) => `${Math.round(v * 100)}%`, (v) => {
        clip.zoom = v;
        applyLivePreview();
      }));
      body.appendChild(makeSlider('Pan X', Number(clip.pan_x || 0), -100, 100, 5, (v) => `${Math.round(v)}%`, (v) => {
        clip.pan_x = v;
        applyLivePreview();
      }));
      body.appendChild(makeSlider('Pan Y', Number(clip.pan_y || 0), -100, 100, 5, (v) => `${Math.round(v)}%`, (v) => {
        clip.pan_y = v;
        applyLivePreview();
      }));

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
      resetBtn.textContent = isEn() ? 'Reset Transform' : 'Konumu Sıfırla';
      resetBtn.addEventListener('click', () => {
        pushUndo();
        clip.zoom = 1.0; clip.pan_x = 0; clip.pan_y = 0; clip.rotation = 0; clip.flip_h = false; clip.flip_v = false;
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
    } else if (iState.tab === 'audio') {
      renderAudioDspSection(body, clip, true);
    }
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
  }

  function renderCaptionInspector(body, tabs, cap, idx) {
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
    else if (kind === 'clip' && (iState.tab === 'caption')) iState.tab = 'basic';
    if (kind && iState.collapsed) iState.collapsed = false;
    render();
    applyLivePreview();
    if (window.StudioTimelineCapCut && typeof window.StudioTimelineCapCut.syncSelectionHighlight === 'function') {
      window.StudioTimelineCapCut.syncSelectionHighlight();
    }
  }

  function applyLivePreview(playheadSec) {
    const pv = $('tl-preview-video');
    const ov = $('tl-live-caption-overlay');
    const pro = P();
    if (!pro) return;

    const ph = typeof playheadSec === 'number'
      ? playheadSec
      : (window.StudioTimelineCapCut ? window.StudioTimelineCapCut.getPlayhead() : 0);

    // Resolve active V1 clip at playhead (fallback to selected clip)
    let activeClip = null;
    let cursor = 0;
    for (let i = 0; i < (pro.state.tlClips || []).length; i++) {
      const c = pro.state.tlClips[i];
      const dur = Math.max(0.25, ((Number(c.end_sec) || c.src_duration) - (Number(c.start_sec) || 0)) / Math.max(0.25, Number(c.speed) || 1));
      if (ph >= cursor && ph <= cursor + dur + 0.05) {
        activeClip = c;
        break;
      }
      cursor += dur;
    }
    if (!activeClip && iState.kind === 'clip') activeClip = findSelected();

    if (pv) {
      if (activeClip) {
        const filters = [];
        const baseCss = FILTER_CSS[activeClip.filter_preset || 'none'];
        if (baseCss) filters.push(baseCss);
        const br = Number(activeClip.brightness || 0);
        if (Math.abs(br) > 0.005) filters.push(`brightness(${(1 + br).toFixed(2)})`);
        const co = activeClip.contrast !== undefined ? Number(activeClip.contrast) : 1;
        if (Math.abs(co - 1) > 0.005) filters.push(`contrast(${co.toFixed(2)})`);
        const sa = activeClip.saturation !== undefined ? Number(activeClip.saturation) : 1;
        if (Math.abs(sa - 1) > 0.005) filters.push(`saturate(${sa.toFixed(2)})`);
        const temp = Number(activeClip.temperature || 0);
        if (temp > 5) filters.push(`sepia(${(temp / 250).toFixed(2)})`);
        else if (temp < -5) filters.push(`hue-rotate(${Math.round(temp * 0.25)}deg)`);
        const blur = Number(activeClip.blur || 0);
        if (blur > 0.15) filters.push(`blur(${(blur * 0.6).toFixed(1)}px)`);
        pv.style.filter = filters.join(' ');

        const transforms = [];
        const zoom = Number(activeClip.zoom || 1);
        if (zoom > 1.01) transforms.push(`scale(${zoom.toFixed(2)})`);
        const px = Number(activeClip.pan_x || 0);
        const py = Number(activeClip.pan_y || 0);
        if (Math.abs(px) > 1 || Math.abs(py) > 1) transforms.push(`translate(${(-px * 0.18).toFixed(1)}%, ${(-py * 0.18).toFixed(1)}%)`);
        const rot = Number(activeClip.rotation || 0);
        if (rot) transforms.push(`rotate(${rot}deg)`);
        if (activeClip.flip_h) transforms.push('scaleX(-1)');
        if (activeClip.flip_v) transforms.push('scaleY(-1)');
        pv.style.transform = transforms.join(' ');
      } else {
        pv.style.filter = '';
        pv.style.transform = '';
      }
    }

    if (ov) {
      const cap = (pro.state.tlCaptions || []).find(
        (c) => String(c.text || '').trim() && ph >= Number(c.start_sec || 0) && ph <= Number(c.end_sec || 0)
      );
      if (!cap) {
        ov.classList.remove('is-visible', 'pos-bottom', 'pos-center', 'pos-top');
        ov.textContent = '';
      } else {
        const pos = cap.position || 'bottom';
        const style = cap.style || 'studio_bar';
        ov.className = `is-visible pos-${pos}`;
        clearEl(ov);
        const span = document.createElement('span');
        span.className = `tl-cap-style-${style}`;
        span.textContent = cap.text;
        span.style.fontSize = `${Math.round(14 * (Number(cap.font_scale) || 1))}px`;
        if (cap.text_color && style !== 'neon_accent') span.style.color = cap.text_color;
        if (style === 'studio_bar') {
          const op = cap.bg_opacity !== undefined ? Math.max(0, Math.min(1, Number(cap.bg_opacity) / 100)) : 0.82;
          span.style.background = `rgba(17, 17, 17, ${op.toFixed(2)})`;
        }
        ov.appendChild(span);
      }
    }
  }

  function bindEvents() {
    const toggleBtn = $('btn-tl-toggle-inspector');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', () => {
        iState.collapsed = !iState.collapsed;
        render();
      });
    }
    const closeBtn = $('btn-tl-inspector-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => {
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
    onLanguageChange: render,
    setPresets(presets) {
      if (!presets) return;
      if (Array.isArray(presets.filters) && presets.filters.length) {
        iState.filters = presets.filters.map((p) => ({ ...p, css: FILTER_CSS[p.id] || '' }));
      }
      if (Array.isArray(presets.reverbs) && presets.reverbs.length) iState.reverbs = presets.reverbs;
      if (Array.isArray(presets.caption_styles) && presets.caption_styles.length) iState.captionStyles = presets.caption_styles;
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
