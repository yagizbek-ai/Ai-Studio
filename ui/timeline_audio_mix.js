/* Prometheus MOD-02T Live Multi-Track Audio Mixer (pre-warmed zero-gap playback for A-TRACK & split audio) */
(function () {
  'use strict';

  const pool = new Map(); // trackId -> { el, url, isVideo, pendingSeek, wantPlay, readyBound }

  function P() {
    return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
  }

  function isVideoSource(tr) {
    const sample = `${tr.audio_path || ''} ${tr.filename || ''} ${tr.audio_url || ''}`.toLowerCase();
    return /\.(mp4|webm|mov)(\?|$|\s)/i.test(sample);
  }

  function clampVol(v) {
    const num = Number(v);
    if (!Number.isFinite(num)) return 1;
    return Math.max(0, Math.min(1, num));
  }

  function trackDuration(tr) {
    const spd = Math.max(0.25, Math.min(4.0, Number(tr.speed) || 1));
    const st = Number(tr.start_sec) || 0;
    const en = Number(tr.end_sec) || Number(tr.src_duration) || 5;
    return Math.max(0.15, (en - st) / spd);
  }

  function destroyEntry(id) {
    const entry = pool.get(id);
    if (!entry) return;
    try {
      entry.wantPlay = false;
      entry.el.pause();
      entry.el.removeAttribute('src');
      entry.el.load();
      if (entry.el.parentNode) entry.el.parentNode.removeChild(entry.el);
    } catch {}
    pool.delete(id);
  }

  function applySeek(entry, targetSec) {
    const el = entry.el;
    if (!el || targetSec === null || !Number.isFinite(targetSec)) return;
    if (el.readyState >= 1) {
      const clamped = Math.min(Math.max(0, targetSec), Math.max(0, (el.duration || targetSec) - 0.04));
      try { el.currentTime = clamped; } catch {}
      entry.pendingSeek = null;
    } else {
      entry.pendingSeek = Math.max(0, targetSec);
    }
  }

  function ensurePlayer(tr, initialSeekSec) {
    const url = tr.audio_url || '';
    if (!url) return null;
    const wantVideo = isVideoSource(tr);
    let entry = pool.get(tr.id);
    if (entry && entry.isVideo !== wantVideo) {
      destroyEntry(tr.id);
      entry = null;
    }
    if (!entry) {
      const el = document.createElement(wantVideo ? 'video' : 'audio');
      el.preload = 'auto';
      // Offscreen 2x2 keeps Chromium/WebView2 audio decoder warm without throttling display:none video tracks
      el.style.cssText = 'position:fixed;left:-9999px;top:-9999px;width:2px;height:2px;opacity:0;pointer-events:none;';
      if (wantVideo) el.playsInline = true;
      entry = {
        el,
        url,
        isVideo: wantVideo,
        pendingSeek: initialSeekSec !== undefined ? Math.max(0, Number(initialSeekSec) || 0) : Math.max(0, Number(tr.start_sec) || 0),
        wantPlay: false,
      };
      const onReady = () => {
        if (entry.pendingSeek !== null) {
          applySeek(entry, entry.pendingSeek);
        }
        if (entry.wantPlay && el.paused && !el.ended) {
          el.play().catch(() => {});
        }
      };
      el.addEventListener('loadedmetadata', onReady);
      el.addEventListener('canplay', () => {
        if (entry.wantPlay && el.paused && !el.ended) {
          el.play().catch(() => {});
        }
      });
      el.src = url;
      document.body.appendChild(el);
      try { el.load(); } catch {}
      pool.set(tr.id, entry);
    } else if (entry.url !== url) {
      entry.url = url;
      entry.pendingSeek = initialSeekSec !== undefined ? Math.max(0, Number(initialSeekSec) || 0) : Math.max(0, Number(tr.start_sec) || 0);
      entry.el.src = url;
      try { entry.el.load(); } catch {}
    }
    return entry;
  }

  function prune() {
    const pro = P();
    const tracks = (pro && pro.state.tlAudioTracks) || [];
    const alive = new Set(tracks.map((t) => t.id));
    Array.from(pool.keys()).forEach((id) => {
      if (!alive.has(id)) destroyEntry(id);
    });
  }

  function sync(playheadSec, isPlaying, forceSeek) {
    const pro = P();
    if (!pro) return;
    const tracks = pro.state.tlAudioTracks || [];
    prune();
    const ph = Math.max(0, Number(playheadSec) || 0);

    tracks.forEach((tr) => {
      if (!tr.audio_url) return;
      const spd = Math.max(0.25, Math.min(4.0, Number(tr.speed) || 1));
      const st = Number(tr.start_sec) || 0;
      const off = Number(tr.offset_sec) || 0;
      const effDur = trackDuration(tr);
      const local = ph - off;
      const active = tr.loop ? (local >= -0.02) : (local >= -0.02 && local < effDur - 0.01);
      const clampedLocal = Math.max(0, local);
      const srcTime = st + (tr.loop ? (clampedLocal % effDur) : Math.min(effDur, clampedLocal)) * spd;

      // Pre-warm EVERY non-muted track (including split right-hand segments) so it starts instantly with zero gap
      const baseVol = tr.muted ? 0 : clampVol(tr.volume !== undefined ? tr.volume : 1);
      if (baseVol <= 0.001 && !pool.has(tr.id)) return;
      const entry = ensurePlayer(tr, active ? srcTime : st);
      if (!entry) return;
      const el = entry.el;

      let effVol = baseVol;
      if (active && effVol > 0.001) {
        const pos = tr.loop ? (clampedLocal % effDur) : clampedLocal;
        const fin = Math.max(0, Number(tr.fade_in) || 0);
        const fout = Math.max(0, Number(tr.fade_out) || 0);
        if (fin > 0.05 && pos < fin) effVol *= Math.max(0, Math.min(1, pos / fin));
        if (!tr.loop && fout > 0.05 && effDur - pos < fout) {
          effVol *= Math.max(0, Math.min(1, (effDur - pos) / fout));
        }
      }

      if (!isPlaying || !active || effVol <= 0.001) {
        entry.wantPlay = false;
        if (!el.paused) {
          try { el.pause(); } catch {}
        }
        if (active) {
          if (forceSeek || entry.pendingSeek !== null) applySeek(entry, srcTime);
        } else if (local < -0.02) {
          // Keep upcoming track (e.g. moved/split right segment) parked precisely at its IN point!
          if (el.readyState >= 1 && Math.abs((el.currentTime || 0) - st) > 0.08) {
            applySeek(entry, st);
          } else if (el.readyState < 1) {
            entry.pendingSeek = st;
          }
        }
        return;
      }

      // Active & playing right now
      entry.wantPlay = true;
      el.muted = false;
      if (Math.abs((el.playbackRate || 1) - spd) > 0.01) el.playbackRate = spd;
      if (Math.abs((el.volume || 0) - effVol) > 0.015) el.volume = effVol;

      const drift = Math.abs((el.currentTime || 0) - srcTime);
      if (forceSeek || entry.pendingSeek !== null || (el.readyState >= 1 && drift > 0.25)) {
        applySeek(entry, srcTime);
      }
      if (el.paused && !el.ended) {
        el.play().catch(() => {});
      }
    });
  }

  function stopAll() {
    pool.forEach((entry) => {
      entry.wantPlay = false;
      try {
        if (!entry.el.paused) entry.el.pause();
      } catch {}
    });
  }

  function releaseAll() {
    Array.from(pool.keys()).forEach((id) => destroyEntry(id));
  }

  window.StudioTimelineAudioMix = {
    sync,
    stopAll,
    releaseAll,
    prune,
  };
})();
