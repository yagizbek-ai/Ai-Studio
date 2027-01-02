/* Prometheus MOD-02T Multi-Track V2+ Video & Photo Overlay (PiP) Engine */
(function () {
  'use strict';

  const stagePool = new Map(); // ovId -> { box, mediaEl, resizer, isVideo, url, pendingSeek, wantPlay }
  const FILTER_CSS = {
    none: '',
    cinematic: 'contrast(1.12) saturate(1.08) brightness(0.98) sepia(0.12)',
    warm: 'contrast(1.05) saturate(1.14) sepia(0.22)',
    cool: 'contrast(1.06) saturate(0.94) hue-rotate(10deg)',
    vintage: 'contrast(0.95) saturate(0.72) sepia(0.35)',
    bw: 'grayscale(1) contrast(1.18)',
    vivid: 'contrast(1.14) saturate(1.35) brightness(1.02)',
    noir: 'grayscale(1) contrast(1.42) brightness(0.92)',
    fade_film: 'contrast(0.88) saturate(0.84) brightness(1.06)',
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

  function FX() {
    return window.StudioTimelineEffects || null;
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

  function pushUndo() {
    if (C() && typeof C().pushUndo === 'function') C().pushUndo();
  }

  function overlayDuration(ov) {
    const spd = Math.max(0.25, Math.min(4.0, Number(ov.speed) || 1));
    const st = Number(ov.start_sec) || 0;
    const en = Number(ov.end_sec) || Number(ov.src_duration) || (ov.media_type === 'image' ? 4 : 5);
    return Math.max(0.2, (en - st) / spd);
  }

  function ensureList() {
    const pro = P();
    if (!pro) return [];
    if (!Array.isArray(pro.state.tlOverlays)) pro.state.tlOverlays = [];
    return pro.state.tlOverlays;
  }

  function addOverlay(item, explicitKind, offsetSec) {
    const pro = P();
    if (!pro || !item || !item.abs_path) return null;
    const list = ensureList();
    pushUndo();
    const isImg = explicitKind === 'image' || item.media_type === 'image' || /\.(png|jpe?g|webp)$/i.test(String(item.abs_path || item.filename || ''));
    const curPh = C() && typeof C().getPlayhead === 'function' ? C().getPlayhead() : 0;
    const off = offsetSec !== undefined && Number.isFinite(Number(offsetSec)) ? Math.max(0, Number(offsetSec)) : Math.max(0, curPh);
    const dur = isImg ? 4.0 : Math.max(0.5, Number(item.duration || 5));

    // Slight staggered placement so multiple overlays are immediately visible
    const shift = (list.length % 4) * 5;
    const ov = {
      id: `ov_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      media_type: isImg ? 'image' : 'video',
      video_path: item.abs_path,
      image_url: isImg ? (item.image_url || item.data_url || '') : '',
      video_url: isImg ? '' : (item.video_url || ''),
      thumb_data_url: item.thumb_data_url || item.image_url || item.data_url || '',
      filename: item.filename || (isImg ? 'overlay.png' : 'overlay.mp4'),
      src_duration: isImg ? 60 : dur,
      start_sec: 0,
      end_sec: Number(dur.toFixed(2)),
      offset_sec: Number(off.toFixed(2)),
      speed: 1.0,
      volume: isImg ? 0 : 0.85,
      muted: isImg,
      x_pct: Math.min(82, 50 + shift),
      y_pct: Math.min(82, 50 - shift),
      width_pct: isImg ? 34 : 40,
      height_pct: isImg ? 34 : 40,
      lock_aspect: true,
      opacity: 100,
      rotation: 0,
      flip_h: false,
      flip_v: false,
      border_radius: 4,
      fade_in: 0.2,
      fade_out: 0.2,
      filter_preset: 'none',
      effect_preset: 'none',
      effect_intensity: 0.7,
    };
    list.push(ov);
    pro.renderBoard();
    if (I()) I().select('overlay', ov.id);
    sync(curPh, C() ? C().isPlaying() : false, true);
    toast(
      isEn() ? `Added to V2+ overlay: ${ov.filename}` : `V2+ üst katmana eklendi: ${ov.filename}`,
      'ok'
    );
    return ov;
  }

  function promoteClipToOverlay(clipId) {
    const pro = P();
    if (!pro) return null;
    const clip = (pro.state.tlClips || []).find((c) => c.id === clipId);
    if (!clip) return null;
    return addOverlay(
      {
        abs_path: clip.video_path,
        media_type: clip.media_type,
        image_url: clip.image_url,
        video_url: clip.video_url,
        thumb_data_url: clip.thumb_data_url,
        filename: clip.filename,
        duration: Math.max(0.5, (Number(clip.end_sec) || Number(clip.src_duration) || 4) - (Number(clip.start_sec) || 0)),
      },
      clip.media_type,
      C() ? C().getPlayhead() : 0
    );
  }

  function splitOverlay(id, ph) {
    const pro = P();
    const list = ensureList();
    const idx = list.findIndex((o) => o.id === id);
    if (idx < 0) return false;
    const ov = list[idx];
    const spd = Math.max(0.25, Number(ov.speed) || 1);
    const effDur = overlayDuration(ov);
    const local = ph - (Number(ov.offset_sec) || 0);
    if (local <= 0.2 || local >= effDur - 0.2) {
      toast(isEn() ? 'Move playhead inside the overlay to split.' : 'Bölmek için oynatma çubuğunu bindirmenin içine getirin.', 'info');
      return false;
    }
    pushUndo();
    const splitSrc = Number(((Number(ov.start_sec) || 0) + local * spd).toFixed(2));
    const right = {
      ...JSON.parse(JSON.stringify(ov)),
      id: `ov_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      start_sec: ov.media_type === 'image' ? 0 : splitSrc,
      end_sec: ov.media_type === 'image' ? Number((effDur - local).toFixed(2)) : ov.end_sec,
      offset_sec: Number(ph.toFixed(2)),
      fade_in: 0,
    };
    ov.end_sec = ov.media_type === 'image' ? Number(local.toFixed(2)) : splitSrc;
    ov.fade_out = 0;
    list.splice(idx + 1, 0, right);
    pro.renderBoard();
    if (I()) I().select('overlay', right.id);
    sync(ph, C() ? C().isPlaying() : false, true);
    toast(isEn() ? 'Overlay split.' : 'Üst katman (V2+) ikiye bölündü.', 'ok');
    return true;
  }

  function duplicateOverlay(id) {
    const pro = P();
    const list = ensureList();
    const idx = list.findIndex((o) => o.id === id);
    if (idx < 0) return false;
    pushUndo();
    const src = list[idx];
    const copy = {
      ...JSON.parse(JSON.stringify(src)),
      id: `ov_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      offset_sec: Number(((Number(src.offset_sec) || 0) + 0.5).toFixed(2)),
      x_pct: Math.min(88, (Number(src.x_pct) || 50) + 6),
      y_pct: Math.min(88, (Number(src.y_pct) || 50) + 6),
    };
    list.splice(idx + 1, 0, copy);
    pro.renderBoard();
    if (I()) I().select('overlay', copy.id);
    sync(C() ? C().getPlayhead() : 0, C() ? C().isPlaying() : false, false);
    toast(isEn() ? 'Overlay duplicated.' : 'Bindirme kopyalandı.', 'ok');
    return true;
  }

  function deleteOverlay(id) {
    const pro = P();
    const list = ensureList();
    const idx = list.findIndex((o) => o.id === id);
    if (idx < 0) return false;
    pushUndo();
    list.splice(idx, 1);
    prune();
    pro.renderBoard();
    if (I()) {
      const cur = I().getSelection();
      if (cur.kind === 'overlay' && cur.id === id) I().select(null, '');
    }
    toast(isEn() ? 'Overlay deleted.' : 'Bindirme silindi.', 'info');
    return true;
  }

  function moveLayer(id, dir) {
    const pro = P();
    const list = ensureList();
    const idx = list.findIndex((o) => o.id === id);
    if (idx < 0) return;
    const nxt = idx + (dir >= 0 ? 1 : -1);
    if (nxt < 0 || nxt >= list.length) return;
    pushUndo();
    const [item] = list.splice(idx, 1);
    list.splice(nxt, 0, item);
    pro.renderBoard();
    sync(C() ? C().getPlayhead() : 0, C() ? C().isPlaying() : false, false);
  }

  function destroyEntry(id) {
    const entry = stagePool.get(id);
    if (!entry) return;
    try {
      entry.wantPlay = false;
      if (entry.isVideo && entry.mediaEl) {
        entry.mediaEl.pause();
        entry.mediaEl.removeAttribute('src');
        entry.mediaEl.load();
      }
      if (entry.box && entry.box.parentNode) entry.box.parentNode.removeChild(entry.box);
    } catch {}
    stagePool.delete(id);
  }

  function prune() {
    const alive = new Set(ensureList().map((o) => o.id));
    Array.from(stagePool.keys()).forEach((id) => {
      if (!alive.has(id)) destroyEntry(id);
    });
  }

  function applySeek(entry, targetSec) {
    if (!entry.isVideo || !entry.mediaEl) return;
    const el = entry.mediaEl;
    if (el.readyState >= 1) {
      const clamped = Math.min(Math.max(0, targetSec), Math.max(0, (el.duration || targetSec) - 0.04));
      try { el.currentTime = clamped; } catch {}
      entry.pendingSeek = null;
    } else {
      entry.pendingSeek = Math.max(0, targetSec);
    }
  }

  function bindMonitorDrag(box, resizer, ovId) {
    box.addEventListener('pointerdown', (ev) => {
      if (ev.target === resizer) return;
      ev.stopPropagation();
      ev.preventDefault();
      const stage = $('tl-overlay-stage');
      if (!stage) return;
      const ov = ensureList().find((o) => o.id === ovId);
      if (!ov) return;
      if (I()) I().select('overlay', ov.id);
      const rect = stage.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const startX = ev.clientX;
      const startY = ev.clientY;
      const origX = Number(ov.x_pct !== undefined ? ov.x_pct : 50);
      const origY = Number(ov.y_pct !== undefined ? ov.y_pct : 50);
      let moved = false;
      box.setPointerCapture(ev.pointerId);

      const move = (mEv) => {
        const dx = mEv.clientX - startX;
        const dy = mEv.clientY - startY;
        if (!moved && Math.hypot(dx, dy) < 3) return;
        if (!moved) { moved = true; pushUndo(); }
        ov.x_pct = Number(Math.max(0, Math.min(100, origX + (dx / rect.width) * 100)).toFixed(1));
        ov.y_pct = Number(Math.max(0, Math.min(100, origY + (dy / rect.height) * 100)).toFixed(1));
        box.style.left = `${ov.x_pct}%`;
        box.style.top = `${ov.y_pct}%`;
      };
      const up = () => {
        box.removeEventListener('pointermove', move);
        box.removeEventListener('pointerup', up);
        box.removeEventListener('pointercancel', up);
        if (moved && I()) I().render();
      };
      box.addEventListener('pointermove', move);
      box.addEventListener('pointerup', up);
      box.addEventListener('pointercancel', up);
    });

    resizer.addEventListener('pointerdown', (ev) => {
      ev.stopPropagation();
      ev.preventDefault();
      const stage = $('tl-overlay-stage');
      if (!stage) return;
      const ov = ensureList().find((o) => o.id === ovId);
      if (!ov) return;
      pushUndo();
      const rect = stage.getBoundingClientRect();
      const startX = ev.clientX;
      const startY = ev.clientY;
      const origW = Number(ov.width_pct || 38);
      const origH = Number(ov.height_pct || 38);
      resizer.setPointerCapture(ev.pointerId);

      const move = (mEv) => {
        const dw = ((mEv.clientX - startX) / Math.max(80, rect.width)) * 200;
        const dh = ((mEv.clientY - startY) / Math.max(80, rect.height)) * 200;
        ov.width_pct = Number(Math.max(10, Math.min(100, origW + dw)).toFixed(1));
        if (ov.lock_aspect === false) {
          ov.height_pct = Number(Math.max(10, Math.min(100, origH + dh)).toFixed(1));
          box.style.height = `${ov.height_pct}%`;
        } else {
          ov.height_pct = ov.width_pct;
          box.style.height = 'auto';
        }
        box.style.width = `${ov.width_pct}%`;
      };
      const up = () => {
        resizer.removeEventListener('pointermove', move);
        resizer.removeEventListener('pointerup', up);
        resizer.removeEventListener('pointercancel', up);
        if (I()) I().render();
      };
      resizer.addEventListener('pointermove', move);
      resizer.addEventListener('pointerup', up);
      resizer.addEventListener('pointercancel', up);
    });
  }

  function ensureEntry(ov, stage) {
    const isVideo = ov.media_type !== 'image';
    const wantUrl = isVideo ? (ov.video_url || '') : (ov.image_url || ov.thumb_data_url || '');
    let entry = stagePool.get(ov.id);
    if (entry && entry.isVideo !== isVideo) {
      destroyEntry(ov.id);
      entry = null;
    }
    if (!entry) {
      const box = document.createElement('div');
      box.className = 'tl-ov-item';
      box.dataset.ovId = ov.id;
      const mediaEl = document.createElement(isVideo ? 'video' : 'img');
      mediaEl.className = 'tl-ov-media';
      mediaEl.draggable = false;
      if (isVideo) {
        mediaEl.playsInline = true;
        mediaEl.preload = 'auto';
      } else {
        mediaEl.alt = ov.filename || 'overlay';
      }
      const resizer = document.createElement('span');
      resizer.className = 'tl-ov-resizer';
      box.appendChild(mediaEl);
      box.appendChild(resizer);
      stage.appendChild(box);
      entry = { box, mediaEl, resizer, isVideo, url: '', pendingSeek: null, wantPlay: false };
      if (isVideo) {
        const onReady = () => {
          if (entry.pendingSeek !== null) applySeek(entry, entry.pendingSeek);
          if (entry.wantPlay && mediaEl.paused && !mediaEl.ended) mediaEl.play().catch(() => {});
        };
        mediaEl.addEventListener('loadedmetadata', onReady);
        mediaEl.addEventListener('canplay', () => {
          if (entry.wantPlay && mediaEl.paused && !mediaEl.ended) mediaEl.play().catch(() => {});
        });
      }
      bindMonitorDrag(box, resizer, ov.id);
      stagePool.set(ov.id, entry);
    }
    if (wantUrl && entry.url !== wantUrl) {
      entry.url = wantUrl;
      entry.mediaEl.src = wantUrl;
      if (isVideo) {
        entry.pendingSeek = Math.max(0, Number(ov.start_sec) || 0);
        try { entry.mediaEl.load(); } catch {}
      }
    }
    return entry;
  }

  function sync(ph, isPlaying, forceSeek) {
    const stage = $('tl-overlay-stage');
    if (!stage) return;
    prune();
    const list = ensureList();
    const sel = I() ? I().getSelection() : { kind: null, id: '' };
    const t = Math.max(0, Number(ph) || 0);

    list.forEach((ov, zIdx) => {
      const entry = ensureEntry(ov, stage);
      const off = Number(ov.offset_sec) || 0;
      const spd = Math.max(0.25, Math.min(4.0, Number(ov.speed) || 1));
      const st = ov.media_type === 'image' ? 0 : (Number(ov.start_sec) || 0);
      const effDur = overlayDuration(ov);
      const local = t - off;
      const active = local >= -0.02 && local < effDur - 0.01;
      const isSelected = sel.kind === 'overlay' && sel.id === ov.id;

      entry.box.style.zIndex = String(10 + zIdx);
      entry.box.classList.toggle('is-selected', isSelected);
      entry.box.classList.toggle('is-alpha', Boolean(ov.has_alpha));

      if (!active) {
        entry.box.style.display = 'none';
        entry.wantPlay = false;
        if (entry.isVideo && !entry.mediaEl.paused) {
          try { entry.mediaEl.pause(); } catch {}
        }
        if (entry.isVideo && local < -0.02) {
          if (entry.mediaEl.readyState >= 1 && Math.abs((entry.mediaEl.currentTime || 0) - st) > 0.08) {
            applySeek(entry, st);
          } else if (entry.mediaEl.readyState < 1) {
            entry.pendingSeek = st;
          }
        }
        return;
      }

      const clampedLocal = Math.max(0, local);
      let op = (ov.opacity !== undefined ? Math.max(0, Math.min(100, Number(ov.opacity))) : 100) / 100;
      const fin = Math.max(0, Number(ov.fade_in) || 0);
      const fout = Math.max(0, Number(ov.fade_out) || 0);
      if (fin > 0.04 && clampedLocal < fin) op *= Math.max(0, Math.min(1, clampedLocal / fin));
      if (fout > 0.04 && effDur - clampedLocal < fout) op *= Math.max(0, Math.min(1, (effDur - clampedLocal) / fout));

      entry.box.style.display = 'block';
      entry.box.style.left = `${ov.x_pct !== undefined ? ov.x_pct : 50}%`;
      entry.box.style.top = `${ov.y_pct !== undefined ? ov.y_pct : 50}%`;
      entry.box.style.width = `${ov.width_pct || 38}%`;
      entry.box.style.height = ov.lock_aspect === false ? `${ov.height_pct || 38}%` : 'auto';
      entry.box.style.opacity = op.toFixed(3);
      entry.box.style.borderRadius = `${Number(ov.border_radius || 0)}px`;

      const tfs = ['translate(-50%, -50%)'];
      if (ov.rotation) tfs.push(`rotate(${ov.rotation}deg)`);
      if (ov.flip_h) tfs.push('scaleX(-1)');
      if (ov.flip_v) tfs.push('scaleY(-1)');
      entry.box.style.transform = tfs.join(' ');

      const flts = [];
      const baseF = FILTER_CSS[ov.filter_preset || 'none'];
      if (baseF) flts.push(baseF);
      if (FX() && typeof FX().computeClipEffectStyle === 'function' && ov.effect_preset && ov.effect_preset !== 'none') {
        const fxS = FX().computeClipEffectStyle(t, ov, clampedLocal, effDur, false);
        if (fxS.filters && fxS.filters.length) flts.push(...fxS.filters);
      }
      entry.mediaEl.style.filter = flts.join(' ');

      if (entry.isVideo) {
        const srcTime = st + clampedLocal * spd;
        const vol = ov.muted ? 0 : Math.max(0, Math.min(1, ov.volume !== undefined ? Number(ov.volume) : 0.85));
        entry.mediaEl.muted = vol <= 0.004;
        if (Math.abs((entry.mediaEl.volume || 0) - vol) > 0.015) entry.mediaEl.volume = vol;
        if (Math.abs((entry.mediaEl.playbackRate || 1) - spd) > 0.01) entry.mediaEl.playbackRate = spd;
        if (forceSeek || entry.pendingSeek !== null || (entry.mediaEl.readyState >= 1 && Math.abs((entry.mediaEl.currentTime || 0) - srcTime) > 0.25)) {
          applySeek(entry, srcTime);
        }
        if (isPlaying) {
          entry.wantPlay = true;
          if (entry.mediaEl.paused && !entry.mediaEl.ended) entry.mediaEl.play().catch(() => {});
        } else {
          entry.wantPlay = false;
          if (!entry.mediaEl.paused) {
            try { entry.mediaEl.pause(); } catch {}
          }
        }
      }
    });
  }

  function stopAll() {
    stagePool.forEach((entry) => {
      entry.wantPlay = false;
      if (entry.isVideo && entry.mediaEl && !entry.mediaEl.paused) {
        try { entry.mediaEl.pause(); } catch {}
      }
    });
  }

  function releaseAll() {
    Array.from(stagePool.keys()).forEach((id) => destroyEntry(id));
  }

  window.StudioTimelineOverlays = {
    addOverlay,
    promoteClipToOverlay,
    splitOverlay,
    duplicateOverlay,
    deleteOverlay,
    moveLayer,
    overlayDuration,
    sync,
    stopAll,
    releaseAll,
    prune,
  };
})();
