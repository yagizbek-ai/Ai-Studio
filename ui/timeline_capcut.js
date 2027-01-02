/* Prometheus MOD-02T CapCut-Level Transport, Playhead, Split, Undo/Redo & Zoom (classic script for file:// WebView2) */
(function () {
  'use strict';

  const cState = {
    playhead: 0,
    zoomPx: 42, // px per second
    playing: false,
    rafId: 0,
    lastFrameTs: 0,
    activeVidClipId: '',
    activeVidUrl: '',
    internalSeek: false,
    preloadedUrl: '',
    preloaderEl: null,
    scrubbing: false,
    undoStack: [],
    redoStack: [],
  };

  function preloadNextClip(currentIdx) {
    const pro = P();
    if (!pro) return;
    const nextClip = (pro.state.tlClips || [])[currentIdx + 1];
    if (!nextClip || !nextClip.video_url || nextClip.video_url === cState.activeVidUrl) return;
    if (cState.preloadedUrl === nextClip.video_url) return;
    if (!cState.preloaderEl) {
      const v = document.createElement('video');
      v.preload = 'auto';
      v.muted = true;
      v.style.display = 'none';
      document.body.appendChild(v);
      cState.preloaderEl = v;
    }
    cState.preloadedUrl = nextClip.video_url;
    cState.preloaderEl.src = nextClip.video_url;
    try { cState.preloaderEl.load(); } catch {}
  }

  function S() {
    return window.__STUDIO01__ || null;
  }

  function P() {
    return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
  }

  function I() {
    return window.StudioTimelineInspector || null;
  }

  function A() {
    return window.StudioTimelineAudioMix || null;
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

  function fmtTime(sec) {
    const s = Math.max(0, Number(sec) || 0);
    const m = Math.floor(s / 60);
    const rem = s - m * 60;
    return `${String(m).padStart(2, '0')}:${rem.toFixed(1).padStart(4, '0')}`;
  }

  function clipDuration(c) {
    const span = Math.max(0.25, (Number(c.end_sec) || Number(c.src_duration) || 5) - (Number(c.start_sec) || 0));
    return span / Math.max(0.25, Number(c.speed) || 1);
  }

  function snapshot() {
    const pro = P();
    if (!pro) return null;
    return JSON.stringify({
      tlClips: pro.state.tlClips || [],
      tlAudioTracks: pro.state.tlAudioTracks || [],
      tlCaptions: pro.state.tlCaptions || [],
    });
  }

  function pushUndo() {
    const snap = snapshot();
    if (!snap) return;
    if (cState.undoStack.length && cState.undoStack[cState.undoStack.length - 1] === snap) return;
    cState.undoStack.push(snap);
    if (cState.undoStack.length > 40) cState.undoStack.shift();
    cState.redoStack = [];
    syncToolbarButtons();
  }

  function restoreSnapshot(snap) {
    const pro = P();
    if (!pro || !snap) return;
    try {
      const parsed = JSON.parse(snap);
      pro.state.tlClips = Array.isArray(parsed.tlClips) ? parsed.tlClips : [];
      pro.state.tlAudioTracks = Array.isArray(parsed.tlAudioTracks) ? parsed.tlAudioTracks : [];
      pro.state.tlCaptions = Array.isArray(parsed.tlCaptions) ? parsed.tlCaptions : [];
      pro.renderBoard();
      pro.renderAudio();
      if (I()) I().render();
    } catch {}
    syncToolbarButtons();
  }

  function undo() {
    if (!cState.undoStack.length) return;
    const cur = snapshot();
    if (cur) cState.redoStack.push(cur);
    restoreSnapshot(cState.undoStack.pop());
    toast(isEn() ? 'Undone.' : 'Geri alındı.', 'info');
  }

  function redo() {
    if (!cState.redoStack.length) return;
    const cur = snapshot();
    if (cur) cState.undoStack.push(cur);
    restoreSnapshot(cState.redoStack.pop());
    toast(isEn() ? 'Redone.' : 'Yinele tamamlandı.', 'info');
  }

  function resolveClipAt(ph) {
    const pro = P();
    if (!pro) return null;
    let cursor = 0;
    const clips = pro.state.tlClips || [];
    for (let i = 0; i < clips.length; i++) {
      const c = clips[i];
      const dur = clipDuration(c);
      if (ph >= cursor && ph <= cursor + dur + (i === clips.length - 1 ? 0.05 : 0)) {
        return { clip: c, index: i, startAt: cursor, dur, localSec: Math.max(0, Math.min(dur, ph - cursor)) };
      }
      cursor += dur;
    }
    return null;
  }

  function totalSeqDur() {
    const pro = P();
    if (!pro) return 0;
    let t = 0;
    (pro.state.tlClips || []).forEach((c) => { t += clipDuration(c); });
    return t;
  }

  function setZoom(val) {
    cState.zoomPx = Math.max(20, Math.min(120, Math.round(Number(val) || 42)));
    if ($('tl-zoom-slider')) $('tl-zoom-slider').value = String(cState.zoomPx);
    decorateBoardCards();
  }

  function renderRuler() {
    const ruler = $('tl-ruler');
    const head = $('tl-playhead');
    if (!ruler) return;
    const total = Math.max(10, Math.ceil(totalSeqDur() + 2));
    const widthPx = Math.max(600, Math.round(total * cState.zoomPx));
    ruler.style.width = `${widthPx}px`;
    while (ruler.firstChild) ruler.removeChild(ruler.firstChild);

    const step = cState.zoomPx >= 55 ? 1 : (cState.zoomPx >= 32 ? 2 : 5);
    for (let s = 0; s <= total; s++) {
      const x = Math.round(s * cState.zoomPx);
      const isMajor = s % step === 0;
      const tick = document.createElement('span');
      tick.className = isMajor ? 'tl-tick is-major' : 'tl-tick is-minor';
      tick.style.left = `${x}px`;
      ruler.appendChild(tick);
      if (isMajor) {
        const lbl = document.createElement('span');
        lbl.className = 'tl-tick-label';
        lbl.style.left = `${x}px`;
        lbl.textContent = `${s}s`;
        ruler.appendChild(lbl);
      }
    }
    if (head) head.style.left = `${Math.round(cState.playhead * cState.zoomPx)}px`;
    const tc = $('tl-timecode');
    if (tc) tc.textContent = `${fmtTime(cState.playhead)} / ${fmtTime(totalSeqDur())}`;
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.syncPlayhead === 'function') {
      window.StudioTimelineDirect.syncPlayhead();
    }
  }

  function seekVideoToPlayhead(forceSeek) {
    const pro = P();
    const pv = $('tl-preview-video');
    const imgEl = $('tl-preview-image');
    if (!pro || !pv) return;
    const hit = resolveClipAt(cState.playhead);
    if (!hit) {
      if (imgEl) imgEl.classList.add('hidden');
      if (A()) A().sync(cState.playhead, cState.playing, Boolean(forceSeek));
      if (I()) I().applyLivePreview(cState.playhead);
      return;
    }

    // Capture outgoing clip frame before crossing seam so live transition preview works across Video ↔ Photo
    if (cState.activeVidClipId && cState.activeVidClipId !== hit.clip.id && window.StudioTimelineEffects) {
      const prevClip = (pro.state.tlClips || []).find((c) => c.id === cState.activeVidClipId);
      if (prevClip) window.StudioTimelineEffects.captureOutgoing(prevClip, pv, imgEl);
    }

    // Photo Clip Mode: show #tl-preview-image, pause/hide #tl-preview-video
    if (hit.clip.media_type === 'image') {
      cState.activeVidClipId = hit.clip.id;
      cState.activeVidUrl = '';
      cState.internalSeek = true;
      try { pv.pause(); } catch {}
      setTimeout(() => { cState.internalSeek = false; }, 0);
      pv.classList.add('hidden');
      if (imgEl) {
        const wantSrc = hit.clip.image_url || hit.clip.thumb_data_url || '';
        if (imgEl.getAttribute('src') !== wantSrc) imgEl.src = wantSrc;
        imgEl.classList.remove('hidden');
      }
      if ($('tl-stage-filename')) $('tl-stage-filename').textContent = hit.clip.filename || 'photo.png';
      const wrap = $('tl-preview-wrap');
      const em = $('tl-preview-empty');
      if (wrap) { wrap.classList.remove('hidden'); wrap.classList.add('flex'); }
      if (em) { em.classList.add('hidden'); em.classList.remove('flex'); }
      if (A()) A().sync(cState.playhead, cState.playing, Boolean(forceSeek));
      if (I()) I().applyLivePreview(cState.playhead);
      return;
    }

    if (imgEl) imgEl.classList.add('hidden');
    pv.classList.remove('hidden');
    if (!hit.clip.video_url) {
      if (A()) A().sync(cState.playhead, cState.playing, Boolean(forceSeek));
      if (I()) I().applyLivePreview(cState.playhead);
      return;
    }
    const spd = Math.max(0.25, Math.min(4.0, Number(hit.clip.speed) || 1));
    const srcTime = (Number(hit.clip.start_sec) || 0) + hit.localSec * spd;
    const sameUrl = cState.activeVidUrl === hit.clip.video_url && pv.getAttribute('src') === hit.clip.video_url;
    const nextVol = hit.clip.muted ? 0 : Math.min(1, hit.clip.volume !== undefined ? Number(hit.clip.volume) : 1);

    if (!sameUrl) {
      cState.activeVidClipId = hit.clip.id;
      cState.activeVidUrl = hit.clip.video_url;
      cState.internalSeek = true;
      pv.src = hit.clip.video_url;
      pv.playbackRate = spd;
      pv.volume = nextVol;
      setTimeout(() => { cState.internalSeek = false; }, 0);
      if ($('tl-stage-filename')) $('tl-stage-filename').textContent = hit.clip.filename || 'clip.mp4';
      const wrap = $('tl-preview-wrap');
      const em = $('tl-preview-empty');
      if (wrap) { wrap.classList.remove('hidden'); wrap.classList.add('flex'); }
      if (em) { em.classList.add('hidden'); em.classList.remove('flex'); }
      pv.onloadedmetadata = () => {
        try { pv.currentTime = Math.min(Math.max(0, srcTime), Math.max(0, (pv.duration || srcTime) - 0.05)); } catch {}
        if (cState.playing) pv.play().catch(() => {});
      };
      preloadNextClip(hit.index);
    } else {
      // Seamless continuation when crossing a split boundary on the same source video!
      cState.activeVidClipId = hit.clip.id;
      if (Math.abs((pv.playbackRate || 1) - spd) > 0.01) pv.playbackRate = spd;
      if (Math.abs((pv.volume || 0) - nextVol) > 0.01) pv.volume = nextVol;
      const drift = Math.abs((pv.currentTime || 0) - srcTime);
      if (forceSeek || drift > 0.35) {
        try { pv.currentTime = Math.min(Math.max(0, srcTime), Math.max(0, (pv.duration || srcTime) - 0.05)); } catch {}
      }
      if (cState.playing && pv.paused && !pv.ended) {
        pv.play().catch(() => {});
      }
      preloadNextClip(hit.index);
    }
    if (A()) A().sync(cState.playhead, cState.playing, Boolean(forceSeek));
    if (I()) I().applyLivePreview(cState.playhead);
  }

  function setPlayhead(sec, doSeek) {
    const maxSec = Math.max(0, totalSeqDur());
    cState.playhead = Math.max(0, Math.min(maxSec || 600, Number(sec) || 0));
    const head = $('tl-playhead');
    if (head) head.style.left = `${Math.round(cState.playhead * cState.zoomPx)}px`;
    const tc = $('tl-timecode');
    if (tc) tc.textContent = `${fmtTime(cState.playhead)} / ${fmtTime(maxSec)}`;
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.syncPlayhead === 'function') {
      window.StudioTimelineDirect.syncPlayhead();
    }
    if (doSeek) seekVideoToPlayhead(true);
    else {
      if (A()) A().sync(cState.playhead, cState.playing, false);
      if (I()) I().applyLivePreview(cState.playhead);
    }
  }

  function stopPlayback() {
    cState.playing = false;
    if (cState.rafId) {
      cancelAnimationFrame(cState.rafId);
      cState.rafId = 0;
    }
    if (A()) A().stopAll();
    const pv = $('tl-preview-video');
    if (pv && !pv.paused) {
      cState.internalSeek = true;
      try { pv.pause(); } catch {}
      setTimeout(() => { cState.internalSeek = false; }, 0);
    }
    const btn = $('btn-tl-play');
    if (btn) btn.textContent = '▶';
  }

  function playbackTick(ts) {
    if (!cState.playing) return;
    if (!cState.lastFrameTs) cState.lastFrameTs = ts;
    const dt = Math.min(0.1, (ts - cState.lastFrameTs) / 1000);
    cState.lastFrameTs = ts;

    const pro = P();
    const pv = $('tl-preview-video');
    const total = totalSeqDur();
    const clips = (pro && pro.state.tlClips) || [];
    if (!clips.length || total <= 0) {
      stopPlayback();
      return;
    }

    const hit = resolveClipAt(cState.playhead);
    if (!hit) {
      setPlayhead(total, false);
      stopPlayback();
      return;
    }

    const spd = Math.max(0.25, Math.min(4.0, Number(hit.clip.speed) || 1));
    const clipStart = Number(hit.clip.start_sec) || 0;
    const clipEnd = Number(hit.clip.end_sec) || Number(hit.clip.src_duration) || (clipStart + hit.dur * spd);

    // Lock playhead smoothly to actual video decoder clock when playing the active URL
    let nextPh = cState.playhead + dt;
    const decoderReady = pv && !pv.paused && !pv.seeking && cState.activeVidUrl === hit.clip.video_url;
    if (decoderReady) {
      const curSrc = pv.currentTime || 0;
      if (curSrc >= clipEnd - 0.04 || pv.ended) {
        // Clip reached end / split boundary -> seamlessly hand off to next clip!
        const nextIdx = hit.index + 1;
        if (nextIdx >= clips.length) {
          setPlayhead(total, false);
          stopPlayback();
          return;
        }
        nextPh = hit.startAt + hit.dur + 0.005;
        const nextClip = clips[nextIdx];
        cState.playhead = nextPh;
        const sameNextUrl = nextClip.video_url === hit.clip.video_url;
        const nextSrcStart = Number(nextClip.start_sec) || 0;
        const contiguous = sameNextUrl && Math.abs(curSrc - nextSrcStart) < 0.25;
        seekVideoToPlayhead(!contiguous);
      } else if (curSrc >= clipStart) {
        nextPh = Math.max(hit.startAt, Math.min(hit.startAt + hit.dur, hit.startAt + (curSrc - clipStart) / spd));
        cState.playhead = nextPh;
      }
    } else if (nextPh >= total) {
      setPlayhead(total, false);
      stopPlayback();
      return;
    } else {
      cState.playhead = nextPh;
      seekVideoToPlayhead(false);
    }

    const head = $('tl-playhead');
    if (head) head.style.left = `${Math.round(cState.playhead * cState.zoomPx)}px`;
    const tc = $('tl-timecode');
    if (tc) tc.textContent = `${fmtTime(cState.playhead)} / ${fmtTime(total)}`;
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.syncPlayhead === 'function') {
      window.StudioTimelineDirect.syncPlayhead();
    }
    if (A()) A().sync(cState.playhead, true, false);
    if (I()) I().applyLivePreview(cState.playhead);

    cState.rafId = requestAnimationFrame(playbackTick);
  }

  function togglePlay() {
    const total = totalSeqDur();
    if (!total) return;
    if (cState.playing) {
      stopPlayback();
      return;
    }
    if (cState.playhead >= total - 0.08) setPlayhead(0, true);
    cState.playing = true;
    cState.lastFrameTs = 0;
    const btn = $('btn-tl-play');
    if (btn) btn.textContent = '❚❚';
    seekVideoToPlayhead(true);
    const hit = resolveClipAt(cState.playhead);
    const pv = $('tl-preview-video');
    if (hit && hit.clip.media_type !== 'image' && pv && pv.getAttribute('src')) {
      pv.play().catch(() => {});
    }
    if (A()) A().sync(cState.playhead, true, true);
    cState.rafId = requestAnimationFrame(playbackTick);
  }

  function splitAtPlayhead() {
    const pro = P();
    if (!pro) return;
    const sel = I() ? I().getSelection() : { kind: null, id: '' };

    // Split selected audio track first if playhead sits inside it
    if (sel.kind === 'audio' && sel.id) {
      const aIdx = (pro.state.tlAudioTracks || []).findIndex((a) => a.id === sel.id);
      if (aIdx >= 0) {
        const a = pro.state.tlAudioTracks[aIdx];
        const spd = Math.max(0.25, Number(a.speed) || 1);
        const effDur = Math.max(0.25, ((Number(a.end_sec) || a.src_duration) - (Number(a.start_sec) || 0)) / spd);
        const startAt = Number(a.offset_sec) || 0;
        const local = cState.playhead - startAt;
        if (local <= 0.25 || local >= effDur - 0.25) {
          toast(isEn() ? 'Move playhead inside the audio track to split.' : 'Bölmek için oynatma çubuğunu ses parçasının içine getirin.', 'info');
          return;
        }
        pushUndo();
        const splitSrc = Number((Number(a.start_sec || 0) + local * spd).toFixed(2));
        const right = {
          ...JSON.parse(JSON.stringify(a)),
          id: `a_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
          start_sec: splitSrc,
          offset_sec: Number(cState.playhead.toFixed(2)),
        };
        a.end_sec = splitSrc;
        pro.state.tlAudioTracks.splice(aIdx + 1, 0, right);
        pro.renderAudio();
        if (I()) I().select('audio', right.id);
        toast(isEn() ? 'Audio split at playhead.' : 'Ses oynatma çubuğundan ikiye bölündü.', 'ok');
        return;
      }
    }

    // Otherwise split V1 video clip under playhead
    const hit = resolveClipAt(cState.playhead);
    if (!hit) {
      toast(isEn() ? 'Place the playhead over a clip to split.' : 'Bölmek için oynatma çubuğunu bir klibin üzerine getirin.', 'info');
      return;
    }
    if (hit.localSec <= 0.25 || hit.localSec >= hit.dur - 0.25) {
      toast(isEn() ? 'Move playhead further from clip edges.' : 'Oynatma çubuğunu klip kenarlarından biraz içeri alın.', 'info');
      return;
    }
    pushUndo();
    const c = hit.clip;
    const spd = Math.max(0.25, Number(c.speed) || 1);
    const splitSrc = Number(((Number(c.start_sec) || 0) + hit.localSec * spd).toFixed(2));
    const right = {
      ...JSON.parse(JSON.stringify(c)),
      id: `c_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      start_sec: splitSrc,
    };
    c.end_sec = splitSrc;
    pro.state.tlClips.splice(hit.index + 1, 0, right);
    pro.renderBoard();
    if (I()) I().select('clip', right.id);
    toast(isEn() ? 'Clip split at playhead.' : 'Video klibi ikiye bölündü.', 'ok');
  }

  function duplicateSelected() {
    const pro = P();
    if (!pro || !I()) return;
    const sel = I().getSelection();
    if (!sel.kind || !sel.id) return;
    if (sel.kind === 'clip') {
      const idx = pro.state.tlClips.findIndex((c) => c.id === sel.id);
      if (idx < 0) return;
      pushUndo();
      const copy = { ...JSON.parse(JSON.stringify(pro.state.tlClips[idx])), id: `c_${Date.now()}_${Math.floor(Math.random() * 1000)}` };
      pro.state.tlClips.splice(idx + 1, 0, copy);
      pro.renderBoard();
      I().select('clip', copy.id);
      toast(isEn() ? 'Clip duplicated.' : 'Klip kopyalandı.', 'ok');
    } else if (sel.kind === 'audio') {
      const idx = pro.state.tlAudioTracks.findIndex((a) => a.id === sel.id);
      if (idx < 0) return;
      pushUndo();
      const copy = {
        ...JSON.parse(JSON.stringify(pro.state.tlAudioTracks[idx])),
        id: `a_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
        offset_sec: Number(((Number(pro.state.tlAudioTracks[idx].offset_sec) || 0) + 0.5).toFixed(1)),
      };
      pro.state.tlAudioTracks.splice(idx + 1, 0, copy);
      pro.renderAudio();
      I().select('audio', copy.id);
      toast(isEn() ? 'Audio track duplicated.' : 'Ses parçası kopyalandı.', 'ok');
    } else if (sel.kind === 'caption') {
      const idx = parseInt(sel.id, 10);
      const src = pro.state.tlCaptions[idx];
      if (!src) return;
      pushUndo();
      const copy = { ...src, start_sec: Number(src.end_sec || 0), end_sec: Number(src.end_sec || 0) + 2.5 };
      pro.state.tlCaptions.splice(idx + 1, 0, copy);
      pro.renderBoard();
      I().select('caption', String(idx + 1));
    }
  }

  function extractAudioFromSelectedClip() {
    const pro = P();
    if (!pro || !I()) return;
    const sel = I().getSelection();
    let clipIdx = -1;
    if (sel.kind === 'clip') {
      clipIdx = pro.state.tlClips.findIndex((c) => c.id === sel.id);
    }
    if (clipIdx < 0) {
      const hit = resolveClipAt(cState.playhead);
      if (hit) clipIdx = hit.index;
    }
    if (clipIdx < 0) {
      toast(isEn() ? 'Select a video clip first.' : 'Önce bir video klibi seçin.', 'info');
      return;
    }
    const c = pro.state.tlClips[clipIdx];
    if (c.media_type === 'image') {
      toast(isEn() ? 'Photo clips have no audio track.' : 'Fotoğraf klibinde ses kanalı yok.', 'info');
      return;
    }
    let offset = 0;
    for (let i = 0; i < clipIdx; i++) offset += clipDuration(pro.state.tlClips[i]);
    pushUndo();
    const audioTrack = {
      id: `a_ext_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      audio_path: c.video_path,
      audio_url: c.video_url || '',
      filename: `[SES] ${c.filename || 'clip.mp4'}`,
      src_duration: c.src_duration || 5,
      start_sec: c.start_sec || 0,
      end_sec: c.end_sec || c.src_duration || 5,
      offset_sec: Number(offset.toFixed(2)),
      speed: c.speed || 1,
      volume: c.volume !== undefined && c.volume > 0 ? c.volume : 1,
      fade_in: c.fade_in || 0,
      fade_out: c.fade_out || 0,
      loop: false,
      muted: false,
    };
    c.muted = true;
    c._prevVol = c.volume !== undefined ? c.volume : 1;
    c.volume = 0;
    const pv = $('tl-preview-video');
    if (pv && cState.activeVidClipId === c.id) pv.volume = 0;
    pro.state.tlAudioTracks.push(audioTrack);
    pro.renderBoard();
    pro.renderAudio();
    if (cState.playing && A()) A().sync(cState.playhead, true, true);
    I().select('audio', audioTrack.id);
    toast(isEn() ? 'Audio extracted to A-TRACK.' : 'Klibin sesi A-TRACK kanalına ayrıldı.', 'ok');
  }

  function deleteItem(kind, id) {
    const pro = P();
    if (!pro || !kind || id === undefined || id === null || id === '') return false;
    const key = String(id);
    if (kind === 'clip') {
      const idx = (pro.state.tlClips || []).findIndex((c) => c.id === key);
      if (idx < 0) return false;
      pushUndo();
      pro.state.tlClips.splice(idx, 1);
      if (!pro.state.tlClips.length) {
        stopPlayback();
        cState.activeVidClipId = '';
        cState.activeVidUrl = '';
        const pv = $('tl-preview-video');
        const ctx = S();
        if (pv && ctx && typeof ctx.resetVideoElement === 'function') ctx.resetVideoElement(pv);
        else if (pv) { pv.pause(); pv.removeAttribute('src'); pv.load(); }
        if ($('tl-stage-filename')) $('tl-stage-filename').textContent = '—';
        if ($('tl-preview-wrap')) {
          $('tl-preview-wrap').classList.add('hidden');
          $('tl-preview-wrap').classList.remove('flex');
        }
        if ($('tl-preview-empty')) {
          $('tl-preview-empty').classList.remove('hidden');
          $('tl-preview-empty').classList.add('flex');
        }
      }
      pro.renderBoard();
      if (I()) {
        const cur = I().getSelection();
        if (cur.kind === 'clip' && cur.id === key) I().select(null, '');
      }
      toast(isEn() ? 'Clip deleted.' : 'Klip silindi.', 'info');
      return true;
    }
    if (kind === 'audio') {
      const idx = (pro.state.tlAudioTracks || []).findIndex((a) => a.id === key);
      if (idx < 0) return false;
      pushUndo();
      if (pro.state.tlPreviewAudioId === key && typeof pro.stopAudioPreview === 'function') {
        pro.stopAudioPreview();
      }
      pro.state.tlAudioTracks.splice(idx, 1);
      if (A()) A().prune();
      pro.renderAudio();
      if (I()) {
        const cur = I().getSelection();
        if (cur.kind === 'audio' && cur.id === key) I().select(null, '');
      }
      toast(isEn() ? 'Audio track deleted.' : 'Ses parçası silindi.', 'info');
      return true;
    }
    if (kind === 'caption') {
      const idx = parseInt(key, 10);
      if (!Number.isFinite(idx) || !(pro.state.tlCaptions || [])[idx]) return false;
      pushUndo();
      pro.state.tlCaptions.splice(idx, 1);
      pro.renderBoard();
      if (I()) {
        const cur = I().getSelection();
        if (cur.kind === 'caption' && cur.id === String(idx)) I().select(null, '');
        I().applyLivePreview();
      }
      toast(isEn() ? 'Caption deleted.' : 'Altyazı silindi.', 'info');
      return true;
    }
    return false;
  }

  function deleteSelected() {
    if (!I()) return;
    const sel = I().getSelection();
    if (!sel.kind || !sel.id) return;
    deleteItem(sel.kind, sel.id);
  }

  function stepClipBoundary(dir) {
    const pro = P();
    if (!pro) return;
    const clips = pro.state.tlClips || [];
    if (!clips.length) return;
    const bounds = [0];
    let cur = 0;
    clips.forEach((c) => {
      cur += clipDuration(c);
      bounds.push(Number(cur.toFixed(3)));
    });
    const ph = cState.playhead;
    const tol = 0.06;
    if (dir < 0) {
      let target = 0;
      for (let i = bounds.length - 1; i >= 0; i--) {
        if (bounds[i] < ph - tol) { target = bounds[i]; break; }
      }
      stopPlayback();
      setPlayhead(target, true);
    } else {
      let target = bounds[bounds.length - 1];
      for (let i = 0; i < bounds.length; i++) {
        if (bounds[i] > ph + tol) { target = bounds[i]; break; }
      }
      stopPlayback();
      setPlayhead(target, true);
    }
  }

  function trimSelectedToPlayhead(side) {
    const pro = P();
    if (!pro || !I()) return;
    const sel = I().getSelection();
    if (!sel.kind || !sel.id) {
      toast(isEn() ? 'Select a clip, audio, or caption first.' : 'Önce bir klip, ses veya altyazı seçin.', 'info');
      return;
    }
    const ph = cState.playhead;
    if (sel.kind === 'clip') {
      const clips = pro.state.tlClips || [];
      const idx = clips.findIndex((c) => c.id === sel.id);
      if (idx < 0) return;
      let startAt = 0;
      for (let i = 0; i < idx; i++) startAt += clipDuration(clips[i]);
      const c = clips[idx];
      const spd = Math.max(0.25, Number(c.speed) || 1);
      const st = Number(c.start_sec) || 0;
      const en = Number(c.end_sec) || Number(c.src_duration) || 5;
      const dur = Math.max(0.25, (en - st) / spd);
      const local = ph - startAt;
      if (local <= 0.05 || local >= dur - 0.05) {
        toast(isEn() ? 'Move playhead inside the selected clip.' : 'Oynatma çubuğunu seçili klibin içine getirin.', 'info');
        return;
      }
      const srcAtPh = st + local * spd;
      if (side === 'in' && en - srcAtPh >= 0.3) {
        pushUndo();
        c.start_sec = Number(srcAtPh.toFixed(2));
        pro.renderBoard();
        I().render();
        toast(isEn() ? 'Clip In trimmed.' : 'Giriş (In) kırpıldı.', 'ok');
      } else if (side === 'out' && srcAtPh - st >= 0.3) {
        pushUndo();
        c.end_sec = Number(srcAtPh.toFixed(2));
        pro.renderBoard();
        I().render();
        toast(isEn() ? 'Clip Out trimmed.' : 'Çıkış (Out) kırpıldı.', 'ok');
      } else {
        toast(isEn() ? 'Minimum clip length is 0.3s.' : 'Minimum klip uzunluğu 0.3 sn.', 'info');
      }
      return;
    }
    if (sel.kind === 'audio') {
      const tr = (pro.state.tlAudioTracks || []).find((a) => a.id === sel.id);
      if (!tr) return;
      const spd = Math.max(0.25, Number(tr.speed) || 1);
      const st = Number(tr.start_sec) || 0;
      const en = Number(tr.end_sec) || Number(tr.src_duration) || 5;
      const off = Number(tr.offset_sec) || 0;
      const dur = Math.max(0.2, (en - st) / spd);
      const local = ph - off;
      if (local <= 0.05 || local >= dur - 0.05) {
        toast(isEn() ? 'Move playhead inside the selected audio track.' : 'Oynatma çubuğunu seçili sesin içine getirin.', 'info');
        return;
      }
      const srcAtPh = st + local * spd;
      if (side === 'in' && en - srcAtPh >= 0.25) {
        pushUndo();
        tr.start_sec = Number(srcAtPh.toFixed(2));
        tr.offset_sec = Number(ph.toFixed(2));
        pro.renderAudio();
        I().render();
        toast(isEn() ? 'Audio In trimmed.' : 'Ses giriş (In) kırpıldı.', 'ok');
      } else if (side === 'out' && srcAtPh - st >= 0.25) {
        pushUndo();
        tr.end_sec = Number(srcAtPh.toFixed(2));
        pro.renderAudio();
        I().render();
        toast(isEn() ? 'Audio Out trimmed.' : 'Ses çıkış (Out) kırpıldı.', 'ok');
      } else {
        toast(isEn() ? 'Minimum audio length is 0.25s.' : 'Minimum ses uzunluğu 0.25 sn.', 'info');
      }
      return;
    }
    if (sel.kind === 'caption') {
      const idx = parseInt(sel.id, 10);
      const cap = Number.isFinite(idx) ? (pro.state.tlCaptions || [])[idx] : null;
      if (!cap) return;
      const st = Number(cap.start_sec) || 0;
      const en = Number(cap.end_sec) || st + 2.5;
      if (side === 'in' && en - ph >= 0.3) {
        pushUndo();
        cap.start_sec = Number(Math.max(0, ph).toFixed(2));
      } else if (side === 'out' && ph - st >= 0.3) {
        pushUndo();
        cap.end_sec = Number(ph.toFixed(2));
      } else {
        toast(isEn() ? 'Playhead must keep caption ≥ 0.3s.' : 'Altyazı en az 0.3 sn kalmalıdır.', 'info');
        return;
      }
      pro.renderBoard();
      I().render();
      I().applyLivePreview();
      toast(side === 'in' ? (isEn() ? 'Caption In trimmed.' : 'Altyazı giriş (In) kırpıldı.') : (isEn() ? 'Caption Out trimmed.' : 'Altyazı çıkış (Out) kırpıldı.'), 'ok');
    }
  }

  function toggleMuteSelected() {
    const pro = P();
    if (!pro) return;
    const sel = I() ? I().getSelection() : { kind: null, id: '' };
    let targetKind = sel.kind;
    let targetId = sel.id;
    if (targetKind !== 'clip' && targetKind !== 'audio') {
      const hit = resolveClipAt(cState.playhead);
      if (hit) { targetKind = 'clip'; targetId = hit.clip.id; }
    }
    if (targetKind === 'clip') {
      const clip = (pro.state.tlClips || []).find((c) => c.id === targetId);
      if (!clip) return;
      pushUndo();
      clip.muted = !clip.muted;
      if (clip.muted) {
        clip._prevVol = clip.volume !== undefined ? clip.volume : 1;
        clip.volume = 0;
      } else {
        clip.volume = clip._prevVol !== undefined ? clip._prevVol : 1;
      }
      const pv = $('tl-preview-video');
      if (pv && cState.activeVidClipId === clip.id) pv.volume = clip.muted ? 0 : Math.min(1, Number(clip.volume) || 1);
      pro.renderBoard();
      if (I()) I().render();
      toast(clip.muted ? (isEn() ? 'Clip muted.' : 'Klip sessize alındı.') : (isEn() ? 'Clip unmuted.' : 'Klip sesi açıldı.'), 'info');
    } else if (targetKind === 'audio') {
      const tr = (pro.state.tlAudioTracks || []).find((a) => a.id === targetId);
      if (!tr) return;
      pushUndo();
      tr.muted = !tr.muted;
      if (tr.muted) {
        tr._prevVol = tr.volume !== undefined ? tr.volume : 1;
        tr.volume = 0;
      } else {
        tr.volume = tr._prevVol !== undefined ? tr._prevVol : 1;
      }
      const ap = $('tl-audio-preview');
      if (ap && pro.state.tlPreviewAudioId === tr.id) ap.volume = tr.muted ? 0 : Math.min(1, Number(tr.volume) || 1);
      pro.renderAudio();
      if (I()) I().render();
      toast(tr.muted ? (isEn() ? 'Audio muted.' : 'Ses sessize alındı.') : (isEn() ? 'Audio unmuted.' : 'Ses açıldı.'), 'info');
    }
  }

  function selectRelativeClip(dir) {
    const pro = P();
    if (!pro || !I()) return;
    const clips = pro.state.tlClips || [];
    if (!clips.length) return;
    const sel = I().getSelection();
    let idx = sel.kind === 'clip' ? clips.findIndex((c) => c.id === sel.id) : -1;
    idx = (idx + (dir >= 0 ? 1 : -1) + clips.length) % clips.length;
    let startAt = 0;
    for (let i = 0; i < idx; i++) startAt += clipDuration(clips[i]);
    I().select('clip', clips[idx].id);
    setPlayhead(startAt + 0.02, true);
  }

  function addCaptionAtPlayhead() {
    const pro = P();
    if (!pro || !I()) return;
    pushUndo();
    const st = Number(cState.playhead.toFixed(1));
    pro.state.tlCaptions.push({
      start_sec: st,
      end_sec: Number((st + 2.5).toFixed(1)),
      text: isEn() ? 'New caption' : 'Yeni altyazı',
      position: 'bottom',
      style: 'studio_bar',
    });
    const newIdx = pro.state.tlCaptions.length - 1;
    pro.renderBoard();
    I().select('caption', String(newIdx));
    toast(isEn() ? 'Caption added at playhead.' : 'Oynatma çubuğuna altyazı eklendi.', 'ok');
  }

  function syncToolbarButtons() {
    const hasSel = Boolean(I() && I().getSelection().kind);
    if ($('btn-tl-undo')) $('btn-tl-undo').disabled = !cState.undoStack.length;
    if ($('btn-tl-redo')) $('btn-tl-redo').disabled = !cState.redoStack.length;
    if ($('btn-tl-dup')) $('btn-tl-dup').disabled = !hasSel;
    if ($('btn-tl-del-selected')) $('btn-tl-del-selected').disabled = !hasSel;
    const hasClips = Boolean(P() && P().state.tlClips.length > 0);
    if ($('btn-tl-split')) $('btn-tl-split').disabled = !hasClips && !hasSel;
    if ($('btn-tl-extract-audio')) $('btn-tl-extract-audio').disabled = !hasClips;
  }

  function syncSelectionHighlight() {
    const sel = I() ? I().getSelection() : { kind: null, id: '' };
    document.querySelectorAll('#tl-clips-track [data-clip-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'clip' && el.dataset.clipId === sel.id);
    });
    document.querySelectorAll('#tl-audio-tracks [data-audio-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'audio' && el.dataset.audioId === sel.id);
    });
    document.querySelectorAll('#tl-caption-lane [data-cap-idx]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'caption' && el.dataset.capIdx === sel.id);
    });
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.syncSelection === 'function') {
      window.StudioTimelineDirect.syncSelection();
    }
    syncToolbarButtons();
  }

  function renderCaptionLane() {
    const lane = $('tl-caption-lane');
    const pro = P();
    if (!lane || !pro) return;
    while (lane.firstChild) lane.removeChild(lane.firstChild);
    const caps = pro.state.tlCaptions || [];
    if (!caps.length) {
      const hint = document.createElement('span');
      hint.className = 'font-mono text-[8px] text-muted';
      hint.textContent = isEn() ? 'T1 Captions: click + Add in left panel' : 'T1 Altyazı Kanalı: sol panelden + Ekle ile ekleyin';
      lane.appendChild(hint);
      return;
    }
    caps.forEach((cap, idx) => {
      const pill = document.createElement('button');
      pill.type = 'button';
      pill.dataset.capIdx = String(idx);
      pill.className = 'tl-cap-pill';
      const dur = Math.max(0.5, Number(cap.end_sec || 0) - Number(cap.start_sec || 0));
      pill.style.minWidth = `${Math.max(72, Math.round(dur * cState.zoomPx * 0.65))}px`;
      pill.textContent = `[${Number(cap.start_sec || 0).toFixed(1)}s] ${cap.text || (isEn() ? '(empty)' : '(boş)')}`;
      pill.addEventListener('click', () => {
        setPlayhead(Number(cap.start_sec || 0) + 0.1, true);
        if (I()) I().select('caption', String(idx));
      });
      lane.appendChild(pill);
    });
  }

  function decorateBoardCards() {
    const track = $('tl-clips-track');
    const pro = P();
    if (!track || !pro) return;
    const cards = Array.from(track.children).filter((el) => el.tagName === 'DIV' && el.draggable);
    cards.forEach((card, idx) => {
      const clip = pro.state.tlClips[idx];
      if (!clip) return;
      card.dataset.clipId = clip.id;
      const dur = clipDuration(clip);
      card.style.width = `${Math.max(168, Math.min(440, Math.round(dur * cState.zoomPx * 0.85)))}px`;

      // Add compact FX/YT/IMG badges if active
      const badges = [];
      if (clip.media_type === 'image') badges.push({ txt: 'IMG', cls: 'tl-badge' });
      if (clip.yt_session_id) badges.push({ txt: `YT #${(clip.yt_scene_index || 0) + 1} v${clip.yt_version || 1}`, cls: 'tl-badge is-yt' });
      if ((clip.filter_preset && clip.filter_preset !== 'none') || Number(clip.zoom || 1) > 1.02 || clip.rotation || clip.flip_h || clip.flip_v) {
        badges.push({ txt: 'FX', cls: 'tl-badge' });
      }
      if (clip.denoise || clip.voice_enhance || Math.abs(Number(clip.pitch_semitones || 0)) >= 0.5 || Math.abs(Number(clip.eq_bass || 0)) >= 1 || (clip.reverb && clip.reverb !== 'none')) {
        badges.push({ txt: 'EQ', cls: 'tl-badge' });
      }
      if (badges.length) {
        const brow = document.createElement('div');
        brow.className = 'flex items-center gap-1 flex-wrap';
        badges.forEach((b) => {
          const sp = document.createElement('span');
          sp.className = b.cls;
          sp.textContent = b.txt;
          brow.appendChild(sp);
        });
        card.appendChild(brow);
      }

      card.addEventListener('click', (ev) => {
        if (ev.target.closest('button, input, select')) return;
        if (I()) I().select('clip', clip.id);
      });
    });

    renderRuler();
    renderCaptionLane();
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.render === 'function') {
      window.StudioTimelineDirect.render();
    }
    syncSelectionHighlight();
  }

  function decorateAudioCards() {
    const lane = $('tl-audio-tracks');
    const pro = P();
    if (!lane || !pro) return;
    const cards = Array.from(lane.children).filter((el) => el.tagName === 'DIV');
    cards.forEach((card, idx) => {
      const tr = pro.state.tlAudioTracks[idx];
      if (!tr) return;
      card.dataset.audioId = tr.id;
      const badges = [];
      if (tr.denoise) badges.push('NR');
      if (tr.voice_enhance) badges.push('VO');
      if (Math.abs(Number(tr.pitch_semitones || 0)) >= 0.5) badges.push('PT');
      if (Math.abs(Number(tr.eq_bass || 0)) >= 1 || Math.abs(Number(tr.eq_mid || 0)) >= 1 || Math.abs(Number(tr.eq_treble || 0)) >= 1) badges.push('EQ');
      if (tr.reverb && tr.reverb !== 'none') badges.push('RV');
      if (badges.length) {
        const row = document.createElement('div');
        row.className = 'flex items-center gap-1 flex-wrap';
        badges.forEach((txt) => {
          const sp = document.createElement('span');
          sp.className = 'tl-badge';
          sp.textContent = txt;
          row.appendChild(sp);
        });
        card.appendChild(row);
      }
      card.addEventListener('click', (ev) => {
        if (ev.target.closest('button, input, select')) return;
        if (I()) I().select('audio', tr.id);
      });
    });
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.render === 'function') {
      window.StudioTimelineDirect.render();
    }
    syncSelectionHighlight();
  }

  function bindEvents() {
    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };
    on('btn-tl-undo', 'click', undo);
    on('btn-tl-redo', 'click', redo);
    on('btn-tl-play', 'click', togglePlay);
    on('btn-tl-reset-head', 'click', () => { stopPlayback(); setPlayhead(0, true); });
    on('btn-tl-split', 'click', splitAtPlayhead);
    on('btn-tl-dup', 'click', duplicateSelected);
    on('btn-tl-extract-audio', 'click', extractAudioFromSelectedClip);
    on('btn-tl-del-selected', 'click', deleteSelected);

    on('btn-tl-zoom-out', 'click', () => setZoom(cState.zoomPx - 12));
    on('btn-tl-zoom-in', 'click', () => setZoom(cState.zoomPx + 12));
    on('tl-zoom-slider', 'input', (ev) => setZoom(ev.target.value));

    const rulerWrap = $('tl-ruler-wrap');
    if (rulerWrap) {
      const scrubAt = (ev) => {
        const rect = rulerWrap.getBoundingClientRect();
        const x = Math.max(0, ev.clientX - rect.left + rulerWrap.scrollLeft);
        setPlayhead(x / cState.zoomPx, true);
      };
      rulerWrap.addEventListener('pointerdown', (ev) => {
        stopPlayback();
        cState.scrubbing = true;
        rulerWrap.setPointerCapture(ev.pointerId);
        scrubAt(ev);
      });
      rulerWrap.addEventListener('pointermove', (ev) => {
        if (!cState.scrubbing) return;
        scrubAt(ev);
      });
      rulerWrap.addEventListener('pointerup', () => { cState.scrubbing = false; });
      rulerWrap.addEventListener('pointercancel', () => { cState.scrubbing = false; });
    }

    // Keep native <video> Play/Pause controls synced with Timeline & separated A-TRACK audio
    const pv = $('tl-preview-video');
    if (pv) {
      pv.addEventListener('play', () => {
        if (cState.internalSeek || cState.playing) return;
        const total = totalSeqDur();
        if (!total) return;
        cState.playing = true;
        cState.lastFrameTs = 0;
        if ($('btn-tl-play')) $('btn-tl-play').textContent = '❚❚';
        if (A()) A().sync(cState.playhead, true, true);
        cState.rafId = requestAnimationFrame(playbackTick);
      });
      pv.addEventListener('pause', () => {
        if (cState.internalSeek || !cState.playing || pv.ended) return;
        stopPlayback();
      });
    }
  }

  window.StudioTimelineCapCut = {
    pushUndo,
    undo,
    redo,
    getZoom: () => cState.zoomPx,
    setZoom,
    getPlayhead: () => cState.playhead,
    setPlayhead,
    getTotalDuration: totalSeqDur,
    isPlaying: () => cState.playing,
    togglePlay,
    stopPlayback,
    splitAtPlayhead,
    duplicateSelected,
    extractAudioFromSelectedClip,
    deleteSelected,
    deleteItem,
    stepClipBoundary,
    trimSelectedToPlayhead,
    toggleMuteSelected,
    selectRelativeClip,
    addCaptionAtPlayhead,
    onBoardRender: decorateBoardCards,
    onAudioRender: decorateAudioCards,
    syncSelectionHighlight,
    onLanguageChange: () => {
      renderCaptionLane();
      syncToolbarButtons();
      if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.render === 'function') {
        window.StudioTimelineDirect.render();
      }
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
