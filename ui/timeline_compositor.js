/* Prometheus MOD-02T CapCut-Grade A/B Dual-Deck Seamless GPU Compositor (classic script for file:// WebView2) */
(function () {
  'use strict';

  const comp = {
    activeSlot: 0,
    standalone: false,
    decks: [
      { slot: 0, clipId: '', mediaType: '', url: '', cueTime: 0 },
      { slot: 1, clipId: '', mediaType: '', url: '', cueTime: 0 },
    ],
    lastPh: 0,
    lastPlaying: false,
    previewWaitTimer: 0,
  };

  function $(id) {
    return document.getElementById(id);
  }

  function P() {
    return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
  }

  function I() {
    return window.StudioTimelineInspector || null;
  }

  function FX() {
    return window.StudioTimelineEffects || null;
  }

  function C() {
    return window.StudioTimelineCapCut || null;
  }

  function getDeckEls(slot) {
    if (slot === 0) {
      return {
        wrap: $('tl-deck-0'),
        video: $('tl-preview-video'),
        img: $('tl-preview-image'),
      };
    }
    return {
      wrap: $('tl-deck-1'),
      video: $('tl-preview-video-b'),
      img: $('tl-preview-image-b'),
    };
  }

  function clipDur(c) {
    const span = Math.max(0.25, (Number(c.end_sec) || Number(c.src_duration) || 5) - (Number(c.start_sec) || 0));
    return span / Math.max(0.25, Number(c.speed) || 1);
  }

  function clipUrlOf(c) {
    if (!c) return '';
    return c.media_type === 'image' ? (c.image_url || c.thumb_data_url || '') : (c.video_url || '');
  }

  function syncAspect() {
    const frame = $('tl-preview-frame');
    const pro = P();
    if (!frame || !pro) return;
    const ar = pro.state.tlAspect || '16:9';
    frame.classList.remove('ar-16-9', 'ar-9-16', 'ar-1-1');
    if (ar === '9:16') frame.classList.add('ar-9-16');
    else if (ar === '1:1') frame.classList.add('ar-1-1');
    else frame.classList.add('ar-16-9');
  }

  function resetDeckStyle(wrap, zIndex, opacity) {
    if (!wrap) return;
    wrap.style.transform = '';
    wrap.style.clipPath = '';
    wrap.style.filter = '';
    wrap.style.opacity = opacity !== undefined ? String(opacity) : '';
    wrap.style.zIndex = zIndex !== undefined ? String(zIndex) : '';
    wrap.classList.remove('is-standalone');
  }

  function clearDipOverlay() {
    const dip = $('tl-dip-overlay');
    if (dip) {
      dip.style.opacity = '0';
      dip.style.background = 'transparent';
    }
  }

  function showStagePreview(filename) {
    const wrap = $('tl-preview-wrap');
    const em = $('tl-preview-empty');
    if (wrap) { wrap.classList.remove('hidden'); wrap.classList.add('flex'); }
    if (em) { em.classList.add('hidden'); em.classList.remove('flex'); }
    if (filename && $('tl-stage-filename')) $('tl-stage-filename').textContent = filename;
  }

  function updateMonitorHud(text, playing, isTransition) {
    const hud = $('tl-monitor-hud');
    const txt = $('tl-hud-text');
    const frame = $('tl-preview-frame');
    if (hud) {
      hud.classList.toggle('is-playing', Boolean(playing));
      hud.classList.toggle('is-transition', Boolean(isTransition));
    }
    if (txt && text) txt.textContent = text;
    if (frame) frame.classList.toggle('is-paused', !playing && !comp.standalone);
  }

  function prepareDeck(slot, clip, srcTime, playing, vol, spd, forceSeek) {
    const d = comp.decks[slot];
    const els = getDeckEls(slot);
    if (!els.wrap || !els.video || !els.img) return;
    if (!clip) {
      if (!els.video.paused) {
        try { els.video.pause(); } catch {}
      }
      els.video.classList.add('hidden');
      els.img.classList.add('hidden');
      d.clipId = '';
      return;
    }

    const isImg = clip.media_type === 'image';
    const wantUrl = clipUrlOf(clip);
    d.clipId = clip.id;
    d.mediaType = isImg ? 'image' : 'video';

    if (isImg) {
      if (!els.video.paused) {
        try { els.video.pause(); } catch {}
      }
      els.video.classList.add('hidden');
      els.img.classList.remove('hidden');
      if (wantUrl && d.url !== wantUrl) {
        d.url = wantUrl;
        els.img.src = wantUrl;
      }
      return;
    }

    // Video clip mode
    els.img.classList.add('hidden');
    els.video.classList.remove('hidden');
    const safeSpd = Math.max(0.25, Math.min(4.0, Number(spd) || 1));
    const safeVol = Math.max(0, Math.min(1, Number(vol) || 0));

    if (d.url !== wantUrl) {
      d.url = wantUrl;
      d.cueTime = Math.max(0, srcTime);
      els.video.preload = 'auto';
      els.video.muted = safeVol <= 0.004;
      els.video.volume = safeVol;
      els.video.playbackRate = safeSpd;
      els.video.src = wantUrl;
      els.video.onloadedmetadata = () => {
        const clamped = Math.min(Math.max(0, d.cueTime), Math.max(0, (els.video.duration || d.cueTime) - 0.04));
        try { els.video.currentTime = clamped; } catch {}
        if (playing && comp.lastPlaying && !comp.standalone) {
          els.video.play().catch(() => {});
        }
      };
      try { els.video.load(); } catch {}
      return;
    }

    d.cueTime = Math.max(0, srcTime);
    if (Math.abs((els.video.playbackRate || 1) - safeSpd) > 0.01) els.video.playbackRate = safeSpd;
    els.video.muted = safeVol <= 0.004;
    if (Math.abs((els.video.volume || 0) - safeVol) > 0.01) els.video.volume = safeVol;

    const driftThreshold = playing ? 0.32 : 0.06;
    if (els.video.readyState >= 1) {
      const targetT = Math.min(Math.max(0, srcTime), Math.max(0, (els.video.duration || srcTime) - 0.04));
      if (forceSeek || Math.abs((els.video.currentTime || 0) - targetT) > driftThreshold) {
        try { els.video.currentTime = targetT; } catch {}
      }
    }
    if (playing) {
      if (els.video.paused && !els.video.ended) els.video.play().catch(() => {});
    } else if (!els.video.paused) {
      try { els.video.pause(); } catch {}
    }
  }

  function computeTimelineWindow(clips, ph) {
    if (!clips || !clips.length) return null;
    const metas = [];
    let cursor = 0;
    for (let i = 0; i < clips.length; i++) {
      const dur = clipDur(clips[i]);
      metas.push({ idx: i, clip: clips[i], startAt: cursor, endAt: cursor + dur, dur });
      cursor += dur;
    }

    // Check overlap transition windows around every non-cut seam
    for (let i = 0; i < metas.length - 1; i++) {
      const a = metas[i];
      const b = metas[i + 1];
      const trId = String(a.clip.transition || 'cut').toLowerCase();
      if (!trId || trId === 'cut') continue;
      const rawTd = Math.max(0.15, Math.min(2.0, Number(a.clip.transition_dur) || 0.5));
      const tdur = Math.min(rawTd, a.dur * 0.45, b.dur * 0.45);
      const seam = a.endAt;
      const winStart = seam - tdur * 0.5;
      const winEnd = seam + tdur * 0.5;
      if (ph >= winStart && ph <= winEnd && tdur >= 0.12) {
        const p = Math.max(0, Math.min(1, (ph - winStart) / tdur));
        return {
          mode: 'transition',
          transitionId: trId,
          tdur,
          p,
          idxA: a.idx,
          clipA: a.clip,
          localA: Math.max(0, ph - a.startAt),
          durA: a.dur,
          idxB: b.idx,
          clipB: b.clip,
          localB: Math.max(0, ph - winStart),
          durB: b.dur,
        };
      }
    }

    // Single clip window
    for (let i = 0; i < metas.length; i++) {
      const m = metas[i];
      if (ph >= m.startAt && ph <= m.endAt + (i === metas.length - 1 ? 0.06 : 0)) {
        return {
          mode: 'single',
          idxA: m.idx,
          clipA: m.clip,
          localA: Math.max(0, Math.min(m.dur, ph - m.startAt)),
          durA: m.dur,
          nextIdx: i + 1 < metas.length ? i + 1 : -1,
          nextClip: i + 1 < metas.length ? metas[i + 1].clip : null,
        };
      }
    }
    const last = metas[metas.length - 1];
    return {
      mode: 'single',
      idxA: last.idx,
      clipA: last.clip,
      localA: last.dur,
      durA: last.dur,
      nextIdx: -1,
      nextClip: null,
    };
  }

  function applyMediaStyle(slot, clip, localSec, dur, ph, isPrimaryOverlay) {
    const els = getDeckEls(slot);
    if (!els.video || !els.img || !clip) return;
    const mediaEl = clip.media_type === 'image' ? els.img : els.video;
    const prog = Math.max(0, Math.min(1, localSec / Math.max(0.25, dur)));
    if (I() && typeof I().styleClipMedia === 'function') {
      I().styleClipMedia(mediaEl, clip, prog, ph, localSec, dur, isPrimaryOverlay);
    }
  }

  function applyDeckTransition(outSlot, inSlot, transitionId, p) {
    const outWrap = getDeckEls(outSlot).wrap;
    const inWrap = getDeckEls(inSlot).wrap;
    const dip = $('tl-dip-overlay');
    if (!outWrap || !inWrap) return;
    clearDipOverlay();

    const meta = FX() ? FX().getTransitionMeta(transitionId) : { preview_kind: 'fade' };
    const kind = meta ? meta.preview_kind : 'fade';
    const e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;

    resetDeckStyle(outWrap, 3, 1);
    resetDeckStyle(inWrap, 4, 1);

    if (kind === 'dip_black' || kind === 'dip_white' || kind === 'dip_gray') {
      const col = kind === 'dip_white' ? '#ffffff' : (kind === 'dip_gray' ? '#6b7280' : '#000000');
      if (p < 0.5) {
        outWrap.style.opacity = '1';
        outWrap.style.zIndex = '4';
        inWrap.style.opacity = '0';
        inWrap.style.zIndex = '2';
        if (dip) { dip.style.background = col; dip.style.opacity = (p * 2).toFixed(3); }
      } else {
        outWrap.style.opacity = '0';
        outWrap.style.zIndex = '2';
        inWrap.style.opacity = '1';
        inWrap.style.zIndex = '4';
        if (dip) { dip.style.background = col; dip.style.opacity = ((1 - p) * 2).toFixed(3); }
      }
      return;
    }

    if (kind === 'slide_l') {
      outWrap.style.transform = `translate3d(${(-e * 100).toFixed(2)}%, 0, 0)`;
      inWrap.style.transform = `translate3d(${((1 - e) * 100).toFixed(2)}%, 0, 0)`;
    } else if (kind === 'slide_r') {
      outWrap.style.transform = `translate3d(${(e * 100).toFixed(2)}%, 0, 0)`;
      inWrap.style.transform = `translate3d(${(-(1 - e) * 100).toFixed(2)}%, 0, 0)`;
    } else if (kind === 'slide_u') {
      outWrap.style.transform = `translate3d(0, ${(-e * 100).toFixed(2)}%, 0)`;
      inWrap.style.transform = `translate3d(0, ${((1 - e) * 100).toFixed(2)}%, 0)`;
    } else if (kind === 'slide_d') {
      outWrap.style.transform = `translate3d(0, ${(e * 100).toFixed(2)}%, 0)`;
      inWrap.style.transform = `translate3d(0, ${(-(1 - e) * 100).toFixed(2)}%, 0)`;
    } else if (kind === 'cover_l') {
      inWrap.style.transform = `translate3d(${((1 - e) * 100).toFixed(2)}%, 0, 0)`;
    } else if (kind === 'wipe_l' || kind === 'wind_l' || kind === 'slice') {
      inWrap.style.clipPath = `inset(0 0 0 ${((1 - e) * 100).toFixed(2)}%)`;
    } else if (kind === 'wipe_r' || kind === 'wind_r') {
      inWrap.style.clipPath = `inset(0 ${((1 - e) * 100).toFixed(2)}% 0 0)`;
    } else if (kind === 'wipe_u') {
      inWrap.style.clipPath = `inset(${((1 - e) * 100).toFixed(2)}% 0 0 0)`;
    } else if (kind === 'wipe_d') {
      inWrap.style.clipPath = `inset(0 0 ${((1 - e) * 100).toFixed(2)}% 0)`;
    } else if (kind === 'curtain_h') {
      const m = ((1 - e) * 50).toFixed(2);
      inWrap.style.clipPath = `inset(0 ${m}% 0 ${m}%)`;
    } else if (kind === 'curtain_v') {
      const m = ((1 - e) * 50).toFixed(2);
      inWrap.style.clipPath = `inset(${m}% 0 ${m}% 0)`;
    } else if (kind === 'circle_open' || kind === 'radial') {
      inWrap.style.clipPath = `circle(${(e * 78).toFixed(2)}% at 50% 50%)`;
    } else if (kind === 'circle_close') {
      outWrap.style.zIndex = '4';
      inWrap.style.zIndex = '3';
      outWrap.style.clipPath = `circle(${((1 - e) * 78).toFixed(2)}% at 50% 50%)`;
    } else if (kind === 'rect' || kind === 'diag') {
      const m = ((1 - e) * 50).toFixed(2);
      inWrap.style.clipPath = `inset(${m}% ${m}% ${m}% ${m}%)`;
    } else if (kind === 'zoom') {
      outWrap.style.opacity = (1 - e).toFixed(3);
      outWrap.style.transform = `scale(${(1 + 0.34 * e).toFixed(3)})`;
      inWrap.style.opacity = e.toFixed(3);
      inWrap.style.transform = `scale(${(0.82 + 0.18 * e).toFixed(3)})`;
    } else if (kind === 'squeeze') {
      outWrap.style.transform = `scaleX(${Math.max(0.01, 1 - e).toFixed(3)})`;
      inWrap.style.transform = `scaleX(${Math.max(0.01, e).toFixed(3)})`;
    } else if (kind === 'blur' || kind === 'pixel') {
      const bl = Math.sin(e * Math.PI) * (kind === 'pixel' ? 7 : 12);
      outWrap.style.opacity = (1 - e).toFixed(3);
      outWrap.style.filter = `blur(${bl.toFixed(1)}px)`;
      inWrap.style.opacity = e.toFixed(3);
      inWrap.style.filter = `blur(${bl.toFixed(1)}px)`;
    } else {
      // Smooth cross-fade / dissolve
      outWrap.style.opacity = (1 - e).toFixed(3);
      inWrap.style.opacity = e.toFixed(3);
    }
  }

  function exitStandalone() {
    if (!comp.standalone) return;
    comp.standalone = false;
    const frame = $('tl-preview-frame');
    if (frame) frame.classList.remove('is-standalone');
    const v0 = $('tl-preview-video');
    if (v0) v0.removeAttribute('controls');
  }

  function sync(ph, playing, forceSeek) {
    const pro = P();
    if (!pro) return null;
    comp.lastPh = Number(ph) || 0;
    comp.lastPlaying = Boolean(playing);
    syncAspect();

    const clips = pro.state.tlClips || [];
    if (!clips.length) return null;
    exitStandalone();

    const win = computeTimelineWindow(clips, comp.lastPh);
    if (!win) return null;

    if (win.mode === 'single') {
      clearDipOverlay();
      const clipA = win.clipA;
      // Zero-reload instant swap when the standby deck already holds clipA!
      if (comp.decks[1 - comp.activeSlot].clipId === clipA.id && comp.decks[comp.activeSlot].clipId !== clipA.id) {
        comp.activeSlot = 1 - comp.activeSlot;
      }
      const act = comp.activeSlot;
      const stb = 1 - act;
      const spdA = Math.max(0.25, Math.min(4.0, Number(clipA.speed) || 1));
      const srcA = (Number(clipA.start_sec) || 0) + win.localA * spdA;
      const volA = clipA.muted ? 0 : Math.min(1, clipA.volume !== undefined ? Number(clipA.volume) : 1);

      prepareDeck(act, clipA, srcA, Boolean(playing), volA, spdA, Boolean(forceSeek));
      resetDeckStyle(getDeckEls(act).wrap, 3, 1);
      getDeckEls(act).wrap.classList.add('is-active');
      applyMediaStyle(act, clipA, win.localA, win.durA, comp.lastPh, true);

      const frame = $('tl-preview-frame');
      if (frame) frame.style.backgroundColor = clipA.bg_color || '#111111';
      const cName = clipA.filename || (clipA.media_type === 'image' ? 'photo.png' : 'clip.mp4');
      showStagePreview(cName);
      updateMonitorHud(`${playing ? '▶' : '❚❚'} ${cName}`, Boolean(playing), false);

      // Pre-cue NEXT clip silently in background on standby deck for zero-stutter transition/cut!
      const stbWrap = getDeckEls(stb).wrap;
      if (stbWrap) {
        stbWrap.classList.remove('is-active');
        resetDeckStyle(stbWrap, 1, 0);
      }
      if (win.nextClip) {
        const nextSrc = Number(win.nextClip.start_sec) || 0;
        const nextSpd = Math.max(0.25, Math.min(4.0, Number(win.nextClip.speed) || 1));
        prepareDeck(stb, win.nextClip, nextSrc, false, 0, nextSpd, false);
      } else {
        prepareDeck(stb, null, 0, false, 0, 1, false);
      }
      return win;
    }

    // Dual-deck LIVE transition window!
    let outSlot = comp.activeSlot;
    if (comp.decks[1 - comp.activeSlot].clipId === win.clipA.id && comp.decks[comp.activeSlot].clipId !== win.clipA.id) {
      outSlot = 1 - comp.activeSlot;
    }
    const inSlot = 1 - outSlot;
    comp.activeSlot = outSlot;

    const e = win.p < 0.5 ? 2 * win.p * win.p : 1 - Math.pow(-2 * win.p + 2, 2) / 2;
    const spdA = Math.max(0.25, Math.min(4.0, Number(win.clipA.speed) || 1));
    const spdB = Math.max(0.25, Math.min(4.0, Number(win.clipB.speed) || 1));
    const srcA = (Number(win.clipA.start_sec) || 0) + win.localA * spdA;
    const srcB = (Number(win.clipB.start_sec) || 0) + win.localB * spdB;
    const volA = (win.clipA.muted ? 0 : Math.min(1, win.clipA.volume !== undefined ? Number(win.clipA.volume) : 1)) * (1 - e);
    const volB = (win.clipB.muted ? 0 : Math.min(1, win.clipB.volume !== undefined ? Number(win.clipB.volume) : 1)) * e;

    prepareDeck(outSlot, win.clipA, srcA, Boolean(playing), volA, spdA, Boolean(forceSeek));
    prepareDeck(inSlot, win.clipB, srcB, Boolean(playing), volB, spdB, Boolean(forceSeek));

    applyMediaStyle(outSlot, win.clipA, win.localA, win.durA, comp.lastPh, win.p < 0.5);
    applyMediaStyle(inSlot, win.clipB, win.localB, win.durB, comp.lastPh, win.p >= 0.5);
    applyDeckTransition(outSlot, inSlot, win.transitionId, win.p);
    const trName = FX() && typeof FX().trLabel === 'function' ? FX().trLabel(win.transitionId) : win.transitionId;
    showStagePreview(`${win.clipA.filename || 'A'} → ${win.clipB.filename || 'B'}`);
    updateMonitorHud(`⇄ ${trName} · ${Math.round(win.p * 100)}%`, Boolean(playing), true);
    return win;
  }

  function refreshStyles(ph) {
    if (comp.standalone) return;
    const pro = P();
    if (!pro) return;
    const win = computeTimelineWindow(pro.state.tlClips || [], typeof ph === 'number' ? ph : comp.lastPh);
    if (!win) return;
    if (win.mode === 'single') {
      applyMediaStyle(comp.activeSlot, win.clipA, win.localA, win.durA, typeof ph === 'number' ? ph : comp.lastPh, true);
    } else {
      let outSlot = comp.activeSlot;
      if (comp.decks[1 - comp.activeSlot].clipId === win.clipA.id && comp.decks[comp.activeSlot].clipId !== win.clipA.id) {
        outSlot = 1 - comp.activeSlot;
      }
      applyMediaStyle(outSlot, win.clipA, win.localA, win.durA, typeof ph === 'number' ? ph : comp.lastPh, win.p < 0.5);
      applyMediaStyle(1 - outSlot, win.clipB, win.localB, win.durB, typeof ph === 'number' ? ph : comp.lastPh, win.p >= 0.5);
    }
  }

  function prepareSeamForPreview(clipId, onReady) {
    const pro = P();
    const clips = (pro && pro.state.tlClips) || [];
    const idx = clips.findIndex((c) => c.id === clipId);
    if (idx < 0 || idx >= clips.length - 1) return;
    const clipA = clips[idx];
    const clipB = clips[idx + 1];
    const durA = clipDur(clipA);
    const durB = clipDur(clipB);
    const rawTd = Math.max(0.15, Math.min(2.0, Number(clipA.transition_dur) || 0.5));
    const tdur = Math.min(rawTd, durA * 0.45, durB * 0.45);
    let seam = 0;
    for (let i = 0; i <= idx; i++) seam += clipDur(clips[i]);
    const startAt = Math.max(0, seam - tdur * 0.5 - 0.45);
    const localA = Math.max(0, startAt - (seam - durA));
    const spdA = Math.max(0.25, Math.min(4.0, Number(clipA.speed) || 1));

    exitStandalone();
    comp.activeSlot = 0;
    prepareDeck(0, clipA, (Number(clipA.start_sec) || 0) + localA * spdA, false, 1, spdA, true);
    prepareDeck(1, clipB, Number(clipB.start_sec) || 0, false, 0, Math.max(0.25, Number(clipB.speed) || 1), true);

    if (comp.previewWaitTimer) clearTimeout(comp.previewWaitTimer);
    let fired = false;
    const fire = () => {
      if (fired) return;
      fired = true;
      if (typeof onReady === 'function') onReady(startAt);
    };
    const waitCheck = () => {
      const v0 = getDeckEls(0).video;
      const v1 = getDeckEls(1).video;
      const okA = clipA.media_type === 'image' || (v0 && v0.readyState >= 2);
      const okB = clipB.media_type === 'image' || (v1 && v1.readyState >= 2);
      if (okA && okB) fire();
    };
    waitCheck();
    if (!fired) {
      comp.previewWaitTimer = setTimeout(fire, 240);
    }
  }

  function showStandalone(item) {
    if (!item || !item.video_url) return;
    if (C() && typeof C().isPlaying === 'function' && C().isPlaying()) {
      C().stopPlayback();
    }
    comp.standalone = true;
    const frame = $('tl-preview-frame');
    if (frame) frame.classList.add('is-standalone');
    clearDipOverlay();

    const d1 = getDeckEls(1);
    if (d1.video && !d1.video.paused) {
      try { d1.video.pause(); } catch {}
    }
    if (d1.wrap) {
      d1.wrap.classList.remove('is-active');
      resetDeckStyle(d1.wrap, 1, 0);
    }

    const d0 = getDeckEls(0);
    if (d0.img) d0.img.classList.add('hidden');
    if (d0.wrap) {
      resetDeckStyle(d0.wrap, 4, 1);
      d0.wrap.classList.add('is-standalone', 'is-active');
    }
    if (d0.video) {
      d0.video.classList.remove('hidden');
      d0.video.style.filter = '';
      d0.video.style.transform = '';
      d0.video.style.opacity = '1';
      d0.video.style.objectFit = 'contain';
      d0.video.setAttribute('controls', 'controls');
      d0.video.muted = false;
      d0.video.volume = 1;
      comp.decks[0].url = item.video_url;
      comp.decks[0].clipId = '';
      d0.video.src = item.video_url;
      d0.video.load();
      d0.video.play().catch(() => {});
    }
  }

  function pauseAll() {
    comp.lastPlaying = false;
    [0, 1].forEach((slot) => {
      const v = getDeckEls(slot).video;
      if (v && !v.paused) {
        try { v.pause(); } catch {}
      }
    });
  }

  function releaseAll() {
    pauseAll();
    clearDipOverlay();
    [0, 1].forEach((slot) => {
      const els = getDeckEls(slot);
      if (els.video) {
        els.video.onloadedmetadata = null;
        els.video.removeAttribute('src');
        try { els.video.load(); } catch {}
      }
      if (els.img) {
        els.img.classList.add('hidden');
        els.img.removeAttribute('src');
      }
      if (els.wrap) resetDeckStyle(els.wrap, slot === 0 ? 3 : 1, slot === 0 ? 1 : 0);
      comp.decks[slot].clipId = '';
      comp.decks[slot].url = '';
    });
    comp.standalone = false;
    comp.activeSlot = 0;
  }

  function bindEvents() {
    const frame = $('tl-preview-frame');
    if (frame) {
      frame.addEventListener('click', (ev) => {
        if (comp.standalone) return;
        if (ev.target.closest('button, input, select')) return;
        if (C() && typeof C().togglePlay === 'function') C().togglePlay();
      });
    }
    syncAspect();
  }

  window.StudioTimelineCompositor = {
    sync,
    syncAspect,
    refreshStyles,
    computeWindow: computeTimelineWindow,
    prepareSeamForPreview,
    showStandalone,
    pauseAll,
    releaseAll,
    isStandalone: () => comp.standalone,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
