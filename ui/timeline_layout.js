/* Prometheus MOD-02T Resizable & Repositionable Timeline Workspace (classic script for file:// WebView2) */
(function () {
  'use strict';

  const STORAGE_KEY = 'studio01_tl_layout_v1';
  const DEFAULTS = {
    leftPos: 'left',     // 'left' | 'right' | 'float' | 'hidden'
    inspPos: 'right',    // 'right' | 'left' | 'float' | 'hidden'
    boardPos: 'bottom',  // 'bottom' | 'top' | 'float'
    leftW: 340,
    inspW: 288,
    boardH: 315,
    showCards: false,
    floats: {
      left: { x: 18, y: 54, w: 340, h: 500 },
      inspector: { x: 640, y: 54, w: 295, h: 460 },
      board: { x: 36, y: 400, w: 860, h: 290 },
    },
  };

  let layout = clone(DEFAULTS);
  let topZ = 36;

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function $(id) {
    return document.getElementById(id);
  }

  function S() {
    return window.__STUDIO01__ || null;
  }

  function isEn() {
    const ctx = S();
    return Boolean(ctx && ctx.state && ctx.state.lang === 'en');
  }

  function loadLayout() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const saved = JSON.parse(raw);
      if (!saved || typeof saved !== 'object') return;
      layout = {
        ...clone(DEFAULTS),
        ...saved,
        floats: {
          left: { ...DEFAULTS.floats.left, ...(saved.floats && saved.floats.left) },
          inspector: { ...DEFAULTS.floats.inspector, ...(saved.floats && saved.floats.inspector) },
          board: { ...DEFAULTS.floats.board, ...(saved.floats && saved.floats.board) },
        },
      };
    } catch {}
  }

  function saveLayout() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(layout));
    } catch {}
  }

  function clamp(val, lo, hi) {
    return Math.max(lo, Math.min(hi, Math.round(Number(val) || lo)));
  }

  function applyFloatRect(el, key) {
    const tab = $('tab-timeline');
    if (!el || !tab) return;
    const rect = tab.getBoundingClientRect();
    const maxW = Math.max(260, (rect.width || 1100) - 20);
    const maxH = Math.max(180, (rect.height || 700) - 20);
    const f = layout.floats[key];
    f.w = clamp(f.w, 240, maxW);
    f.h = clamp(f.h, 170, maxH);
    f.x = clamp(f.x, 4, Math.max(4, (rect.width || 1100) - f.w - 4));
    f.y = clamp(f.y, 4, Math.max(4, (rect.height || 700) - f.h - 4));
    el.style.left = `${f.x}px`;
    el.style.top = `${f.y}px`;
    el.style.width = `${f.w}px`;
    el.style.height = `${f.h}px`;
  }

  function clearInlineFloat(el) {
    if (!el) return;
    el.style.left = '';
    el.style.top = '';
    el.style.width = '';
    el.style.height = '';
    el.style.zIndex = '';
  }

  function syncMenuButtons() {
    const syncGrp = (grpId, val) => {
      const grp = $(grpId);
      if (!grp) return;
      grp.querySelectorAll('button[data-pos]').forEach((b) => {
        b.classList.toggle('active', b.dataset.pos === val);
      });
    };
    syncGrp('tl-pos-left-group', layout.leftPos);
    syncGrp('tl-pos-insp-group', layout.inspPos);
    syncGrp('tl-pos-board-group', layout.boardPos);

    if ($('btn-tl-float-left')) {
      $('btn-tl-float-left').textContent = layout.leftPos === 'float' ? '⤡' : '⤢';
      $('btn-tl-float-left').title = layout.leftPos === 'float'
        ? (isEn() ? 'Dock Left Panel' : 'Sol Paneli Yerleştir')
        : (isEn() ? 'Float & Resize Left Panel' : 'Serbest Pencere Yap');
    }
    if ($('btn-tl-float-inspector')) {
      $('btn-tl-float-inspector').textContent = layout.inspPos === 'float' ? '⤡' : '⤢';
      $('btn-tl-float-inspector').title = layout.inspPos === 'float'
        ? (isEn() ? 'Dock Inspector' : 'Denetçiyi Yerleştir')
        : (isEn() ? 'Float & Resize Inspector' : 'Serbest Pencere Yap');
    }
    if ($('btn-tl-float-board')) {
      $('btn-tl-float-board').textContent = layout.boardPos === 'float' ? '⤡' : '⤢';
      $('btn-tl-float-board').title = layout.boardPos === 'float'
        ? (isEn() ? 'Dock Timeline' : 'Zaman Çizelgesini Yerleştir')
        : (isEn() ? 'Float & Resize Timeline' : 'Serbest Pencere Yap');
    }
    if ($('btn-tl-toggle-cards')) {
      $('btn-tl-toggle-cards').classList.toggle('is-primary', Boolean(layout.showCards));
      $('btn-tl-toggle-cards').textContent = layout.showCards
        ? (isEn() ? 'Cards ▲' : 'Kartlar ▲')
        : (isEn() ? 'Cards ▼' : 'Kartlar ▼');
    }
  }

  function applyLayout() {
    const tab = $('tab-timeline');
    const leftPanel = $('tl-left-panel');
    const rightStage = $('tl-right-stage');
    const topRow = $('tl-top-row');
    const inspPanel = $('tl-inspector-panel');
    const board = $('vid-timeline-board');
    const spLeft = $('tl-split-left');
    const spInsp = $('tl-split-inspector');
    const spBoard = $('tl-split-board');
    const cardsWrap = $('tl-cards-detail-wrap');

    if (!tab || !leftPanel || !rightStage || !topRow || !inspPanel || !board) return;

    const tabRect = tab.getBoundingClientRect();
    const maxW = Math.max(360, Math.round((tabRect.width || 1200) * 0.48));
    const maxH = Math.max(240, Math.round((tabRect.height || 720) * 0.72));
    layout.leftW = clamp(layout.leftW, 220, maxW);
    layout.inspW = clamp(layout.inspW, 220, maxW);
    layout.boardH = clamp(layout.boardH, 165, maxH);

    tab.style.setProperty('--tl-left-w', `${layout.leftW}px`);
    tab.style.setProperty('--tl-insp-w', `${layout.inspW}px`);
    tab.style.setProperty('--tl-board-h', `${layout.boardH}px`);

    // 1. Left Media Panel
    tab.classList.toggle('tl-left-right', layout.leftPos === 'right');
    leftPanel.classList.toggle('is-hidden', layout.leftPos === 'hidden');
    leftPanel.classList.toggle('tl-floating', layout.leftPos === 'float');
    if (layout.leftPos === 'float') applyFloatRect(leftPanel, 'left');
    else clearInlineFloat(leftPanel);
    if (spLeft) spLeft.classList.toggle('is-hidden', layout.leftPos === 'hidden' || layout.leftPos === 'float');

    // 2. Inspector Panel
    topRow.classList.toggle('tl-insp-left', layout.inspPos === 'left');
    inspPanel.classList.toggle('is-hidden', layout.inspPos === 'hidden');
    inspPanel.classList.toggle('is-collapsed', layout.inspPos === 'hidden');
    inspPanel.classList.toggle('tl-floating', layout.inspPos === 'float');
    if (layout.inspPos === 'float') {
      if (inspPanel.parentElement !== tab) tab.appendChild(inspPanel);
      applyFloatRect(inspPanel, 'inspector');
    } else {
      if (inspPanel.parentElement !== topRow) topRow.appendChild(inspPanel);
      clearInlineFloat(inspPanel);
    }
    if (spInsp) spInsp.classList.toggle('is-hidden', layout.inspPos === 'hidden' || layout.inspPos === 'float');

    // 3. Timeline Board
    rightStage.classList.toggle('tl-board-top', layout.boardPos === 'top');
    board.classList.toggle('tl-floating', layout.boardPos === 'float');
    const stageBody = $('tl-stage-body');
    if (layout.boardPos === 'float') {
      if (board.parentElement !== tab) tab.appendChild(board);
      applyFloatRect(board, 'board');
    } else {
      if (stageBody && board.parentElement !== stageBody) stageBody.appendChild(board);
      clearInlineFloat(board);
    }
    if (spBoard) spBoard.classList.toggle('is-hidden', layout.boardPos === 'float');

    if (cardsWrap) cardsWrap.classList.toggle('is-collapsed', !layout.showCards);

    syncMenuButtons();
    saveLayout();
    if (window.StudioTimelineDirect && typeof window.StudioTimelineDirect.render === 'function') {
      requestAnimationFrame(() => window.StudioTimelineDirect.render());
    }
  }

  function setPreset(name) {
    if (name === 'monitor') {
      layout.leftPos = 'left';
      layout.inspPos = 'hidden';
      layout.boardPos = 'bottom';
      layout.leftW = 260;
      layout.boardH = 210;
    } else if (name === 'timeline') {
      layout.leftPos = 'left';
      layout.inspPos = 'right';
      layout.boardPos = 'bottom';
      layout.leftW = 265;
      layout.inspW = 260;
      layout.boardH = 420;
    } else if (name === 'focus') {
      layout.leftPos = 'hidden';
      layout.inspPos = 'hidden';
      layout.boardPos = 'bottom';
      layout.boardH = 240;
    } else {
      layout.leftPos = DEFAULTS.leftPos;
      layout.inspPos = DEFAULTS.inspPos;
      layout.boardPos = DEFAULTS.boardPos;
      layout.leftW = DEFAULTS.leftW;
      layout.inspW = DEFAULTS.inspW;
      layout.boardH = DEFAULTS.boardH;
    }
    applyLayout();
    const menu = $('tl-layout-menu');
    if (menu) menu.classList.add('hidden');
  }

  function resetLayout() {
    layout = clone(DEFAULTS);
    applyLayout();
    const menu = $('tl-layout-menu');
    if (menu) menu.classList.add('hidden');
  }

  function toggleFloat(which) {
    if (which === 'left') {
      layout.leftPos = layout.leftPos === 'float' ? 'left' : 'float';
    } else if (which === 'inspector') {
      layout.inspPos = layout.inspPos === 'float' ? 'right' : 'float';
    } else if (which === 'board') {
      layout.boardPos = layout.boardPos === 'float' ? 'bottom' : 'float';
    }
    applyLayout();
  }

  function openInspector() {
    if (layout.inspPos === 'hidden') {
      layout.inspPos = 'right';
      applyLayout();
    }
  }

  function toggleInspector() {
    layout.inspPos = layout.inspPos === 'hidden' ? 'right' : 'hidden';
    applyLayout();
  }

  function bindSplitter(splitterId, axis, onDelta, onReset) {
    const sp = $(splitterId);
    if (!sp) return;
    sp.addEventListener('dblclick', () => {
      onReset();
      applyLayout();
    });
    sp.addEventListener('pointerdown', (ev) => {
      ev.preventDefault();
      const startPos = axis === 'x' ? ev.clientX : ev.clientY;
      let lastPos = startPos;
      sp.classList.add('is-dragging');
      sp.setPointerCapture(ev.pointerId);

      const onMove = (mEv) => {
        const cur = axis === 'x' ? mEv.clientX : mEv.clientY;
        const delta = cur - lastPos;
        lastPos = cur;
        onDelta(delta);
        applyLayout();
      };
      const onUp = () => {
        sp.classList.remove('is-dragging');
        sp.removeEventListener('pointermove', onMove);
        sp.removeEventListener('pointerup', onUp);
        sp.removeEventListener('pointercancel', onUp);
      };
      sp.addEventListener('pointermove', onMove);
      sp.addEventListener('pointerup', onUp);
      sp.addEventListener('pointercancel', onUp);
    });
  }

  function bindFloatingPanel(panelId, handleId, resizerId, key, posGetter) {
    const panel = $(panelId);
    const handle = $(handleId);
    const resizer = $(resizerId);
    if (!panel) return;

    panel.addEventListener('pointerdown', () => {
      if (posGetter() === 'float') {
        topZ += 1;
        panel.style.zIndex = String(topZ);
      }
    });

    if (handle) {
      handle.addEventListener('pointerdown', (ev) => {
        if (posGetter() !== 'float') return;
        if (ev.target.closest('button, input, select, textarea')) return;
        ev.preventDefault();
        topZ += 1;
        panel.style.zIndex = String(topZ);
        const startX = ev.clientX;
        const startY = ev.clientY;
        const origX = layout.floats[key].x;
        const origY = layout.floats[key].y;
        handle.setPointerCapture(ev.pointerId);

        const onMove = (mEv) => {
          layout.floats[key].x = origX + (mEv.clientX - startX);
          layout.floats[key].y = origY + (mEv.clientY - startY);
          applyFloatRect(panel, key);
        };
        const onUp = () => {
          saveLayout();
          handle.removeEventListener('pointermove', onMove);
          handle.removeEventListener('pointerup', onUp);
          handle.removeEventListener('pointercancel', onUp);
        };
        handle.addEventListener('pointermove', onMove);
        handle.addEventListener('pointerup', onUp);
        handle.addEventListener('pointercancel', onUp);
      });
    }

    if (resizer) {
      resizer.addEventListener('pointerdown', (ev) => {
        if (posGetter() !== 'float') return;
        ev.preventDefault();
        ev.stopPropagation();
        topZ += 1;
        panel.style.zIndex = String(topZ);
        const startX = ev.clientX;
        const startY = ev.clientY;
        const origW = layout.floats[key].w;
        const origH = layout.floats[key].h;
        resizer.setPointerCapture(ev.pointerId);

        const onMove = (mEv) => {
          layout.floats[key].w = origW + (mEv.clientX - startX);
          layout.floats[key].h = origH + (mEv.clientY - startY);
          applyFloatRect(panel, key);
        };
        const onUp = () => {
          saveLayout();
          resizer.removeEventListener('pointermove', onMove);
          resizer.removeEventListener('pointerup', onUp);
          resizer.removeEventListener('pointercancel', onUp);
        };
        resizer.addEventListener('pointermove', onMove);
        resizer.addEventListener('pointerup', onUp);
        resizer.addEventListener('pointercancel', onUp);
      });
    }
  }

  function bindEvents() {
    loadLayout();

    const on = (id, ev, fn) => {
      const el = $(id);
      if (el) el.addEventListener(ev, fn);
    };

    on('btn-tl-layout', 'click', (ev) => {
      ev.stopPropagation();
      const menu = $('tl-layout-menu');
      if (menu) menu.classList.toggle('hidden');
    });
    document.addEventListener('click', (ev) => {
      const menu = $('tl-layout-menu');
      const btn = $('btn-tl-layout');
      if (menu && !menu.classList.contains('hidden') && !menu.contains(ev.target) && (!btn || !btn.contains(ev.target))) {
        menu.classList.add('hidden');
      }
    });

    on('btn-tl-preset-default', 'click', () => setPreset('default'));
    on('btn-tl-preset-monitor', 'click', () => setPreset('monitor'));
    on('btn-tl-preset-timeline', 'click', () => setPreset('timeline'));
    on('btn-tl-preset-focus', 'click', () => setPreset('focus'));
    on('btn-tl-layout-reset', 'click', resetLayout);

    on('btn-tl-float-left', 'click', () => toggleFloat('left'));
    on('btn-tl-float-inspector', 'click', () => toggleFloat('inspector'));
    on('btn-tl-float-board', 'click', () => toggleFloat('board'));

    on('btn-tl-toggle-cards', 'click', () => {
      layout.showCards = !layout.showCards;
      applyLayout();
    });

    const wirePosGrp = (grpId, prop) => {
      const grp = $(grpId);
      if (!grp) return;
      grp.querySelectorAll('button[data-pos]').forEach((b) => {
        b.addEventListener('click', () => {
          layout[prop] = b.dataset.pos;
          applyLayout();
        });
      });
    };
    wirePosGrp('tl-pos-left-group', 'leftPos');
    wirePosGrp('tl-pos-insp-group', 'inspPos');
    wirePosGrp('tl-pos-board-group', 'boardPos');

    bindSplitter('tl-split-left', 'x', (dx) => {
      layout.leftW += layout.leftPos === 'right' ? -dx : dx;
    }, () => { layout.leftW = DEFAULTS.leftW; });

    bindSplitter('tl-split-inspector', 'x', (dx) => {
      layout.inspW += layout.inspPos === 'left' ? dx : -dx;
    }, () => { layout.inspW = DEFAULTS.inspW; });

    bindSplitter('tl-split-board', 'y', (dy) => {
      layout.boardH += layout.boardPos === 'top' ? dy : -dy;
    }, () => { layout.boardH = DEFAULTS.boardH; });

    bindFloatingPanel('tl-left-panel', 'tl-left-drag-handle', 'tl-left-resizer', 'left', () => layout.leftPos);
    bindFloatingPanel('tl-inspector-panel', 'tl-insp-drag-handle', 'tl-insp-resizer', 'inspector', () => layout.inspPos);
    bindFloatingPanel('vid-timeline-board', 'tl-board-drag-handle', 'tl-board-resizer', 'board', () => layout.boardPos);

    window.addEventListener('resize', () => {
      const tab = $('tab-timeline');
      if (tab && tab.classList.contains('active')) applyLayout();
    });

    applyLayout();
  }

  window.StudioTimelineLayout = {
    applyLayout,
    setPreset,
    resetLayout,
    toggleFloat,
    openInspector,
    toggleInspector,
    closeInspector() {
      layout.inspPos = 'hidden';
      applyLayout();
    },
    isInspectorVisible: () => layout.inspPos !== 'hidden',
    getPresetState: () => ({ leftPos: layout.leftPos, inspPos: layout.inspPos, boardPos: layout.boardPos }),
    toggleFocusMode() {
      const isFocus = layout.leftPos === 'hidden' && layout.inspPos === 'hidden';
      setPreset(isFocus ? 'default' : 'focus');
    },
    onLanguageChange: syncMenuButtons,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
