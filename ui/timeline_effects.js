/* Prometheus MOD-02T Effects & Transitions Library + Live Seam/FX Preview Engine */
(function () {
  'use strict';

  const FALLBACK_TR_CATS = [
    { id: 'all', label: 'Tümü', label_en: 'All' },
    { id: 'basic', label: 'Temel', label_en: 'Basic' },
    { id: 'slide', label: 'Kaydırma', label_en: 'Slide' },
    { id: 'wipe', label: 'Silme', label_en: 'Wipe' },
    { id: 'camera', label: 'Kamera', label_en: 'Camera' },
    { id: 'creative', label: 'Yaratıcı', label_en: 'Creative' },
  ];

  const FALLBACK_TRANSITIONS = [
    { id: 'cut', label: 'Kesme', label_en: 'Cut', category: 'basic', icon: '|', preview_kind: 'cut' },
    { id: 'fade', label: 'Kararma', label_en: 'Fade', category: 'basic', icon: '◐', preview_kind: 'fade' },
    { id: 'dissolve', label: 'Eritme', label_en: 'Dissolve', category: 'basic', icon: '▒', preview_kind: 'fade' },
    { id: 'fadeblack', label: 'Siyaha Geçiş', label_en: 'Fade Black', category: 'basic', icon: '■', preview_kind: 'dip_black' },
    { id: 'fadewhite', label: 'Beyaza Geçiş', label_en: 'Fade White', category: 'basic', icon: '□', preview_kind: 'dip_white' },
    { id: 'fadegrays', label: 'Griye Geçiş', label_en: 'Fade Grays', category: 'basic', icon: '▣', preview_kind: 'dip_gray' },
    { id: 'slideleft', label: 'Sola Kaydır', label_en: 'Slide Left', category: 'slide', icon: '←', preview_kind: 'slide_l' },
    { id: 'slideright', label: 'Sağa Kaydır', label_en: 'Slide Right', category: 'slide', icon: '→', preview_kind: 'slide_r' },
    { id: 'slideup', label: 'Yukarı Kaydır', label_en: 'Slide Up', category: 'slide', icon: '↑', preview_kind: 'slide_u' },
    { id: 'slidedown', label: 'Aşağı Kaydır', label_en: 'Slide Down', category: 'slide', icon: '↓', preview_kind: 'slide_d' },
    { id: 'smoothleft', label: 'Akıcı Sol', label_en: 'Smooth Left', category: 'slide', icon: '⇐', preview_kind: 'slide_l' },
    { id: 'smoothright', label: 'Akıcı Sağ', label_en: 'Smooth Right', category: 'slide', icon: '⇒', preview_kind: 'slide_r' },
    { id: 'smoothup', label: 'Yukarı Akış', label_en: 'Smooth Up', category: 'slide', icon: '⇑', preview_kind: 'slide_u' },
    { id: 'smoothdown', label: 'Aşağı Akış', label_en: 'Smooth Down', category: 'slide', icon: '⇓', preview_kind: 'slide_d' },
    { id: 'wipeleft', label: 'Sola Silme', label_en: 'Wipe Left', category: 'wipe', icon: '◧', preview_kind: 'wipe_l' },
    { id: 'wiperight', label: 'Sağa Silme', label_en: 'Wipe Right', category: 'wipe', icon: '◨', preview_kind: 'wipe_r' },
    { id: 'wipeup', label: 'Yukarı Silme', label_en: 'Wipe Up', category: 'wipe', icon: '⬒', preview_kind: 'wipe_u' },
    { id: 'wipedown', label: 'Aşağı Silme', label_en: 'Wipe Down', category: 'wipe', icon: '⬓', preview_kind: 'wipe_d' },
    { id: 'coverleft', label: 'Sola Ört', label_en: 'Cover Left', category: 'wipe', icon: '◫', preview_kind: 'cover_l' },
    { id: 'revealright', label: 'Sağa Aç', label_en: 'Reveal Right', category: 'wipe', icon: '◫', preview_kind: 'wipe_r' },
    { id: 'horzopen', label: 'Yatay Perde', label_en: 'Horz Open', category: 'wipe', icon: '↔', preview_kind: 'curtain_h' },
    { id: 'vertopen', label: 'Dikey Perde', label_en: 'Vert Open', category: 'wipe', icon: '↕', preview_kind: 'curtain_v' },
    { id: 'zoomin', label: 'Yakınlaşma', label_en: 'Zoom In', category: 'camera', icon: '⊕', preview_kind: 'zoom' },
    { id: 'circleopen', label: 'Daire Açılış', label_en: 'Circle Open', category: 'camera', icon: '◎', preview_kind: 'circle_open' },
    { id: 'circleclose', label: 'Daire Kapanış', label_en: 'Circle Close', category: 'camera', icon: '◉', preview_kind: 'circle_close' },
    { id: 'radial', label: 'Dairesel Tarama', label_en: 'Radial', category: 'camera', icon: '◔', preview_kind: 'radial' },
    { id: 'rectcrop', label: 'Kare Kırpma', label_en: 'Rect Crop', category: 'camera', icon: '⊞', preview_kind: 'rect' },
    { id: 'squeezeh', label: 'Yatay Sıkıştır', label_en: 'Squeeze H', category: 'camera', icon: '⇔', preview_kind: 'squeeze' },
    { id: 'hblur', label: 'Hareket Bulanıklığı', label_en: 'Motion Blur', category: 'creative', icon: '≋', preview_kind: 'blur' },
    { id: 'pixelize', label: 'Pikselleşme', label_en: 'Pixelize', category: 'creative', icon: '▦', preview_kind: 'pixel' },
    { id: 'hlwind', label: 'Rüzgar Sola', label_en: 'Wind Left', category: 'creative', icon: '«', preview_kind: 'wind_l' },
    { id: 'hrwind', label: 'Rüzgar Sağa', label_en: 'Wind Right', category: 'creative', icon: '»', preview_kind: 'wind_r' },
    { id: 'diagtl', label: 'Çapraz Geçiş', label_en: 'Diagonal', category: 'creative', icon: '◩', preview_kind: 'diag' },
    { id: 'hlslice', label: 'Dilim Geçiş', label_en: 'Slice', category: 'creative', icon: '☰', preview_kind: 'slice' },
  ];

  const FALLBACK_FX_CATS = [
    { id: 'all', label: 'Tümü', label_en: 'All' },
    { id: 'cinema', label: 'Sinema', label_en: 'Cinema' },
    { id: 'glitch', label: 'Glitch & Retro', label_en: 'Glitch & Retro' },
    { id: 'motion', label: 'Hareket', label_en: 'Motion' },
    { id: 'stylize', label: 'Stilize', label_en: 'Stylize' },
  ];

  const FALLBACK_EFFECTS = [
    { id: 'none', label: 'Efekt Yok', label_en: 'None', category: 'all', badge: '—', desc_tr: 'Ham görüntü', desc_en: 'Original clean image' },
    { id: 'letterbox', label: 'Sinema 2.35:1', label_en: 'Cinema Bars', category: 'cinema', badge: '2.35', desc_tr: 'Üst ve alt sinema bandı', desc_en: 'Top & bottom anamorphic bars' },
    { id: 'film_grain', label: 'Film Greni', label_en: 'Film Grain', category: 'cinema', badge: '35MM', desc_tr: 'Analog 35mm film dokusu', desc_en: 'Analog 35mm noise texture' },
    { id: 'sepia_old', label: 'Eski Film 1920', label_en: 'Vintage 1920', category: 'cinema', badge: '1920', desc_tr: 'Sepya ton, gren ve vinyet', desc_en: 'Sepia tone, grain & vignette' },
    { id: 'dream_glow', label: 'Rüya Parlaması', label_en: 'Dream Glow', category: 'cinema', badge: 'GLOW', desc_tr: 'Yumuşak sinematik ışık yayılımı', desc_en: 'Soft glowing cinema highlight' },
    { id: 'soft_vignette', label: 'Odak Vinyet', label_en: 'Spotlight Vignette', category: 'cinema', badge: 'VIG', desc_tr: 'Kenarları karartan derin odak', desc_en: 'Edge darkening focal frame' },
    { id: 'rgb_split', label: 'RGB Glitch', label_en: 'Chromatic Split', category: 'glitch', badge: 'RGB', desc_tr: 'Kırmızı/mavi kanal ayrışması', desc_en: 'Red/blue channel offset glitch' },
    { id: 'vhs_retro', label: 'VHS Retro', label_en: 'VHS Tape', category: 'glitch', badge: 'VHS', desc_tr: 'Tarama çizgili 90\'lar kaset görünümü', desc_en: '90s scanline tape aesthetic' },
    { id: 'pixel_art', label: 'Piksel Mozaik', label_en: 'Pixelate', category: 'glitch', badge: '8BIT', desc_tr: 'Retro piksel blok efekti', desc_en: 'Retro pixel mosaic blocks' },
    { id: 'camera_shake', label: 'Kamera Sarsıntısı', label_en: 'Handheld Shake', category: 'motion', badge: 'SHK', desc_tr: 'Dinamik el kamerası hareketi', desc_en: 'Dynamic handheld camera motion' },
    { id: 'flash_pulse', label: 'Flaş Giriş', label_en: 'White Flash In', category: 'motion', badge: 'FLS', desc_tr: 'Parlak beyaz flaş açılışı', desc_en: 'Bright white flash intro' },
    { id: 'beat_pulse', label: 'Ritim Parlama', label_en: 'Beat Pulse', category: 'motion', badge: 'BPM', desc_tr: 'Ritmik ışık nabız dalgası', desc_en: 'Rhythmic brightness pulse wave' },
    { id: 'breath_vignette', label: 'Nabız Vinyet', label_en: 'Breathing Vignette', category: 'motion', badge: 'BRH', desc_tr: 'Yavaşça nefes alan odak halkası', desc_en: 'Animated breathing focus vignette' },
    { id: 'cyber_neon', label: 'Siber Neon', label_en: 'Cyber Neon', category: 'stylize', badge: 'NEON', desc_tr: 'Yüksek doygunluk ve neon kontrast', desc_en: 'Punchy neon contrast & tint' },
    { id: 'sketch_edge', label: 'Çizim Kenar', label_en: 'Sketch Edge', category: 'stylize', badge: 'EDGE', desc_tr: 'Renkli kontur çizim efekti', desc_en: 'Color-mixed edge contour sketch' },
    { id: 'negative', label: 'Negatif', label_en: 'Invert', category: 'stylize', badge: 'NEG', desc_tr: 'Ters çevrilmiş film negatif renkleri', desc_en: 'Inverted film negative colors' },
    { id: 'thermal', label: 'Termal Isı', label_en: 'Thermal Vision', category: 'stylize', badge: 'HEAT', desc_tr: 'Kızılötesi termal renk dönüşümü', desc_en: 'Infrared thermal hue shift' },
  ];

  const fxState = {
    transitions: FALLBACK_TRANSITIONS.slice(),
    trCats: FALLBACK_TR_CATS.slice(),
    effects: FALLBACK_EFFECTS.slice(),
    fxCats: FALLBACK_FX_CATS.slice(),
    activeTrCat: 'all',
    activeFxCat: 'all',
    defaultTrDur: 0.6,
    defaultFxInt: 0.7,
    lastTrId: 'dissolve',
    lastFxId: 'letterbox',
    outgoingMap: {}, // prevClip.id -> dataUrl / imageUrl
    captureCanvas: null,
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function P() {
    return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
  }

  function C() {
    return window.StudioTimelineCapCut || null;
  }

  function I() {
    return window.StudioTimelineInspector || null;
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
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function pushUndo() {
    if (C() && typeof C().pushUndo === 'function') C().pushUndo();
  }

  function trLabel(trId) {
    const hit = fxState.transitions.find((t) => t.id === trId);
    if (!hit) return trId || 'cut';
    return isEn() ? (hit.label_en || hit.label) : hit.label;
  }

  function getTransitionMeta(trId) {
    return fxState.transitions.find((t) => t.id === trId) || fxState.transitions[0];
  }

  function getEffectMeta(fxId) {
    return fxState.effects.find((e) => e.id === fxId) || fxState.effects[0];
  }

  function mediaTypeWord(clip) {
    if (!clip) return '';
    if (clip.media_type === 'image') return isEn() ? 'Photo' : 'Fotoğraf';
    return 'Video';
  }

  function seamPairLabel(idx) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    const a = clips[idx];
    const b = clips[idx + 1];
    if (!a || !b) return '';
    return `${mediaTypeWord(a)} → ${mediaTypeWord(b)}`;
  }

  function clipEffDur(c) {
    const span = Math.max(0.25, (Number(c.end_sec) || Number(c.src_duration) || 5) - (Number(c.start_sec) || 0));
    return span / Math.max(0.25, Number(c.speed) || 1);
  }

  function seamTimeOfClip(clipId) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    let cur = 0;
    for (let i = 0; i < clips.length; i++) {
      cur += clipEffDur(clips[i]);
      if (clips[i].id === clipId) return cur;
    }
    return 0;
  }

  function resolveTargetClipId(preferTransitionSeam) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    if (!clips.length) return '';
    const sel = I() ? I().getSelection() : { kind: null, id: '' };
    if (sel && (sel.kind === 'clip' || sel.kind === 'transition') && sel.id) {
      if (preferTransitionSeam && clips.length >= 2 && clips[clips.length - 1].id === sel.id) {
        return clips[clips.length - 2].id;
      }
      return sel.id;
    }
    if (preferTransitionSeam && clips.length >= 2) return clips[0].id;
    return clips[0].id;
  }

  function applyTransitionToClip(clipId, trId, dur) {
    const pro = P();
    if (!pro || !clipId) return false;
    const clip = (pro.state.tlClips || []).find((c) => c.id === clipId);
    if (!clip) return false;
    pushUndo();
    clip.transition = trId || 'cut';
    if (dur !== undefined && Number.isFinite(Number(dur))) {
      clip.transition_dur = Math.max(0.15, Math.min(2.0, Number(dur)));
    } else if (!clip.transition_dur) {
      clip.transition_dur = fxState.defaultTrDur;
    }
    fxState.lastTrId = clip.transition;
    pro.renderBoard();
    if (I()) I().render();
    return true;
  }

  function applyTransitionAll(trId, dur) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    if (clips.length < 2) {
      toast(isEn() ? 'Add at least 2 clips/photos first.' : 'Geçiş için en az 2 klip/fotoğraf ekleyin.', 'info');
      return;
    }
    pushUndo();
    const useTr = trId || fxState.lastTrId || 'dissolve';
    const useDur = Number.isFinite(Number(dur)) ? Math.max(0.15, Math.min(2.0, Number(dur))) : fxState.defaultTrDur;
    for (let i = 0; i < clips.length - 1; i++) {
      clips[i].transition = useTr;
      clips[i].transition_dur = useDur;
    }
    pro.renderBoard();
    if (I()) I().render();
    toast(
      isEn()
        ? `Applied "${trLabel(useTr)}" (${useDur.toFixed(1)}s) to ${clips.length - 1} seams.`
        : `"${trLabel(useTr)}" (${useDur.toFixed(1)}s) ${clips.length - 1} geçişe uygulandı.`,
      'ok'
    );
  }

  function applyEffectToClip(clipId, fxId, intensity) {
    const pro = P();
    if (!pro || !clipId) return false;
    const clip = (pro.state.tlClips || []).find((c) => c.id === clipId);
    if (!clip) return false;
    pushUndo();
    clip.effect_preset = fxId || 'none';
    if (intensity !== undefined && Number.isFinite(Number(intensity))) {
      clip.effect_intensity = Math.max(0.1, Math.min(1.0, Number(intensity)));
    } else if (clip.effect_intensity === undefined) {
      clip.effect_intensity = fxState.defaultFxInt;
    }
    fxState.lastFxId = clip.effect_preset;
    pro.renderBoard();
    if (I()) {
      I().applyLivePreview();
      I().render();
    }
    return true;
  }

  function applyEffectAll(fxId, intensity) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    if (!clips.length) {
      toast(isEn() ? 'Timeline is empty.' : 'Zaman çizelgesi boş.', 'info');
      return;
    }
    pushUndo();
    const useFx = fxId !== undefined ? fxId : fxState.lastFxId;
    const useInt = Number.isFinite(Number(intensity)) ? Math.max(0.1, Math.min(1.0, Number(intensity))) : fxState.defaultFxInt;
    clips.forEach((c) => {
      c.effect_preset = useFx || 'none';
      c.effect_intensity = useInt;
    });
    pro.renderBoard();
    if (I()) {
      I().applyLivePreview();
      I().render();
    }
    const meta = getEffectMeta(useFx);
    toast(
      useFx === 'none'
        ? (isEn() ? 'Effects cleared from all clips.' : 'Tüm kliplerden efekt temizlendi.')
        : (isEn() ? `Applied "${meta.label_en}" to all clips.` : `"${meta.label}" tüm kliplere uygulandı.`),
      'ok'
    );
  }

  function previewTransitionSeam(clipId) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    const idx = clips.findIndex((c) => c.id === clipId);
    if (idx < 0 || idx >= clips.length - 1) return;
    const seam = seamTimeOfClip(clipId);
    const clipA = clips[idx];
    // Pre-seed outgoing image immediately when clipA is a photo
    if (clipA.media_type === 'image' && (clipA.image_url || clipA.thumb_data_url)) {
      fxState.outgoingMap[clipA.id] = clipA.image_url || clipA.thumb_data_url;
    }
    const startAt = Math.max(0, seam - 0.65);
    if (C()) {
      C().setPlayhead(startAt, true);
      if (typeof C().togglePlay === 'function') {
        const playingNow = typeof C().isPlaying === 'function' ? C().isPlaying() : false;
        if (!playingNow) C().togglePlay();
      }
    }
  }

  function captureOutgoing(prevClip, videoEl, imgEl) {
    if (!prevClip || !prevClip.id) return;
    if (prevClip.media_type === 'image') {
      const src = prevClip.image_url || prevClip.thumb_data_url || (imgEl && imgEl.src) || '';
      if (src) fxState.outgoingMap[prevClip.id] = src;
      return;
    }
    if (videoEl && videoEl.readyState >= 2 && videoEl.videoWidth > 0 && videoEl.videoHeight > 0) {
      try {
        if (!fxState.captureCanvas) fxState.captureCanvas = document.createElement('canvas');
        const cw = Math.min(480, videoEl.videoWidth);
        const ch = Math.max(2, Math.round((videoEl.videoHeight / videoEl.videoWidth) * cw));
        fxState.captureCanvas.width = cw;
        fxState.captureCanvas.height = ch;
        const g = fxState.captureCanvas.getContext('2d');
        g.drawImage(videoEl, 0, 0, cw, ch);
        fxState.outgoingMap[prevClip.id] = fxState.captureCanvas.toDataURL('image/jpeg', 0.7);
        return;
      } catch {}
    }
    if (prevClip.thumb_data_url) {
      fxState.outgoingMap[prevClip.id] = prevClip.thumb_data_url;
    }
  }

  function renderCatBar(container, cats, activeId, onPick) {
    if (!container) return;
    clearEl(container);
    cats.forEach((cat) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = cat.id === activeId ? 'tl-filter-chip active' : 'tl-filter-chip';
      b.textContent = isEn() ? (cat.label_en || cat.label) : cat.label;
      b.addEventListener('click', () => onPick(cat.id));
      container.appendChild(b);
    });
  }

  function renderTransitionsBin() {
    const catBar = $('tl-tr-cat-bar');
    const grid = $('tl-transitions-bin');
    if (!grid) return;
    renderCatBar(catBar, fxState.trCats, fxState.activeTrCat, (cid) => {
      fxState.activeTrCat = cid;
      renderTransitionsBin();
    });
    clearEl(grid);
    const items = fxState.activeTrCat === 'all'
      ? fxState.transitions
      : fxState.transitions.filter((t) => t.category === fxState.activeTrCat);
    items.forEach((tr) => {
      const card = document.createElement('div');
      card.draggable = true;
      card.className = fxState.lastTrId === tr.id ? 'tl-tr-card is-active' : 'tl-tr-card';
      card.title = isEn()
        ? 'Click to apply to selected seam, or drag between Video & Photo clips'
        : 'Seçili araya uygulamak için tıklayın veya Video ↔ Fotoğraf arasına sürükleyin';
      card.addEventListener('dragstart', (ev) => {
        ev.stopPropagation();
        try {
          ev.dataTransfer.setData('application/x-studio01-transition', JSON.stringify({
            id: tr.id,
            dur: fxState.defaultTrDur,
          }));
          ev.dataTransfer.effectAllowed = 'copy';
        } catch {}
      });
      card.addEventListener('click', () => {
        const cid = resolveTargetClipId(true);
        fxState.lastTrId = tr.id;
        if (!cid) {
          toast(isEn() ? 'Add clips to the timeline first.' : 'Önce zaman çizelgesine klip veya fotoğraf ekleyin.', 'info');
          renderTransitionsBin();
          return;
        }
        if (applyTransitionToClip(cid, tr.id, fxState.defaultTrDur)) {
          toast(
            isEn() ? `Transition set: ${tr.label_en}` : `Geçiş uygulandı: ${tr.label}`,
            'ok'
          );
          renderTransitionsBin();
        }
      });

      const icon = document.createElement('span');
      icon.className = 'tl-tr-icon';
      icon.textContent = tr.icon || '◐';
      const lbl = document.createElement('span');
      lbl.className = 'truncate';
      lbl.textContent = isEn() ? (tr.label_en || tr.label) : tr.label;
      card.appendChild(icon);
      card.appendChild(lbl);
      grid.appendChild(card);
    });
    const pro = P();
    if (pro && pro.state.tlBinTab === 'transitions' && $('tl-bin-count')) {
      $('tl-bin-count').textContent = String(items.length);
    }
  }

  function renderEffectsBin() {
    const catBar = $('tl-fx-cat-bar');
    const grid = $('tl-effects-bin');
    if (!grid) return;
    renderCatBar(catBar, fxState.fxCats, fxState.activeFxCat, (cid) => {
      fxState.activeFxCat = cid;
      renderEffectsBin();
    });
    clearEl(grid);
    const items = fxState.activeFxCat === 'all'
      ? fxState.effects
      : fxState.effects.filter((e) => e.category === fxState.activeFxCat || e.id === 'none');
    items.forEach((fx) => {
      const card = document.createElement('div');
      card.draggable = true;
      card.className = fxState.lastFxId === fx.id ? 'tl-fx-card is-active' : 'tl-fx-card';
      card.title = isEn() ? fx.desc_en : fx.desc_tr;
      card.addEventListener('dragstart', (ev) => {
        ev.stopPropagation();
        try {
          ev.dataTransfer.setData('application/x-studio01-effect', JSON.stringify({
            id: fx.id,
            intensity: fxState.defaultFxInt,
          }));
          ev.dataTransfer.effectAllowed = 'copy';
        } catch {}
      });
      card.addEventListener('click', () => {
        const cid = resolveTargetClipId(false);
        fxState.lastFxId = fx.id;
        if (!cid) {
          toast(isEn() ? 'Add clips to the timeline first.' : 'Önce zaman çizelgesine klip veya fotoğraf ekleyin.', 'info');
          renderEffectsBin();
          return;
        }
        if (applyEffectToClip(cid, fx.id, fxState.defaultFxInt)) {
          toast(
            fx.id === 'none'
              ? (isEn() ? 'Effect removed from clip.' : 'Klip efekti kaldırıldı.')
              : (isEn() ? `Effect applied: ${fx.label_en}` : `Efekt uygulandı: ${fx.label}`),
            'ok'
          );
          renderEffectsBin();
        }
      });

      const badge = document.createElement('span');
      badge.className = `tl-fx-mini-badge fx-${fx.id}`;
      badge.textContent = fx.badge || 'FX';
      const lbl = document.createElement('span');
      lbl.className = 'truncate';
      lbl.textContent = isEn() ? (fx.label_en || fx.label) : fx.label;
      card.appendChild(badge);
      card.appendChild(lbl);
      grid.appendChild(card);
    });
    const pro = P();
    if (pro && pro.state.tlBinTab === 'effects' && $('tl-bin-count')) {
      $('tl-bin-count').textContent = String(items.length);
    }
  }

  function applyLivePreview(ph, activeClip, activeIdx, localSec, dur) {
    const outImg = $('tl-trans-out');
    const fxOv = $('tl-fx-overlay');
    const outFilters = [];
    const outTransforms = [];
    let outOpacity = null;
    let outClipPath = '';

    if (fxOv) {
      fxOv.className = 'pointer-events-none';
      fxOv.style.cssText = '';
    }

    if (activeClip) {
      const fxId = String(activeClip.effect_preset || 'none').toLowerCase();
      const k = activeClip.effect_intensity !== undefined
        ? Math.max(0.1, Math.min(1.0, Number(activeClip.effect_intensity)))
        : 0.7;
      if (fxId === 'letterbox' && fxOv) {
        const pct = (7 + 8 * k).toFixed(1);
        fxOv.classList.add('fx-ov-letterbox');
        fxOv.style.setProperty('--lb-pct', `${pct}%`);
      } else if (fxId === 'film_grain' && fxOv) {
        fxOv.classList.add('fx-ov-grain');
        fxOv.style.opacity = (0.14 + 0.24 * k).toFixed(2);
      } else if (fxId === 'sepia_old') {
        outFilters.push(`sepia(${(0.55 + 0.4 * k).toFixed(2)})`, 'contrast(1.08)');
        if (fxOv) {
          fxOv.classList.add('fx-ov-vignette', 'fx-ov-grain');
          fxOv.style.opacity = (0.35 + 0.45 * k).toFixed(2);
        }
      } else if (fxId === 'dream_glow') {
        outFilters.push(`brightness(${(1.04 + 0.08 * k).toFixed(2)})`, `saturate(${(1.1 + 0.2 * k).toFixed(2)})`, `contrast(0.96)`);
        if (fxOv) fxOv.classList.add('fx-ov-glow');
      } else if (fxId === 'soft_vignette' && fxOv) {
        fxOv.classList.add('fx-ov-vignette');
        fxOv.style.opacity = (0.4 + 0.55 * k).toFixed(2);
      } else if (fxId === 'rgb_split') {
        const px = Math.round(1 + 4 * k);
        outFilters.push(`drop-shadow(${px}px 0 0 rgba(255,40,80,0.45))`, `drop-shadow(-${px}px 0 0 rgba(0,220,255,0.45))`);
      } else if (fxId === 'vhs_retro') {
        outFilters.push('contrast(0.95)', 'saturate(0.82)', 'brightness(1.03)');
        if (fxOv) fxOv.classList.add('fx-ov-vhs');
      } else if (fxId === 'pixel_art') {
        outFilters.push(`contrast(${(1.12 + 0.2 * k).toFixed(2)})`);
      } else if (fxId === 'camera_shake') {
        const ax = Math.sin(ph * 22) * (1.2 + 2.8 * k);
        const ay = Math.cos(ph * 17) * (0.9 + 2.1 * k);
        outTransforms.push(`scale(${(1.04 + 0.04 * k).toFixed(3)})`, `translate(${ax.toFixed(1)}%, ${ay.toFixed(1)}%)`);
      } else if (fxId === 'flash_pulse') {
        const fd = Math.min(dur * 0.45, 0.18 + 0.52 * k);
        if (localSec < fd && fxOv) {
          const alpha = Math.max(0, 1 - localSec / Math.max(0.05, fd));
          fxOv.style.background = `rgba(255,255,255,${alpha.toFixed(2)})`;
        }
      } else if (fxId === 'beat_pulse') {
        const b = 1 + (0.1 + 0.24 * k) * Math.sin(ph * 7);
        outFilters.push(`brightness(${b.toFixed(2)})`);
      } else if (fxId === 'breath_vignette' && fxOv) {
        fxOv.classList.add('fx-ov-vignette');
        fxOv.style.opacity = (0.35 + (0.35 + 0.25 * k) * (0.5 + 0.5 * Math.sin(ph * 4.5))).toFixed(2);
      } else if (fxId === 'cyber_neon') {
        outFilters.push(`contrast(${(1.16 + 0.2 * k).toFixed(2)})`, `saturate(${(1.3 + 0.5 * k).toFixed(2)})`, 'hue-rotate(-14deg)');
      } else if (fxId === 'sketch_edge') {
        outFilters.push('contrast(1.65)', 'grayscale(0.55)', 'brightness(1.06)');
      } else if (fxId === 'negative') {
        outFilters.push('invert(1)');
      } else if (fxId === 'thermal') {
        outFilters.push(`hue-rotate(${Math.round(120 + 55 * k)}deg)`, 'saturate(1.9)', 'contrast(1.25)');
      }
    }

    // Live Seam Transition Preview (Video ↔ Photo / Video ↔ Video / Photo ↔ Photo)
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    const prevClip = activeIdx > 0 ? clips[activeIdx - 1] : null;
    const prevTr = prevClip ? String(prevClip.transition || 'cut').toLowerCase() : 'cut';
    const tdur = prevClip ? Math.max(0.15, Math.min(2.0, Number(prevClip.transition_dur) || 0.5)) : 0;

    if (!outImg || !prevClip || prevTr === 'cut' || localSec < 0 || localSec > tdur) {
      if (outImg) {
        outImg.classList.add('hidden');
        outImg.style.cssText = '';
      }
      return { filters: outFilters, transforms: outTransforms, opacity: outOpacity, clipPath: outClipPath };
    }

    const p = Math.max(0, Math.min(1, localSec / tdur));
    const prevSrc = fxState.outgoingMap[prevClip.id] || prevClip.image_url || prevClip.thumb_data_url || '';
    const meta = getTransitionMeta(prevTr);
    const kind = meta ? meta.preview_kind : 'fade';

    if (prevSrc) {
      if (outImg.getAttribute('src') !== prevSrc) outImg.src = prevSrc;
      outImg.classList.remove('hidden');
      outImg.style.opacity = '1';
      outImg.style.transform = '';
      outImg.style.clipPath = '';
      outImg.style.filter = '';
    } else {
      outImg.classList.add('hidden');
    }

    if (kind === 'dip_black' || kind === 'dip_white' || kind === 'dip_gray') {
      const dipCol = kind === 'dip_white' ? '#ffffff' : (kind === 'dip_gray' ? '#6b7280' : '#000000');
      if (p < 0.5) {
        outImg.style.opacity = '1';
        outOpacity = 0;
        if (fxOv) fxOv.style.background = `${dipCol}${Math.round(p * 2 * 255).toString(16).padStart(2, '0')}`;
      } else {
        outImg.classList.add('hidden');
        outOpacity = 1;
        if (fxOv) fxOv.style.background = `${dipCol}${Math.round((1 - p) * 2 * 255).toString(16).padStart(2, '0')}`;
      }
    } else if (kind === 'slide_l') {
      outImg.style.transform = `translateX(${(-p * 100).toFixed(1)}%)`;
      outTransforms.push(`translateX(${((1 - p) * 100).toFixed(1)}%)`);
    } else if (kind === 'slide_r') {
      outImg.style.transform = `translateX(${(p * 100).toFixed(1)}%)`;
      outTransforms.push(`translateX(${(-(1 - p) * 100).toFixed(1)}%)`);
    } else if (kind === 'slide_u') {
      outImg.style.transform = `translateY(${(-p * 100).toFixed(1)}%)`;
      outTransforms.push(`translateY(${((1 - p) * 100).toFixed(1)}%)`);
    } else if (kind === 'slide_d') {
      outImg.style.transform = `translateY(${(p * 100).toFixed(1)}%)`;
      outTransforms.push(`translateY(${(-(1 - p) * 100).toFixed(1)}%)`);
    } else if (kind === 'cover_l') {
      outTransforms.push(`translateX(${((1 - p) * 100).toFixed(1)}%)`);
    } else if (kind === 'wipe_l' || kind === 'wind_l' || kind === 'slice') {
      outClipPath = `inset(0 0 0 ${((1 - p) * 100).toFixed(1)}%)`;
    } else if (kind === 'wipe_r' || kind === 'wind_r') {
      outClipPath = `inset(0 ${((1 - p) * 100).toFixed(1)}% 0 0)`;
    } else if (kind === 'wipe_u') {
      outClipPath = `inset(${((1 - p) * 100).toFixed(1)}% 0 0 0)`;
    } else if (kind === 'wipe_d') {
      outClipPath = `inset(0 0 ${((1 - p) * 100).toFixed(1)}% 0)`;
    } else if (kind === 'curtain_h') {
      const m = ((1 - p) * 50).toFixed(1);
      outClipPath = `inset(0 ${m}% 0 ${m}%)`;
    } else if (kind === 'curtain_v') {
      const m = ((1 - p) * 50).toFixed(1);
      outClipPath = `inset(${m}% 0 ${m}% 0)`;
    } else if (kind === 'circle_open' || kind === 'radial') {
      outClipPath = `circle(${(p * 76).toFixed(1)}% at 50% 50%)`;
    } else if (kind === 'circle_close') {
      outImg.style.clipPath = `circle(${((1 - p) * 76).toFixed(1)}% at 50% 50%)`;
      outImg.style.zIndex = '4';
    } else if (kind === 'rect' || kind === 'diag') {
      const m = ((1 - p) * 50).toFixed(1);
      outClipPath = `inset(${m}% ${m}% ${m}% ${m}%)`;
    } else if (kind === 'zoom') {
      outImg.style.opacity = (1 - p).toFixed(2);
      outImg.style.transform = `scale(${(1 + 0.35 * p).toFixed(3)})`;
      outOpacity = p;
      outTransforms.push(`scale(${(1.28 - 0.28 * p).toFixed(3)})`);
    } else if (kind === 'squeeze') {
      outImg.style.transform = `scaleX(${Math.max(0.02, 1 - p).toFixed(3)})`;
      outTransforms.push(`scaleX(${Math.max(0.02, p).toFixed(3)})`);
    } else if (kind === 'blur') {
      const bl = Math.sin(p * Math.PI) * 12;
      outImg.style.opacity = (1 - p).toFixed(2);
      outImg.style.filter = `blur(${bl.toFixed(1)}px)`;
      outFilters.push(`blur(${bl.toFixed(1)}px)`);
      outOpacity = p;
    } else if (kind === 'pixel') {
      outImg.style.opacity = (1 - p).toFixed(2);
      outOpacity = p;
      const bl = Math.sin(p * Math.PI) * 6;
      outFilters.push(`blur(${bl.toFixed(1)}px)`, 'contrast(1.35)');
    } else {
      // Cross fade / dissolve
      outImg.style.opacity = (1 - p).toFixed(2);
      outOpacity = p;
    }

    return { filters: outFilters, transforms: outTransforms, opacity: outOpacity, clipPath: outClipPath };
  }

  function bindEvents() {
    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };
    on('btn-tl-bin-transitions', 'click', () => {
      const pro = P();
      if (pro && typeof pro.switchBinTab === 'function') pro.switchBinTab('transitions');
      renderTransitionsBin();
    });
    on('btn-tl-bin-effects', 'click', () => {
      const pro = P();
      if (pro && typeof pro.switchBinTab === 'function') pro.switchBinTab('effects');
      renderEffectsBin();
    });
    on('tl-tr-default-dur', 'input', () => {
      const v = parseFloat($('tl-tr-default-dur').value) || 0.6;
      fxState.defaultTrDur = v;
      if ($('tl-tr-default-dur-val')) $('tl-tr-default-dur-val').textContent = `${v.toFixed(1)}s`;
    });
    on('btn-tl-tr-apply-all', 'click', () => applyTransitionAll(fxState.lastTrId, fxState.defaultTrDur));
    on('tl-fx-default-int', 'input', () => {
      const v = (parseFloat($('tl-fx-default-int').value) || 70) / 100;
      fxState.defaultFxInt = v;
      if ($('tl-fx-default-int-val')) $('tl-fx-default-int-val').textContent = `${Math.round(v * 100)}%`;
    });
    on('btn-tl-fx-apply-all', 'click', () => applyEffectAll(fxState.lastFxId, fxState.defaultFxInt));
    on('btn-tl-fx-clear-all', 'click', () => applyEffectAll('none', fxState.defaultFxInt));

    renderTransitionsBin();
    renderEffectsBin();
  }

  window.StudioTimelineEffects = {
    getTransitions: () => fxState.transitions,
    getTransitionCats: () => fxState.trCats,
    getEffects: () => fxState.effects,
    getEffectCats: () => fxState.fxCats,
    getTransitionMeta,
    getEffectMeta,
    getCount: (kind) => (kind === 'effects' ? fxState.effects.length : fxState.transitions.length),
    seamPairLabel,
    trLabel,
    applyTransitionToClip,
    applyTransitionAll,
    applyEffectToClip,
    applyEffectAll,
    previewTransitionSeam,
    captureOutgoing,
    applyLivePreview,
    renderTransitionsBin,
    renderEffectsBin,
    onLanguageChange() {
      renderTransitionsBin();
      renderEffectsBin();
    },
    setPresets(presets) {
      if (!presets) return;
      if (Array.isArray(presets.transitions) && presets.transitions.length) fxState.transitions = presets.transitions;
      if (Array.isArray(presets.transition_categories) && presets.transition_categories.length) fxState.trCats = presets.transition_categories;
      if (Array.isArray(presets.effects) && presets.effects.length) fxState.effects = presets.effects;
      if (Array.isArray(presets.effect_categories) && presets.effect_categories.length) fxState.fxCats = presets.effect_categories;
      renderTransitionsBin();
      renderEffectsBin();
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
