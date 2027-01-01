/* Prometheus Modular YouTube Single-Scene Regeneration Controller (classic script for file:// WebView2) */
(function () {
  'use strict';

  const ytState = {
    sessionId: '',
    sceneClips: [],
    busyIndices: {},
    reassembling: false,
  };

  function S() {
    return window.__STUDIO01__ || null;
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

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function tr(key, fallback) {
    const ctx = S();
    if (ctx && typeof ctx.t === 'function') {
      const val = ctx.t(key);
      if (val && val !== key) return val;
    }
    return fallback !== undefined ? fallback : key;
  }

  function syncSessionBar() {
    const bar = $('yt-session-bar');
    const badge = $('yt-session-badge');
    const reBtn = $('btn-yt-reassemble');
    const sendBtn = $('btn-yt-send-timeline');
    if (!bar) return;

    const hasSession = Boolean(ytState.sessionId && ytState.sceneClips.length > 0);
    bar.classList.toggle('hidden', !hasSession);
    if (!hasSession) return;

    if (badge) {
      badge.textContent = isEn()
        ? `CACHE · ${ytState.sceneClips.length} scenes ready`
        : `ÖNBELLEK · ${ytState.sceneClips.length} sahne hazır`;
    }
    if (reBtn) {
      reBtn.disabled = ytState.reassembling;
      reBtn.textContent = ytState.reassembling
        ? (isEn() ? 'MERGING...' : 'BİRLEŞİYOR...')
        : tr('yt.fastReassemble', '⚡ Hızlı Birleştir');
    }
    if (sendBtn) sendBtn.disabled = false;
  }

  function setSession(sessionId, sceneClips) {
    ytState.sessionId = sessionId ? String(sessionId) : '';
    ytState.sceneClips = Array.isArray(sceneClips) ? sceneClips.slice() : [];
    ytState.busyIndices = {};
    syncSessionBar();
    const ctx = S();
    if (ctx && typeof ctx.renderYtScenes === 'function') ctx.renderYtScenes();
  }

  function clearSession() {
    ytState.sessionId = '';
    ytState.sceneClips = [];
    ytState.busyIndices = {};
    syncSessionBar();
  }

  function previewCachedScene(clip) {
    if (!clip || !clip.video_url) {
      toast(isEn() ? 'Cached clip URL unavailable.' : 'Sahne önizleme adresi bulunamadı.', 'info');
      return;
    }
    const vid = $('result-video');
    const ctx = S();
    if (!vid || !ctx) return;
    vid.src = clip.video_url;
    vid.load();
    vid.play().catch(() => {});
    const meta = $('vid-result-meta');
    if (meta) {
      meta.textContent = isEn()
        ? `Scene #${(clip.scene_index || 0) + 1} · v${clip.version || 1} · ${clip.actual_duration || clip.duration || 0}s (cached preview)`
        : `Sahne #${(clip.scene_index || 0) + 1} · v${clip.version || 1} · ${clip.actual_duration || clip.duration || 0}s (önbellek önizleme)`;
    }
    ctx.setVideoCanvasMode('result');
    ctx.switchTab('video');
  }

  async function rerenderScene(idx, sc) {
    const bridge = api();
    const ctx = S();
    if (!bridge || !ctx || !ytState.sessionId || ytState.busyIndices[idx]) return;

    ytState.busyIndices[idx] = true;
    ctx.setVideoError('');
    ctx.renderYtScenes();

    const modelSel = $('vid-model-select');
    const effModel = modelSel ? modelSel.value : '';
    const override = {
      visual_prompt: (sc && sc.visual_prompt) || '',
      narration: (sc && sc.narration) || '',
      duration: (sc && sc.duration) || 7,
      motion: (sc && sc.motion) || 'ken_burns',
      image_path: (sc && sc.image_path) || '',
    };

    try {
      const res = await bridge.rerender_youtube_scene(
        ytState.sessionId,
        idx,
        override,
        effModel,
        true,
        true
      );
      if (!res || !res.ok) {
        ctx.setVideoError(
          (res && res.error) || (isEn() ? 'Scene regeneration failed.' : 'Sahne yenilenemedi.'),
          (res && res.error_code) || ''
        );
        return;
      }
      if (Array.isArray(res.scene_clips)) ytState.sceneClips = res.scene_clips.slice();
      if (res.video && res.video.ok) {
        ctx.showVideoOnCanvas(res.video);
      }
      toast(
        isEn()
          ? `Scene #${idx + 1} regenerated (v${(res.scene_clip && res.scene_clip.version) || '?'}) & reassembled.`
          : `Sahne #${idx + 1} yenilendi (v${(res.scene_clip && res.scene_clip.version) || '?'}) ve video hızla birleştirildi.`,
        'ok'
      );
    } catch (err) {
      ctx.setVideoError(String(err && err.message ? err.message : err));
    } finally {
      delete ytState.busyIndices[idx];
      syncSessionBar();
      ctx.renderYtScenes();
    }
  }

  function decorateSceneCard(card, sc, idx) {
    if (!card || !ytState.sessionId) return;
    const clip = ytState.sceneClips.find((c) => Number(c.scene_index) === Number(idx));
    if (!clip) return;

    const busy = Boolean(ytState.busyIndices[idx]);
    const strip = document.createElement('div');
    strip.className = 'mt-1.5 pt-1.5 border-t border-line/80 flex items-center gap-2 font-mono text-[9px]';

    if (clip.thumb_data_url) {
      const img = document.createElement('img');
      img.src = clip.thumb_data_url;
      img.alt = `#${idx + 1}`;
      img.className = 'w-12 h-7 object-cover border border-line shrink-0 cursor-pointer';
      img.title = isEn() ? 'Preview this scene' : 'Bu sahneyi önizle';
      img.addEventListener('click', () => previewCachedScene(clip));
      strip.appendChild(img);
    }

    const info = document.createElement('div');
    info.className = 'min-w-0 flex-1 flex items-center gap-1.5';
    const ver = document.createElement('span');
    ver.className = 'border border-accent/40 bg-accent/10 text-accent px-1 py-0 text-[8px] shrink-0';
    ver.textContent = `v${clip.version || 1}`;
    const dur = document.createElement('span');
    dur.className = 'text-muted text-[8px] truncate';
    dur.textContent = `${Number(clip.actual_duration || clip.duration || 0).toFixed(1)}s`;
    info.appendChild(ver);
    info.appendChild(dur);
    strip.appendChild(info);

    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.textContent = isEn() ? '▶' : '▶';
    prevBtn.title = tr('yt.previewScene', 'Sahneyi Önizle');
    prevBtn.className = 'border border-line bg-bg hover:border-accent text-ink px-1.5 py-0.5 cursor-pointer shrink-0';
    prevBtn.disabled = busy;
    prevBtn.addEventListener('click', () => previewCachedScene(clip));

    const regenBtn = document.createElement('button');
    regenBtn.type = 'button';
    regenBtn.textContent = busy
      ? (isEn() ? '⏳' : '⏳')
      : tr('yt.regenSceneBtn', '↻ Yenile');
    regenBtn.title = tr('yt.regenSceneTip', 'Yalnızca bu sahneyi yeniden üret ve videoyu birleştir');
    regenBtn.className = busy
      ? 'border border-accent bg-accent/20 text-accent px-2 py-0.5 uppercase cursor-wait shrink-0'
      : 'border border-accent/50 bg-accent/10 hover:bg-accent hover:text-[#111111] text-accent px-2 py-0.5 uppercase cursor-pointer shrink-0 transition-colors';
    regenBtn.disabled = busy;
    regenBtn.addEventListener('click', () => rerenderScene(idx, sc));

    strip.appendChild(prevBtn);
    strip.appendChild(regenBtn);
    card.appendChild(strip);
  }

  async function handleReassemble() {
    const bridge = api();
    const ctx = S();
    if (!bridge || !ctx || !ytState.sessionId || ytState.reassembling) return;

    ytState.reassembling = true;
    syncSessionBar();
    const ambientSel = $('vid-ambient-select');
    const amb = ambientSel ? ambientSel.value : '';
    const mus = ctx.state.musicTrack ? ctx.state.musicTrack.abs_path : '';

    try {
      const res = await bridge.reassemble_youtube_session(ytState.sessionId, amb, mus);
      if (!res || !res.ok) {
        ctx.setVideoError((res && res.error) || (isEn() ? 'Reassembly failed.' : 'Birleştirme başarısız.'));
        return;
      }
      if (Array.isArray(res.scene_clips)) ytState.sceneClips = res.scene_clips.slice();
      ctx.showVideoOnCanvas(res);
      toast(tr('yt.reassembleOk', 'Video önbellekteki sahnelerden hızla birleştirildi.'), 'ok');
    } catch (err) {
      ctx.setVideoError(String(err && err.message ? err.message : err));
    } finally {
      ytState.reassembling = false;
      syncSessionBar();
    }
  }

  function sendScenesToTimeline() {
    const ctx = S();
    const pro = window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null;
    if (!ctx || !pro || !ytState.sceneClips.length) {
      toast(isEn() ? 'No cached scenes to send.' : 'Kurguya gönderilecek sahne klibi yok.', 'info');
      return;
    }

    pro.state.tlClips = ytState.sceneClips.map((sc, idx) => {
      const dur = Number(sc.actual_duration || sc.duration || 5);
      return {
        id: `yt_${Date.now()}_${idx}_${Math.floor(Math.random() * 1000)}`,
        video_path: sc.clip_path,
        video_url: sc.video_url || '',
        filename: `Sahne_${idx + 1}_v${sc.version || 1}.mp4`,
        thumb_data_url: sc.thumb_data_url || '',
        src_duration: dur > 0 ? dur : 5,
        start_sec: 0,
        end_sec: dur > 0 ? Number(dur.toFixed(1)) : 5,
        speed: 1.0,
        volume: 1.0,
        transition: 'cut',
        transition_dur: 0.4,
        yt_session_id: ytState.sessionId,
        yt_scene_index: idx,
        yt_prompt: sc.visual_prompt || '',
        yt_narration: sc.narration || '',
        yt_version: sc.version || 1,
      };
    });

    pro.renderBoard();
    if (pro.state.tlClips[0] && pro.state.tlClips[0].video_url) {
      pro.previewVideo(pro.state.tlClips[0]);
      pro.refreshWaveform(pro.state.tlClips[0].video_path);
    }
    ctx.switchTab('timeline');
    toast(
      isEn()
        ? `${ytState.sceneClips.length} scenes sent to Timeline. Select any scene to regenerate it.`
        : `${ytState.sceneClips.length} sahne Kurguya gönderildi. İstediğiniz sahneyi seçip yeniden üretebilirsiniz.`,
      'ok'
    );
  }

  async function rerenderSceneFromTimeline(clip, override) {
    const bridge = api();
    if (!bridge || !clip || !clip.yt_session_id) return null;
    const idx = Number(clip.yt_scene_index);
    if (!Number.isFinite(idx) || idx < 0) return null;

    const modelSel = $('vid-model-select');
    const effModel = modelSel ? modelSel.value : '';
    const res = await bridge.rerender_youtube_scene(
      clip.yt_session_id,
      idx,
      override || null,
      effModel,
      true,
      false
    );
    if (!res || !res.ok || !res.scene_clip) return res;

    const nc = res.scene_clip;
    clip.video_path = nc.clip_path;
    clip.video_url = nc.video_url || '';
    clip.thumb_data_url = nc.thumb_data_url || clip.thumb_data_url;
    clip.yt_version = nc.version || (clip.yt_version || 1) + 1;
    clip.yt_prompt = nc.visual_prompt || clip.yt_prompt;
    clip.yt_narration = nc.narration || clip.yt_narration;
    clip.filename = `Sahne_${idx + 1}_v${clip.yt_version}.mp4`;
    const dur = Number(nc.actual_duration || nc.duration || clip.src_duration || 5);
    clip.src_duration = dur;
    clip.start_sec = 0;
    clip.end_sec = Number(dur.toFixed(1));

    if (ytState.sessionId === clip.yt_session_id && Array.isArray(res.scene_clips)) {
      ytState.sceneClips = res.scene_clips.slice();
      syncSessionBar();
    }
    return res;
  }

  function bindEvents() {
    const reBtn = $('btn-yt-reassemble');
    if (reBtn) reBtn.addEventListener('click', handleReassemble);
    const sendBtn = $('btn-yt-send-timeline');
    if (sendBtn) sendBtn.addEventListener('click', sendScenesToTimeline);
  }

  window.StudioYtScenes = {
    getSessionId: () => ytState.sessionId,
    getSceneClips: () => ytState.sceneClips.slice(),
    setSession,
    clearSession,
    decorateSceneCard,
    handleReassemble,
    sendScenesToTimeline,
    rerenderSceneFromTimeline,
    onLanguageChange: syncSessionBar,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
