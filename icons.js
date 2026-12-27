/**
 * 臺北市政府地政局「智慧輿情戰情室」共用向量圖示庫（方案 A：統一雙色線性 SVG＋CSS 燈號圓點）
 * 規則：全站網頁介面統一使用本庫圖示；僅「複製至 TaipeiON／LINE」之純文字保留原生 Emoji。
 */
(function () {
  if (window.WR_ICONS_LOADED) return;
  window.WR_ICONS_LOADED = true;

  const style = document.createElement('style');
  style.textContent = `
    .wr-ico {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 1.05em;
      height: 1.05em;
      vertical-align: -0.15em;
      flex-shrink: 0;
      margin-right: 0.28em;
    }
    .wr-ico-only { margin-right: 0 !important; }
    .wr-ico svg { width: 100%; height: 100%; display: block; }
    .dropdown-item .wr-ico { width: 17px; height: 17px; margin-right: 8px; }
    .wr-ico-blue { color: #2B5470; }
    .wr-ico-red { color: #B42318; }
    .wr-ico-amber { color: #9A6700; }
    .wr-ico-green { color: #146C43; }
    .wr-ico-muted { color: #7A746C; }
    .wr-dot {
      display: inline-block;
      width: 9px;
      height: 9px;
      border-radius: 50%;
      vertical-align: 0.05em;
      margin-right: 0.32em;
      flex-shrink: 0;
    }
    .wr-dot-red { background: #D9534F; box-shadow: 0 0 0 2px rgba(217, 83, 79, 0.18); }
    .wr-dot-yellow { background: #E0A800; box-shadow: 0 0 0 2px rgba(224, 168, 0, 0.2); }
    .wr-dot-green { background: #2E8B57; box-shadow: 0 0 0 2px rgba(46, 139, 87, 0.18); }

    /* === v4.22 三段字級切換（A / A+ / A++・跨頁記憶・鎖定標題列） === */
    :root { --wr-fs-delta: 0px; }
    html[data-font-scale="1"] { --wr-fs-delta: 1.5px; }
    html[data-font-scale="2"] { --wr-fs-delta: 3px; }
    .wr-fs-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 2.35rem;
      padding-left: 0.42rem;
      padding-right: 0.42rem;
      font-weight: 600;
      letter-spacing: -0.02em;
      line-height: 1.25;
      white-space: nowrap;
    }
    .wr-fs-btn-compact {
      min-width: 2.1rem;
      padding-left: 0.3rem;
      padding-right: 0.3rem;
    }
    .wr-fs-btn.is-scaled {
      background-color: #E3EEF6 !important;
      border-color: #A8C6DC !important;
      color: #1F4158 !important;
      font-weight: 700;
    }
    .wr-fs-btn.is-scaled-max {
      background-color: #D2E4F1 !important;
      border-color: #8FB6D4 !important;
      color: #153145 !important;
      font-weight: 700;
    }
    .wr-fs-toast {
      position: fixed;
      left: 50%;
      bottom: calc(1.1rem + env(safe-area-inset-bottom, 0px));
      transform: translateX(-50%) translateY(8px);
      z-index: 2100;
      background: rgba(47, 46, 44, 0.92);
      color: #FFFDF9;
      padding: 0.42rem 0.95rem;
      border-radius: 999px;
      font-size: 13.5px;
      font-weight: 600;
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.16);
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.18s ease, transform 0.18s ease;
      white-space: nowrap;
    }
    .wr-fs-toast.show {
      opacity: 1;
      transform: translateX(-50%) translateY(0);
    }
  `;
  document.head.appendChild(style);

  const S = (body) =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;

  const ICONS = {
    'refresh': S('<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>'),
    'dashboard': S('<rect x="3" y="3" width="7" height="7" rx="1.5" fill="currentColor" fill-opacity="0.12"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5" fill="currentColor" fill-opacity="0.12"/><rect x="3" y="14" width="7" height="7" rx="1.5"/>'),
    'shield': S('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" fill="currentColor" fill-opacity="0.12"/><path d="m9 12 2 2 4-4"/>'),
    'clipboard': S('<rect x="8" y="2" width="8" height="4" rx="1" fill="currentColor" fill-opacity="0.14"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M9 12h6"/><path d="M9 16h6"/>'),
    'sparkles': S('<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z" fill="currentColor" fill-opacity="0.14"/>'),
    'help': S('<circle cx="12" cy="12" r="9.5" fill="currentColor" fill-opacity="0.1"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>'),
    'bolt': S('<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" fill="currentColor" fill-opacity="0.16"/>'),
    'file-text': S('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" fill="currentColor" fill-opacity="0.1"/><polyline points="14 2 14 8 20 8"/><line x1="9" y1="13" x2="15" y2="13"/><line x1="9" y1="17" x2="13" y2="17"/>'),
    'message': S('<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" fill="currentColor" fill-opacity="0.1"/>'),
    'radio': S('<circle cx="12" cy="12" r="2" fill="currentColor"/><path d="M16.24 7.76a6 6 0 0 1 0 8.49m-8.48-.01a6 6 0 0 1 0-8.49m11.31-2.82a10 10 0 0 1 0 14.14m-14.14 0a10 10 0 0 1 0-14.14"/>'),
    'newspaper': S('<path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2" fill="currentColor" fill-opacity="0.08"/><path d="M10 6h8"/><path d="M10 10h8"/><path d="M10 14h4"/>'),
    'search': S('<circle cx="11" cy="11" r="7.5" fill="currentColor" fill-opacity="0.1"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>'),
    'logout': S('<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>'),
    'menu': S('<line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/>'),
    'sliders': S('<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>'),
    'eye': S('<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" fill="currentColor" fill-opacity="0.1"/><circle cx="12" cy="12" r="3"/>'),
    'eye-off': S('<path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c6.5 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3.5 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" y1="2" x2="22" y2="22"/>'),
    'check': S('<circle cx="12" cy="12" r="9.5" fill="currentColor" fill-opacity="0.14"/><path d="m8.5 12.2 2.3 2.3 4.7-4.8"/>'),
    'clock': S('<circle cx="12" cy="12" r="9.5" fill="currentColor" fill-opacity="0.1"/><polyline points="12 7 12 12 15.5 14"/>'),
    'scale': S('<path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z" fill="currentColor" fill-opacity="0.12"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z" fill="currentColor" fill-opacity="0.12"/><path d="M7 21h10"/><path d="M12 3v18"/><path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/>'),
    'archive': S('<rect x="2" y="4" width="20" height="5" rx="1.5" fill="currentColor" fill-opacity="0.14"/><path d="M4 9v10a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9"/><path d="M10 13h4"/>'),
    'megaphone': S('<path d="m3 11 18-5v12L3 14v-3z" fill="currentColor" fill-opacity="0.14"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>'),
    'flame': S('<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z" fill="currentColor" fill-opacity="0.16"/>'),
    'alert': S('<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z" fill="currentColor" fill-opacity="0.14"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>'),
    'pin': S('<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z" fill="currentColor" fill-opacity="0.14"/>'),
    'link': S('<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>'),
    'image': S('<rect x="3" y="3" width="18" height="18" rx="2.5" fill="currentColor" fill-opacity="0.1"/><circle cx="8.5" cy="8.5" r="1.5" fill="currentColor"/><path d="m21 15-5-5L5 21"/>'),
    'camera': S('<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z" fill="currentColor" fill-opacity="0.1"/><circle cx="12" cy="13" r="3"/>'),
    'edit': S('<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z" fill="currentColor" fill-opacity="0.12"/>'),
    'trash': S('<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" fill="currentColor" fill-opacity="0.1"/>'),
    'eraser': S('<path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" fill="currentColor" fill-opacity="0.1"/><path d="M22 21H7"/><path d="m5 11 9 9"/>'),
    'save': S('<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" fill="currentColor" fill-opacity="0.1"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/>'),
    'send': S('<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2" fill="currentColor" fill-opacity="0.14"/>'),
    'download': S('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>'),
    'upload': S('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>'),
    'folder': S('<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" fill="currentColor" fill-opacity="0.12"/>'),
    'building': S('<rect x="4" y="2" width="16" height="20" rx="2" fill="currentColor" fill-opacity="0.1"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01"/><path d="M16 6h.01"/><path d="M12 6h.01"/><path d="M12 10h.01"/><path d="M12 14h.01"/><path d="M16 10h.01"/><path d="M16 14h.01"/><path d="M8 10h.01"/><path d="M8 14h.01"/>'),
    'user-tie': S('<circle cx="12" cy="7" r="4" fill="currentColor" fill-opacity="0.14"/><path d="M5.5 21a6.5 6.5 0 0 1 13 0"/>'),
    'wrench': S('<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" fill="currentColor" fill-opacity="0.12"/>'),
    'target': S('<circle cx="12" cy="12" r="9" fill="currentColor" fill-opacity="0.08"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/>'),
    'leaf': S('<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z" fill="currentColor" fill-opacity="0.14"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>'),
    'book': S('<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20" fill="currentColor" fill-opacity="0.1"/>'),
    'key': S('<circle cx="7.5" cy="15.5" r="4.5" fill="currentColor" fill-opacity="0.12"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/>'),
    'lock': S('<rect x="5" y="11" width="14" height="10" rx="2" fill="currentColor" fill-opacity="0.12"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>'),
    'ban': S('<circle cx="12" cy="12" r="9.5" fill="currentColor" fill-opacity="0.1"/><line x1="5.3" y1="5.3" x2="18.7" y2="18.7"/>'),
    'bulb': S('<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5" fill="currentColor" fill-opacity="0.14"/><path d="M9 18h6"/><path d="M10 22h4"/>'),
    'bot': S('<rect x="3" y="8" width="18" height="12" rx="3" fill="currentColor" fill-opacity="0.12"/><path d="M12 4v4"/><circle cx="9" cy="14" r="1" fill="currentColor"/><circle cx="15" cy="14" r="1" fill="currentColor"/>'),
    'x-circle': S('<circle cx="12" cy="12" r="9.5" fill="currentColor" fill-opacity="0.12"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>'),
    'at-sign': S('<circle cx="12" cy="12" r="4" fill="currentColor" fill-opacity="0.1"/><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-3.92 7.94"/>'),
    'arrow-right': S('<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>'),
    'return': S('<polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/>')
  };

  window.WR_ICONS = ICONS;
  window.wrIcon = function (name, extraCls) {
    if (name === 'dot-red' || name === 'dot-yellow' || name === 'dot-green') {
      return `<span class="wr-dot wr-${name}${extraCls ? ' ' + extraCls : ''}" aria-hidden="true"></span>`;
    }
    const svg = ICONS[name] || '';
    return `<span class="wr-ico${extraCls ? ' ' + extraCls : ''}" aria-hidden="true">${svg}</span>`;
  };
window.wrHydrateIcons = function (root) {
    (root || document).querySelectorAll('[data-ico]').forEach(function (el) {
      const name = el.getAttribute('data-ico');
      const extra = el.getAttribute('data-ico-cls') || '';
      const tmp = document.createElement('span');
      tmp.innerHTML = window.wrIcon(name, extra);
      if (tmp.firstElementChild) el.replaceWith(tmp.firstElementChild);
    });
  };

  // === v4.22 全站三段字級切換控制器（A → A+ → A++・localStorage 跨頁記憶） ===
  const FS_STORAGE_KEY = 'WARROOM_FONT_SCALE';
  const FS_LEVELS = [
    { code: '0', btnText: 'A',   label: '標準（A）' },
    { code: '1', btnText: 'A+',  label: '大字（A+）' },
    { code: '2', btnText: 'A++', label: '特大（A++）' }
  ];
  let fsToastTimer = null;

  function readFontScaleLevel() {
    try {
      const v = localStorage.getItem(FS_STORAGE_KEY);
      return (v === '1' || v === '2') ? Number(v) : 0;
    } catch (e) { return 0; }
  }

  function showFontScaleToast(text) {
    let el = document.getElementById('wrFontScaleToast');
    if (!el && document.body) {
      el = document.createElement('div');
      el.id = 'wrFontScaleToast';
      el.className = 'wr-fs-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    if (!el) return;
    el.textContent = text;
    el.classList.add('show');
    if (fsToastTimer) clearTimeout(fsToastTimer);
    fsToastTimer = setTimeout(function () { el.classList.remove('show'); }, 1250);
  }

  function applyFontScaleLevel(level, notify) {
    const idx = (level === 1 || level === 2) ? level : 0;
    const info = FS_LEVELS[idx];
    document.documentElement.setAttribute('data-font-scale', info.code);
    try { localStorage.setItem(FS_STORAGE_KEY, info.code); } catch (e) {}
    document.querySelectorAll('[data-font-scale-btn]').forEach(function (btn) {
      btn.textContent = info.btnText;
      btn.classList.toggle('is-scaled', idx === 1);
      btn.classList.toggle('is-scaled-max', idx === 2);
      btn.setAttribute('aria-label', '切換字級，目前為' + info.label);
      btn.title = '字級：' + info.label + '（點擊切換 A／A+／A++）';
    });
    if (notify) showFontScaleToast('字級已切換：' + info.label);
  }

  function initFontScaleControls() {
    applyFontScaleLevel(readFontScaleLevel(), false);
    document.querySelectorAll('[data-font-scale-btn]').forEach(function (btn) {
      if (btn.dataset.fsBound === '1') return;
      btn.dataset.fsBound = '1';
      btn.addEventListener('click', function () {
        const next = (readFontScaleLevel() + 1) % FS_LEVELS.length;
        applyFontScaleLevel(next, true);
      });
    });
  }

  // 立即套用字級屬性，避免頁面初次繪製時字級閃動
  document.documentElement.setAttribute('data-font-scale', String(readFontScaleLevel()));
  window.addEventListener('storage', function (e) {
    if (e.key === FS_STORAGE_KEY) applyFontScaleLevel(readFontScaleLevel(), false);
  });
  window.wrSetFontScale = function (lvl) { applyFontScaleLevel(Number(lvl) || 0, true); };

  function bootWrCommon() {
    window.wrHydrateIcons(document);
    initFontScaleControls();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootWrCommon);
  } else {
    bootWrCommon();
  }
})();

