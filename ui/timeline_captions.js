/* Prometheus MOD-02T ASS Subtitle Templates, Live Preview Animations & Auto-Caption Modal */
(function () {
  'use strict';

  const DEFAULT_FONTS = [
    { id: 'Segoe UI', label: 'Segoe UI (Modern)', label_en: 'Segoe UI (Modern)' },
    { id: 'Arial', label: 'Arial (Klasik)', label_en: 'Arial (Classic)' },
    { id: 'Impact', label: 'Impact (Güçlü / Reels)', label_en: 'Impact (Bold / Reels)' },
    { id: 'Georgia', label: 'Georgia (Serif)', label_en: 'Georgia (Serif)' },
    { id: 'Verdana', label: 'Verdana (Geniş)', label_en: 'Verdana (Wide)' },
    { id: 'Trebuchet MS', label: 'Trebuchet MS (Yumuşak)', label_en: 'Trebuchet MS (Soft)' },
    { id: 'Consolas', label: 'Consolas (Mono)', label_en: 'Consolas (Mono)' },
  ];

  const DEFAULT_ANIMATIONS = [
    { id: 'none', label: 'Sabit', label_en: 'Static' },
    { id: 'fade', label: 'Fade', label_en: 'Fade' },
    { id: 'pop', label: 'Pop', label_en: 'Pop' },
    { id: 'karaoke', label: 'Karaoke', label_en: 'Karaoke' },
    { id: 'slide_up', label: 'Yukarı Kay', label_en: 'Slide Up' },
    { id: 'word_pop', label: 'Kelime Pop', label_en: 'Word Pop' },
  ];

  const DEFAULT_STYLES = [
    { id: 'studio_bar', label: 'Stüdyo Bant', label_en: 'Studio Bar' },
    { id: 'bold_outline', label: 'Kalın Çerçeve', label_en: 'Bold Outline' },
    { id: 'neon_accent', label: 'Turuncu Etiket', label_en: 'Signal Pill' },
    { id: 'minimal', label: 'Minimal', label_en: 'Minimal' },
  ];

  const DEFAULT_TEMPLATES = [
    {
      id: 'studio_bar',
      label: 'Stüdyo Bant',
      label_en: 'Studio Bar',
      preview_bg: '#111111',
      preview_fg: '#F3F3F3',
      preview_accent: '#F06A38',
      props: { style: 'studio_bar', animation: 'fade', font_family: 'Segoe UI', font_scale: 1.0, text_color: '#F3F3F3', highlight_color: '#F06A38', outline_color: '#000000', outline_width: 0.0, shadow_depth: 0.0, bg_color: '#111111', bg_opacity: 82, position: 'bottom', alignment: 'center', bold: true, italic: false, uppercase: false },
    },
    {
      id: 'viral_reels',
      label: 'Viral Reels',
      label_en: 'Viral Reels',
      preview_bg: '#0B0D12',
      preview_fg: '#FFFFFF',
      preview_accent: '#FACC15',
      props: { style: 'bold_outline', animation: 'word_pop', font_family: 'Impact', font_scale: 1.15, text_color: '#FFFFFF', highlight_color: '#FACC15', outline_color: '#000000', outline_width: 4.0, shadow_depth: 2.2, bg_color: '#000000', bg_opacity: 0, position: 'bottom', alignment: 'center', bold: true, italic: false, uppercase: true },
    },
    {
      id: 'karaoke_gold',
      label: 'Karaoke Altın',
      label_en: 'Gold Karaoke',
      preview_bg: '#181B22',
      preview_fg: '#FFFFFF',
      preview_accent: '#FACC15',
      props: { style: 'bold_outline', animation: 'karaoke', font_family: 'Segoe UI', font_scale: 1.1, text_color: '#FFFFFF', highlight_color: '#FACC15', outline_color: '#000000', outline_width: 3.2, shadow_depth: 1.8, bg_color: '#000000', bg_opacity: 0, position: 'bottom', alignment: 'center', bold: true, italic: false, uppercase: false },
    },
    {
      id: 'pop_coral',
      label: 'Mercan Pop',
      label_en: 'Coral Pop',
      preview_bg: '#F06A38',
      preview_fg: '#111111',
      preview_accent: '#FFFFFF',
      props: { style: 'neon_accent', animation: 'pop', font_family: 'Arial', font_scale: 1.05, text_color: '#111111', highlight_color: '#FFFFFF', outline_color: '#000000', outline_width: 0.0, shadow_depth: 0.0, bg_color: '#F06A38', bg_opacity: 95, position: 'bottom', alignment: 'center', bold: true, italic: false, uppercase: false },
    },
    {
      id: 'cinema_clean',
      label: 'Sinematik Minimal',
      label_en: 'Cinema Minimal',
      preview_bg: '#161A24',
      preview_fg: '#F8FAFC',
      preview_accent: '#94A3B8',
      props: { style: 'minimal', animation: 'fade', font_family: 'Georgia', font_scale: 0.95, text_color: '#F8FAFC', highlight_color: '#FACC15', outline_color: '#000000', outline_width: 0.6, shadow_depth: 2.5, bg_color: '#000000', bg_opacity: 0, position: 'bottom', alignment: 'center', bold: false, italic: false, uppercase: false },
    },
    {
      id: 'news_ticker',
      label: 'Haber / Belgesel',
      label_en: 'Documentary Bar',
      preview_bg: '#0F172A',
      preview_fg: '#F3F3F3',
      preview_accent: '#38BDF8',
      props: { style: 'studio_bar', animation: 'slide_up', font_family: 'Verdana', font_scale: 0.95, text_color: '#F3F3F3', highlight_color: '#38BDF8', outline_color: '#000000', outline_width: 0.0, shadow_depth: 0.0, bg_color: '#0F172A', bg_opacity: 90, position: 'bottom', alignment: 'left', bold: true, italic: false, uppercase: false },
    },
    {
      id: 'cyber_glow',
      label: 'Neon Vurgu',
      label_en: 'Neon Accent',
      preview_bg: '#0F172A',
      preview_fg: '#38BDF8',
      preview_accent: '#F472B6',
      props: { style: 'bold_outline', animation: 'pop', font_family: 'Trebuchet MS', font_scale: 1.05, text_color: '#38BDF8', highlight_color: '#F472B6', outline_color: '#0F172A', outline_width: 3.5, shadow_depth: 2.0, bg_color: '#0F172A', bg_opacity: 0, position: 'bottom', alignment: 'center', bold: true, italic: false, uppercase: true },
    },
    {
      id: 'mono_code',
      label: 'Teknik Mono',
      label_en: 'Tech Mono',
      preview_bg: '#111111',
      preview_fg: '#4ADE80',
      preview_accent: '#22C55E',
      props: { style: 'studio_bar', animation: 'fade', font_family: 'Consolas', font_scale: 0.95, text_color: '#4ADE80', highlight_color: '#FFFFFF', outline_color: '#000000', outline_width: 0.0, shadow_depth: 0.0, bg_color: '#111111', bg_opacity: 88, position: 'bottom', alignment: 'center', bold: true, italic: false, uppercase: false },
    },
  ];

  const TEXT_SWATCHES = ['#FFFFFF', '#F3F3F3', '#FACC15', '#F06A38', '#38BDF8', '#4ADE80', '#F472B6', '#111111'];
  const BG_SWATCHES = ['#111111', '#0F172A', '#1C2029', '#F06A38', '#FACC15', '#000000'];

  const capState = {
    inspTab: 'design', // 'design' | 'style'
    templates: DEFAULT_TEMPLATES,
    animations: DEFAULT_ANIMATIONS,
    fonts: DEFAULT_FONTS,
    styles: DEFAULT_STYLES,
    acBusy: false,
  };

  function S() { return window.__STUDIO01__ || null; }
  function P() { return window.StudioPro && window.StudioPro._tl ? window.StudioPro._tl : null; }
  function C() { return window.StudioTimelineCapCut || null; }
  function I() { return window.StudioTimelineInspector || null; }
  function $(id) { return document.getElementById(id); }
  function isEn() { const ctx = S(); return Boolean(ctx && ctx.state && ctx.state.lang === 'en'); }
  function toast(msg, kind) { const ctx = S(); if (ctx && typeof ctx.showToast === 'function') ctx.showToast(msg, kind || 'info'); }
  function api() { const ctx = S(); return ctx && ctx.state ? ctx.state.api : null; }
  function clearEl(el) { if (!el) return; while (el.firstChild) el.removeChild(el.firstChild); }

  function hexToRgba(hex, opacityPct) {
    const clean = String(hex || '#111111').trim();
    const ok = /^#[0-9a-fA-F]{6}$/.test(clean) ? clean : '#111111';
    const r = parseInt(ok.slice(1, 3), 16);
    const g = parseInt(ok.slice(3, 5), 16);
    const b = parseInt(ok.slice(5, 7), 16);
    const a = Math.max(0, Math.min(1, Number(opacityPct) / 100));
    return `rgba(${r}, ${g}, ${b}, ${a.toFixed(2)})`;
  }

  function makeColorRow(label, currentHex, swatches, onPick) {
    const wrap = document.createElement('div');
    wrap.className = 'space-y-1';
    const lbl = document.createElement('p');
    lbl.className = 'font-mono text-[9px] uppercase text-muted';
    lbl.textContent = label;
    wrap.appendChild(lbl);

    const row = document.createElement('div');
    row.className = 'flex items-center gap-1.5 flex-wrap';
    const normCur = String(currentHex || '').toUpperCase();
    swatches.forEach((hex) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = normCur === hex.toUpperCase() ? 'tl-swatch active' : 'tl-swatch';
      btn.style.background = hex;
      btn.title = hex;
      btn.addEventListener('click', () => onPick(hex));
      row.appendChild(btn);
    });
    const picker = document.createElement('input');
    picker.type = 'color';
    picker.className = 'tl-cap-color-input';
    picker.value = /^#[0-9a-fA-F]{6}$/.test(String(currentHex || '')) ? currentHex : '#F3F3F3';
    picker.title = label;
    picker.addEventListener('input', () => onPick(picker.value.toUpperCase()));
    row.appendChild(picker);
    wrap.appendChild(row);
    return wrap;
  }

  function applyTemplateToCaption(cap, tpl) {
    if (!cap || !tpl || !tpl.props) return;
    Object.keys(tpl.props).forEach((k) => {
      cap[k] = tpl.props[k];
    });
    cap.template_id = tpl.id;
  }

  function copyStyleToAll(srcCap) {
    const pro = P();
    if (!pro || !srcCap || !Array.isArray(pro.state.tlCaptions)) return;
    const styleKeys = [
      'template_id', 'style', 'animation', 'font_family', 'font_scale',
      'text_color', 'highlight_color', 'outline_color', 'outline_width',
      'shadow_depth', 'bg_color', 'bg_opacity', 'position', 'alignment',
      'bold', 'italic', 'uppercase',
    ];
    pro.state.tlCaptions.forEach((target) => {
      styleKeys.forEach((k) => {
        if (srcCap[k] !== undefined) target[k] = srcCap[k];
      });
    });
  }

  function renderCaptionInspector(body, tabs, cap, idx, h) {
    const pro = h.P();
    const en = h.isEn();

    const makeTabBtn = (key, lbl) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = capState.inspTab === key ? 'tl-insp-tab active' : 'tl-insp-tab';
      b.textContent = lbl;
      b.addEventListener('click', () => {
        capState.inspTab = key;
        h.render();
      });
      return b;
    };
    tabs.appendChild(makeTabBtn('design', en ? 'Templates & FX' : 'Şablon & Efekt'));
    tabs.appendChild(makeTabBtn('style', en ? 'Style & Color' : 'Stil & Renk'));

    if (capState.inspTab === 'design') {
      const ta = document.createElement('textarea');
      ta.rows = 3;
      ta.value = cap.text || '';
      ta.placeholder = en ? 'Subtitle text...' : 'Altyazı metni...';
      ta.className = 'w-full bg-bg border border-line text-ink font-mono text-[10px] p-2 resize-none rounded-md';
      ta.addEventListener('input', () => {
        cap.text = ta.value;
        h.applyLivePreview();
        if (pro) pro.renderBoard();
      });
      body.appendChild(ta);

      const timeGrid = document.createElement('div');
      timeGrid.className = 'grid grid-cols-2 gap-2';
      timeGrid.appendChild(h.makeNumField(en ? 'Start (s)' : 'Baş (sn)', cap.start_sec, 0.2, 0, 600, (v) => {
        cap.start_sec = Math.max(0, Number.isFinite(v) ? v : 0);
        if (pro) pro.renderBoard();
        h.applyLivePreview();
      }));
      timeGrid.appendChild(h.makeNumField(en ? 'End (s)' : 'Son (sn)', cap.end_sec, 0.2, 0.3, 600, (v) => {
        cap.end_sec = Math.max(cap.start_sec + 0.3, Number.isFinite(v) ? v : cap.start_sec + 2);
        if (pro) pro.renderBoard();
        h.applyLivePreview();
      }));
      body.appendChild(timeGrid);

      const tplLbl = document.createElement('p');
      tplLbl.className = 'font-mono text-[9px] uppercase text-accent pt-1 border-t border-line';
      tplLbl.textContent = en ? 'Caption Templates (ASS)' : 'Altyazı Şablonları (ASS)';
      body.appendChild(tplLbl);

      const tplGrid = document.createElement('div');
      tplGrid.className = 'grid grid-cols-2 gap-1.5';
      capState.templates.forEach((tpl) => {
        const card = document.createElement('button');
        card.type = 'button';
        const isActive = (cap.template_id || cap.style || 'studio_bar') === tpl.id;
        card.className = isActive ? 'tl-cap-tpl-card active' : 'tl-cap-tpl-card';
        const swatch = document.createElement('span');
        swatch.className = 'tl-cap-tpl-swatch';
        swatch.style.background = tpl.preview_bg || '#111111';
        swatch.style.color = tpl.preview_fg || '#F3F3F3';
        swatch.style.borderLeft = `3px solid ${tpl.preview_accent || '#F06A38'}`;
        swatch.textContent = tpl.props && tpl.props.uppercase ? 'AB' : 'Aa';
        const nm = document.createElement('span');
        nm.className = 'truncate text-[9.5px]';
        nm.textContent = en ? (tpl.label_en || tpl.label) : tpl.label;
        card.appendChild(swatch);
        card.appendChild(nm);
        card.addEventListener('click', () => {
          h.pushUndo();
          applyTemplateToCaption(cap, tpl);
          h.applyLivePreview();
          if (pro) pro.renderBoard();
          h.render();
        });
        tplGrid.appendChild(card);
      });
      body.appendChild(tplGrid);

      const animLbl = document.createElement('p');
      animLbl.className = 'font-mono text-[9px] uppercase text-muted pt-1 border-t border-line';
      animLbl.textContent = en ? 'Animation Effect' : 'Animasyon Efekti';
      body.appendChild(animLbl);

      const animGrid = document.createElement('div');
      animGrid.className = 'grid grid-cols-3 gap-1';
      capState.animations.forEach((an) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = en ? (an.label_en || an.label) : an.label;
        b.className = (cap.animation || 'none') === an.id ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', () => {
          h.pushUndo();
          cap.animation = an.id;
          h.applyLivePreview();
          h.render();
        });
        animGrid.appendChild(b);
      });
      body.appendChild(animGrid);

      const posRow = document.createElement('div');
      posRow.className = 'grid grid-cols-3 gap-1 pt-1';
      [['top', en ? 'Top' : 'Üst'], ['center', en ? 'Center' : 'Orta'], ['bottom', en ? 'Bottom' : 'Alt']].forEach(([val, lbl]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = lbl;
        b.className = (cap.position || 'bottom') === val ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', () => {
          h.pushUndo();
          cap.position = val;
          h.applyLivePreview();
          h.render();
        });
        posRow.appendChild(b);
      });
      body.appendChild(posRow);

      const alignRow = document.createElement('div');
      alignRow.className = 'grid grid-cols-3 gap-1';
      [['left', en ? 'Left' : 'Sol'], ['center', en ? 'Center' : 'Orta'], ['right', en ? 'Right' : 'Sağ']].forEach(([val, lbl]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = lbl;
        b.className = (cap.alignment || 'center') === val ? 'tl-filter-chip active' : 'tl-filter-chip';
        b.addEventListener('click', () => {
          h.pushUndo();
          cap.alignment = val;
          h.applyLivePreview();
          h.render();
        });
        alignRow.appendChild(b);
      });
      body.appendChild(alignRow);

      const applyAllBtn = document.createElement('button');
      applyAllBtn.type = 'button';
      applyAllBtn.className = 'tl-tool-btn is-primary w-full mt-2';
      applyAllBtn.textContent = en ? '✦ Apply Style to All Captions' : '✦ Tüm Altyazılara Uygula';
      applyAllBtn.addEventListener('click', () => {
        h.pushUndo();
        copyStyleToAll(cap);
        if (pro) pro.renderBoard();
        h.applyLivePreview();
        h.toast(en ? 'Applied style to all T1 captions.' : 'Stil tüm T1 altyazılara uygulandı.', 'ok');
      });
      body.appendChild(applyAllBtn);

      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'tl-tool-btn w-full mt-1';
      delBtn.textContent = en ? '× Delete Caption' : '× Altyazıyı Sil';
      delBtn.addEventListener('click', () => {
        if (!pro) return;
        h.pushUndo();
        pro.state.tlCaptions.splice(idx, 1);
        h.select(null, '');
        pro.renderBoard();
        h.applyLivePreview();
      });
      body.appendChild(delBtn);
      return;
    }

    // --- Tab 2: Style & Color ---
    const fontWrap = document.createElement('label');
    fontWrap.className = 'flex flex-col gap-1 font-mono text-[9px] uppercase text-muted';
    fontWrap.textContent = en ? 'Font Family' : 'Yazı Tipi';
    const fontSel = document.createElement('select');
    fontSel.className = 'w-full bg-bg border border-line text-ink px-2 py-1 text-[10px] font-mono rounded-md';
    capState.fonts.forEach((fn) => {
      const opt = document.createElement('option');
      opt.value = fn.id;
      opt.textContent = en ? (fn.label_en || fn.label) : fn.label;
      fontSel.appendChild(opt);
    });
    fontSel.value = cap.font_family || 'Segoe UI';
    fontSel.addEventListener('change', () => {
      h.pushUndo();
      cap.font_family = fontSel.value;
      h.applyLivePreview();
    });
    fontWrap.appendChild(fontSel);
    body.appendChild(fontWrap);

    const fmtRow = document.createElement('div');
    fmtRow.className = 'grid grid-cols-3 gap-1';
    [
      ['bold', 'B', cap.bold !== false, (v) => { cap.bold = v; }],
      ['italic', 'I', Boolean(cap.italic), (v) => { cap.italic = v; }],
      ['uppercase', 'AA', Boolean(cap.uppercase), (v) => { cap.uppercase = v; }],
    ].forEach(([key, glyph, active, setter]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = active ? 'tl-cap-fmt-btn active' : 'tl-cap-fmt-btn';
      b.textContent = glyph;
      if (key === 'bold') b.style.fontWeight = '700';
      if (key === 'italic') b.style.fontStyle = 'italic';
      b.addEventListener('click', () => {
        h.pushUndo();
        setter(!active);
        h.applyLivePreview();
        h.render();
      });
      fmtRow.appendChild(b);
    });
    body.appendChild(fmtRow);

    body.appendChild(h.makeSlider(en ? 'Font Size' : 'Yazı Boyutu', Number(cap.font_scale || 1), 0.6, 2.0, 0.05, (v) => `${Math.round(v * 100)}%`, (v) => {
      cap.font_scale = v;
      h.applyLivePreview();
    }));

    const stGrid = document.createElement('div');
    stGrid.className = 'grid grid-cols-2 gap-1';
    capState.styles.forEach((st) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = en ? (st.label_en || st.label) : st.label;
      b.className = (cap.style || 'studio_bar') === st.id ? 'tl-filter-chip active' : 'tl-filter-chip';
      b.addEventListener('click', () => {
        h.pushUndo();
        cap.style = st.id;
        h.applyLivePreview();
        h.render();
      });
      stGrid.appendChild(b);
    });
    body.appendChild(stGrid);

    body.appendChild(makeColorRow(en ? 'Text Color' : 'Metin Rengi', cap.text_color || '#F3F3F3', TEXT_SWATCHES, (hex) => {
      h.pushUndo();
      cap.text_color = hex;
      h.applyLivePreview();
      h.render();
    }));

    body.appendChild(makeColorRow(en ? 'Highlight / Karaoke' : 'Vurgu / Karaoke Rengi', cap.highlight_color || '#FACC15', TEXT_SWATCHES, (hex) => {
      h.pushUndo();
      cap.highlight_color = hex;
      h.applyLivePreview();
      h.render();
    }));

    body.appendChild(makeColorRow(en ? 'Box Background' : 'Kutu Arka Plan', cap.bg_color || '#111111', BG_SWATCHES, (hex) => {
      h.pushUndo();
      cap.bg_color = hex;
      h.applyLivePreview();
      h.render();
    }));

    body.appendChild(h.makeSlider(en ? 'Box Opacity' : 'Kutu Opaklığı', cap.bg_opacity !== undefined ? Number(cap.bg_opacity) : 82, 0, 100, 5, (v) => `${Math.round(v)}%`, (v) => {
      cap.bg_opacity = v;
      h.applyLivePreview();
    }));

    body.appendChild(makeColorRow(en ? 'Outline Color' : 'Kontur Rengi', cap.outline_color || '#000000', BG_SWATCHES, (hex) => {
      h.pushUndo();
      cap.outline_color = hex;
      h.applyLivePreview();
      h.render();
    }));

    body.appendChild(h.makeSlider(en ? 'Outline Width' : 'Kontur Kalınlığı', Number(cap.outline_width !== undefined ? cap.outline_width : 0), 0, 8, 0.5, (v) => `${v.toFixed(1)}px`, (v) => {
      cap.outline_width = v;
      h.applyLivePreview();
    }));

    body.appendChild(h.makeSlider(en ? 'Shadow Depth' : 'Gölge Derinliği', Number(cap.shadow_depth !== undefined ? cap.shadow_depth : 0), 0, 6, 0.5, (v) => `${v.toFixed(1)}px`, (v) => {
      cap.shadow_depth = v;
      h.applyLivePreview();
    }));
  }

  function buildTextShadow(cap, style) {
    const outHex = cap.outline_color || '#000000';
    const ow = cap.outline_width !== undefined ? Number(cap.outline_width) : (style === 'bold_outline' ? 3.5 : (style === 'minimal' ? 0.8 : 0));
    const sh = cap.shadow_depth !== undefined ? Number(cap.shadow_depth) : (style === 'minimal' ? 2.4 : (style === 'bold_outline' ? 2.0 : 0));
    const parts = [];
    if (ow > 0.2) {
      const d = Math.max(1, Math.min(4, ow * 0.65)).toFixed(1);
      parts.push(
        `-${d}px -${d}px 0 ${outHex}`,
        `${d}px -${d}px 0 ${outHex}`,
        `-${d}px ${d}px 0 ${outHex}`,
        `${d}px ${d}px 0 ${outHex}`
      );
    }
    if (sh > 0.2) {
      const sy = Math.min(6, sh * 1.1).toFixed(1);
      const sb = Math.min(12, sh * 2.4).toFixed(1);
      parts.push(`0 ${sy}px ${sb}px rgba(0, 0, 0, 0.82)`);
    }
    return parts.join(', ');
  }

  function renderLiveCaption(ov, cap, playheadSec) {
    if (!ov) return;
    if (!cap || !String(cap.text || '').trim()) {
      ov.classList.remove('is-visible', 'pos-bottom', 'pos-center', 'pos-top');
      ov.textContent = '';
      ov.style.justifyContent = '';
      return;
    }

    const pos = cap.position || 'bottom';
    const align = cap.alignment || 'center';
    const style = cap.style || 'studio_bar';
    const anim = cap.animation || 'none';
    const rawText = cap.uppercase ? String(cap.text).toUpperCase() : String(cap.text);
    const startSec = Number(cap.start_sec || 0);
    const endSec = Math.max(startSec + 0.3, Number(cap.end_sec || startSec + 2.5));
    const dur = Math.max(0.3, endSec - startSec);
    const ph = typeof playheadSec === 'number' ? playheadSec : startSec + dur * 0.5;
    const elapsed = Math.max(0, ph - startSec);
    const rem = Math.max(0, endSec - ph);

    ov.className = `is-visible pos-${pos}`;
    ov.style.justifyContent = align === 'left' ? 'flex-start' : (align === 'right' ? 'flex-end' : 'center');
    clearEl(ov);

    const span = document.createElement('span');
    span.className = `tl-cap-style-${style}`;
    const stageEl = ov.parentElement;
    const stageH = stageEl && stageEl.clientHeight ? stageEl.clientHeight : 320;
    const stageW = stageEl && stageEl.clientWidth ? stageEl.clientWidth : 568;
    const baseRatio = stageW >= stageH ? 0.044 : 0.048;
    const px = Math.max(11, Math.round(Math.min(stageW, stageH) * baseRatio * (Number(cap.font_scale) || 1)));
    span.style.fontSize = `${px}px`;
    span.style.lineHeight = '1.3';
    span.style.maxWidth = '84%';
    span.style.textAlign = align;
    span.style.fontFamily = `"${cap.font_family || 'Segoe UI'}", "Inter", sans-serif`;
    span.style.fontWeight = cap.bold === false ? '400' : '700';
    span.style.fontStyle = cap.italic === true ? 'italic' : 'normal';

    const primaryCol = cap.text_color || (style === 'neon_accent' ? '#111111' : '#F3F3F3');
    const highlightCol = cap.highlight_color || '#FACC15';
    span.style.color = primaryCol;

    if (style === 'studio_bar') {
      const bgHex = cap.bg_color || '#111111';
      const op = cap.bg_opacity !== undefined ? Number(cap.bg_opacity) : 82;
      span.style.background = hexToRgba(bgHex, op);
      span.style.borderLeftColor = highlightCol || 'var(--accent)';
    } else if (style === 'neon_accent') {
      const bgHex = cap.bg_color || '#F06A38';
      const op = Math.max(72, cap.bg_opacity !== undefined ? Number(cap.bg_opacity) : 95);
      span.style.background = hexToRgba(bgHex, op);
    } else {
      span.style.background = 'transparent';
    }

    const shadow = buildTextShadow(cap, style);
    span.style.textShadow = shadow || 'none';

    // Animation preview synced to playhead
    let opacity = 1;
    let transform = 'none';
    if (anim === 'fade') {
      const fi = Math.min(1, elapsed / 0.16);
      const fo = Math.min(1, rem / 0.16);
      opacity = Math.max(0.08, Math.min(fi, fo));
    } else if (anim === 'pop') {
      if (elapsed < 0.13) {
        const s = 0.78 + 0.28 * (elapsed / 0.13);
        transform = `scale(${s.toFixed(3)})`;
      } else if (elapsed < 0.22) {
        const s = 1.06 - 0.06 * ((elapsed - 0.13) / 0.09);
        transform = `scale(${s.toFixed(3)})`;
      }
    } else if (anim === 'slide_up') {
      const p = Math.min(1, elapsed / 0.18);
      opacity = Math.max(0.1, p);
      transform = `translateY(${((1 - p) * 16).toFixed(1)}px)`;
    }
    span.style.opacity = opacity.toFixed(2);
    span.style.transform = transform;

    if (anim === 'karaoke' || anim === 'word_pop') {
      const words = rawText.split(/\s+/).filter(Boolean);
      const weights = words.map((w) => Math.max(2, w.length));
      const wSum = weights.reduce((a, b) => a + b, 0) || 1;
      let cursor = 0;
      words.forEach((word, wIdx) => {
        const wDur = dur * (weights[wIdx] / wSum);
        const wStart = cursor;
        const wEnd = cursor + wDur;
        cursor = wEnd;

        const ws = document.createElement('span');
        ws.className = 'tl-cap-word';
        ws.textContent = wIdx < words.length - 1 ? `${word} ` : word;

        if (anim === 'karaoke') {
          ws.style.color = elapsed >= wStart ? highlightCol : primaryCol;
        } else {
          if (elapsed < wStart) {
            ws.style.opacity = '0.2';
          } else if (elapsed < wStart + 0.13) {
            ws.style.opacity = '1';
            ws.style.color = highlightCol;
            ws.style.transform = 'scale(1.1)';
          } else {
            ws.style.opacity = '1';
            ws.style.color = elapsed <= wEnd ? highlightCol : primaryCol;
          }
        }
        span.appendChild(ws);
      });
    } else {
      span.textContent = rawText;
    }

    ov.appendChild(span);
  }

  function populateAutoCaptionTemplates() {
    const sel = $('tl-ac-template');
    if (!sel) return;
    const prev = sel.value || 'viral_reels';
    const en = isEn();
    clearEl(sel);
    capState.templates.forEach((tpl) => {
      const opt = document.createElement('option');
      opt.value = tpl.id;
      opt.textContent = en ? (tpl.label_en || tpl.label) : tpl.label;
      sel.appendChild(opt);
    });
    if (Array.from(sel.options).some((o) => o.value === prev)) sel.value = prev;
  }

  function setAcStatus(msg, kind) {
    const el = $('tl-ac-status');
    if (!el) return;
    if (!msg) {
      el.classList.add('hidden');
      el.textContent = '';
      return;
    }
    el.classList.remove('hidden');
    el.textContent = msg;
    el.style.color = kind === 'ok' ? '#86EFAC' : (kind === 'err' ? '#FCA5A5' : '#9AA5B8');
  }

  function openAutoCaptionModal() {
    const modal = $('tl-autocaption-modal');
    if (!modal) return;
    populateAutoCaptionTemplates();
    setAcStatus('', 'info');
    modal.classList.remove('hidden');
    modal.classList.add('flex');
  }

  function closeAutoCaptionModal() {
    const modal = $('tl-autocaption-modal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }

  async function runAutoCaption() {
    if (capState.acBusy) return;
    const bridge = api();
    const pro = P();
    if (!bridge || !pro || typeof bridge.auto_caption_timeline !== 'function') {
      setAcStatus(isEn() ? 'Bridge not ready.' : 'Uygulama köprüsü hazır değil.', 'err');
      return;
    }
    const clips = pro.state.tlClips || [];
    const audioTracks = pro.state.tlAudioTracks || [];
    if (!clips.length && !audioTracks.length) {
      setAcStatus(
        isEn() ? 'Add a video clip (V1) or audio track (A+) first.' : 'Önce kurguya bir video klibi (V1) veya ses parçası (A+) ekleyin.',
        'err'
      );
      return;
    }

    const srcMode = ($('tl-ac-source') && $('tl-ac-source').value) || 'auto';
    const lang = ($('tl-ac-lang') && $('tl-ac-lang').value) || '';
    const maxWords = Number(($('tl-ac-words') && $('tl-ac-words').value) || 6);
    const templateId = ($('tl-ac-template') && $('tl-ac-template').value) || 'viral_reels';
    const replaceAll = Boolean(!$('tl-ac-replace') || $('tl-ac-replace').checked);
    const runBtn = $('btn-tl-ac-run');

    capState.acBusy = true;
    if (runBtn) runBtn.disabled = true;
    setAcStatus(
      isEn() ? 'Extracting audio and running Whisper transcription...' : 'Ses çıkarılıyor ve Whisper ile altyazıya çevriliyor...',
      'info'
    );
    try {
      const res = await bridge.auto_caption_timeline(clips, audioTracks, srcMode, lang, maxWords, templateId);
      if (res && res.ok && Array.isArray(res.cues) && res.cues.length) {
        if (C() && typeof C().pushUndo === 'function') C().pushUndo();
        if (replaceAll) {
          pro.state.tlCaptions = res.cues;
        } else {
          pro.state.tlCaptions = (pro.state.tlCaptions || []).concat(res.cues).slice(0, 40);
        }
        pro.renderBoard();
        if (I()) I().select('caption', '0');
        if (C() && typeof C().setPlayhead === 'function') {
          C().setPlayhead(Number(res.cues[0].start_sec || 0), true);
        }
        closeAutoCaptionModal();
        toast(
          isEn()
            ? `${res.cues.length} auto-captions added to T1!`
            : `${res.cues.length} otomatik altyazı bloğu T1 kanalına eklendi!`,
          'ok'
        );
      } else {
        setAcStatus((res && res.error) || (isEn() ? 'Auto-caption failed.' : 'Otomatik altyazı başarısız oldu.'), 'err');
      }
    } catch (err) {
      setAcStatus(String(err || 'Hata'), 'err');
    } finally {
      capState.acBusy = false;
      if (runBtn) runBtn.disabled = false;
    }
  }

  function applyPresets(presets) {
    if (!presets || typeof presets !== 'object') return;
    if (Array.isArray(presets.caption_templates) && presets.caption_templates.length) {
      capState.templates = presets.caption_templates;
    }
    if (Array.isArray(presets.caption_animations) && presets.caption_animations.length) {
      capState.animations = presets.caption_animations;
    }
    if (Array.isArray(presets.caption_fonts) && presets.caption_fonts.length) {
      capState.fonts = presets.caption_fonts;
    }
    if (Array.isArray(presets.caption_styles) && presets.caption_styles.length) {
      capState.styles = presets.caption_styles;
    }
    populateAutoCaptionTemplates();
  }

  function bindAutoCaptionUI() {
    ['btn-tl-auto-caption', 'btn-tl-auto-caption-acc'].forEach((id) => {
      const btn = $(id);
      if (btn) btn.addEventListener('click', openAutoCaptionModal);
    });
    const closeBtn = $('btn-tl-ac-close');
    if (closeBtn) closeBtn.addEventListener('click', closeAutoCaptionModal);
    const runBtn = $('btn-tl-ac-run');
    if (runBtn) runBtn.addEventListener('click', runAutoCaption);
    const modal = $('tl-autocaption-modal');
    if (modal) {
      modal.addEventListener('click', (ev) => {
        if (ev.target === modal) closeAutoCaptionModal();
      });
    }
    populateAutoCaptionTemplates();
  }

  window.StudioTimelineCaptions = {
    renderCaptionInspector,
    renderLiveCaption,
    applyPresets,
    applyTemplateToCaption,
    openAutoCaptionModal,
    closeAutoCaptionModal,
    getTemplates: () => capState.templates,
    onLanguageChange: () => {
      populateAutoCaptionTemplates();
      if (I()) I().render();
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindAutoCaptionUI);
  } else {
    bindAutoCaptionUI();
  }
})();
