/* Prometheus MOD-02T Live Multi-Track Audio Mixer (plays A-TRACK & extracted video audio in sync) */
(function () {
  'use strict';

  const pool = new Map(); // trackId -> { el, url, isVideo, pendingSeek }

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
      entry.el.pause();
      entry.el.removeAttribute('src');
      entry.el.load();
      if (entry.el.parentNode) entry.el.parentNode.removeChild(entry.el);
    } catch {}
    pool.delete(id);
  }

  function ensurePlayer(tr) {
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
      el.style.display = 'none';
      if (wantVideo) el.playsInline = true;
      el.src = url;
      document.body.appendChild(el);
      entry = { el, url, isVideo: wantVideo, pendingSeek: null };
      el.addEventListener('loadedmetadata', () => {
        if (entry.pendingSeek !== null) {
          const target = entry.pendingSeek;
          entry.pendingSeek = null;
          try {
            el.currentTime = Math.min(Math.max(0, target), Math.max(0, (el.duration || target) - 0.05));
          } catch {}
        }
      });
      pool.set(tr.id, entry);
    } else if (entry.url !== url) {
      entry.url = url;
      entry.pendingSeek = null;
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
      const active = tr.loop ? (local >= 0) : (local >= 0 && local < effDur - 0.03);

      let effVol = tr.muted ? 0 : clampVol(tr.volume !== undefined ? tr.volume : 1);
      if (active && effVol > 0.001) {
        const pos = tr.loop ? (local % effDur) : local;
        const fin = Math.max(0, Number(tr.fade_in) || 0);
        const fout = Math.max(0, Number(tr.fade_out) || 0);
        if (fin > 0.05 && pos < fin) effVol *= Math.max(0, Math.min(1, pos / fin));
        if (!tr.loop && fout > 0.05 && effDur - pos < fout) {
          effVol *= Math.max(0, Math.min(1, (effDur - pos) / fout));
        }
      }

      if (!isPlaying || !active || effVol <= 0.001) {
        const existing = pool.get(tr.id);
        if (existing) {
          if (!existing.el.paused) existing.el.pause();
          if (forceSeek && active) {
            const srcTime = st + (tr.loop ? (local % effDur) : local) * spd;
            if (existing.el.readyState >= 1) {
              try {
                existing.el.currentTime = Math.min(Math.max(0, srcTime), Math.max(0, (existing.el.duration || srcTime) - 0.05));
              } catch {}
            } else {
              existing.pendingSeek = srcTime;
            }
          }
        }
        return;
      }

      const entry = ensurePlayer(tr);
      if (!entry) return;
      const el = entry.el;
      const srcTime = st + (tr.loop ? (local % effDur) : local) * spd;

      if (Math.abs((el.playbackRate || 1) - spd) > 0.01) el.playbackRate = spd;
      if (Math.abs((el.volume || 0) - effVol) > 0.015) el.volume = effVol;

      const drift = Math.abs((el.currentTime || 0) - srcTime);
      if (forceSeek || drift > 0.28) {
        if (el.readyState >= 1) {
          try {
            el.currentTime = Math.min(Math.max(0, srcTime), Math.max(0, (el.duration || srcTime) - 0.05));
          } catch {}
        } else {
          entry.pendingSeek = srcTime;
        }
      }
      if (el.paused && !el.ended) {
        el.play().catch(() => {});
      }
    });
  }

  function stopAll() {
    pool.forEach((entry) => {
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
