/* STUDIO-01 Audio & Music Studio Controller (classic script for file:// WebView2) */
(function () {
  'use strict';

  const aState = {
    mode: 'tts',
    generating: false,
    timerId: null,
    engines: { tts: [], music: [], sfx: [], openai_voices: [], gemini_voices: [], aura_speakers: [], chatterbox_langs: [], qwen3_voices: [] },
    edgeVoices: [],
    ambientPresets: [],
    sfxPresets: [],
    sfxId: 'whoosh',
    ttsSpeed: 1.0,
    ttsTargetDur: 0,
    musicDuration: 15,
    sfxDuration: 6,
    volumePct: 100,
    intensity: 'normal',
    fadeIn: 0,
    fadeOut: 0,
    currentAudio: null,
    cloneRef: null,
    foleyVideo: null,
    foleyResult: null,
    toolSource: null,
    lastTranscript: null,
    library: [],
  };

  function S() {
    return window.__STUDIO01__ || null;
  }

  function $(id) {
    return document.getElementById(id);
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

  function api() {
    const ctx = S();
    return ctx && ctx.state ? ctx.state.api : null;
  }

  function toast(msg, kind) {
    const ctx = S();
    if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info');
  }

  function setError(msg) {
    const box = $('audio-error');
    if (!box) return;
    if (!msg) {
      box.classList.add('hidden');
      box.textContent = '';
      return;
    }
    box.textContent = String(msg);
    box.classList.remove('hidden');
  }

  function setStageMode(mode) {
    const empty = $('audio-empty-state');
    const loading = $('audio-loading-state');
    const result = $('audio-result-card');
    const foleyRes = $('audio-foley-result-card');
    if (empty) {
      empty.classList.toggle('hidden', mode !== 'empty');
      empty.classList.toggle('flex', mode === 'empty');
    }
    if (loading) {
      loading.classList.toggle('hidden', mode !== 'loading');
      loading.classList.toggle('flex', mode === 'loading');
    }
    if (result) {
      result.classList.toggle('hidden', mode !== 'result');
      result.classList.toggle('flex', mode === 'result');
    }
    if (foleyRes) {
      foleyRes.classList.toggle('hidden', mode !== 'foley');
      foleyRes.classList.toggle('flex', mode === 'foley');
    }
  }

  function startLoading(label) {
    stopLoading();
    aState.generating = true;
    const lbl = $('audio-loading-label');
    const tEl = $('audio-loading-timer');
    const fill = $('audio-progress-fill');
    const tel = $('audio-telemetry-state');
    const genBtn = $('btn-audio-generate');
    if (lbl) lbl.textContent = label || tr('audioStudio.generating', 'SES ÜRETİLİYOR...');
    if (tEl) tEl.textContent = '0.0s';
    if (fill) fill.style.width = '18%';
    if (tel) tel.textContent = tr('dyn.processing', 'İŞLENİYOR');
    if (genBtn) genBtn.disabled = true;
    setStageMode('loading');

    const t0 = performance.now();
    aState.timerId = setInterval(() => {
      const sec = (performance.now() - t0) / 1000;
      if (tEl) tEl.textContent = `${sec.toFixed(1)}s`;
      if ($('audio-telemetry-time')) $('audio-telemetry-time').textContent = `${sec.toFixed(1)}s`;
      if (fill) fill.style.width = `${Math.min(92, 18 + Math.round(sec * 7))}%`;
    }, 150);
  }

  function stopLoading(doneState) {
    if (aState.timerId) {
      clearInterval(aState.timerId);
      aState.timerId = null;
    }
    aState.generating = false;
    const genBtn = $('btn-audio-generate');
    if (genBtn) genBtn.disabled = false;
    const fill = $('audio-progress-fill');
    if (fill) fill.style.width = '100%';
    const tel = $('audio-telemetry-state');
    if (tel && doneState) tel.textContent = doneState;
  }

  function fillSelect(sel, items, preferred) {
    if (!sel) return;
    const prev = preferred !== undefined ? preferred : sel.value;
    while (sel.firstChild) sel.removeChild(sel.firstChild);
    (items || []).forEach((item) => {
      const opt = document.createElement('option');
      opt.value = item.id;
      const locked = item.requires_key && item.enabled === false;
      opt.textContent = locked ? `${item.label} [${tr('dyn.keyReq', 'Anahtar Gerekli')}]` : item.label;
      opt.disabled = Boolean(locked);
      sel.appendChild(opt);
    });
    if (prev && Array.from(sel.options).some((o) => o.value === prev && !o.disabled)) {
      sel.value = prev;
    } else {
      const firstOk = Array.from(sel.options).find((o) => !o.disabled);
      if (firstOk) sel.value = firstOk.value;
    }
  }

  function populateVoicesForEngine(engId) {
    const sel = $('audio-tts-voice');
    if (!sel) return;
    let list = [];
    if (engId === 'cf_aura') {
      list = aState.engines.aura_speakers || [];
    } else if (engId === 'hf_chatterbox_multi') {
      list = aState.engines.chatterbox_langs || [];
    } else if (engId === 'hf_qwen3_tts') {
      list = aState.engines.qwen3_voices || [];
    } else if (engId === 'openai_tts') {
      list = aState.engines.openai_voices || [];
    } else if (engId === 'gemini_tts') {
      list = aState.engines.gemini_voices || [];
    } else {
      list = (aState.edgeVoices || []).filter((v) => v.id !== 'none');
    }
    if (!list.length && engId === 'edge_tts') {
      list = [{ id: 'tr-TR-AhmetNeural', label: 'Türkçe — Ahmet (Erkek · Ücretsiz AI)' }];
    }
    fillSelect(sel, list, sel.value);
  }

  function syncTtsEngineUI() {
    const eng = $('audio-tts-engine') ? $('audio-tts-engine').value : 'edge_tts';
    populateVoicesForEngine(eng);
    const rateWrap = $('audio-rate-pitch-wrap');
    const styleWrap = $('audio-style-wrap');
    const cloneWrap = $('audio-clone-wrap');
    const voiceWrap = $('audio-tts-voice-wrap');

    // Speed, pitch, and target length now work across all TTS engines
    if (rateWrap) rateWrap.classList.remove('hidden');
    if (styleWrap) styleWrap.classList.toggle('hidden', eng !== 'openai_tts' && eng !== 'gemini_tts' && eng !== 'hf_qwen3_tts');
    if (cloneWrap) cloneWrap.classList.toggle('hidden', eng !== 'hf_chatterbox' && eng !== 'hf_chatterbox_multi' && eng !== 'hf_qwen3_tts');
    if (voiceWrap) voiceWrap.classList.toggle('hidden', eng === 'hf_chatterbox');
    if ($('audio-telemetry-engine')) $('audio-telemetry-engine').textContent = eng;
  }

  function formatVolumeBadge(vol) {
    const v = Math.max(10, Math.min(200, Math.round(Number(vol) || 100)));
    const db = 20 * Math.log10(v / 100);
    const dbTxt = Math.abs(db) < 0.05 ? '0.0 dB' : `${db > 0 ? '+' : ''}${db.toFixed(1)} dB`;
    return `${v}% · ${dbTxt}`;
  }

  function syncSpeedUI(val) {
    const sp = Math.max(0.5, Math.min(2.0, Number(val) || 1.0));
    aState.ttsSpeed = sp;
    if ($('audio-tts-speed')) $('audio-tts-speed').value = sp.toFixed(2);
    if ($('audio-tts-speed-val')) $('audio-tts-speed-val').textContent = `${sp.toFixed(2)}×`;
    const grp = $('audio-tts-speed-group');
    if (grp) {
      grp.querySelectorAll('button[data-tspeed]').forEach((b) => {
        b.classList.toggle('active', Math.abs(Number(b.dataset.tspeed) - sp) < 0.015);
      });
    }
  }

  function syncTargetDurUI(val) {
    const td = Math.max(0, Math.min(120, Math.round(Number(val) || 0)));
    aState.ttsTargetDur = td;
    if ($('audio-tts-target-dur')) $('audio-tts-target-dur').value = String(td);
    if ($('audio-tts-target-dur-val')) {
      $('audio-tts-target-dur-val').textContent = td > 0 ? `${td}s` : tr('audioStudio.autoDur', 'Oto');
    }
  }

  function syncMusicDurUI(val) {
    const d = Math.max(3, Math.min(180, Math.round(Number(val) || 15)));
    aState.musicDuration = d;
    if ($('audio-music-dur-slider')) $('audio-music-dur-slider').value = String(d);
    if ($('audio-music-dur-val')) $('audio-music-dur-val').textContent = `${d}s`;
    const grp = $('audio-music-dur-group');
    if (grp) {
      grp.querySelectorAll('button[data-mdur]').forEach((b) => {
        b.classList.toggle('active', Number(b.dataset.mdur) === d);
      });
    }
  }

  function syncSfxDurUI(val) {
    const d = Math.max(0.5, Math.min(30, Number(val) || 6));
    aState.sfxDuration = d;
    if ($('audio-sfx-dur-slider')) $('audio-sfx-dur-slider').value = String(d);
    if ($('audio-sfx-dur-val')) $('audio-sfx-dur-val').textContent = `${d.toFixed(1)}s`;
    const grp = $('audio-sfx-dur-group');
    if (grp) {
      grp.querySelectorAll('button[data-sdur]').forEach((b) => {
        b.classList.toggle('active', Math.abs(Number(b.dataset.sdur) - d) < 0.05);
      });
    }
  }

  function syncVolumeUI(val) {
    const vol = Math.max(10, Math.min(200, Math.round(Number(val) || 100)));
    aState.volumePct = vol;
    if ($('audio-out-volume')) $('audio-out-volume').value = String(vol);
    if ($('audio-out-volume-val')) $('audio-out-volume-val').textContent = formatVolumeBadge(vol);
    const grp = $('audio-vol-group');
    if (grp) {
      grp.querySelectorAll('button[data-avol]').forEach((b) => {
        b.classList.toggle('active', Number(b.dataset.avol) === vol);
      });
    }
  }

  function syncIntensityUI(val) {
    const inten = ['soft', 'normal', 'strong'].includes(val) ? val : 'normal';
    aState.intensity = inten;
    const grp = $('audio-intensity-group');
    if (grp) {
      grp.querySelectorAll('button[data-aint]').forEach((b) => {
        b.classList.toggle('active', b.dataset.aint === inten);
      });
    }
  }

  function syncMusicEngineUI() {
    const eng = $('audio-music-engine') ? $('audio-music-engine').value : 'local_music';
    const isLocal = eng === 'local_music';
    if ($('audio-music-prompt-wrap')) $('audio-music-prompt-wrap').classList.toggle('hidden', isLocal);
    if ($('audio-music-lyrics-wrap')) $('audio-music-lyrics-wrap').classList.toggle('hidden', eng !== 'hf_acemusic_flash');
    if ($('audio-music-ambient-wrap')) $('audio-music-ambient-wrap').classList.toggle('hidden', !isLocal);
    if ($('audio-telemetry-engine')) $('audio-telemetry-engine').textContent = eng;
  }

  function syncSfxEngineUI() {
    const eng = $('audio-sfx-engine') ? $('audio-sfx-engine').value : 'local_sfx';
    const isAi = eng === 'hf_mmaudio';
    if ($('audio-sfx-prompt-wrap')) $('audio-sfx-prompt-wrap').classList.toggle('hidden', !isAi);
    if ($('audio-foley-wrap')) $('audio-foley-wrap').classList.toggle('hidden', !isAi);
    if ($('audio-telemetry-engine')) $('audio-telemetry-engine').textContent = eng;
  }

  function renderSfxPresets() {
    const grid = $('audio-sfx-preset-grid');
    if (!grid) return;
    while (grid.firstChild) grid.removeChild(grid.firstChild);
    (aState.sfxPresets || []).forEach((p) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.sfxid = p.id;
      btn.title = p.hint || '';
      btn.className = `ratio-btn text-[10px] py-1.5 px-2 truncate ${aState.sfxId === p.id ? 'active' : ''}`;
      btn.textContent = p.label;
      btn.addEventListener('click', () => {
        aState.sfxId = p.id;
        grid.querySelectorAll('button[data-sfxid]').forEach((b) => {
          b.classList.toggle('active', b === btn);
        });
      });
      grid.appendChild(btn);
    });
  }

  function setMode(mode) {
    aState.mode = mode || 'tts';
    setError('');
    document.querySelectorAll('button[data-amode]').forEach((b) => {
      b.classList.toggle('active', b.dataset.amode === aState.mode);
    });
    ['tts', 'music', 'sfx', 'tools'].forEach((m) => {
      const el = $(`audio-panel-${m}`);
      if (el) el.classList.toggle('hidden', m !== aState.mode);
    });
    const genWrap = $('audio-generate-wrap');
    if (genWrap) genWrap.classList.toggle('hidden', aState.mode === 'tools');
    const shapeWrap = $('audio-output-shaping-wrap');
    if (shapeWrap) shapeWrap.classList.toggle('hidden', aState.mode === 'tools');

    const lbl = $('btn-audio-generate-label');
    if (lbl) {
      if (aState.mode === 'tts') lbl.textContent = tr('audioStudio.genTts', 'SESLENDİRME ÜRET');
      else if (aState.mode === 'music') lbl.textContent = tr('audioStudio.genMusic', 'MÜZİK ÜRET');
      else if (aState.mode === 'sfx') lbl.textContent = tr('audioStudio.genSfx', 'SES EFEKTİ ÜRET');
    }
    if (aState.mode === 'tts') syncTtsEngineUI();
    else if (aState.mode === 'music') syncMusicEngineUI();
    else if (aState.mode === 'sfx') syncSfxEngineUI();
    else if (aState.mode === 'tools') syncToolSourceLabel();
  }

  function syncToolSourceLabel() {
    const lbl = $('audio-tool-source-name');
    if (!lbl) return;
    if (aState.toolSource && aState.toolSource.filename) {
      lbl.textContent = aState.toolSource.filename;
    } else if (aState.currentAudio && aState.currentAudio.filename) {
      lbl.textContent = aState.currentAudio.filename;
    } else {
      lbl.textContent = tr('audioStudio.noToolSrc', 'Henüz kaynak seçilmedi.');
    }
  }

  function showAudioOnStage(item) {
    if (!item || !item.audio_url) return;
    aState.currentAudio = item;
    aState.toolSource = item;
    syncToolSourceLabel();

    const player = $('audio-player');
    if (player) {
      player.src = item.audio_url;
      player.load();
      player.play().catch(() => {});
    }
    const wfImg = $('audio-waveform-img');
    const wfEmpty = $('audio-waveform-empty');
    if (wfImg) {
      if (item.waveform_data_url) {
        wfImg.src = item.waveform_data_url;
        wfImg.classList.remove('hidden');
        if (wfEmpty) wfEmpty.classList.add('hidden');
      } else {
        wfImg.classList.add('hidden');
        if (wfEmpty) wfEmpty.classList.remove('hidden');
      }
    }
    const fname = $('audio-stage-filename');
    if (fname) fname.textContent = item.filename || 'audio.mp3';

    const meta = $('audio-meta-strip');
    if (meta) {
      const parts = [];
      if (item.model_label) parts.push(item.model_label);
      if (item.duration) parts.push(`${item.duration}s`);
      if (item.speed && Math.abs(Number(item.speed) - 1) >= 0.01) parts.push(`${Number(item.speed).toFixed(2)}×`);
      if (item.volume_pct && Number(item.volume_pct) !== 100) parts.push(`${item.volume_pct}%`);
      if (item.intensity && item.intensity !== 'normal') {
        const key = item.intensity === 'strong' ? 'audioStudio.intStrong' : 'audioStudio.intSoft';
        parts.push(tr(key, item.intensity));
      }
      if (item.size_kb) parts.push(`${item.size_kb} KB`);
      meta.textContent = parts.join(' · ');
    }

    const lyricsBox = $('audio-lyrics-box');
    const lyricsTxt = $('audio-lyrics-text');
    if (lyricsBox && lyricsTxt) {
      if (item.lyrics_plan) {
        lyricsTxt.textContent = item.lyrics_plan;
        lyricsBox.classList.remove('hidden');
      } else {
        lyricsBox.classList.add('hidden');
      }
    }

    const dock = $('audio-action-dock');
    if (dock) {
      dock.classList.remove('hidden');
      dock.classList.add('flex');
    }
    if ($('btn-audio-delete')) $('btn-audio-delete').disabled = false;
    setStageMode('result');
  }

  function showFoleyVideoOnStage(res) {
    aState.foleyResult = res;
    const v = $('audio-foley-video');
    if (v && res.video_url) {
      v.src = res.video_url;
      v.load();
      v.play().catch(() => {});
    }
    if ($('audio-foley-meta')) {
      $('audio-foley-meta').textContent = `${res.model_label || 'MMAudio'} · ${res.duration || 0}s · ${res.size_kb || 0} KB`;
    }
    if ($('audio-stage-filename')) $('audio-stage-filename').textContent = res.filename || 'foley.mp4';
    setStageMode('foley');
  }

  async function deleteAudioFile(absPath) {
    const bridge = api();
    if (!bridge || !absPath) return;
    const isCurrent = Boolean(aState.currentAudio && aState.currentAudio.abs_path === absPath);
    const p = $('audio-player');
    if (p && (isCurrent || (p.getAttribute('src') && aState.currentAudio && aState.currentAudio.audio_url && p.src === aState.currentAudio.audio_url))) {
      p.pause();
      p.removeAttribute('src');
      p.load();
    }
    if (window.StudioPro && window.StudioPro._tl && typeof window.StudioPro._tl.stopAudioPreview === 'function') {
      window.StudioPro._tl.stopAudioPreview();
    }
    if (window.StudioTimelineAudioMix && typeof window.StudioTimelineAudioMix.releaseAll === 'function') {
      window.StudioTimelineAudioMix.releaseAll();
    }
    await new Promise((r) => setTimeout(r, 60));
    const res = await bridge.delete_audio(absPath);
    if (!res || !res.ok) {
      const errMsg = (res && res.error) || tr('audioStudio.deleteErr', 'Ses dosyası silinemedi.');
      setError(errMsg);
      toast(errMsg, 'err');
      return;
    }
    if (isCurrent) {
      aState.currentAudio = null;
      if ($('audio-stage-filename')) $('audio-stage-filename').textContent = '—';
      if ($('audio-action-dock')) {
        $('audio-action-dock').classList.add('hidden');
        $('audio-action-dock').classList.remove('flex');
      }
      if ($('btn-audio-delete')) $('btn-audio-delete').disabled = true;
      setStageMode('empty');
    }
    if (aState.toolSource && aState.toolSource.abs_path === absPath) {
      aState.toolSource = null;
    }
    syncToolSourceLabel();
    toast(tr('audioStudio.deleted', 'Ses dosyası silindi.'), 'info');
    await refreshLibrary();
    if (window.StudioPro && window.StudioPro._tl && typeof window.StudioPro._tl.refreshAudioBin === 'function') {
      window.StudioPro._tl.refreshAudioBin();
    }
  }

  async function refreshLibrary() {
    const bridge = api();
    const listEl = $('audio-library-list');
    const cntEl = $('audio-library-count');
    if (!bridge || typeof bridge.list_audio_library !== 'function' || !listEl) return;
    try {
      const items = await bridge.list_audio_library();
      aState.library = Array.isArray(items) ? items : [];
      if (cntEl) cntEl.textContent = `${aState.library.length} ${isEn() ? 'tracks' : 'kayıt'}`;
      while (listEl.firstChild) listEl.removeChild(listEl.firstChild);

      if (!aState.library.length) {
        const empty = document.createElement('p');
        empty.className = 'font-mono text-[10px] text-muted py-3 text-center';
        empty.textContent = tr('audioStudio.libEmpty', 'Henüz kaydedilmiş ses dosyası yok.');
        listEl.appendChild(empty);
        return;
      }

      aState.library.forEach((item) => {
        const row = document.createElement('div');
        row.className = 'flex items-center justify-between gap-2 border border-line bg-bg px-2.5 py-1.5 hover:border-accent/60 transition-colors';

        const left = document.createElement('button');
        left.type = 'button';
        left.className = 'flex items-center gap-2 min-w-0 flex-1 text-left bg-transparent border-0 p-0 cursor-pointer';
        const badge = document.createElement('span');
        badge.className = 'font-mono text-[8px] uppercase tracking-wider px-1.5 py-0.5 border border-line bg-panel text-accent shrink-0';
        badge.textContent = String(item.kind || 'AUD').toUpperCase();
        const nm = document.createElement('span');
        nm.className = 'font-mono text-[10px] text-ink truncate';
        nm.textContent = item.filename;
        left.appendChild(badge);
        left.appendChild(nm);
        left.addEventListener('click', () => {
          showAudioOnStage({ ...item, model_label: `${String(item.kind || 'audio').toUpperCase()} · ${item.created_at || ''}` });
        });

        const meta = document.createElement('span');
        meta.className = 'font-mono text-[9px] text-muted shrink-0';
        meta.textContent = `${item.duration ? `${item.duration}s · ` : ''}${item.size_kb || 0} KB`;

        const delBtn = document.createElement('button');
        delBtn.type = 'button';
        delBtn.className = 'font-mono text-[11px] text-muted hover:text-[#EF4444] bg-transparent border-0 px-1 cursor-pointer shrink-0';
        delBtn.textContent = '×';
        delBtn.title = tr('dyn.delete', 'Sil');
        delBtn.addEventListener('click', () => {
          deleteAudioFile(item.abs_path);
        });

        row.appendChild(left);
        row.appendChild(meta);
        row.appendChild(delBtn);
        listEl.appendChild(row);
      });
    } catch {}
  }

  async function handleGenerate() {
    const bridge = api();
    if (!bridge || aState.generating) return;
    setError('');

    if (aState.mode === 'tts') {
      const text = ($('audio-tts-text') ? $('audio-tts-text').value : '').trim();
      if (!text) {
        setError(tr('audioStudio.needText', 'Lütfen seslendirilecek metni yazın.'));
        if ($('audio-tts-text')) $('audio-tts-text').focus();
        return;
      }
      const eng = $('audio-tts-engine').value;
      const voice = $('audio-tts-voice').value;
      const pitchNum = Number($('audio-tts-pitch') ? $('audio-tts-pitch').value : 0);
      const style = ($('audio-tts-style') ? $('audio-tts-style').value : '').trim();
      const exag = Number($('audio-clone-exag') ? $('audio-clone-exag').value : 0.5);
      const refPath = aState.cloneRef ? aState.cloneRef.abs_path : '';

      startLoading(tr('audioStudio.loadingTts', 'SESLENDİRME ÜRETİLİYOR...'));
      try {
        const res = await bridge.synthesize_speech(
          text,
          eng,
          voice,
          '+0%',
          `${pitchNum >= 0 ? '+' : ''}${pitchNum}Hz`,
          style,
          refPath,
          exag,
          aState.ttsSpeed,
          aState.volumePct,
          aState.intensity,
          aState.ttsTargetDur,
          aState.fadeIn,
          aState.fadeOut
        );
        if (!res || !res.ok) {
          setError((res && res.error) || 'Seslendirme başarısız.');
          setStageMode(aState.currentAudio ? 'result' : 'empty');
          stopLoading(tr('dyn.error', 'HATA'));
          return;
        }
        showAudioOnStage(res);
        stopLoading(tr('dyn.done', 'TAMAMLANDI'));
        toast(res.notice || tr('audioStudio.genOk', 'Ses dosyası hazır.'), res.notice ? 'info' : 'ok');
        refreshLibrary();
        if (window.StudioPro && typeof window.StudioPro.refreshUsage === 'function') {
          window.StudioPro.refreshUsage();
        }
      } catch (err) {
        setError(String(err && err.message ? err.message : err));
        setStageMode(aState.currentAudio ? 'result' : 'empty');
        stopLoading(tr('dyn.error', 'HATA'));
      }
      return;
    }

    if (aState.mode === 'music') {
      const eng = $('audio-music-engine').value;
      const prompt = ($('audio-music-prompt') ? $('audio-music-prompt').value : '').trim();
      const amb = $('audio-music-ambient') ? $('audio-music-ambient').value : 'cinematic_drone';
      if (eng !== 'local_music' && !prompt) {
        setError(tr('audioStudio.needMusicPrompt', 'Lütfen müzik tarifini yazın.'));
        if ($('audio-music-prompt')) $('audio-music-prompt').focus();
        return;
      }
      const lyrics = ($('audio-music-lyrics') ? $('audio-music-lyrics').value : '').trim();
      startLoading(tr('audioStudio.loadingMusic', 'MÜZİK ÜRETİLİYOR...'));
      try {
        const res = await bridge.generate_music(
          prompt,
          eng,
          amb,
          aState.musicDuration,
          true,
          aState.volumePct,
          aState.intensity,
          aState.fadeIn,
          aState.fadeOut,
          lyrics
        );
        if (!res || !res.ok) {
          setError((res && res.error) || 'Müzik üretilemedi.');
          setStageMode(aState.currentAudio ? 'result' : 'empty');
          stopLoading(tr('dyn.error', 'HATA'));
          return;
        }
        showAudioOnStage(res);
        stopLoading(tr('dyn.done', 'TAMAMLANDI'));
        toast(res.notice || tr('audioStudio.genOk', 'Ses dosyası hazır.'), res.notice ? 'info' : 'ok');
        refreshLibrary();
        if (window.StudioPro && typeof window.StudioPro.refreshUsage === 'function') {
          window.StudioPro.refreshUsage();
        }
      } catch (err) {
        setError(String(err && err.message ? err.message : err));
        setStageMode(aState.currentAudio ? 'result' : 'empty');
        stopLoading(tr('dyn.error', 'HATA'));
      }
      return;
    }

    if (aState.mode === 'sfx') {
      const eng = $('audio-sfx-engine').value;
      const prompt = ($('audio-sfx-prompt') ? $('audio-sfx-prompt').value : '').trim();
      const foleyPath = eng === 'hf_mmaudio' && aState.foleyVideo ? aState.foleyVideo.abs_path : '';
      startLoading(
        foleyPath
          ? tr('audioStudio.loadingFoley', 'VİDEO FOLEY ÜRETİLİYOR...')
          : tr('audioStudio.loadingSfx', 'SES EFEKTİ ÜRETİLİYOR...')
      );
      try {
        const res = await bridge.generate_sfx(
          prompt,
          eng,
          aState.sfxId,
          aState.sfxDuration,
          foleyPath,
          true,
          aState.volumePct,
          aState.intensity,
          aState.fadeIn,
          aState.fadeOut
        );
        if (!res || !res.ok) {
          setError((res && res.error) || 'SFX üretilemedi.');
          setStageMode(aState.currentAudio ? 'result' : 'empty');
          stopLoading(tr('dyn.error', 'HATA'));
          return;
        }
        if (res.media_type === 'video') {
          showFoleyVideoOnStage(res);
          stopLoading(tr('dyn.done', 'TAMAMLANDI'));
          toast(tr('audioStudio.foleyOk', 'Seslendirilmiş video hazır.'), 'ok');
        } else {
          showAudioOnStage(res);
          stopLoading(tr('dyn.done', 'TAMAMLANDI'));
          toast(res.notice || tr('audioStudio.genOk', 'Ses dosyası hazır.'), res.notice ? 'info' : 'ok');
          refreshLibrary();
        }
        if (window.StudioPro && typeof window.StudioPro.refreshUsage === 'function') {
          window.StudioPro.refreshUsage();
        }
      } catch (err) {
        setError(String(err && err.message ? err.message : err));
        setStageMode(aState.currentAudio ? 'result' : 'empty');
        stopLoading(tr('dyn.error', 'HATA'));
      }
    }
  }

  async function handleEnhanceAudio(explicitPath) {
    const bridge = api();
    if (!bridge || aState.generating) return;
    const srcPath =
      explicitPath ||
      (aState.toolSource && aState.toolSource.abs_path) ||
      (aState.currentAudio && aState.currentAudio.abs_path) ||
      '';
    if (!srcPath) {
      setError(tr('audioStudio.needToolSrc', 'Önce bir ses veya video dosyası seçin.'));
      return;
    }
    setError('');
    const denoise = $('audio-tool-denoise') ? $('audio-tool-denoise').checked : true;
    const norm = $('audio-tool-loudnorm') ? $('audio-tool-loudnorm').checked : true;
    startLoading(tr('audioStudio.enhancing', 'SES TEMİZLENİYOR...'));
    try {
      const res = await bridge.enhance_audio(srcPath, denoise, norm);
      if (!res || !res.ok) {
        setError((res && res.error) || 'Ses temizleme başarısız.');
        setStageMode(aState.currentAudio ? 'result' : 'empty');
        stopLoading(tr('dyn.error', 'HATA'));
        return;
      }
      showAudioOnStage(res);
      stopLoading(tr('dyn.done', 'TAMAMLANDI'));
      toast(tr('audioStudio.enhanceOk', 'Ses temizlendi (-14 LUFS).'), 'ok');
      refreshLibrary();
    } catch (err) {
      setError(String(err && err.message ? err.message : err));
      setStageMode(aState.currentAudio ? 'result' : 'empty');
      stopLoading(tr('dyn.error', 'HATA'));
    }
  }

  async function handleTranscribe(explicitPath) {
    const bridge = api();
    if (!bridge || aState.generating) return;
    const srcPath =
      explicitPath ||
      (aState.toolSource && aState.toolSource.abs_path) ||
      (aState.currentAudio && aState.currentAudio.abs_path) ||
      '';
    if (!srcPath) {
      setError(tr('audioStudio.needToolSrc', 'Önce bir ses veya video dosyası seçin.'));
      return;
    }
    setError('');
    const lang = $('audio-whisper-lang') ? $('audio-whisper-lang').value : '';
    startLoading(tr('audioStudio.transcribing', 'WHISPER TRANSKRİPSİYON...'));
    try {
      const res = await bridge.transcribe_audio(srcPath, lang);
      if (!res || !res.ok) {
        setError((res && res.error) || 'Transkripsiyon başarısız.');
        setStageMode(aState.currentAudio ? 'result' : 'empty');
        stopLoading(tr('dyn.error', 'HATA'));
        return;
      }
      aState.lastTranscript = res;
      if ($('audio-transcript-card')) $('audio-transcript-card').classList.remove('hidden');
      if ($('audio-transcript-text')) $('audio-transcript-text').textContent = res.text || '—';
      if ($('audio-transcript-meta')) {
        const cueCnt = Array.isArray(res.cues) ? res.cues.length : 0;
        $('audio-transcript-meta').textContent = `${res.word_count || 0} ${isEn() ? 'words' : 'kelime'} · ${cueCnt} ${isEn() ? 'cues' : 'satır'}`;
      }
      setStageMode(aState.currentAudio ? 'result' : 'empty');
      stopLoading(tr('dyn.done', 'TAMAMLANDI'));
      toast(tr('audioStudio.transcribeOk', 'Altyazı ve transkript hazır.'), 'ok');
      if (window.StudioPro && typeof window.StudioPro.refreshUsage === 'function') {
        window.StudioPro.refreshUsage();
      }
    } catch (err) {
      setError(String(err && err.message ? err.message : err));
      setStageMode(aState.currentAudio ? 'result' : 'empty');
      stopLoading(tr('dyn.error', 'HATA'));
    }
  }

  function applyEnginesPayload(engines, voices, ambients, sfxPresets) {
    if (engines) aState.engines = engines;
    if (Array.isArray(voices) && voices.length) aState.edgeVoices = voices;
    if (Array.isArray(ambients) && ambients.length) {
      aState.ambientPresets = ambients.filter((a) => a.id !== 'none');
    }
    if (Array.isArray(sfxPresets) && sfxPresets.length) aState.sfxPresets = sfxPresets;

    fillSelect($('audio-tts-engine'), aState.engines.tts || []);
    fillSelect($('audio-music-engine'), aState.engines.music || []);
    fillSelect($('audio-sfx-engine'), aState.engines.sfx || []);
    fillSelect($('audio-music-ambient'), aState.ambientPresets || []);
    renderSfxPresets();
    syncTtsEngineUI();
    syncMusicEngineUI();
    syncSfxEngineUI();
  }

  function bindEvents() {
    document.querySelectorAll('button[data-amode]').forEach((btn) => {
      btn.addEventListener('click', () => setMode(btn.dataset.amode));
    });

    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };

    on('audio-tts-engine', 'change', syncTtsEngineUI);
    on('audio-music-engine', 'change', syncMusicEngineUI);
    on('audio-sfx-engine', 'change', syncSfxEngineUI);

    on('audio-tts-speed', 'input', (ev) => syncSpeedUI(ev.target.value));
    const speedGrp = $('audio-tts-speed-group');
    if (speedGrp) {
      speedGrp.querySelectorAll('button[data-tspeed]').forEach((b) => {
        b.addEventListener('click', () => syncSpeedUI(b.dataset.tspeed));
      });
    }
    on('audio-tts-target-dur', 'input', (ev) => syncTargetDurUI(ev.target.value));
    on('audio-tts-pitch', 'input', (ev) => {
      const v = Number(ev.target.value || 0);
      if ($('audio-tts-pitch-val')) $('audio-tts-pitch-val').textContent = `${v >= 0 ? '+' : ''}${v}Hz`;
    });
    on('audio-clone-exag', 'input', (ev) => {
      if ($('audio-clone-exag-val')) $('audio-clone-exag-val').textContent = Number(ev.target.value || 0.5).toFixed(2);
    });

    on('audio-out-volume', 'input', (ev) => syncVolumeUI(ev.target.value));
    const volGrp = $('audio-vol-group');
    if (volGrp) {
      volGrp.querySelectorAll('button[data-avol]').forEach((b) => {
        b.addEventListener('click', () => syncVolumeUI(b.dataset.avol));
      });
    }
    const intGrp = $('audio-intensity-group');
    if (intGrp) {
      intGrp.querySelectorAll('button[data-aint]').forEach((b) => {
        b.addEventListener('click', () => syncIntensityUI(b.dataset.aint));
      });
    }
    on('audio-fade-in', 'input', (ev) => {
      const v = Math.max(0, Math.min(3, Number(ev.target.value) || 0));
      aState.fadeIn = v;
      if ($('audio-fade-in-val')) $('audio-fade-in-val').textContent = `${v.toFixed(1)}s`;
    });
    on('audio-fade-out', 'input', (ev) => {
      const v = Math.max(0, Math.min(3, Number(ev.target.value) || 0));
      aState.fadeOut = v;
      if ($('audio-fade-out-val')) $('audio-fade-out-val').textContent = `${v.toFixed(1)}s`;
    });

    on('btn-audio-clone-upload', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_audio_file();
      if (!res || res.cancelled || !res.ok) return;
      aState.cloneRef = res;
      if ($('audio-clone-name')) $('audio-clone-name').textContent = res.filename;
      if ($('audio-clone-chip')) $('audio-clone-chip').classList.remove('hidden');
      toast(tr('audioStudio.cloneReady', 'Referans ses örneği yüklendi.'), 'ok');
    });
    on('btn-audio-clone-clear', 'click', () => {
      aState.cloneRef = null;
      if ($('audio-clone-name')) $('audio-clone-name').textContent = '—';
      if ($('audio-clone-chip')) $('audio-clone-chip').classList.add('hidden');
    });

    const musicDurGrp = $('audio-music-dur-group');
    if (musicDurGrp) {
      musicDurGrp.querySelectorAll('button[data-mdur]').forEach((b) => {
        b.addEventListener('click', () => syncMusicDurUI(b.dataset.mdur));
      });
    }
    on('audio-music-dur-slider', 'input', (ev) => syncMusicDurUI(ev.target.value));
    const sfxDurGrp = $('audio-sfx-dur-group');
    if (sfxDurGrp) {
      sfxDurGrp.querySelectorAll('button[data-sdur]').forEach((b) => {
        b.addEventListener('click', () => syncSfxDurUI(b.dataset.sdur));
      });
    }
    on('audio-sfx-dur-slider', 'input', (ev) => syncSfxDurUI(ev.target.value));

    on('btn-audio-foley-current', 'click', () => {
      const ctx = S();
      if (ctx && ctx.state.currentVideo && ctx.state.currentVideo.abs_path) {
        window.StudioAudio.onVideoPicked(ctx.state.currentVideo);
      } else {
        toast(tr('audioStudio.noActiveVideo', 'Video stüdyosunda aktif video yok.'), 'info');
      }
    });
    on('btn-audio-foley-gallery', 'click', () => {
      const ctx = S();
      if (ctx && typeof ctx.openFramePicker === 'function') ctx.openFramePicker('audio_foley');
    });
    on('btn-audio-foley-clear', 'click', () => {
      aState.foleyVideo = null;
      if ($('audio-foley-name')) $('audio-foley-name').textContent = '—';
      if ($('audio-foley-chip')) $('audio-foley-chip').classList.add('hidden');
    });

    on('btn-audio-tool-current', 'click', () => {
      if (aState.currentAudio) {
        aState.toolSource = aState.currentAudio;
        syncToolSourceLabel();
      } else {
        toast(tr('audioStudio.needToolSrc', 'Önce bir ses veya video dosyası seçin.'), 'info');
      }
    });
    on('btn-audio-tool-upload', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_audio_file();
      if (!res || res.cancelled || !res.ok) return;
      showAudioOnStage(res);
      refreshLibrary();
      toast(tr('audioStudio.uploaded', 'Ses dosyası yüklendi.'), 'ok');
    });
    on('btn-audio-tool-video', 'click', () => {
      const ctx = S();
      if (ctx && ctx.state.currentVideo && ctx.state.currentVideo.abs_path) {
        aState.toolSource = ctx.state.currentVideo;
        syncToolSourceLabel();
        toast(tr('audioStudio.videoSrcSet', 'Aktif video ses kaynağı olarak seçildi.'), 'ok');
      } else {
        toast(tr('audioStudio.noActiveVideo', 'Video stüdyosunda aktif video yok.'), 'info');
      }
    });

    on('btn-audio-enhance', 'click', () => handleEnhanceAudio(''));
    on('btn-audio-transcribe', 'click', () => handleTranscribe(''));
    on('btn-audio-generate', 'click', handleGenerate);

    on('btn-audio-upload', 'click', async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.upload_audio_file();
      if (!res || res.cancelled || !res.ok) return;
      showAudioOnStage(res);
      refreshLibrary();
      toast(tr('audioStudio.uploaded', 'Ses dosyası yüklendi.'), 'ok');
    });
    on('btn-audio-open-folder', 'click', () => {
      const bridge = api();
      if (!bridge) return;
      bridge.open_in_folder(aState.currentAudio ? aState.currentAudio.abs_path : 'audio');
    });
    on('btn-audio-delete', 'click', () => {
      if (!aState.currentAudio) return;
      deleteAudioFile(aState.currentAudio.abs_path);
    });

    // Cross-studio 1-click transfers
    on('btn-audio-send-video', 'click', () => {
      const ctx = S();
      if (!ctx || !aState.currentAudio) return;
      if (typeof ctx.setMusicTrack === 'function') {
        ctx.setMusicTrack(aState.currentAudio);
      }
      ctx.switchTab('video');
      toast(tr('audioStudio.sentToVideo', 'Ses dosyası Video Stüdyosu arka plan müziğine eklendi.'), 'ok');
    });
    on('btn-audio-send-tl', 'click', () => {
      if (!aState.currentAudio) return;
      if (window.StudioPro && typeof window.StudioPro.setTimelineMusic === 'function') {
        window.StudioPro.setTimelineMusic(aState.currentAudio);
      }
    });
    on('btn-audio-send-lipsync', 'click', () => {
      if (!aState.currentAudio) return;
      if (window.StudioPro && typeof window.StudioPro.setLipsyncAudio === 'function') {
        window.StudioPro.setLipsyncAudio(aState.currentAudio);
      }
    });
    on('btn-audio-quick-enhance', 'click', () => {
      if (aState.currentAudio) handleEnhanceAudio(aState.currentAudio.abs_path);
    });
    on('btn-audio-quick-whisper', 'click', () => {
      if (aState.currentAudio) handleTranscribe(aState.currentAudio.abs_path);
    });
    on('btn-audio-foley-to-video', 'click', () => {
      const ctx = S();
      if (ctx && aState.foleyResult) {
        ctx.showVideoOnCanvas(aState.foleyResult, { pushHistory: true });
        ctx.switchTab('video');
      }
    });

    on('btn-audio-copy-text', 'click', () => {
      if (!aState.lastTranscript || !aState.lastTranscript.text) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(aState.lastTranscript.text).catch(() => {});
      }
      toast(tr('audioStudio.copied', 'Panoya kopyalandı.'), 'ok');
    });
    on('btn-audio-copy-vtt', 'click', () => {
      if (!aState.lastTranscript || !aState.lastTranscript.vtt) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(aState.lastTranscript.vtt).catch(() => {});
      }
      toast(tr('audioStudio.copied', 'Panoya kopyalandı.'), 'ok');
    });
    on('btn-audio-send-captions', 'click', () => {
      if (!aState.lastTranscript || !Array.isArray(aState.lastTranscript.cues)) return;
      if (window.StudioPro && typeof window.StudioPro.setTimelineCaptions === 'function') {
        window.StudioPro.setTimelineCaptions(aState.lastTranscript.cues);
      }
    });

    on('btn-audio-lib-refresh', 'click', refreshLibrary);

    // Quick starters in empty state
    on('btn-aq-tts', 'click', () => {
      setMode('tts');
      if ($('audio-tts-text')) {
        $('audio-tts-text').value = isEn()
          ? 'Welcome to Prometheus, your calm local AI production desk.'
          : 'Prometheus yerel yapay zeka stüdyosuna hoş geldiniz. Her şey kontrolünüz altında.';
        $('audio-tts-text').focus();
      }
    });
    on('btn-aq-music', 'click', () => setMode('music'));
    on('btn-aq-sfx', 'click', () => setMode('sfx'));
    on('btn-aq-tools', 'click', () => setMode('tools'));
  }

  window.StudioAudio = {
    async onBridgeReady(voices, ambients) {
      const bridge = api();
      if (!bridge) return;
      try {
        const [engines, sfxPresets] = await Promise.all([
          bridge.get_audio_engines(),
          bridge.get_sfx_presets(),
        ]);
        applyEnginesPayload(engines, voices, ambients, sfxPresets);
        await refreshLibrary();
      } catch (err) {
        console.error('Audio studio init error:', err);
      }
    },
    onEnginesUpdated(engines) {
      if (engines) applyEnginesPayload(engines, null, null, null);
    },
    onTabOpen() {
      refreshLibrary();
      syncToolSourceLabel();
    },
    onLanguageChange() {
      setMode(aState.mode);
      syncTargetDurUI(aState.ttsTargetDur);
      syncToolSourceLabel();
      refreshLibrary();
    },
    onVideoPicked(item) {
      if (!item || !item.abs_path) return;
      aState.foleyVideo = item;
      if ($('audio-foley-name')) $('audio-foley-name').textContent = item.filename || 'video.mp4';
      if ($('audio-foley-chip')) $('audio-foley-chip').classList.remove('hidden');
      toast(tr('audioStudio.foleyVideoSet', 'Video Foley kaynağı seçildi.'), 'ok');
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
