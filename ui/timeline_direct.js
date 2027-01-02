/* Prometheus MOD-02T Direct Mouse-Drag Reposition & Edge-Handle Resize on Multi-Track Timeline */
(function () {
  'use strict';

  let syncingScroll = false;

  function $(id) {
    return document.getElementById(id);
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

  function S() {
    return window.__STUDIO01__ || null;
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function getZoom() {
    return C() && typeof C().getZoom === 'function' ? C().getZoom() : 42;
  }

  function clipEffDur(c) {
    const span = Math.max(0.25, (Number(c.end_sec) || Number(c.src_duration) || 5) - (Number(c.start_sec) || 0));
    return span / Math.max(0.25, Number(c.speed) || 1);
  }

  function audioEffDur(a) {
    const span = Math.max(0.2, (Number(a.end_sec) || Number(a.src_duration) || 5) - (Number(a.start_sec) || 0));
    return span / Math.max(0.25, Number(a.speed) || 1);
  }

  function showTooltip(text, x, y) {
    const tip = $('tl-drag-tooltip');
    if (!tip) return;
    tip.textContent = text;
    tip.style.left = `${Math.round(x + 12)}px`;
    tip.style.top = `${Math.round(y - 26)}px`;
    tip.classList.add('is-visible');
  }

  function hideTooltip() {
    const tip = $('tl-drag-tooltip');
    if (tip) tip.classList.remove('is-visible');
  }

  function snapSec(sec, zoom, extras) {
    const thresholdSec = 6 / Math.max(12, zoom);
    const targets = [0];
    if (C() && typeof C().getPlayhead === 'function') targets.push(C().getPlayhead());
    if (Array.isArray(extras)) {
      extras.forEach((v) => { if (Number.isFinite(v)) targets.push(v); });
    }
    for (let i = 0; i < targets.length; i++) {
      if (Math.abs(sec - targets[i]) <= thresholdSec) return targets[i];
    }
    return sec;
  }

  function getClipEdges() {
    const pro = P();
    const edges = [];
    if (!pro) return edges;
    let cur = 0;
    (pro.state.tlClips || []).forEach((c) => {
      edges.push(cur);
      cur += clipEffDur(c);
      edges.push(cur);
    });
    return edges;
  }

  function syncPlayhead() {
    const ph = $('tl-direct-playhead');
    if (!ph || !C()) return;
    const x = Math.round(C().getPlayhead() * getZoom());
    ph.style.left = `${x}px`;
  }

  function syncSelection() {
    const sel = I() ? I().getSelection() : { kind: null, id: '' };
    document.querySelectorAll('#tl-direct-v2 [data-d-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'overlay' && el.dataset.dId === sel.id);
    });
    document.querySelectorAll('#tl-direct-v1 [data-d-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'clip' && el.dataset.dId === sel.id);
    });
    document.querySelectorAll('#tl-direct-v1 [data-joint-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'transition' && el.dataset.jointId === sel.id);
    });
    document.querySelectorAll('#tl-direct-t1 [data-d-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'caption' && el.dataset.dId === sel.id);
    });
    document.querySelectorAll('#tl-direct-audio [data-d-id]').forEach((el) => {
      el.classList.toggle('tl-item-selected', sel.kind === 'audio' && el.dataset.dId === sel.id);
    });
  }

  function bindResizeHandle(el, block, side, onStart, onDrag, onDone) {
    el.addEventListener('pointerdown', (ev) => {
      ev.stopPropagation();
      ev.preventDefault();
      if (C() && typeof C().pushUndo === 'function') C().pushUndo();
      const startX = ev.clientX;
      const state = onStart();
      block.classList.add('is-resizing');
      el.setPointerCapture(ev.pointerId);

      const move = (mEv) => {
        const dx = mEv.clientX - startX;
        const msg = onDrag(dx, state);
        if (msg) showTooltip(msg, mEv.clientX, mEv.clientY);
      };
      const up = () => {
        block.classList.remove('is-resizing');
        hideTooltip();
        el.removeEventListener('pointermove', move);
        el.removeEventListener('pointerup', up);
        el.removeEventListener('pointercancel', up);
        onDone();
      };
      el.addEventListener('pointermove', move);
      el.addEventListener('pointerup', up);
      el.addEventListener('pointercancel', up);
    });
  }

  function clearEl(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function makeQuickDel(kind, id) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'tl-direct-del';
    b.textContent = '×';
    b.title = isEn() ? 'Delete (Del)' : 'Sil (Del)';
    b.addEventListener('pointerdown', (ev) => {
      ev.stopPropagation();
    });
    b.addEventListener('click', (ev) => {
      ev.stopPropagation();
      ev.preventDefault();
      if (C() && typeof C().deleteItem === 'function') C().deleteItem(kind, id);
    });
    return b;
  }

  function packTrackRows(items, getRange) {
    const rowEnds = [];
    return items.map((item) => {
      const [st, en] = getRange(item);
      let rowIdx = rowEnds.findIndex((endT) => st >= endT - 0.04);
      if (rowIdx < 0) {
        rowIdx = rowEnds.length;
        rowEnds.push(en);
      } else {
        rowEnds[rowIdx] = Math.max(rowEnds[rowIdx], en);
      }
      return { item, rowIdx, st, en };
    });
  }

  function render() {
    const canvas = $('tl-direct-canvas');
    const v2Lane = $('tl-direct-v2');
    const vLane = $('tl-direct-v1');
    const tLane = $('tl-direct-t1');
    const aLane = $('tl-direct-audio');
    const pro = P();
    if (!canvas || !vLane || !tLane || !aLane || !pro) return;

    const zoom = getZoom();
    let totalDur = 0;
    (pro.state.tlClips || []).forEach((c) => { totalDur += clipEffDur(c); });
    (pro.state.tlOverlays || []).forEach((o) => { totalDur = Math.max(totalDur, (Number(o.offset_sec) || 0) + audioEffDur(o)); });
    (pro.state.tlCaptions || []).forEach((c) => { totalDur = Math.max(totalDur, Number(c.end_sec) || 0); });
    (pro.state.tlAudioTracks || []).forEach((a) => { totalDur = Math.max(totalDur, (Number(a.offset_sec) || 0) + audioEffDur(a)); });

    const widthPx = Math.max(600, Math.ceil((Math.max(10, totalDur) + 3) * zoom));
    canvas.style.width = `${widthPx}px`;
    [v2Lane, vLane, tLane, aLane].forEach((ln) => {
      if (!ln) return;
      ln.style.backgroundSize = `${Math.max(20, Math.round(zoom))}px 100%`;
      clearEl(ln);
    });

    // --- Lane V2+: Video & Photo Overlays (PiP, multi-row auto-stacked, drag + head/tail trim) ---
    if (v2Lane) {
      const ovList = Array.isArray(pro.state.tlOverlays) ? pro.state.tlOverlays : [];
      const ovPacked = packTrackRows(ovList, (ov) => {
        const off = Math.max(0, Number(ov.offset_sec) || 0);
        return [off, off + audioEffDur(ov)];
      });
      const ovRows = Math.max(1, ovPacked.reduce((mx, p) => Math.max(mx, p.rowIdx + 1), 0));
      const ovLaneH = Math.max(36, ovRows * 33 + 4);
      v2Lane.style.height = `${ovLaneH}px`;
      const v2LabelEl = document.querySelector('#tl-direct-stage .tl-lane-label.is-v2');
      if (v2LabelEl) v2LabelEl.style.height = `${ovLaneH}px`;

      ovPacked.forEach(({ item: ov, rowIdx }) => {
        const off = Math.max(0, Number(ov.offset_sec) || 0);
        const effDur = audioEffDur(ov);
        const isImg = ov.media_type === 'image';
        const blk = document.createElement('div');
        blk.className = isImg ? 'tl-direct-block is-overlay is-ov-img' : 'tl-direct-block is-overlay';
        blk.dataset.dId = ov.id;
        blk.style.top = `${4 + rowIdx * 33}px`;
        blk.style.left = `${Math.round(off * zoom)}px`;
        blk.style.width = `${Math.max(28, Math.round(effDur * zoom))}px`;
        if (ov.thumb_data_url || ov.image_url) {
          const bg = ov.thumb_data_url || ov.image_url;
          const tint = isImg ? 'rgba(56,189,248,0.22)' : 'rgba(168,85,247,0.24)';
          blk.style.backgroundImage = `linear-gradient(90deg, rgba(16,17,20,0.74), ${tint}), url("${bg}")`;
          blk.style.backgroundSize = 'cover';
          blk.style.backgroundPosition = 'center';
        }
        const hL = document.createElement('span');
        hL.className = 'tl-resize-handle-l';
        const hR = document.createElement('span');
        hR.className = 'tl-resize-handle-r';
        const lbl = document.createElement('span');
        lbl.className = 'tl-direct-block-lbl';
        lbl.textContent = `${isImg ? 'IMG' : 'VID'} · ${ov.filename || 'overlay'}`;
        const dEl = document.createElement('span');
        dEl.className = 'tl-direct-block-dur';
        dEl.textContent = `${effDur.toFixed(1)}s`;
        blk.appendChild(hL);
        blk.appendChild(lbl);
        blk.appendChild(dEl);
        blk.appendChild(makeQuickDel('overlay', ov.id));
        blk.appendChild(hR);

        bindResizeHandle(hL, blk, 'l',
          () => ({ st: Number(ov.start_sec) || 0, en: Number(ov.end_sec) || Number(ov.src_duration) || 4, off: Number(ov.offset_sec) || 0, spd: Math.max(0.25, Number(ov.speed) || 1) }),
          (dx, o) => {
            if (isImg) {
              const dSec = dx / zoom;
              const newDur = Math.max(0.3, Math.min(60, (o.en - o.st) - dSec));
              const used = (o.en - o.st) - newDur;
              ov.offset_sec = Number(Math.max(0, o.off + used).toFixed(2));
              ov.end_sec = Number(newDur.toFixed(2));
              blk.style.left = `${Math.round(ov.offset_sec * zoom)}px`;
              blk.style.width = `${Math.max(28, Math.round(newDur * zoom))}px`;
              dEl.textContent = `${newDur.toFixed(1)}s`;
              return `${newDur.toFixed(1)}s`;
            }
            const nextSt = Math.max(0, Math.min(o.en - 0.25, o.st + (dx / zoom) * o.spd));
            ov.start_sec = Number(nextSt.toFixed(2));
            ov.offset_sec = Number(Math.max(0, o.off + (nextSt - o.st) / o.spd).toFixed(2));
            const newDur = (o.en - ov.start_sec) / o.spd;
            blk.style.left = `${Math.round(ov.offset_sec * zoom)}px`;
            blk.style.width = `${Math.max(28, Math.round(newDur * zoom))}px`;
            dEl.textContent = `${newDur.toFixed(1)}s`;
            return `IN ${ov.start_sec.toFixed(1)}s · ${newDur.toFixed(1)}s`;
          },
          () => { pro.renderBoard(); if (I()) I().render(); }
        );
        bindResizeHandle(hR, blk, 'r',
          () => ({ st: Number(ov.start_sec) || 0, en: Number(ov.end_sec) || Number(ov.src_duration) || 4, src: isImg ? 60 : (Number(ov.src_duration) || 60), spd: Math.max(0.25, Number(ov.speed) || 1) }),
          (dx, o) => {
            const nextEn = Math.max(o.st + 0.25, Math.min(o.src, o.en + (dx / zoom) * o.spd));
            ov.end_sec = Number(nextEn.toFixed(2));
            const newDur = (ov.end_sec - o.st) / o.spd;
            blk.style.width = `${Math.max(28, Math.round(newDur * zoom))}px`;
            dEl.textContent = `${newDur.toFixed(1)}s`;
            return `OUT ${ov.end_sec.toFixed(1)}s · ${newDur.toFixed(1)}s`;
          },
          () => { pro.renderBoard(); if (I()) I().render(); }
        );

        blk.addEventListener('pointerdown', (ev) => {
          if (ev.target === hL || ev.target === hR || (ev.target.closest && ev.target.closest('.tl-direct-del'))) return;
          const startX = ev.clientX;
          const origOff = Number(ov.offset_sec) || 0;
          let moved = false;
          blk.setPointerCapture(ev.pointerId);
          const move = (mEv) => {
            const dx = mEv.clientX - startX;
            if (!moved && Math.abs(dx) < 4) return;
            if (!moved) {
              moved = true;
              if (C() && typeof C().pushUndo === 'function') C().pushUndo();
              blk.classList.add('is-dragging');
            }
            const nxt = snapSec(Math.max(0, origOff + dx / zoom), zoom, getClipEdges());
            ov.offset_sec = Number(nxt.toFixed(2));
            blk.style.left = `${Math.round(ov.offset_sec * zoom)}px`;
            showTooltip(`V2+ ${ov.offset_sec.toFixed(1)}s`, mEv.clientX, mEv.clientY);
          };
          const up = () => {
            blk.classList.remove('is-dragging');
            hideTooltip();
            blk.removeEventListener('pointermove', move);
            blk.removeEventListener('pointerup', up);
            blk.removeEventListener('pointercancel', up);
            if (!moved) {
              if (I()) I().select('overlay', ov.id);
              if (C()) C().setPlayhead(origOff + 0.02, true);
              return;
            }
            pro.renderBoard();
            if (window.StudioTimelineOverlays) window.StudioTimelineOverlays.sync(C() ? C().getPlayhead() : 0, C() ? C().isPlaying() : false, false);
            if (I()) I().render();
          };
          blk.addEventListener('pointermove', move);
          blk.addEventListener('pointerup', up);
          blk.addEventListener('pointercancel', up);
        });

        v2Lane.appendChild(blk);
      });
    }

    // --- Lane V1: Video Clips (edge-trim + drag-reorder) ---
    let cursor = 0;
    (pro.state.tlClips || []).forEach((clip, idx) => {
      const dur = clipEffDur(clip);
      const startAt = cursor;
      cursor += dur;

      const blk = document.createElement('div');
      const isImg = clip.media_type === 'image';
      blk.className = isImg ? 'tl-direct-block is-video is-photo' : 'tl-direct-block is-video';
      blk.dataset.dId = clip.id;
      blk.style.left = `${Math.round(startAt * zoom)}px`;
      blk.style.width = `${Math.max(26, Math.round(dur * zoom) - 1)}px`;
      if (clip.thumb_data_url || clip.image_url) {
        const bgUrl = clip.thumb_data_url || clip.image_url;
        const tint = isImg ? 'rgba(56,189,248,0.22)' : 'rgba(234,90,28,0.18)';
        blk.style.backgroundImage = `linear-gradient(90deg, rgba(16,17,20,0.72), ${tint}), url("${bgUrl}")`;
        blk.style.backgroundSize = 'cover';
        blk.style.backgroundPosition = 'center';
      }

      const hL = document.createElement('span');
      hL.className = 'tl-resize-handle-l';
      const hR = document.createElement('span');
      hR.className = 'tl-resize-handle-r';
      const topRow = document.createElement('div');
      topRow.className = 'tl-v1-top';
      const lbl = document.createElement('span');
      lbl.className = 'tl-direct-block-lbl';
      lbl.textContent = `${idx + 1}. ${clip.filename || 'clip'}`;
      topRow.appendChild(lbl);
      if (clip.effect_preset && clip.effect_preset !== 'none') {
        const fxBadge = document.createElement('span');
        fxBadge.className = 'tl-fx-badge';
        fxBadge.textContent = 'FX';
        topRow.appendChild(fxBadge);
      }
      const botRow = document.createElement('div');
      botRow.className = 'tl-v1-bot';
      const kindPill = document.createElement('span');
      kindPill.className = isImg ? 'tl-kind-pill is-img' : 'tl-kind-pill';
      kindPill.textContent = isImg ? 'IMG' : 'VID';
      const dEl = document.createElement('span');
      dEl.className = 'tl-direct-block-dur';
      dEl.textContent = `${dur.toFixed(1)}s`;
      botRow.appendChild(kindPill);
      botRow.appendChild(dEl);
      blk.appendChild(hL);
      blk.appendChild(topRow);
      blk.appendChild(botRow);
      blk.appendChild(makeQuickDel('clip', clip.id));
      blk.appendChild(hR);

      // Accept dragged FX or Transition cards directly onto V1 clip/photo blocks
      blk.addEventListener('dragover', (ev) => {
        const types = Array.from((ev.dataTransfer && ev.dataTransfer.types) || []);
        if (types.includes('application/x-studio01-effect') || types.includes('application/x-studio01-transition')) {
          ev.preventDefault();
          ev.stopPropagation();
          blk.classList.add('is-fx-drop-target');
        }
      });
      blk.addEventListener('dragleave', () => blk.classList.remove('is-fx-drop-target'));
      blk.addEventListener('drop', (ev) => {
        const types = Array.from((ev.dataTransfer && ev.dataTransfer.types) || []);
        blk.classList.remove('is-fx-drop-target');
        const fxMod = window.StudioTimelineEffects;
        if (!fxMod) return;
        if (types.includes('application/x-studio01-effect')) {
          ev.preventDefault();
          ev.stopPropagation();
          try {
            const payload = JSON.parse(ev.dataTransfer.getData('application/x-studio01-effect'));
            if (fxMod.applyEffectToClip(clip.id, payload.id, payload.intensity)) {
              const meta = fxMod.getEffectMeta(payload.id);
              const ctx = S();
              if (ctx && typeof ctx.showToast === 'function') {
                ctx.showToast(isEn() ? `FX applied: ${meta.label_en}` : `Efekt uygulandı: ${meta.label}`, 'ok');
              }
            }
          } catch {}
        } else if (types.includes('application/x-studio01-transition')) {
          ev.preventDefault();
          ev.stopPropagation();
          try {
            const payload = JSON.parse(ev.dataTransfer.getData('application/x-studio01-transition'));
            const clipsArr = pro.state.tlClips || [];
            const targetId = idx < clipsArr.length - 1 ? clip.id : (idx > 0 ? clipsArr[idx - 1].id : clip.id);
            if (fxMod.applyTransitionToClip(targetId, payload.id, payload.dur)) {
              const ctx = S();
              if (ctx && typeof ctx.showToast === 'function') {
                ctx.showToast(isEn() ? `Transition set: ${fxMod.trLabel(payload.id)}` : `Geçiş uygulandı: ${fxMod.trLabel(payload.id)}`, 'ok');
              }
            }
          } catch {}
        }
      });

      // Trim left handle (clip.start_sec)
      bindResizeHandle(hL, blk, 'l',
        () => ({ st: Number(clip.start_sec) || 0, en: Number(clip.end_sec) || Number(clip.src_duration) || 5, spd: Math.max(0.25, Number(clip.speed) || 1) }),
        (dx, st) => {
          const nextSt = Math.max(0, Math.min(st.en - 0.3, st.st + (dx / zoom) * st.spd));
          clip.start_sec = Number(nextSt.toFixed(2));
          const newDur = (st.en - clip.start_sec) / st.spd;
          blk.style.width = `${Math.max(26, Math.round(newDur * zoom) - 1)}px`;
          dEl.textContent = `${newDur.toFixed(1)}s`;
          return `IN ${clip.start_sec.toFixed(1)}s · ${newDur.toFixed(1)}s`;
        },
        () => { pro.renderBoard(); if (I()) I().render(); }
      );

      // Trim right handle (clip.end_sec — photos stretch freely up to 60s)
      bindResizeHandle(hR, blk, 'r',
        () => ({ st: Number(clip.start_sec) || 0, en: Number(clip.end_sec) || Number(clip.src_duration) || 5, src: clip.media_type === 'image' ? 60 : (Number(clip.src_duration) || 30), spd: Math.max(0.25, Number(clip.speed) || 1) }),
        (dx, st) => {
          const nextEn = Math.max(st.st + 0.3, Math.min(st.src, st.en + (dx / zoom) * st.spd));
          clip.end_sec = Number(nextEn.toFixed(2));
          const newDur = (clip.end_sec - st.st) / st.spd;
          blk.style.width = `${Math.max(26, Math.round(newDur * zoom) - 1)}px`;
          dEl.textContent = `${newDur.toFixed(1)}s`;
          return `OUT ${clip.end_sec.toFixed(1)}s · ${newDur.toFixed(1)}s`;
        },
        () => { pro.renderBoard(); if (I()) I().render(); }
      );

      // Body click (select) or horizontal drag (reorder in V1)
      blk.addEventListener('pointerdown', (ev) => {
        if (ev.target === hL || ev.target === hR || (ev.target.closest && ev.target.closest('.tl-direct-del'))) return;
        const startX = ev.clientX;
        const origLeft = startAt * zoom;
        let moved = false;
        blk.setPointerCapture(ev.pointerId);

        const move = (mEv) => {
          const dx = mEv.clientX - startX;
          if (!moved && Math.abs(dx) < 6) return;
          if (!moved) {
            moved = true;
            if (C() && typeof C().pushUndo === 'function') C().pushUndo();
            blk.classList.add('is-dragging');
          }
          blk.style.left = `${Math.max(0, Math.round(origLeft + dx))}px`;
          showTooltip(isEn() ? 'Drag to reorder' : 'Sırayı değiştirmek için bırak', mEv.clientX, mEv.clientY);
        };
        const up = (uEv) => {
          blk.classList.remove('is-dragging');
          hideTooltip();
          blk.removeEventListener('pointermove', move);
          blk.removeEventListener('pointerup', up);
          blk.removeEventListener('pointercancel', up);
          if (!moved) {
            if (I()) I().select('clip', clip.id);
            if (C()) C().setPlayhead(startAt + 0.02, true);
            return;
          }
          const dropX = Math.max(0, origLeft + (uEv.clientX - startX));
          const dropSec = dropX / zoom;
          let targetIdx = pro.state.tlClips.length - 1;
          let acc = 0;
          for (let j = 0; j < pro.state.tlClips.length; j++) {
            const d = clipEffDur(pro.state.tlClips[j]);
            if (dropSec < acc + d * 0.5) {
              targetIdx = j;
              break;
            }
            acc += d;
          }
          if (targetIdx !== idx) {
            const [item] = pro.state.tlClips.splice(idx, 1);
            pro.state.tlClips.splice(targetIdx, 0, item);
          }
          pro.renderBoard();
          if (I()) I().select('clip', clip.id);
        };
        blk.addEventListener('pointermove', move);
        blk.addEventListener('pointerup', up);
        blk.addEventListener('pointercancel', up);
      });

      vLane.appendChild(blk);

      // Clickable & Droppable Seam Transition Joint Pill between adjacent clips (Video ↔ Photo / Video ↔ Video / Photo ↔ Photo)
      if (idx < (pro.state.tlClips || []).length - 1) {
        const fxMod = window.StudioTimelineEffects;
        const trId = clip.transition || 'cut';
        const trMeta = fxMod ? fxMod.getTransitionMeta(trId) : { icon: '+', label: trId };
        const joint = document.createElement('button');
        joint.type = 'button';
        joint.className = trId !== 'cut' ? 'tl-joint-pill is-active' : 'tl-joint-pill';
        joint.dataset.jointId = clip.id;
        joint.style.left = `${Math.max(0, Math.round(cursor * zoom) - 9)}px`;
        joint.textContent = trId !== 'cut' ? (trMeta.icon || '◐') : '+';
        const pairTxt = fxMod ? fxMod.seamPairLabel(idx) : '';
        const trName = fxMod ? fxMod.trLabel(trId) : trId;
        const td = Number(clip.transition_dur || 0.5).toFixed(1);
        joint.title = trId !== 'cut'
          ? `${pairTxt} · ${trName} (${td}s)`
          : `${pairTxt} · ${isEn() ? 'Add transition (click or drop)' : 'Geçiş ekle (tıkla veya sürükle)'}`;
        joint.addEventListener('pointerdown', (ev) => {
          ev.stopPropagation();
        });
        joint.addEventListener('click', (ev) => {
          ev.stopPropagation();
          if (I()) I().select('transition', clip.id);
        });
        joint.addEventListener('dragover', (ev) => {
          const types = Array.from((ev.dataTransfer && ev.dataTransfer.types) || []);
          if (types.includes('application/x-studio01-transition')) {
            ev.preventDefault();
            ev.stopPropagation();
            joint.classList.add('is-drop-target');
          }
        });
        joint.addEventListener('dragleave', () => joint.classList.remove('is-drop-target'));
        joint.addEventListener('drop', (ev) => {
          const types = Array.from((ev.dataTransfer && ev.dataTransfer.types) || []);
          joint.classList.remove('is-drop-target');
          if (!types.includes('application/x-studio01-transition') || !fxMod) return;
          ev.preventDefault();
          ev.stopPropagation();
          try {
            const payload = JSON.parse(ev.dataTransfer.getData('application/x-studio01-transition'));
            if (fxMod.applyTransitionToClip(clip.id, payload.id, payload.dur)) {
              if (I()) I().select('transition', clip.id);
              const ctx = S();
              if (ctx && typeof ctx.showToast === 'function') {
                ctx.showToast(isEn() ? `Transition set: ${fxMod.trLabel(payload.id)}` : `Geçiş eklendi: ${fxMod.trLabel(payload.id)}`, 'ok');
              }
            }
          } catch {}
        });
        vLane.appendChild(joint);
      }
    });

    // --- Lane T1: Captions (auto-stacked rows + free horizontal slide + edge-resize) ---
    const capPacked = packTrackRows(pro.state.tlCaptions || [], (cap) => {
      const st = Math.max(0, Number(cap.start_sec) || 0);
      const en = Math.max(st + 0.3, Number(cap.end_sec) || st + 2.5);
      return [st, en];
    });
    const capRows = Math.max(1, capPacked.reduce((mx, p) => Math.max(mx, p.rowIdx + 1), 0));
    const capLaneH = Math.max(34, capRows * 30 + 4);
    tLane.style.height = `${capLaneH}px`;
    const tLabelEl = document.querySelector('#tl-direct-stage .tl-lane-label.is-t1');
    if (tLabelEl) tLabelEl.style.height = `${capLaneH}px`;

    capPacked.forEach(({ item: cap, rowIdx, st, en }, idx) => {
      const dur = en - st;

      const blk = document.createElement('div');
      blk.className = 'tl-direct-block is-caption';
      blk.dataset.dId = String(idx);
      blk.style.top = `${4 + rowIdx * 30}px`;
      blk.style.left = `${Math.round(st * zoom)}px`;
      blk.style.width = `${Math.max(24, Math.round(dur * zoom))}px`;

      const hL = document.createElement('span');
      hL.className = 'tl-resize-handle-l';
      const hR = document.createElement('span');
      hR.className = 'tl-resize-handle-r';
      const lbl = document.createElement('span');
      lbl.className = 'tl-direct-block-lbl';
      lbl.textContent = cap.text || (isEn() ? '(caption)' : '(altyazı)');
      blk.appendChild(hL);
      blk.appendChild(lbl);
      blk.appendChild(makeQuickDel('caption', String(idx)));
      blk.appendChild(hR);

      bindResizeHandle(hL, blk, 'l',
        () => ({ st: Number(cap.start_sec) || 0, en: Number(cap.end_sec) || 2.5 }),
        (dx, o) => {
          const nxt = snapSec(Math.max(0, Math.min(o.en - 0.3, o.st + dx / zoom)), zoom, getClipEdges());
          cap.start_sec = Number(nxt.toFixed(2));
          blk.style.left = `${Math.round(cap.start_sec * zoom)}px`;
          blk.style.width = `${Math.max(24, Math.round((o.en - cap.start_sec) * zoom))}px`;
          if (I()) I().applyLivePreview();
          return `${cap.start_sec.toFixed(1)}s → ${o.en.toFixed(1)}s`;
        },
        () => { pro.renderBoard(); if (I()) I().render(); }
      );
      bindResizeHandle(hR, blk, 'r',
        () => ({ st: Number(cap.start_sec) || 0, en: Number(cap.end_sec) || 2.5 }),
        (dx, o) => {
          const nxt = snapSec(Math.max(o.st + 0.3, o.en + dx / zoom), zoom, getClipEdges());
          cap.end_sec = Number(nxt.toFixed(2));
          blk.style.width = `${Math.max(24, Math.round((cap.end_sec - o.st) * zoom))}px`;
          if (I()) I().applyLivePreview();
          return `${o.st.toFixed(1)}s → ${cap.end_sec.toFixed(1)}s`;
        },
        () => { pro.renderBoard(); if (I()) I().render(); }
      );

      blk.addEventListener('pointerdown', (ev) => {
        if (ev.target === hL || ev.target === hR || (ev.target.closest && ev.target.closest('.tl-direct-del'))) return;
        const startX = ev.clientX;
        const oSt = Number(cap.start_sec) || 0;
        const oEn = Math.max(oSt + 0.3, Number(cap.end_sec) || oSt + 2.5);
        const span = oEn - oSt;
        let moved = false;
        blk.setPointerCapture(ev.pointerId);

        const move = (mEv) => {
          const dx = mEv.clientX - startX;
          if (!moved && Math.abs(dx) < 4) return;
          if (!moved) {
            moved = true;
            if (C() && typeof C().pushUndo === 'function') C().pushUndo();
            blk.classList.add('is-dragging');
          }
          const nxtSt = snapSec(Math.max(0, oSt + dx / zoom), zoom, getClipEdges());
          cap.start_sec = Number(nxtSt.toFixed(2));
          cap.end_sec = Number((nxtSt + span).toFixed(2));
          blk.style.left = `${Math.round(cap.start_sec * zoom)}px`;
          if (I()) I().applyLivePreview();
          showTooltip(`${cap.start_sec.toFixed(1)}s → ${cap.end_sec.toFixed(1)}s`, mEv.clientX, mEv.clientY);
        };
        const up = () => {
          blk.classList.remove('is-dragging');
          hideTooltip();
          blk.removeEventListener('pointermove', move);
          blk.removeEventListener('pointerup', up);
          blk.removeEventListener('pointercancel', up);
          if (!moved) {
            if (I()) I().select('caption', String(idx));
            if (C()) C().setPlayhead(oSt + 0.05, true);
            return;
          }
          pro.renderBoard();
          if (I()) I().render();
        };
        blk.addEventListener('pointermove', move);
        blk.addEventListener('pointerup', up);
        blk.addEventListener('pointercancel', up);
      });

      tLane.appendChild(blk);
    });

    // --- Lane A+: Audio Tracks (auto-stacked rows + free horizontal drag + NLE trim) ---
    const audPacked = packTrackRows(pro.state.tlAudioTracks || [], (tr) => {
      const off = Math.max(0, Number(tr.offset_sec) || 0);
      return [off, off + audioEffDur(tr)];
    });
    const audRows = Math.max(1, audPacked.reduce((mx, p) => Math.max(mx, p.rowIdx + 1), 0));
    const audLaneH = Math.max(38, audRows * 33 + 5);
    aLane.style.height = `${audLaneH}px`;
    const aLabelEl = document.querySelector('#tl-direct-stage .tl-lane-label.is-a1');
    if (aLabelEl) aLabelEl.style.height = `${audLaneH}px`;

    audPacked.forEach(({ item: tr, rowIdx }) => {
      const off = Math.max(0, Number(tr.offset_sec) || 0);
      const effDur = audioEffDur(tr);
      const blk = document.createElement('div');
      blk.className = 'tl-direct-block is-audio';
      blk.dataset.dId = tr.id;
      blk.style.top = `${4 + rowIdx * 33}px`;
      blk.style.left = `${Math.round(off * zoom)}px`;
      blk.style.width = `${Math.max(26, Math.round(effDur * zoom))}px`;
      if (tr.muted) blk.style.opacity = '0.45';

      const hL = document.createElement('span');
      hL.className = 'tl-resize-handle-l';
      const hR = document.createElement('span');
      hR.className = 'tl-resize-handle-r';
      const lbl = document.createElement('span');
      lbl.className = 'tl-direct-block-lbl';
      lbl.textContent = tr.filename || 'audio';
      const dEl = document.createElement('span');
      dEl.className = 'tl-direct-block-dur';
      dEl.textContent = `${effDur.toFixed(1)}s`;
      blk.appendChild(hL);
      blk.appendChild(lbl);
      blk.appendChild(dEl);
      blk.appendChild(makeQuickDel('audio', tr.id));
      blk.appendChild(hR);

      // Left handle trims head while anchoring tail position
      bindResizeHandle(hL, blk, 'l',
        () => ({ st: Number(tr.start_sec) || 0, en: Number(tr.end_sec) || Number(tr.src_duration) || 5, off: Number(tr.offset_sec) || 0, spd: Math.max(0.25, Number(tr.speed) || 1) }),
        (dx, o) => {
          const dSrc = (dx / zoom) * o.spd;
          const nextSt = Math.max(0, Math.min(o.en - 0.2, o.st + dSrc));
          const usedDeltaSec = (nextSt - o.st) / o.spd;
          tr.start_sec = Number(nextSt.toFixed(2));
          tr.offset_sec = Number(Math.max(0, o.off + usedDeltaSec).toFixed(2));
          const newDur = (o.en - tr.start_sec) / o.spd;
          blk.style.left = `${Math.round(tr.offset_sec * zoom)}px`;
          blk.style.width = `${Math.max(26, Math.round(newDur * zoom))}px`;
          dEl.textContent = `${newDur.toFixed(1)}s`;
          return `IN ${tr.start_sec.toFixed(1)}s · POS ${tr.offset_sec.toFixed(1)}s`;
        },
        () => { pro.renderAudio(); if (I()) I().render(); }
      );

      // Right handle trims tail
      bindResizeHandle(hR, blk, 'r',
        () => ({ st: Number(tr.start_sec) || 0, en: Number(tr.end_sec) || Number(tr.src_duration) || 5, src: Number(tr.src_duration) || 60, spd: Math.max(0.25, Number(tr.speed) || 1) }),
        (dx, o) => {
          const nextEn = Math.max(o.st + 0.2, Math.min(o.src, o.en + (dx / zoom) * o.spd));
          tr.end_sec = Number(nextEn.toFixed(2));
          const newDur = (tr.end_sec - o.st) / o.spd;
          blk.style.width = `${Math.max(26, Math.round(newDur * zoom))}px`;
          dEl.textContent = `${newDur.toFixed(1)}s`;
          return `OUT ${tr.end_sec.toFixed(1)}s · ${newDur.toFixed(1)}s`;
        },
        () => { pro.renderAudio(); if (I()) I().render(); }
      );

      blk.addEventListener('pointerdown', (ev) => {
        if (ev.target === hL || ev.target === hR || (ev.target.closest && ev.target.closest('.tl-direct-del'))) return;
        const startX = ev.clientX;
        const origOff = Number(tr.offset_sec) || 0;
        let moved = false;
        blk.setPointerCapture(ev.pointerId);

        const move = (mEv) => {
          const dx = mEv.clientX - startX;
          if (!moved && Math.abs(dx) < 4) return;
          if (!moved) {
            moved = true;
            if (C() && typeof C().pushUndo === 'function') C().pushUndo();
            blk.classList.add('is-dragging');
          }
          const nxt = snapSec(Math.max(0, origOff + dx / zoom), zoom, getClipEdges());
          tr.offset_sec = Number(nxt.toFixed(2));
          blk.style.left = `${Math.round(tr.offset_sec * zoom)}px`;
          showTooltip(`${isEn() ? 'POS' : 'KONUM'} ${tr.offset_sec.toFixed(1)}s`, mEv.clientX, mEv.clientY);
        };
        const up = () => {
          blk.classList.remove('is-dragging');
          hideTooltip();
          blk.removeEventListener('pointermove', move);
          blk.removeEventListener('pointerup', up);
          blk.removeEventListener('pointercancel', up);
          if (!moved) {
            if (I()) I().select('audio', tr.id);
            return;
          }
          pro.renderAudio();
          if (I()) I().render();
        };
        blk.addEventListener('pointermove', move);
        blk.addEventListener('pointerup', up);
        blk.addEventListener('pointercancel', up);
      });

      aLane.appendChild(blk);
    });

    syncPlayhead();
    syncSelection();
  }

  function bindEvents() {
    const scrollEl = $('tl-direct-scroll');
    const rulerWrap = $('tl-ruler-wrap');
    if (scrollEl && rulerWrap) {
      scrollEl.addEventListener('scroll', () => {
        if (syncingScroll) return;
        syncingScroll = true;
        rulerWrap.scrollLeft = scrollEl.scrollLeft;
        syncingScroll = false;
      });
      rulerWrap.addEventListener('scroll', () => {
        if (syncingScroll) return;
        syncingScroll = true;
        scrollEl.scrollLeft = rulerWrap.scrollLeft;
        syncingScroll = false;
      });
    }

    // Clicking empty space on any lane jumps the playhead there
    ['tl-direct-v2', 'tl-direct-v1', 'tl-direct-t1', 'tl-direct-audio'].forEach((id) => {
      const ln = $(id);
      if (!ln) return;
      ln.addEventListener('pointerdown', (ev) => {
        if (ev.target !== ln) return;
        const rect = ln.getBoundingClientRect();
        const x = Math.max(0, ev.clientX - rect.left);
        if (C()) C().setPlayhead(x / getZoom(), true);
      });
    });

    // Drop Videos or Photos directly onto V2+ overlay lane
    const v2Lane = $('tl-direct-v2');
    if (v2Lane) {
      v2Lane.addEventListener('dragover', (ev) => {
        const types = Array.from((ev.dataTransfer && ev.dataTransfer.types) || []);
        if (types.includes('application/x-studio01-image') || types.includes('application/x-studio01-video') || types.includes('Files')) {
          ev.preventDefault();
          ev.stopPropagation();
          v2Lane.classList.add('is-v2-drop-target');
        }
      });
      v2Lane.addEventListener('dragleave', () => v2Lane.classList.remove('is-v2-drop-target'));
      v2Lane.addEventListener('drop', async (ev) => {
        const types = Array.from((ev.dataTransfer && ev.dataTransfer.types) || []);
        v2Lane.classList.remove('is-v2-drop-target');
        const ovMod = window.StudioTimelineOverlays;
        if (!ovMod) return;
        const rect = v2Lane.getBoundingClientRect();
        const dropSec = Math.max(0, (ev.clientX - rect.left) / getZoom());
        if (types.includes('application/x-studio01-image')) {
          ev.preventDefault(); ev.stopPropagation();
          try {
            const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-image'));
            ovMod.addOverlay(item, 'image', dropSec);
          } catch {}
        } else if (types.includes('application/x-studio01-video')) {
          ev.preventDefault(); ev.stopPropagation();
          try {
            const item = JSON.parse(ev.dataTransfer.getData('application/x-studio01-video'));
            ovMod.addOverlay(item, 'video', dropSec);
          } catch {}
        } else if (types.includes('Files') && ev.dataTransfer.files && ev.dataTransfer.files.length) {
          ev.preventDefault(); ev.stopPropagation();
          const ctx = S();
          const b = ctx && ctx.state ? ctx.state.api : null;
          if (!ctx || !b) return;
          for (let i = 0; i < ev.dataTransfer.files.length; i++) {
            const f = ev.dataTransfer.files[i];
            const ext = (f.name.split('.').pop() || '').toLowerCase();
            if (['png', 'jpg', 'jpeg', 'webp'].includes(ext)) {
              const dUrl = await ctx.readFileAsDataUrl(f);
              const res = await b.import_dropped_image(f.name, dUrl);
              if (res && res.ok) ovMod.addOverlay(res, 'image', dropSec);
            } else if (['mp4', 'webm', 'mov'].includes(ext)) {
              const dUrl = await ctx.readFileAsDataUrl(f);
              const res = await b.import_dropped_video(f.name, dUrl);
              if (res && res.ok) ovMod.addOverlay(res, 'video', dropSec);
            }
          }
        }
      });
    }

    render();
  }

  window.StudioTimelineDirect = {
    render,
    syncPlayhead,
    syncSelection,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
