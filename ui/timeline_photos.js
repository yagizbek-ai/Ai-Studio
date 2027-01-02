/* Prometheus MOD-02T Timeline Photo Bin & Photo-Clip Insertion (classic script for file:// WebView2) */
(function () {
  'use strict';

  let photoCache = [];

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

  function api() {
    const ctx = S();
    return ctx && ctx.state ? ctx.state.api : null;
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function tr(key, fallback) {
    const ctx = S();
    if (ctx && typeof ctx.t === 'function') {
      const val = ctx.t(key);
      if (val && val !== key) return val;
    }
    return fallback !== undefined ? fallback : key;
  }

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function clipStartOffset(targetId) {
    const pro = P();
    if (!pro) return 0;
    let cursor = 0;
    const clips = pro.state.tlClips || [];
    for (let i = 0; i < clips.length; i++) {
      const c = clips[i];
      if (c.id === targetId) return cursor;
      const span = Math.max(0.25, (Number(c.end_sec) || Number(c.src_duration) || 4) - (Number(c.start_sec) || 0));
      cursor += span / Math.max(0.25, Number(c.speed) || 1);
    }
    return 0;
  }

  function addPhotoToTimeline(item, insertIdx, msgKey) {
    const pro = P();
    if (!pro || !item || !item.abs_path) return;
    if (C() && typeof C().pushUndo === 'function') C().pushUndo();

    const imgUrl = item.image_url || item.data_url || '';
    const clip = {
      id: `img_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
      media_type: 'image',
      video_path: item.abs_path,
      image_url: imgUrl,
      thumb_data_url: item.thumb_data_url || imgUrl,
      filename: item.filename || 'photo.png',
      src_duration: 60,
      start_sec: 0,
      end_sec: 4.0,
      speed: 1.0,
      volume: 0,
      muted: true,
      transition: 'dissolve',
      transition_dur: 0.5,
      fit_mode: 'cover',
      scale_x: 100,
      scale_y: 100,
      lock_aspect: true,
      pos_x: 0,
      pos_y: 0,
      bg_color: '#111111',
      opacity: 100,
      photo_motion: 'none',
    };
    if (typeof insertIdx === 'number' && insertIdx >= 0 && insertIdx <= pro.state.tlClips.length) {
      pro.state.tlClips.splice(insertIdx, 0, clip);
    } else {
      pro.state.tlClips.push(clip);
    }
    pro.renderBoard();
    if (I()) I().select('clip', clip.id);
    if (C()) C().setPlayhead(clipStartOffset(clip.id) + 0.02, true);
    toast(tr(msgKey || 'tl.photoAdded', 'Fotoğraf zaman çizelgesine eklendi.'), 'ok');
  }

  async function refreshPhotoBin() {
    const bridge = api();
    const bin = $('tl-photo-bin');
    if (!bridge || !bin || typeof bridge.list_images !== 'function') return;
    try {
      const list = await bridge.list_images();
      photoCache = Array.isArray(list) ? list : [];
      const pro = P();
      if (pro && pro.state.tlBinTab === 'photos' && $('tl-bin-count')) {
        $('tl-bin-count').textContent = String(photoCache.length);
      }
      while (bin.firstChild) bin.removeChild(bin.firstChild);
      if (!photoCache.length) {
        const em = document.createElement('p');
        em.className = 'col-span-2 font-mono text-[9px] text-muted text-center py-4 border border-dashed border-line';
        em.textContent = tr('tl.photoBinEmpty', 'Henüz fotoğraf bulunamadı.');
        bin.appendChild(em);
        return;
      }
      photoCache.forEach((item) => {
        const card = document.createElement('div');
        card.draggable = true;
        card.className = 'border border-line bg-panel hover:border-[#38BDF8] overflow-hidden flex flex-col cursor-grab active:cursor-grabbing select-none';
        card.addEventListener('dragstart', (ev) => {
          ev.stopPropagation();
          try {
            ev.dataTransfer.setData('application/x-studio01-image', JSON.stringify(item));
            ev.dataTransfer.effectAllowed = 'copy';
          } catch {}
        });

        const imWrap = document.createElement('div');
        imWrap.className = 'relative h-16 bg-bg overflow-hidden';
        const im = document.createElement('img');
        im.src = item.image_url || item.data_url || '';
        im.alt = item.filename || 'photo';
        im.className = 'w-full h-full object-cover';
        imWrap.appendChild(im);

        const addBtn = document.createElement('button');
        addBtn.type = 'button';
        addBtn.textContent = '+';
        addBtn.title = isEn() ? 'Add photo to timeline' : 'Fotoğrafı kurguya ekle';
        addBtn.className = 'absolute top-1 right-1 font-mono text-[10px] leading-none bg-bg/90 border border-[#38BDF8]/70 text-[#38BDF8] hover:bg-[#38BDF8] hover:text-[#111111] px-1.5 py-0.5 cursor-pointer';
        addBtn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          addPhotoToTimeline(item);
        });
        imWrap.appendChild(addBtn);

        const meta = document.createElement('div');
        meta.className = 'px-1.5 py-1 flex items-center justify-between gap-1 font-mono text-[8px] text-muted';
        const nm = document.createElement('span');
        nm.className = 'truncate text-ink';
        nm.textContent = item.filename || 'photo.png';
        const dims = document.createElement('span');
        dims.className = 'shrink-0';
        dims.textContent = item.width && item.height ? `${item.width}×${item.height}` : '';
        meta.appendChild(nm);
        meta.appendChild(dims);

        card.appendChild(imWrap);
        card.appendChild(meta);
        card.addEventListener('click', () => addPhotoToTimeline(item));
        bin.appendChild(card);
      });
    } catch {}
  }

  function bindEvents() {
    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };

    on('btn-tl-bin-photos', 'click', () => {
      const pro = P();
      if (pro && typeof pro.switchBinTab === 'function') {
        pro.switchBinTab('photos');
        return;
      }
      if (!pro) return;
      pro.state.tlBinTab = 'photos';
      if ($('btn-tl-bin-videos')) $('btn-tl-bin-videos').classList.remove('active');
      if ($('btn-tl-bin-audio')) $('btn-tl-bin-audio').classList.remove('active');
      if ($('btn-tl-bin-photos')) $('btn-tl-bin-photos').classList.add('active');
      if ($('tl-video-bin-body')) $('tl-video-bin-body').classList.add('hidden');
      if ($('tl-audio-bin-body')) $('tl-audio-bin-body').classList.add('hidden');
      if ($('tl-photo-bin-body')) $('tl-photo-bin-body').classList.remove('hidden');
      if ($('tl-bin-count')) $('tl-bin-count').textContent = String(photoCache.length);
      refreshPhotoBin();
    });

    on('btn-tl-add-photo-current', 'click', () => {
      const ctx = S();
      if (!ctx || !ctx.state.currentImage || !ctx.state.currentImage.abs_path) {
        toast(isEn() ? 'No active photo in Photo Studio.' : 'Fotoğraf Stüdyosu\'nda aktif fotoğraf yok.', 'info');
        return;
      }
      const cur = ctx.state.currentImage;
      addPhotoToTimeline({
        abs_path: cur.abs_path,
        filename: cur.filename || 'photo.png',
        image_url: cur.image_url || cur.data_url || '',
        width: cur.width || 0,
        height: cur.height || 0,
      });
    });

    on('btn-tl-add-photo-upload', 'click', async () => {
      const b = api();
      if (!b || typeof b.upload_image !== 'function') return;
      const res = await b.upload_image();
      if (res && res.ok) {
        addPhotoToTimeline(res);
        refreshPhotoBin();
      }
    });
  }

  window.StudioTimelinePhotos = {
    refreshPhotoBin,
    addPhotoToTimeline,
    getCount: () => photoCache.length,
    onLanguageChange: refreshPhotoBin,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
