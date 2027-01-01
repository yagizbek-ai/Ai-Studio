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
    scrubbing: false,
    undoStack: [],
    redoStack: [],
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function P() {
    return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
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
  }

  function seekVideoToPlayhead() {
    const pro = P();
    const pv = $('tl-preview-video');
    if (!pro || !pv) return;
    const hit = resolveClipAt(cState.playhead);
    if (!hit || !hit.clip.video_url) {
      if (I()) I().applyLivePreview(cState.playhead);
      return;
    }
    const srcTime = (Number(hit.clip.start_sec) || 0) + hit.localSec * Math.max(0.25, Number(hit.clip.speed) || 1);
    if (cState.activeVidClipId !== hit.clip.id || pv.getAttribute('src') !== hit.clip.video_url) {
      cState.activeVidClipId = hit.clip.id;
      pv.src = hit.clip.video_url;
      pv.playbackRate = Math.max(0.25, Math.min(4.0, Number(hit.clip.speed) || 1));
      pv.volume = hit.clip.muted ? 0 : Math.min(1, hit.clip.volume !== undefined ? Number(hit.clip.volume) : 1);
      if ($('tl-stage-filename')) $('tl-stage-filename').textContent = hit.clip.filename || 'clip.mp4';
      const wrap = $('tl-preview-wrap');
      const em = $('tl-preview-empty');
      if (wrap) { wrap.classList.remove('hidden'); wrap.classList.add('flex'); }
      if (em) { em.classList.add('hidden'); em.classList.remove('flex'); }
      pv.onloadedmetadata = () => {
        try { pv.currentTime = Math.min(Math.max(0, srcTime), Math.max(0, (pv.duration || srcTime) - 0.05)); } catch {}
        if (cState.playing) pv.play().catch(() => {});
      };
    } else {
      pv.playbackRate = Math.max(0.25, Math.min(4.0, Number(hit.clip.speed) || 1));
      pv.volume = hit.clip.muted ? 0 : Math.min(1, hit.clip.volume !== undefined ? Number(hit.clip.volume) : 1);
      if (Math.abs((pv.currentTime || 0) - srcTime) > 0.14) {
        try { pv.currentTime = Math.min(Math.max(0, srcTime), Math.max(0, (pv.duration || srcTime) - 0.05)); } catch {}
      }
    }
    if (I()) I().applyLivePreview(cState.playhead);
  }

  function setPlayhead(sec, doSeek) {
    const maxSec = Math.max(0, totalSeqDur());
    cState.playhead = Math.max(0, Math.min(maxSec || 600, Number(sec) || 0));
    const head = $('tl-playhead');
    if (head) head.style.left = `${Math.round(cState.playhead * cState.zoomPx)}px`;
    const tc = $('tl-timecode');
    if (tc) tc.textContent = `${fmtTime(cState.playhead)} / ${fmtTime(maxSec)}`;
    if (doSeek) seekVideoToPlayhead();
    else if (I()) I().applyLivePreview(cState.playhead);
  }

  function stopPlayback() {
    cState.playing = false;
    if (cState.rafId) {
      cancelAnimationFrame(cState.rafId);
      cState.rafId = 0;
    }
    const pv = $('tl-preview-video');
    if (pv) pv.pause();
    const btn = $('btn-tl-play');
    if (btn) btn.textContent = '▶';
  }

  function playbackTick(ts) {
    if (!cState.playing) return;
    if (!cState.lastFrameTs) cState.lastFrameTs = ts;
    const dt = Math.min(0.12, (ts - cState.lastFrameTs) / 1000);
    cState.lastFrameTs = ts;
    const total = totalSeqDur();
    const nextPh = cState.playhead + dt;
    if (nextPh >= total) {
      setPlayhead(total, false);
      stopPlayback();
      return;
    }
    setPlayhead(nextPh, true);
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
    seekVideoToPlayhead();
    const pv = $('tl-preview-video');
    if (pv && pv.getAttribute('src')) pv.play().catch(() => {});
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
    pro.state.tlAudioTracks.push(audioTrack);
    pro.renderBoard();
    pro.renderAudio();
    I().select('audio', audioTrack.id);
    toast(isEn() ? 'Audio extracted to A-TRACK.' : 'Klibin sesi A-TRACK kanalına ayrıldı.', 'ok');
  }

  function deleteSelected() {
    const pro = P();
    if (!pro || !I()) return;
    const sel = I().getSelection();
    if (!sel.kind || !sel.id) return;
    pushUndo();
    if (sel.kind === 'clip') {
      const idx = pro.state.tlClips.findIndex((c) => c.id === sel.id);
      if (idx >= 0) pro.state.tlClips.splice(idx, 1);
      pro.renderBoard();
    } else if (sel.kind === 'audio') {
      const idx = pro.state.tlAudioTracks.findIndex((a) => a.id === sel.id);
      if (idx >= 0) pro.state.tlAudioTracks.splice(idx, 1);
      pro.renderAudio();
    } else if (sel.kind === 'caption') {
      const idx = parseInt(sel.id, 10);
      if (Number.isFinite(idx) && pro.state.tlCaptions[idx]) pro.state.tlCaptions.splice(idx, 1);
      pro.renderBoard();
    }
    I().select(null, '');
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

      // Add compact FX/YT badges if active
      const badges = [];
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

    const setZoom = (val) => {
      cState.zoomPx = Math.max(20, Math.min(120, Math.round(Number(val) || 42)));
      if ($('tl-zoom-slider')) $('tl-zoom-slider').value = String(cState.zoomPx);
      decorateBoardCards();
    };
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

    document.addEventListener('keydown', (ev) => {
      const ctx = S();
      if (!ctx || ctx.state.activeTab !== 'timeline') return;
      const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z') {
        ev.preventDefault();
        if (ev.shiftKey) redo();
        else undo();
      } else if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'y') {
        ev.preventDefault();
        redo();
      } else if (ev.key === ' ') {
        ev.preventDefault();
        togglePlay();
      } else if (ev.key.toLowerCase() === 'b' && (ev.ctrlKey || ev.metaKey)) {
        ev.preventDefault();
        splitAtPlayhead();
      }
    });
  }

  window.StudioTimelineCapCut = {
    pushUndo,
    undo,
    redo,
    getPlayhead: () => cState.playhead,
    setPlayhead,
    onBoardRender: decorateBoardCards,
    onAudioRender: decorateAudioCards,
    syncSelectionHighlight,
    stopPlayback,
    onLanguageChange: () => {
      renderCaptionLane();
      syncToolbarButtons();
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
