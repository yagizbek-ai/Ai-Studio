/* Prometheus MOD-02T Modular Keyboard Shortcuts & Cheat-Sheet Modal (classic script for file:// WebView2) */
(function () {
  'use strict';

  const GROUPS = [
    {
      titleTr: 'Oynatma & Gezinme',
      titleEn: 'Playback & Scrubbing',
      items: [
        { keys: ['Space', 'K'], tr: 'Oynat / Duraklat', en: 'Play / Pause' },
        { keys: ['J'], tr: '1 sn geri sar', en: 'Step back 1s' },
        { keys: ['L'], tr: '1 sn ileri sar', en: 'Step forward 1s' },
        { keys: ['←', '→'], tr: '±0.1 sn adım', en: 'Step ±0.1s' },
        { keys: ['Shift', '←/→'], tr: '±1.0 sn adım', en: 'Step ±1.0s' },
        { keys: ['[', '↑'], tr: 'Önceki klip sınırı', en: 'Prev clip edge' },
        { keys: [']', '↓'], tr: 'Sonraki klip sınırı', en: 'Next clip edge' },
        { keys: ['Home', 'End'], tr: 'Baş / Son', en: 'Jump start / end' },
      ],
    },
    {
      titleTr: 'Kurgu & Düzenleme',
      titleEn: 'Editing',
      items: [
        { keys: ['S', 'Ctrl+B'], tr: 'Oynatma çizgisinden böl', en: 'Split at playhead' },
        { keys: ['Del'], tr: 'Seçili öğeyi sil', en: 'Delete selected' },
        { keys: ['I'], tr: 'Girişi (In) kırp', en: 'Trim In to head' },
        { keys: ['O'], tr: 'Çıkışı (Out) kırp', en: 'Trim Out to head' },
        { keys: ['Ctrl+D'], tr: 'Seçiliyi kopyala', en: 'Duplicate selected' },
        { keys: ['E'], tr: 'Klipten sesi ayır', en: 'Extract audio' },
        { keys: ['M'], tr: 'Sesi kapat / aç', en: 'Toggle mute' },
        { keys: ['C'], tr: 'Altyazı ekle', en: 'Add caption' },
        { keys: ['Ctrl+Z'], tr: 'Geri al', en: 'Undo' },
        { keys: ['Ctrl+Y'], tr: 'Yinele', en: 'Redo' },
      ],
    },
    {
      titleTr: 'Görünüm & Seçim',
      titleEn: 'View & Workspace',
      items: [
        { keys: ['Tab'], tr: 'Sonraki / önceki klip', en: 'Next / prev clip' },
        { keys: ['+', '-'], tr: 'Yakınlaştır / uzaklaştır', en: 'Zoom in / out' },
        { keys: ['Ctrl+0'], tr: 'Zoom sıfırla', en: 'Reset zoom' },
        { keys: ['1', '2', '3', '4'], tr: 'Yerleşim şablonları', en: 'Layout presets' },
        { keys: ['F'], tr: 'Odak modunu aç/kapat', en: 'Toggle focus mode' },
        { keys: ['H'], tr: 'Denetçi panelini gizle', en: 'Toggle inspector' },
        { keys: ['Ctrl+Enter'], tr: 'Kurguyu render et', en: 'Render timeline' },
        { keys: ['?'], tr: 'Kısayol listesi', en: 'Shortcuts help' },
        { keys: ['Esc'], tr: 'Seçimi temizle / kapat', en: 'Deselect / close' },
      ],
    },
  ];

  function S() {
    return window.__STUDIO01__ || null;
  }

  function C() {
    return window.StudioTimelineCapCut || null;
  }

  function I() {
    return window.StudioTimelineInspector || null;
  }

  function L() {
    return window.StudioTimelineLayout || null;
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

  function isModalOpen() {
    const m = $('tl-shortcuts-modal');
    return Boolean(m && !m.classList.contains('hidden'));
  }

  function renderModal() {
    const grid = $('tl-shortcuts-grid');
    if (!grid) return;
    while (grid.firstChild) grid.removeChild(grid.firstChild);
    const en = isEn();
    GROUPS.forEach((grp) => {
      const col = document.createElement('div');
      col.className = 'tl-sc-col';
      const head = document.createElement('h3');
      head.className = 'tl-sc-head';
      head.textContent = en ? grp.titleEn : grp.titleTr;
      col.appendChild(head);

      grp.items.forEach((it) => {
        const row = document.createElement('div');
        row.className = 'tl-sc-row';
        const desc = document.createElement('span');
        desc.className = 'tl-sc-desc';
        desc.textContent = en ? it.en : it.tr;
        const kWrap = document.createElement('span');
        kWrap.className = 'tl-sc-keys';
        it.keys.forEach((k) => {
          const kb = document.createElement('kbd');
          kb.className = 'tl-sc-kbd';
          kb.textContent = k;
          kWrap.appendChild(kb);
        });
        row.appendChild(desc);
        row.appendChild(kWrap);
        col.appendChild(row);
      });
      grid.appendChild(col);
    });
  }

  function openModal() {
    const m = $('tl-shortcuts-modal');
    if (!m) return;
    renderModal();
    m.classList.remove('hidden');
  }

  function closeModal() {
    const m = $('tl-shortcuts-modal');
    if (m) m.classList.add('hidden');
  }

  function toggleModal() {
    if (isModalOpen()) closeModal();
    else openModal();
  }

  function handleKeyDown(ev) {
    const ctx = S();
    if (!ctx || !ctx.state || ctx.state.activeTab !== 'timeline' || ctx.state.tourActive) return;
    if (ev.altKey) return;
    const anyDialogOpen = Array.from(document.querySelectorAll('dialog')).some((d) => d.open);
    if (anyDialogOpen) return;

    const code = ev.code || '';
    const key = ev.key || '';
    const mod = ev.ctrlKey || ev.metaKey;

    if (isModalOpen()) {
      if (key === 'Escape' || key === '?' || code === 'F1') {
        ev.preventDefault();
        closeModal();
      }
      return;
    }

    const tgt = ev.target;
    const tag = tgt && tgt.tagName ? tgt.tagName.toLowerCase() : '';
    const editable = Boolean(tgt && tgt.isContentEditable);
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || editable) {
      if (key === 'Escape' && tgt && typeof tgt.blur === 'function') tgt.blur();
      return;
    }

    const cap = C();
    if (!cap) return;

    // Help modal (? or F1)
    if (key === '?' || code === 'F1') {
      ev.preventDefault();
      toggleModal();
      return;
    }

    // Undo / Redo / Ctrl combos
    if (mod) {
      if (code === 'KeyZ') {
        ev.preventDefault();
        if (ev.shiftKey) cap.redo();
        else cap.undo();
      } else if (code === 'KeyY') {
        ev.preventDefault();
        cap.redo();
      } else if (code === 'KeyB') {
        ev.preventDefault();
        cap.splitAtPlayhead();
      } else if (code === 'KeyD') {
        ev.preventDefault();
        cap.duplicateSelected();
      } else if (code === 'Digit0') {
        ev.preventDefault();
        cap.setZoom(42);
      } else if (key === '+' || key === '=' || code === 'NumpadAdd') {
        ev.preventDefault();
        cap.setZoom(cap.getZoom() + 12);
      } else if (key === '-' || code === 'NumpadSubtract') {
        ev.preventDefault();
        cap.setZoom(cap.getZoom() - 12);
      } else if (code === 'Enter') {
        const rb = $('btn-tl-render');
        if (rb && !rb.disabled) {
          ev.preventDefault();
          rb.click();
        }
      }
      return;
    }

    // Zoom (unmodified + / = / -) — works cleanly on both Turkish Q and US layouts
    if (key === '+' || key === '=' || code === 'NumpadAdd') {
      ev.preventDefault();
      cap.setZoom(cap.getZoom() + 12);
      return;
    }
    if (key === '-' || code === 'NumpadSubtract') {
      ev.preventDefault();
      cap.setZoom(cap.getZoom() - 12);
      return;
    }

    // Escape: close layout popover first, else deselect
    if (key === 'Escape') {
      const menu = $('tl-layout-menu');
      if (menu && !menu.classList.contains('hidden')) {
        ev.preventDefault();
        menu.classList.add('hidden');
      } else if (I()) {
        ev.preventDefault();
        I().select(null, '');
      }
      return;
    }

    // Delete / Backspace
    if (code === 'Delete' || code === 'Backspace') {
      ev.preventDefault();
      cap.deleteSelected();
      return;
    }

    // Tab: cycle V1 clips
    if (code === 'Tab') {
      ev.preventDefault();
      cap.selectRelativeClip(ev.shiftKey ? -1 : 1);
      return;
    }

    // Transport & Scrubbing
    if (code === 'Space' || (!ev.shiftKey && code === 'KeyK')) {
      ev.preventDefault();
      cap.togglePlay();
      return;
    }
    if (code === 'ArrowLeft') {
      ev.preventDefault();
      cap.stopPlayback();
      cap.setPlayhead(cap.getPlayhead() - (ev.shiftKey ? 1.0 : 0.1), true);
      return;
    }
    if (code === 'ArrowRight') {
      ev.preventDefault();
      cap.stopPlayback();
      cap.setPlayhead(cap.getPlayhead() + (ev.shiftKey ? 1.0 : 0.1), true);
      return;
    }
    if (code === 'ArrowUp' || code === 'BracketLeft') {
      ev.preventDefault();
      cap.stepClipBoundary(-1);
      return;
    }
    if (code === 'ArrowDown' || code === 'BracketRight') {
      ev.preventDefault();
      cap.stepClipBoundary(1);
      return;
    }
    if (code === 'Home') {
      ev.preventDefault();
      cap.stopPlayback();
      cap.setPlayhead(0, true);
      return;
    }
    if (code === 'End') {
      ev.preventDefault();
      cap.stopPlayback();
      cap.setPlayhead(cap.getTotalDuration(), true);
      return;
    }

    if (ev.shiftKey) return;

    // Unmodified Single-Key Editing & Workspace (matched by physical ev.code for TR-Q safety)
    switch (code) {
      case 'KeyJ':
        ev.preventDefault();
        cap.stopPlayback();
        cap.setPlayhead(cap.getPlayhead() - 1.0, true);
        break;
      case 'KeyL':
        ev.preventDefault();
        cap.stopPlayback();
        cap.setPlayhead(cap.getPlayhead() + 1.0, true);
        break;
      case 'KeyS':
        ev.preventDefault();
        cap.splitAtPlayhead();
        break;
      case 'KeyE':
        ev.preventDefault();
        cap.extractAudioFromSelectedClip();
        break;
      case 'KeyM':
        ev.preventDefault();
        cap.toggleMuteSelected();
        break;
      case 'KeyI':
        ev.preventDefault();
        cap.trimSelectedToPlayhead('in');
        break;
      case 'KeyO':
        ev.preventDefault();
        cap.trimSelectedToPlayhead('out');
        break;
      case 'KeyC':
        ev.preventDefault();
        cap.addCaptionAtPlayhead();
        break;
      case 'KeyH':
        if (L()) {
          ev.preventDefault();
          L().toggleInspector();
        }
        break;
      case 'KeyF':
        if (L()) {
          ev.preventDefault();
          L().toggleFocusMode();
        }
        break;
      case 'Digit1':
        if (L()) { ev.preventDefault(); L().setPreset('default'); toast(isEn() ? 'Layout: Default' : 'Yerleşim: Varsayılan', 'info'); }
        break;
      case 'Digit2':
        if (L()) { ev.preventDefault(); L().setPreset('monitor'); toast(isEn() ? 'Layout: Big Monitor' : 'Yerleşim: Büyük Ekran', 'info'); }
        break;
      case 'Digit3':
        if (L()) { ev.preventDefault(); L().setPreset('timeline'); toast(isEn() ? 'Layout: Wide Timeline' : 'Yerleşim: Geniş Kurgu', 'info'); }
        break;
      case 'Digit4':
        if (L()) { ev.preventDefault(); L().setPreset('focus'); toast(isEn() ? 'Layout: Focus Mode' : 'Yerleşim: Odak Modu', 'info'); }
        break;
      default:
        break;
    }
  }

  function bindEvents() {
    const openBtn = $('btn-tl-shortcuts');
    if (openBtn) openBtn.addEventListener('click', toggleModal);
    const closeBtn = $('btn-tl-shortcuts-close');
    if (closeBtn) closeBtn.addEventListener('click', closeModal);
    const modal = $('tl-shortcuts-modal');
    if (modal) {
      modal.addEventListener('click', (ev) => {
        if (ev.target === modal) closeModal();
      });
    }
    document.addEventListener('keydown', handleKeyDown);
    renderModal();
  }

  window.StudioTimelineShortcuts = {
    openModal,
    closeModal,
    toggleModal,
    onLanguageChange: renderModal,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
