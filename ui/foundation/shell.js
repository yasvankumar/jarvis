/* J.A.R.V.I.S. shared foundation (Design Bible V4, Phase 1).
 *
 *  JF.core     presentation state for the ORIGINAL neural core (position, scale, brightness, functional palette,
 *              voice state, interruption, reduced motion). The renderer in desktop.html reads it; with no
 *              foreground task it changes nothing, so the approved Ambient Standby looks exactly as before.
 *  JF.ctx      separated session concerns: conversation state, foreground task, background work, display mode,
 *              accent, status. Background work never overrides the foreground.
 *  JF.ui       reusable primitives built from tokens.css/components.css (text only via textContent).
 *  JF.shell    the shared active-workspace shell (brand + inline time row, centred title, status strip).
 *              Infrastructure only: no interface calls it until that interface is approved.
 */
(function () {
  'use strict';
  const doc = document, root = doc.documentElement;
  const css = name => getComputedStyle(root).getPropertyValue(name).trim();
  const listeners = new Set();

  /* ------------------------------------------------------------ tokens bridge */
  const TASKS = ['conversation', 'dashboard', 'command', 'research', 'creative', 'diagnostics', 'workflow', 'communication', 'knowledge'];
  const PALETTES = {
    conversation: ['#4598FF', '#64D8F2', '#8B7CEB'], dashboard: ['#36C8BB', '#6799EB', '#A494DD'],
    command: ['#39C7F4', '#7161EB', '#36CFA7'], research: ['#A38BFA', '#398DEB', '#56D8D4'],
    creative: ['#F6AD75', '#AA70E8', '#6BBBD9'], diagnostics: ['#4CD6AC', '#348BD9', '#B6D879'],
    workflow: ['#EAC16C', '#487EEA', '#43CDB2'], communication: ['#5FB5F4', '#8C9FEA', '#4EC5B6'],
    knowledge: ['#B78BF0', '#5269D9', '#E19BD1'] };
  const hexRGB = h => { const n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  const ms = name => { const v = css(name); return v.endsWith('ms') ? parseFloat(v) : v.endsWith('s') ? parseFloat(v) * 1000 : 0; };

  /* ------------------------------------------------------------ core presentation state */
  const core = {
    position: 'center',      // center | left | side | corner   (geometry is never changed, only placement)
    scale: 1, brightness: 1,
    task: null,              // functional palette of the foreground task; null = original state colours
    voice: 'standby',        // standby | listening | processing | speaking
    interrupted: false,
    reduced: false,
    level: 0                 // real input/TTS amplitude only (fed by the existing audio meters)
  };
  const coreApi = {
    get: () => ({...core}),
    set(patch) {
      let changed = false;
      for (const k in patch) if (k in core && core[k] !== patch[k]) { core[k] = patch[k]; changed = true; }
      if ('task' in patch) { if (core.task) root.dataset.jTask = core.task; else delete root.dataset.jTask; }
      if ('reduced' in patch) root.toggleAttribute('data-j-reduced', !!core.reduced);
      if (changed) listeners.forEach(fn => { try { fn({...core}); } catch (e) {} });
      return {...core};
    },
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    /* Colour the renderer should aim for. Returns null when no task is in the foreground: the renderer then
       uses its own state colours, unchanged. With a task, listening/processing/speaking take the task palette
       (semantic states such as error or success keep their meaning). */
    colorFor(state) {
      if (!core.task || !PALETTES[core.task]) return null;
      if (['error', 'success', 'sleep', 'executing'].includes(state)) return null;
      const p = PALETTES[core.task];
      return hexRGB(state === 'thinking' ? p[2] : state === 'speaking' ? p[0] : p[1]);
    },
    palette: task => (PALETTES[task] || PALETTES.conversation).slice()
  };

  /* ------------------------------------------------------------ session context (separate concerns) */
  const ctx = { conversation: 'idle', task: null, background: [], display: 'immersive', accent: null, status: {} };
  const ctxApi = {
    get: () => JSON.parse(JSON.stringify(ctx)),
    set(patch) {
      Object.assign(ctx, patch);
      if ('task' in patch) { ctx.accent = patch.task ? patch.task.kind : null; coreApi.set({task: patch.task && patch.task.kind || null}); }
      return ctxApi.get();
    }
  };

  /* ------------------------------------------------------------ DOM helpers */
  const el = (tag, cls, text) => { const e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; };
  const NS = 'http://www.w3.org/2000/svg';
  const ICONS = {          // outline, 24px grid, 1.5 stroke, rounded — same family as the app's existing svg.i icons
    activity: 'M3 12h4l3-8 4 16 3-8h4', layers: 'M12 3 2 8l10 5 10-5-10-5zM2 13l10 5 10-5M2 17.5 12 22l10-4.5',
    calendar: 'M4 6h16v15H4zM4 10h16M9 3v4M15 3v4', search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4',
    shield: 'M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z', file: 'M6 3h8l4 4v14H6zM14 3v4h4',
    check: 'M5 12.5 10 17l9-10', clock: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4l3 2',
    alert: 'M12 4 2.5 20h19zM12 10v4M12 17v.01', x: 'M6 6l12 12M18 6 6 18', chevron: 'M9 6l6 6-6 6',
    spinner: 'M12 4a8 8 0 1 1-8 8', pause: 'M8 5v14M16 5v14', image: 'M4 5h16v14H4zM8 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM20 16l-5-5-9 8' };
  const icon = (name, cls = 'j-i') => { const s = doc.createElementNS(NS, 'svg'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', cls);
    s.setAttribute('aria-hidden', 'true'); s.setAttribute('fill', 'none'); s.setAttribute('stroke', 'currentColor');
    s.setAttribute('stroke-width', '1.5'); s.setAttribute('stroke-linecap', 'round'); s.setAttribute('stroke-linejoin', 'round');
    const p = doc.createElementNS(NS, 'path'); p.setAttribute('d', ICONS[name] || ICONS.file); s.append(p); return s; };
  const enter = node => { node.dataset.enter = ''; requestAnimationFrame(() => requestAnimationFrame(() => delete node.dataset.enter)); return node; };

  /* ------------------------------------------------------------ primitives */
  const badge = (text, s = 'unknown') => { const b = el('span', 'j-badge', text); b.dataset.s = s; return b; };

  /* collapse: undefined (always open) | 'open' | 'closed' — progressive disclosure: the header becomes a keyboard-operable
     toggle and the body stays in the DOM (state survives data refreshes because the caller keeps the same key). */
  const COLLAPSED = new Map();
  function panel({icon: ic, title, meta, badge: bd, action, body = [], active = false, ctx: isCtx = false, label, collapse, key} = {}) {
    const p = el('section', 'j-panel' + (isCtx ? ' j-ctx' : ''));
    if (active) p.dataset.active = '';
    let bodyHost = p;
    if (title) {
      const h = el('header', 'j-head'); if (ic) h.append(icon(ic));
      const h3 = el('h3', null, title); h.append(h3); p.setAttribute('aria-label', label || title);
      if (meta) h.append(el('span', 'j-meta', meta));
      if (bd) h.append(badge(bd.text, bd.s));
      if (action) { const a = el('button', 'j-act'); a.type = 'button'; a.setAttribute('aria-label', action.label); a.append(icon(action.icon || 'chevron')); a.onclick = action.onClick; h.append(a); }
      p.append(h);
      if (collapse) {
        const k = key || title, closed = COLLAPSED.has(k) ? COLLAPSED.get(k) : collapse === 'closed';
        bodyHost = el('div', 'j-pbody'); p.append(bodyHost); p.classList.add('j-collapsible');
        const t = el('button', 'j-toggle'); t.type = 'button'; t.append(icon('chevron'));
        const set = c => { p.toggleAttribute('data-collapsed', c); t.setAttribute('aria-expanded', String(!c)); t.setAttribute('aria-label', (c ? 'Show ' : 'Hide ') + title); bodyHost.hidden = c; COLLAPSED.set(k, c); };
        t.onclick = e => { e.stopPropagation(); set(!p.hasAttribute('data-collapsed')); };
        h.onclick = e => { if (e.target.closest('button') && e.target.closest('button') !== t) return; t.click(); };
        h.append(t); set(closed);
      }
    }
    for (const b of [].concat(body)) if (b) bodyHost.append(typeof b === 'string' ? el('p', 'j-text-2', b) : b);
    return enter(p);
  }
  const ctxPanel = opts => panel({...opts, ctx: true});

  const rows = items => { const r = el('div', 'j-rows');
    for (const it of items) { const row = el('div', 'j-row'); if (it.icon) row.append(icon(it.icon)); const tx = el('span', null, it.text);
      if (typeof it.text === 'string' && it.text.length > 40) tx.title = it.text; row.append(tx);           // full text always reachable
      if (it.meta) { const m = el('span', 'j-row-meta', it.meta); if (typeof it.meta === 'string' && it.meta.length > 24) m.title = it.meta; row.append(m); } if (it.badge) row.append(badge(it.badge.text, it.badge.s)); r.append(row); }
    return r; };

  /* value: number 0–100, or null when unknown (then it is shown as indeterminate, never as a made-up figure) */
  const progress = (value, label) => { const p = el('div', 'j-progress'); p.setAttribute('role', 'progressbar'); p.setAttribute('aria-label', label || 'Progress');
    const b = el('b'); p.append(b);
    if (value == null) { p.dataset.indeterminate = ''; p.setAttribute('aria-valuetext', 'In progress'); }
    else { const v = Math.max(0, Math.min(100, +value)); b.style.setProperty('--v', v + '%'); p.setAttribute('aria-valuenow', v); p.setAttribute('aria-valuemin', 0); p.setAttribute('aria-valuemax', 100); }
    return p; };

  const gauge = (value, label) => { const w = el('div', 'j-gauge-wrap'); const g = el('div', 'j-gauge'); w.append(g);
    if (value == null) { w.dataset.na = ''; w.append(el('span', null, 'n/a')); w.setAttribute('aria-label', `${label}: not available`); }
    else { g.style.setProperty('--v', Math.max(0, Math.min(100, value))); w.append(el('span', null, Math.round(value) + '%')); w.setAttribute('aria-label', `${label}: ${Math.round(value)} percent`); }
    w.setAttribute('role', 'img'); return w; };

  /* line/bar chart from real series; always paired with a screen-reader table */
  function chart(series, {type = 'line', label = 'Chart', height = 64, unit = ''} = {}) {
    const wrap = el('figure', null); wrap.style.margin = '0';
    const vals = series.map(p => +p.value), W = 240, H = height, max = Math.max(1, ...vals), n = Math.max(1, vals.length - 1);
    const s = doc.createElementNS(NS, 'svg'); s.setAttribute('viewBox', `0 0 ${W} ${H}`); s.setAttribute('class', 'j-chart'); s.setAttribute('role', 'img'); s.setAttribute('aria-label', label);
    const ax = doc.createElementNS(NS, 'line'); Object.entries({x1: 0, y1: H - .5, x2: W, y2: H - .5, class: 'j-axis'}).forEach(([k, v]) => ax.setAttribute(k, v)); s.append(ax);
    if (type === 'bar') vals.forEach((v, i) => { const r = doc.createElementNS(NS, 'rect'), bw = W / vals.length * .6;
      Object.entries({x: i * W / vals.length + bw * .33, y: H - v / max * (H - 4), width: bw, height: v / max * (H - 4), rx: 2, class: 'j-bar'}).forEach(([k, val]) => r.setAttribute(k, val)); s.append(r); });
    else { const pts = vals.map((v, i) => `${(i / n * W).toFixed(1)},${(H - 2 - v / max * (H - 6)).toFixed(1)}`).join(' ');
      const pl = doc.createElementNS(NS, 'polyline'); pl.setAttribute('points', pts); pl.setAttribute('class', 'j-line'); s.append(pl); }
    const t = el('table', 'j-sr'); const cap = el('caption', null, label); t.append(cap);
    for (const p of series) { const tr = el('tr'); tr.append(el('th', null, p.label), el('td', null, p.value + unit)); t.append(tr); }
    wrap.append(s, t); return wrap; }

  /* workflow stages: status must be one of pending|running|blocked|failed|complete (verified states only) */
  const STAGE_ICON = {pending: 'clock', running: 'spinner', blocked: 'alert', failed: 'x', complete: 'check'};
  const STAGE_WORD = {pending: 'Pending', running: 'Running', blocked: 'Blocked', failed: 'Failed', complete: 'Complete'};
  function stages(list, {selected = -1, onSelect} = {}) {
    const ol = el('ol', 'j-stages'); ol.setAttribute('aria-label', 'Workflow stages');
    list.forEach((st, i) => { const s = STAGE_WORD[st.status] ? st.status : 'pending';
      const li = el('li', 'j-stage-item'); li.dataset.s = s; li.tabIndex = 0;
      li.append(icon(STAGE_ICON[s]), el('span', null, st.name), el('small', null, st.note || STAGE_WORD[s]));
      li.setAttribute('aria-label', `${st.name}: ${STAGE_WORD[s]}`);
      if (i === selected) li.setAttribute('aria-current', 'step');
      if (onSelect) { li.onclick = () => onSelect(i); li.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(i); } }; }
      ol.append(li); });
    return ol; }

  /* artwork preview: native aspect ratio and colours, optional numbered annotations at relative positions */
  function preview(src, {alt = '', caption, annotations = []} = {}) {
    const f = el('figure', 'j-preview'); f.style.margin = '0';
    const box = el('div'); box.style.position = 'relative'; box.style.maxWidth = '100%'; box.style.maxHeight = '100%';
    const img = el('img'); img.src = src; img.alt = alt; img.decoding = 'async'; box.append(img);
    if (annotations.length) { const a = el('div', 'j-annot');
      annotations.forEach((n, i) => { const b = el('b', null, i + 1); b.style.left = (n.x * 100) + '%'; b.style.top = (n.y * 100) + '%'; b.title = n.note || ''; b.setAttribute('aria-label', `Note ${i + 1}: ${n.note || ''}`); a.append(b); });
      box.append(a); }
    f.append(box); if (caption) f.append(el('figcaption', null, caption)); return f; }

  const compare = items => { const c = el('div', 'j-compare'); c.style.setProperty('--n', items.length);
    for (const it of items) c.append(preview(it.src, {alt: it.alt || it.label, caption: it.label, annotations: it.annotations || []})); return c; };

  /* spatial card path (Research only): active card frontal, neighbours angled inward and dimmed; drag, keys, categories */
  function spatial(cards, {index = 0, onSelect, float = true} = {}) {
    const wrap = el('div', 'j-spatial'); wrap.tabIndex = 0; wrap.setAttribute('role', 'listbox'); wrap.setAttribute('aria-label', 'Categories');
    if (float) wrap.dataset.float = '';
    const track = el('div', 'j-spatial-track'); wrap.append(track);
    const nodes = cards.map((c, i) => { const n = el('div', 'j-card'); n.setAttribute('role', 'option'); n.tabIndex = -1;
      if (c.node) n.append(c.node); else { n.append(el('div', 'j-eyebrow', c.eyebrow || ''), el('h3', 'j-h1', c.title)); }
      n.onclick = () => go(i); track.append(n); return n; });
    const cats = el('ul', 'j-cats'); const catBtns = cards.map((c, i) => { const li = el('li'), b = el('button', null, c.title); b.type = 'button'; b.onclick = () => go(i); li.append(b); cats.append(li); return b; });
    let cur = index, first = true;
    /* One travel direction: "next" always slides right-to-left and the incoming card always arrives from the right,
       also when wrapping from the last card to the first (a card never crosses behind to the other side). */
    function go(i, dir) {
      const n = cards.length, prev = cur; cur = (i + n) % n;
      if (dir == null) { const d = (cur - prev + n) % n; dir = d === 0 ? 0 : d <= n / 2 ? 1 : -1; }
      nodes.forEach((node, j) => { let k = j - cur; if (k > n / 2) k -= n; if (k < -n / 2) k += n;
        if (n === 2 && k === -1 && dir > 0) k = 1;                       // two cards: the other one waits on the arrival side
        if (n === 2 && k === 1 && dir < 0) k = -1;
        const old = parseFloat(node.style.getPropertyValue('--k'));
        if (!first && !Number.isNaN(old) && Math.abs(k - old) > 1.5) {    // would cross the stage: re-enter from the travel side
          node.style.transition = 'none'; node.style.setProperty('--k', k + (dir >= 0 ? 1 : -1)); node.setAttribute('data-far', '');
          void node.offsetWidth; node.style.transition = '';
        }
        node.style.setProperty('--k', k); node.toggleAttribute('data-active', k === 0); node.toggleAttribute('data-far', Math.abs(k) > 1);
        node.setAttribute('aria-selected', k === 0); });
      first = false;
      catBtns.forEach((b, j) => j === cur ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
      if (onSelect) onSelect(cur); }
    wrap.onkeydown = e => { if (e.key === 'ArrowRight') { go(cur + 1, 1); e.preventDefault(); } if (e.key === 'ArrowLeft') { go(cur - 1, -1); e.preventDefault(); } };
    let x0 = null; wrap.onpointerdown = e => { x0 = e.clientX; wrap.dataset.dragging = ''; wrap.setPointerCapture(e.pointerId); };
    wrap.onpointerup = e => { delete wrap.dataset.dragging; if (x0 == null) return; const dx = e.clientX - x0; x0 = null; if (Math.abs(dx) > 40) go(cur + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1); };
    go(cur);
    return {el: wrap, categories: cats, go, next: () => go(cur + 1, 1), prev: () => go(cur - 1, -1), get index() { return cur; }}; }

  /* permission overlay: action, target, scope, risk, consequences, preview; approve/reject come from the existing broker */
  function permission(req, {onApprove, onReject, onReview} = {}) {
    const o = el('div', 'j-overlay'); o.dataset.risk = req.risk || 'consequential'; o.setAttribute('role', 'dialog'); o.setAttribute('aria-modal', 'true');
    const eyebrow = el('div', 'j-eyebrow', req.risk === 'critical' ? 'Critical action' : 'Permission required');
    eyebrow.style.color = req.risk === 'critical' ? 'var(--j-crit)' : req.risk === 'routine' ? 'var(--j-acc-2)' : 'var(--j-warn)';
    const dl = el('dl', 'j-kv');
    for (const [k, v] of [['Action', req.action], ['Target', req.target], ['Scope', req.scope], ['Consequences', req.consequences], ['Preview', req.preview]])
      if (v) dl.append(el('dt', null, k), el('dd', null, v));
    const acts = el('div', 'j-actions');
    const mk = (t, kind, fn) => { const b = el('button', 'j-btn', t); b.type = 'button'; if (kind) b.dataset.kind = kind; b.onclick = () => { close(); fn && fn(); }; return b; };
    acts.append(mk('Reject', null, onReject)); if (onReview) acts.append(mk('Review', null, onReview)); acts.append(mk('Approve', 'primary', onApprove));
    if (req.needsStrongAuth) acts.lastChild.disabled = true;         // voice alone is never enough for sensitive actions
    const p = panel({title: req.title || req.action, body: [eyebrow, dl, req.needsStrongAuth ? el('p', 'j-text-2', 'Needs strong authentication before it can be approved.') : null, acts]});
    p.prepend(eyebrow); o.append(p); doc.body.append(o); requestAnimationFrame(() => o.dataset.on = '');
    const prevFocus = doc.activeElement; acts.querySelector('button').focus();
    o.onkeydown = e => { if (e.key === 'Escape') { close(); onReject && onReject(); } };
    function close() { o.remove(); if (prevFocus && prevFocus.focus) prevFocus.focus(); }
    return close; }

  /* status strip items: [{label, value, s: ok|warn|crit|unknown}] from real runtime state */
  const statusStrip = items => { const s = el('div', 'j-status'); s.setAttribute('role', 'status');
    for (const it of items) { const sp = el('span'); sp.dataset.s = it.s || 'unknown'; sp.append(el('i'), doc.createTextNode(`${it.label}: ${it.value}`)); s.append(sp); }
    return s; };

  /* ------------------------------------------------------------ shared active shell */
  let shellEl = null;
  const shell = {
    /* opts: {task, title, inline:{time,date,weather}, status:[...], body: Node} — called only by approved interfaces */
    mount(opts = {}) {
      shell.unmount(true);
      shellEl = el('div', 'j-shell'); shellEl.setAttribute('aria-live', 'polite');
      if (opts.inline) { const r = el('div', 'j-inline');
        const parts = [opts.inline.time && ['b', opts.inline.time], opts.inline.date && ['span', opts.inline.date], opts.inline.weather && ['span', opts.inline.weather]].filter(Boolean);
        parts.forEach(([t, v], i) => { if (i) r.append(el('i', 'j-sep')); r.append(el(t, null, v)); }); shellEl.append(r); }
      if (opts.title) shellEl.append(el('h2', 'j-title', opts.title));
      const stage = el('div', 'j-stage'); if (opts.body) stage.append(opts.body); shellEl.append(stage);
      if (opts.status) shellEl.append(statusStrip(opts.status));
      doc.body.append(shellEl); ctxApi.set({task: opts.task ? {kind: opts.task, title: opts.title || ''} : null});
      requestAnimationFrame(() => shellEl && (shellEl.dataset.on = ''));
      return stage; },
    unmount(immediate) { if (!shellEl) return; const s = shellEl; shellEl = null; delete s.dataset.on; ctxApi.set({task: null});
      setTimeout(() => s.remove(), immediate ? 0 : ms('--j-t-return')); },
    get mounted() { return !!shellEl; }
  };

  const reduced = () => core.reduced || matchMedia('(prefers-reduced-motion: reduce)').matches;

  window.JF = Object.freeze({
    version: '1.0.0', TASKS, PALETTES,
    token: css, ms, reduced,
    core: coreApi, ctx: ctxApi,
    ui: Object.freeze({el, icon, badge, panel, ctxPanel, rows, progress, gauge, chart, stages, preview, compare, spatial, permission, statusStrip}),
    shell
  });
})();
