/* V4 workspaces 03–11 + 02 contextual layout. Renders only what the engine sends (real data, real status);
   anything missing is labelled as missing, never filled in. Uses JF.ui primitives and JF.shell only. */
(() => {
  'use strict';
  const doc = document, root = doc.documentElement;
  const U = () => window.JF.ui;
  const api = () => window.pywebview && window.pywebview.api;
  const el = (t, c, x) => U().el(t, c, x);
  const empty = t => el('p', 'j-empty', t);
  const P = o => U().panel(o);
  let last = {kind: null, ambient: null};

  /* ---------------- helpers ---------------- */
  const PLACE = {dashboard: 'left', command: 'center', research: 'corner', creative: 'corner', diagnostics: 'center',
                 workflow: 'corner', communication: 'center', knowledge: 'center', context: 'ctx'};
  const SEM = s => ({available: 'ok', running: 'active', complete: 'ok', blocked: 'warn', disconnected: 'unknown', unsupported: 'unknown',
                     'permission required': 'warn', degraded: 'warn', failed: 'crit'})[s] || 'unknown';
  const WORD = s => ({available: 'Connected', disconnected: 'Not connected', unsupported: 'Not set up', 'permission required': 'Needs permission',
                      degraded: 'Degraded', running: 'Running', complete: 'Done', blocked: 'Blocked'})[s] || (s ? s[0].toUpperCase() + s.slice(1) : 'Unknown');
  const nums = list => { const w = el('div', 'j-nums'); for (const [v, l] of list) { const n = el('div', 'j-num'); n.append(el('b', null, v ?? '—'), el('span', null, l)); w.append(n); } return w; };
  const ring = (v, label) => { const w = el('div', 'j-ringwrap'); const r = el('div', 'j-ring'); r.style.setProperty('--v', Math.round(v)); w.append(r, el('span', null, Math.round(v) + '%'));
    w.setAttribute('role', 'img'); w.setAttribute('aria-label', `${label}: ${Math.round(v)} percent`); return w; };
  const scroll = node => { const s = el('div', 'j-scroll'); s.append(node); return s; };
  const ask = t => api() && api().ask_text(t);
  const btn = (t, fn, kind) => { const b = el('button', 'j-btn', t); b.type = 'button'; if (kind) b.dataset.kind = kind; b.onclick = fn; return b; };
  const link = (title, url) => { if (!url) return el('span', null, title);
    const a = el('a', null, title || url); a.href = '#'; a.title = url; a.onclick = e => { e.preventDefault(); api() && api().open_link(url); }; return a; };
  const timeline = items => { const t = el('div', 'j-tl');
    for (const it of items) { const d = el('div'); d.append(el('time', null, it.time || ''), el('span', null, it.title)); if (it.meta) d.append(el('small', null, it.meta)); t.append(d); }
    return t; };
  const inlineRow = () => {
    const now = new Date(), w = (last.ambient || {}).weather;
    return {time: now.toLocaleTimeString('en-US', {hour: 'numeric', minute: '2-digit'}),
            date: now.toLocaleDateString('en-GB', {weekday: 'long', day: 'numeric', month: 'long'}),
            weather: w && !w.unavailable && !w.loading && w.temp != null ? `${w.temp}° ${w.condition}` : null};
  };
  const strip = (st, extra = []) => {
    st = st || {};
    const items = [{label: 'Assistant', value: st.assistant || 'Unknown', s: st.assistant === 'Available' ? 'ok' : st.assistant ? 'crit' : 'unknown'},
                   {label: 'Mic', value: st.mic || 'Unknown', s: st.mic === 'Active' ? 'ok' : 'warn'}];
    if (st.speaker) items.push({label: 'Voice ID', value: st.speaker.replace(/^Voice ID\s*/i, '') || st.speaker, s: /not set up/i.test(st.speaker) ? 'unknown' : 'ok'});
    return items.concat(extra);
  };

  /* Command Centre arrangement shared by 07–10: left column · centre (core above, summary below) · right column */
  function three(host, cls = '') {
    const w = el('div', 'jw jw-3 ' + cls), col = c => { const d = el('div', 'col' + (c ? ' ' + c : '')); w.append(d); return d; };
    const L = col(), M = col('mid'), R = col(); host.append(w); return {L, M, R};
  }

  /* live(): a panel whose body follows one feed. render(data, env, head) returns nodes; head.meta()/head.badge() update the header
     in place. Initial envelope comes with the view payload, later ones by push — only this body re-renders. */
  function live(opts, feeds, feed, render, extra = {}) {
    const host = el('div', 'j-live'); const pnl = P({...opts, body: [host]});
    const hd = pnl.querySelector('.j-head');
    const head = {
      node: hd,
      meta: t => { if (!hd) return; let m = hd.querySelector('.j-meta'); if (!t) { m && m.remove(); return; } if (!m) { m = el('span', 'j-meta'); hd.querySelector('h3').after(m); } m.textContent = t; },
      badge: (t, st) => { if (!hd) return; const old = hd.querySelector('.j-badge'); if (old) old.remove(); if (t) hd.append(U().badge(t, st)); },
    };
    bind(host, feed, (dd, env) => render(dd, env, head), {...extra, initial: (feeds || {})[feed]});
    if (extra.cls) pnl.classList.add(extra.cls);
    return pnl;
  }
  const more = (n, label = 'more') => n > 0 ? el('small', 'j-text-2 j-more', `+${n} ${label}`) : null;
  const ageNote = env => env && env.age_s != null && env.age_s > 90 && env.state === 'ready' ? el('small', 'j-text-2 j-age', `Updated ${ago(env.age_s)}`) : null;

  /* ---------------- 03 Personal Intelligence Dashboard ---------------- */
  function dashboard(d, host) {
    const F = d.feeds || {};
    const g = el('div', 'jw-greet'); const gh = el('h2', 'j-greet'), gs = el('p', 'j-text-2');
    g.append(gh, gs); host.parentNode.append(g);
    bind(gs, 'focus', (f) => { gh.textContent = f.greeting || '';
      const bits = [`${f.open} open`, `${f.done_today} done today`]; if (f.overdue) bits.push(`${f.overdue} overdue`); if (f.due_today) bits.push(`${f.due_today} due today`);
      return el('span', null, bits.join(' · ')); }, {initial: F.focus});
    const w = el('div', 'jw jw-dash');
    const STATE_B = {overdue: ['Overdue', 'crit'], today: ['Today', 'warn'], soon: [null], later: [null], undated: [null]};
    const fp = live({icon: 'activity', title: "Today's focus"}, F, 'focus', (f, env, head) => {
      const out = [];
      const r = f.ring; head.meta(r.total ? `${r.done} of ${r.total} done today` : 'No tasks due today');
      const hd = head.node; if (hd) { hd.querySelectorAll('.j-ringwrap').forEach(n => n.remove()); if (r.pct != null) hd.append(ring(r.pct, 'Done today')); }
      if (f.items.length) out.push(U().rows(f.items.map(t => ({icon: t.state === 'overdue' ? 'alert' : t.due ? 'clock' : 'check', text: t.title,
        meta: t.due_label || 'No date', badge: STATE_B[t.state][0] ? {text: STATE_B[t.state][0], s: STATE_B[t.state][1]} : null}))));
      else out.push(empty('No open tasks in your notes.'));
      out.push(more(f.more, 'more tasks'));
      if (f.suggestions && f.suggestions.length) { const sg = el('div', 'j-suggest'); sg.append(el('div', 'j-eyebrow', 'Suggested by Jarvis · not counted'));
        sg.append(U().rows(f.suggestions.map(x => ({icon: 'activity', text: x.title, meta: x.reason})))); out.push(sg); }
      return out; });
    fp.classList.add('span2');
    const sched = live({icon: 'calendar', title: 'Schedule', meta: 'Today'}, F, 'schedule', (sc, env, head) => {
      head.badge(sc.conflicts.length ? `${sc.conflicts.length} clash${sc.conflicts.length > 1 ? 'es' : ''}` : null, 'warn');
      const out = [scroll(timeline(sc.items.map(x => ({time: x.state === 'ongoing' ? 'Now' : x.time, title: x.title + (x.conflict ? ' · overlaps' : ''),
        meta: x.kind === 'reminder' ? 'Reminder' : x.location})))), more(sc.more)];
      if (sc.calendar_note) out.push(el('small', 'j-text-2', sc.calendar_note));
      return out; }, {empty: 'Nothing else on today.'});
    const inbox = live({icon: 'file', title: 'Unread email'}, F, 'inbox', (m, env, head) => {
      const ACC = {auth_required: 'sign-in needed', permission_unavailable: 'access blocked', not_connected: 'not connected', temporarily_unavailable: 'temporarily unavailable', sync_failed: 'sync failed'};
      const acc = Object.entries(m.accounts || {}).filter(([, a]) => a.state !== 'unavailable').map(([k, a]) => `${k[0].toUpperCase() + k.slice(1)}${a.state === 'ready' || a.state === 'empty' ? '' :
        ` (${ACC[a.detail] || (a.state === 'denied' ? 'sign-in refused' : 'sync failed')}${a.last_sync ? ', last synced ' + ago(Math.round(Date.now() / 1000 - a.last_sync)) : ''})`}`);
      head.meta(acc.join(' · '));
      const top = m.messages.slice(0, 3);
      const box = el('div');
      for (const x of top) { const r = el('div', 'j-mail'); const l1 = el('div'); l1.append(el('span', 'j-text', x.subject));
        if (x.reason) l1.append(U().badge(x.reason, x.reason.startsWith('Urgent') ? 'warn' : 'unknown')); r.append(l1, el('small', 'j-text-2', `${x.from} · ${x.received}`)); box.append(r); }
      return [box,
              more(m.messages.length - top.length, 'more unread'), m.partial ? el('small', 'j-text-2', 'Partial: one account did not answer') : null]; },
      {empty: 'No unread email.'});
    const ev = live({icon: 'calendar', title: 'Upcoming events'}, F, 'events', (list, env, head) => { head.meta(list[0] && list[0].source);
      return U().rows(list.map(e => ({icon: 'calendar', text: e.name, meta: [e.when, e.venue].filter(Boolean).join(' · '),
        badge: e.days != null ? {text: e.days === 0 ? 'Today' : `${e.days} d`, s: e.days <= 14 ? 'warn' : 'unknown'} : null}))); }, {empty: 'No upcoming events in your list.'});
    const wk = live({icon: 'spinner', title: 'Working on'}, F, 'jobs', (j, env, head) => {
      const lv = j.live.slice(0, 3); head.meta(lv.length ? `${j.live.length} running` : null);
      if (!lv.length) return empty('Nothing running in the background.');
      const box = el('div', 'j-rows'); for (const x of lv) { const r = el('div'); r.append(el('p', 'j-text', x.text), U().progress(null, x.text),
        el('small', 'j-text-2', `${x.steps.slice(-1)[0] || 'Starting'} · ${x.minutes} min`)); box.append(r); } return box; }, {empty: 'Nothing running in the background.'});
    wk.classList.add('tall');
    const qa = el('div', 'j-qa');
    for (const [t, ic, fn] of [['Check email', 'file', () => ask('Check my unread email')], ['Calendar', 'calendar', () => api() && api().open_workspace('communication')],
                               ['Command Centre', 'layers', () => api() && api().open_workspace('command')], ['System health', 'shield', () => api() && api().open_workspace('diagnostics')]]) {
      const b = el('button'); b.type = 'button'; b.append(U().icon(ic), el('span', null, t)); b.onclick = fn; qa.append(b); }
    const qp = P({icon: 'layers', title: 'Quick actions', body: [qa]}); qp.classList.add('span2');
    w.append(fp, sched, inbox, ev, wk, qp); host.append(w);
  }

  /* ---------------- 04 Command Centre (Bible V4 page 7, the master reference) ----------------
     left: System Status (arc gauges) · Active Agents · System Resources | centre: core + task counts |
     right: Activity Feed · Connected Applications · AI Models | bottom row: Memory & Knowledge · Active Workflows · Pending Approvals.
     Every value is a real reading; anything unavailable says so. */
  const arc = (v, label) => { const w = el('div', 'j-arc'); const pct = v == null ? null : Math.max(0, Math.min(100, Math.round(v)));
    w.innerHTML = `<svg viewBox="0 0 80 46" aria-hidden="true"><path d="M8 42a32 32 0 0 1 64 0" class="t"/><path d="M8 42a32 32 0 0 1 64 0" class="v" pathLength="100" style="stroke-dasharray:${pct ?? 0} 100"/></svg>`;
    w.append(el('span', null, label), el('b', null, pct == null ? '—' : pct + '%')); w.setAttribute('role', 'img'); w.setAttribute('aria-label', `${label} ${pct == null ? 'not available' : pct + ' percent'}`); return w; };
  const bar = (label, v) => { const r = el('div', 'j-bar'); const t = el('i'); const f = el('b'); f.style.width = (v == null ? 0 : Math.round(v)) + '%'; t.append(f);
    r.append(el('span', null, label), t, el('small', null, v == null ? '—' : Math.round(v) + '%')); return r; };
  const APP_ICON = {'Outlook (classic)': 'Ol', 'Gmail': 'Gm', 'Web search': 'Web', 'Files on D: and E:': 'D:E:', 'Weather': 'Wx', 'Teams': 'Tm', 'Adobe apps': 'Ad'};
  const SVC = {Available: 'ok', Degraded: 'warn', Offline: 'crit', Unknown: 'unknown'};
  const SVC_IC = {'AI intelligence': 'activity', 'Voice services': 'activity', 'Agents & tools': 'layers', 'Integrations': 'layers'};
  function command(d, host) {
    const F = d.feeds || {};
    const w = el('div', 'jw jw-cc');
    const col = c => { const x = el('div', 'cc-col ' + c); w.append(x); return x; };
    const L = col('l'), M = col('m'), R = col('r'), B = el('div', 'cc-bottom'); w.append(B);
    // System Status: four real service checks (hardware lives in System Resources)
    L.append(live({icon: 'activity', title: 'System Status'}, F, 'services', (sv, env, head) => {
      const worst = ['Offline', 'Degraded', 'Unknown', 'Available'].find(x => sv.some(s => s.state === x));
      head.badge(worst === 'Available' ? 'Operational' : worst, SVC[worst]);
      const g = el('div', 'j-svcs');
      for (const x of sv) { const t = el('div', 'j-svc'); t.dataset.s = x.state; t.title = x.detail;
        t.append(el('i'), el('span', null, x.name), el('b', null, x.state), el('small', null, x.detail)); g.append(t); }
      return g; }));
    L.append(live({icon: 'layers', title: 'Active Agents'}, F, 'jobs', (j, env, head) => {
      head.meta(`${j.live.length} running`);
      if (!j.live.length) return empty('No agents running. Long tasks appear here while they work.');
      const ag = el('div', 'j-rows');
      for (const x of j.live.slice(0, 3)) { const r = el('div', 'j-row'); r.append(U().icon('search'), el('span', null, x.text), el('small', 'j-text-2', `${x.steps.slice(-1)[0] || 'Starting'} · ${x.minutes} min`), el('i', 'j-spin')); ag.append(r); }
      return [ag, more(j.live.length - 3)]; }, {empty: 'No agents running. Long tasks appear here while they work.'}));
    L.append(live({icon: 'activity', title: 'System Resources'}, F, 'telemetry', (t) => {
      const rb = el('div', 'j-res'); const hist = (t.cpu_history || []).map((v, k) => ({label: String(k), value: v}));
      const c0 = (t.disks || []).find(x => x.used_pct != null);
      const bars = el('div', 'j-bars'); bars.append(bar('CPU', t.cpu), bar('Memory', t.ram_pct), bar('GPU', t.gpu ? t.gpu.util : null), bar(c0 ? `Disk ${c0.name}` : 'Disk', c0 ? c0.used_pct : null));
      rb.append(hist.length > 2 ? U().chart(hist, {label: 'CPU, recent', unit: '%', height: 54}) : el('small', 'j-text-2', 'Collecting CPU history…'), bars); return rb; }));
    const cnt = el('div', 'j-counts'); M.append(cnt);
    const counts = {active: null, queue: null, awaiting: null};
    const paintCounts = () => { cnt.replaceChildren();
      for (const [ic, k, l] of [['spinner', 'active', 'Active Tasks'], ['clock', 'queue', 'In Queue'], ['shield', 'awaiting', 'Awaiting Approval']]) {
        const x = el('div'); x.append(U().icon(ic), el('b', null, counts[k] == null ? '—' : String(counts[k])), el('span', null, l)); cnt.append(x); } };
    paintCounts();
    // counts are mutually exclusive current states, from the same feeds as the panels
    const cj = el('div'); cj.hidden = true; M.append(cj);
    bind(cj, 'jobs', j => { counts.active = j.live.length; counts.queue = 0; paintCounts(); return null; }, {initial: F.jobs});
    const ca = el('div'); ca.hidden = true; M.append(ca);
    bind(ca, 'approvals', a => { counts.awaiting = a.length; paintCounts(); return null; }, {initial: F.approvals});
    R.append(live({icon: 'activity', title: 'Activity Feed', badge: {text: 'Live', s: 'ok'}}, F, 'activity', (a) => {
      const feed = el('div', 'j-feed');
      for (const x of a.slice(0, 5)) { const r = el('div'); if (x.error) r.dataset.s = 'err'; r.append(el('i'), el('span', null, x.text), el('small', null, x.error ? `${x.time} · ${x.status}` : x.time)); feed.append(r); }
      return feed; }, {empty: 'No activity in the last three days.'}));
    R.append(live({icon: 'layers', title: 'Connected Applications'}, F, 'connections', (conns, env, head) => {
      const on = conns.filter(x => x.status === 'available').length; head.badge(`${on} Active`, on ? 'ok' : 'unknown');
      const apps = el('div', 'j-tiles');
      for (const x of conns) { const t = el('div', 'j-tile'); t.dataset.s = x.status; t.title = `${x.name}: ${WORD(x.status)}${x.note ? ' · ' + x.note : ''}`;
        t.append(el('b', null, APP_ICON[x.name] || x.name.slice(0, 2)), el('span', null, x.name.replace(' (classic)', '').replace('Files on D: and E:', 'Files'))); apps.append(t); }
      return apps; }));
    R.append(live({icon: 'activity', title: 'AI Models'}, F, 'models', (ms, env, head) => {
      const allOk = ms.every(m => m.status === 'available'); head.badge(allOk ? 'Active' : 'Check', allOk ? 'ok' : 'warn');
      const mods = el('div', 'j-tiles j-models');
      for (const m of ms) { const t = el('div', 'j-tile'); t.dataset.s = m.status; t.title = `${m.name} · ${m.role} · ${WORD(m.status)}`;
        t.append(el('b', null, m.role.split(' ')[0]), el('span', null, m.name.replace(/ \(.*\)/, ''))); mods.append(t); }
      return mods; }));
    B.append(live({icon: 'file', title: 'Memory & Knowledge'}, F, 'memory', (mem) => {
      const tot = mem.approved + mem.pending_count;
      const mk = el('div', 'j-mem'); const lft = el('div'); lft.append(el('div', 'j-memnum', `${mem.approved}`), el('small', 'j-text-2', `approved · ${mem.pending_count} to review`));
      const mb = el('div', 'j-bar'); const mt = el('i'); const mf = el('b'); mf.style.width = (tot ? mem.approved / tot * 100 : 0) + '%'; mt.append(mf); mb.append(mt, el('small', null, tot ? Math.round(mem.approved / tot * 100) + '%' : '—')); lft.append(mb);
      const cats = el('ul', 'j-checks'); Object.entries(mem.category_counts || {}).filter(([, n]) => n).slice(0, 4).forEach(([k, n]) => cats.append(el('li', null, `${k} · ${n}`)));
      cats.append(el('li', null, `${mem.sources.length} knowledge source${mem.sources.length === 1 ? '' : 's'}`)); mk.append(lft, cats);
      const b = btn('Open Knowledge Centre', () => api() && api().open_workspace('knowledge')); b.classList.add('j-link'); return [mk, b]; }));
    B.append(live({icon: 'layers', title: 'Active Workflows'}, F, 'jobs', (j, env, head) => {
      head.meta(`${j.live.length} running`);
      if (!j.live.length) return empty('No workflows running.');
      const wf = el('div', 'j-rows');
      for (const x of j.live.slice(0, 3)) { const r = el('div'); r.append(el('p', 'j-text', x.text), U().progress(null, x.text), el('small', 'j-text-2', `Current: ${x.steps.slice(-1)[0] || 'Starting'} · ${x.minutes} min`)); wf.append(r); }
      const b = btn('Open Workflow', () => api() && api().open_workspace('workflow')); b.classList.add('j-link'); return [wf, b]; }, {empty: 'No workflows running.'}));
    B.append(live({icon: 'check', title: 'Pending Approvals'}, F, 'approvals', (a, env, head) => {
      head.meta(`${a.length} item${a.length === 1 ? '' : 's'}`);
      const ap = el('div', 'j-rows');
      for (const x of a.slice().sort((p, q) => p.expires - q.expires).slice(0, 3)) { const r = el('div', 'j-row'); r.append(el('span', null, x.summary), el('small', 'j-text-2', `${Math.max(0, x.expires)} s left`),
        btn('Review', () => api() && api().review_approval(x.token))); ap.append(r); }
      return [ap, more(a.length - 3)]; }, {empty: 'Nothing needs your approval.'}));
    host.append(w);
  }

  /* ---------------- 07 System Diagnostics: live PC readings; unsupported sensors say so (never 0) ---------------- */
  const na = (v, unit = '', txt = 'Not reported') => v == null ? txt : `${v}${unit}`;
  function diagnostics(d, host) {
    const F = d.feeds || {};
    const {L, M, R} = three(host);
    const gr = (v, l, sub) => { const r = el('div', 'gauge-row'); r.append(U().gauge(v, l)); const t = el('div'); t.append(el('b', null, l), el('p', 'j-text-2', sub)); r.append(t); return r; };
    L.append(live({icon: 'activity', title: 'Processor'}, F, 'telemetry', (t, env, head) => {
      head.meta(`${na(t.cores_physical, '', '?')} cores · ${t.cores} threads`);
      const hist = (t.cpu_history || []).map((v, i) => ({label: String(i), value: v}));
      return [gr(t.cpu, 'CPU', [t.cpu_model, t.cpu_mhz ? `${(t.cpu_mhz / 1000).toFixed(2)} GHz` : null].filter(Boolean).join(' · ') || 'Model not reported'),
              el('small', 'j-text-2', `Temperature: ${na(t.cpu_temp, '°C', 'not reported by Windows')}`),
              hist.length > 2 ? U().chart(hist, {label: 'CPU use, recent', unit: '%', height: 48}) : null]; }));
    L.append(live({icon: 'layers', title: 'Memory'}, F, 'telemetry', (t) => gr(t.ram_pct, 'RAM', `${t.ram_used_gb} GB used · ${na(t.ram_avail_gb, ' GB')} available of ${t.ram_total_gb} GB`)));
    L.append(live({icon: 'activity', title: 'Graphics'}, F, 'telemetry', (t) => {
      const out = [];
      if (t.gpu) out.push(gr(t.gpu.util, t.gpu.name, `${na(t.gpu.temp, '°C')} · ${Math.round(t.gpu.mem_used)} / ${Math.round(t.gpu.mem_total)} MB dedicated`));
      const others = (t.adapters || []).filter(a => !t.gpu || !a.name.includes(t.gpu.name.split(' ').slice(-1)[0]));
      if (others.length) { const box = el('div', 'j-rows'); for (const a of others) { const r = el('div'); r.append(el('p', 'j-text', a.name),
        el('small', 'j-text-2', `${a.mem_mb ? a.mem_mb + ' MB reported by Windows' : 'Memory not reported'} · utilisation not reported for this adapter`)); box.append(r); } out.push(box); }
      if (!out.length) out.push(empty('No graphics adapter reported by Windows.'));
      return out; }));
    M.append(live({}, F, 'telemetry', (t) => { const low = t.disks.filter(k => k.used_pct != null && k.used_pct >= 90).length;
      return nums([[Math.round(t.cpu) + '%', 'CPU'], [t.ram_pct + '%', 'Memory'], [t.disks.length, low ? `drives · ${low} nearly full` : 'drives']]); }));
    M.append(live({icon: 'shield', title: 'System Health'}, F, 'telemetry', (t) => {
      const out = [U().rows([
        {icon: 'clock', text: 'Uptime', meta: `${t.uptime_h} h`},
        {icon: 'activity', text: 'Battery', meta: t.battery ? (t.battery.pct == null ? `charge not reported · ${t.battery.plugged ? 'on mains power' : 'on battery'}` : `${t.battery.pct}% · ${t.battery.plugged ? 'charging / plugged in' : 'on battery'}`) : 'No battery (desktop or not reported)'},
        {icon: 'activity', text: 'Network', meta: (t.net_up || []).length ? `Connected: ${t.net_up.join(', ')}` : 'No active network adapter', },
        {icon: 'activity', text: 'Data since boot', meta: `↑ ${t.net_sent_mb} MB · ↓ ${t.net_recv_mb} MB`}])];
      if ((t.findings || []).length) { const f = el('div', 'j-suggest'); f.append(el('div', 'j-eyebrow', 'Observed (symptoms, not diagnosed causes)'));
        f.append(U().rows(t.findings.map(x => ({icon: 'alert', text: x.text, badge: {text: x.kind, s: 'warn'}})))); out.push(f); }
      else out.push(el('small', 'j-text-2', 'No issues observed in the recent readings.'));
      if (t.source) out.push(el('small', 'j-text-2', `Source: ${t.source}${t.sampled_at ? ' · read ' + new Date(t.sampled_at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit', second: '2-digit'}) : ''}`));
      if ((t.limitations || []).length) { const lim = el('details', 'j-limits'); lim.append(el('summary', 'j-text-2', 'What these readings can\'t tell you'));
        lim.append(U().rows(t.limitations.map(x => ({icon: 'info', text: x})))); out.push(lim); }
      return out; }));
    R.append(live({icon: 'file', title: 'Storage'}, F, 'telemetry', (t) => {
      const disks = el('div', 'j-rows');
      for (const k of t.disks) { const r = el('div');
        if (k.used_pct == null) { r.append(el('p', 'j-text', `${k.name}  ·  ${k.state === 'denied' ? 'access denied' : 'offline'}`)); }
        else { r.append(el('p', 'j-text', `${k.name}  ·  ${k.free_gb} GB free of ${k.total_gb} GB`), U().progress(k.used_pct, `${k.name} used`)); if (k.used_pct >= 90) r.dataset.s = 'warn'; }
        disks.append(r); }
      return disks; }));
    R.append(live({icon: 'layers', title: 'Top programs', meta: 'by memory'}, F, 'telemetry', (t) =>
      U().rows(t.processes.map(p => ({text: p.name, meta: `${p.mb} MB · CPU ${p.cpu == null ? '—' : p.cpu + '%'} · PID ${p.pid}`})))));
  }

  /* ---------------- 08 Workflow Execution (Bible V4 page 11): real stages, latest 8 record entries, live ---------------- */
  const WSTATE = {complete: ['check', 'Complete', 'ok'], running: ['spinner', 'Running', 'active'], blocked: ['alert', 'Waiting for approval', 'warn'],
                  failed: ['x', 'Failed', 'crit'], paused: ['clock', 'Paused', 'warn'], pending: ['clock', 'Pending', 'unknown'],
                  partial: ['alert', 'Partially completed', 'warn'], expired: ['clock', 'Expired', 'warn'], cancelled: ['x', 'Cancelled', 'unknown'],
                  interrupted: ['alert', 'Interrupted', 'warn']};
  function workflow(d, host) {
    const F = d.feeds || {};
    const w = el('div', 'jw jw-wf'); host.append(w);
    let sel = null, showAll = false;
    bind(w, 'workflow', (wf) => {
      const out = [];
      const head = el('div', 'jw-head'); head.append(el('div', 'j-eyebrow', wf.eyebrow + (wf.started ? ` · started ${wf.started}` : '')), el('h2', 'j-h1 j-wf-title', wf.title || 'Nothing running right now'));
      const top = el('div', 'j-wf-top'); top.append(head);
      if (wf.state !== 'idle') { const m = WSTATE[wf.state] || WSTATE.running; top.append(U().badge(m[1], m[2])); }
      out.push(top);
      if (!wf.stages.length) {
        out.push(P({icon: 'check', title: 'No task runs yet', body: ['Ask me for something with several steps and its stages, approvals and record appear here.']}));
        if (wf.finished.length) out.push(P({icon: 'check', title: 'Finished today', body: [U().rows(wf.finished.map(f => ({icon: 'check', text: f.text, meta: `${f.minutes_ago} min ago`})))]}));
        return out;
      }
      const n = wf.stages.length; if (sel == null || sel >= n || wf.stages[wf.selected].status !== 'complete') sel = wf.selected;
      const row = el('div', 'j-wf-stages'); row.setAttribute('role', 'tablist'); row.setAttribute('aria-label', 'Workflow stages');
      const detail = el('div'); detail.style.cssText = 'display:contents';
      const btns = [];
      const pick = k => { sel = k; const st = wf.stages[k], m = WSTATE[st.status] || WSTATE.pending;
        btns.forEach((b, x) => { b.setAttribute('aria-selected', x === k); b.toggleAttribute('data-sel', x === k); });
        const body = el('div'); body.style.cssText = 'display:flex;flex-direction:column;gap:10px';
        body.append(el('div', 'j-eyebrow', `Stage ${k + 1} / ${n}`), el('h3', 'j-h1 j-wf-stage', st.name), el('p', 'j-text-2', st.detail || ''));
        const meta = el('div'); meta.style.cssText = 'display:flex;gap:10px;align-items:center'; meta.append(U().badge(m[1], m[2])); if (st.time) meta.append(el('small', 'j-text-2', st.time)); body.append(meta);
        if (st.status === 'blocked' && wf.waiting.length) body.append(btn('Review approval', () => api() && api().review_approval(wf.waiting[0].token)));
        // the stage is the high-level step; its individual tool actions are secondary detail, shown on request
        const calls = st.calls || [];
        const parts = [P({icon: 'activity', title: 'Stage details', body: [body]})];
        if (calls.length) parts.push(P({icon: 'layers', title: 'Tool actions', key: 'wf-calls', collapse: calls.some(c => c.status !== 'completed') ? 'open' : 'closed', meta: String(calls.length),
          body: [U().rows(calls.map(c => ({text: c.label, meta: [c.time, c.detail].filter(Boolean).join(' · '), badge: {text: c.status[0].toUpperCase() + c.status.slice(1), s: {completed: 'ok', failed: 'crit', running: 'active'}[c.status] || 'warn'}})))]}));
        const col = el('div'); col.style.cssText = 'display:flex;flex-direction:column;gap:var(--j-gap);min-height:0'; col.append(...parts);
        detail.replaceChildren(col); };
      wf.stages.forEach((st, k) => { const m = WSTATE[st.status] || WSTATE.pending; const b = el('button', 'j-wf-stage-btn'); b.type = 'button'; b.dataset.fid = 'st' + k;
        b.dataset.s = st.status; b.setAttribute('role', 'tab'); b.title = st.name; const node = el('span', 'j-wf-node'); node.append(U().icon(m[0]));
        b.append(node, el('b', null, st.name), el('small', null, m[1])); b.onclick = () => pick(k); row.append(b); btns.push(b); });
      row.onkeydown = e => { if (!/^Arrow(Left|Right)$/.test(e.key)) return; e.preventDefault(); const k = Math.max(0, Math.min(n - 1, sel + (e.key === 'ArrowRight' ? 1 : -1))); pick(k); btns[k].focus(); btns[k].scrollIntoView({block: 'nearest', inline: 'nearest'}); };
      out.push(row);
      const bottom = el('div', 'j-wf-bottom');
      const recs = wf.record.slice().reverse(), shown = showAll ? recs : recs.slice(0, 8);
      const rec = el('div', 'j-rows');
      for (const r of shown) { const x = el('div', 'j-row'); const m = WSTATE[r.status] || WSTATE.pending;
        x.append(el('small', 'j-text-2 j-wf-time', r.time || ''), el('span', null, r.text), U().badge(m[1], m[2])); rec.append(x); }
      const recBody = [rec];
      if (recs.length > 8) { const t = btn(showAll ? 'Show latest 8' : `Show all ${recs.length}`, () => { showAll = !showAll; JW.feed(Object.assign({}, lastWf)); }); t.dataset.fid = 'recall'; recBody.push(t); }
      const right = el('div'); right.style.cssText = 'display:flex;flex-direction:column;gap:var(--j-gap);min-height:0';
      right.append(P({icon: 'clock', title: 'Execution record', meta: 'newest first', body: recBody}));
      if (wf.deliverables && wf.deliverables.length) right.append(P({icon: 'file', title: 'Deliverables', body: [U().rows(wf.deliverables.map(dv => ({icon: 'file', text: dv.path ? dv.path.split(/[\\/]/).pop() : dv.label,
        meta: dv.path || dv.summary, badge: {text: dv.verified ? 'Saved' : 'Not verified', s: dv.verified ? 'ok' : 'warn'}})))]}));
      if (wf.errors && wf.errors.length) right.append(P({icon: 'alert', title: 'Problems', body: [U().rows(wf.errors.map(x => ({icon: 'x', text: `${x.stage}: ${x.call}`, meta: x.detail})))]}));
      if (wf.runs && wf.runs.length > 1) { const list = el('div', 'j-rows');      // earlier runs can be reopened (restoring completed tasks)
        wf.runs.filter(x => x.id !== wf.id).forEach(x => { const r = el('button', 'j-row j-row-btn'); r.type = 'button'; r.title = `${x.title} (${x.id})`;
          r.append(el('span', null, x.title), el('span', 'j-row-meta', `${x.id} · ${x.time}`), U().badge(x.status[0].toUpperCase() + x.status.slice(1), {completed: 'ok', failed: 'crit', running: 'active'}[x.status] || 'warn'));
          r.onclick = () => api() && api().ask_text(`open task ${x.id}`); list.append(r); });
        right.append(P({icon: 'layers', title: 'Recent task runs', key: 'wf-runs', collapse: 'closed', meta: String(wf.runs.length - 1), body: [list]})); }
      if (/^(running|blocked)$/.test(wf.state)) right.append(el('small', 'j-text-2', wf.controls || ''));   // no stop/cancel hints for finished runs
      bottom.append(detail, right); out.push(bottom);
      setTimeout(() => pick(Math.min(n - 1, sel)), 0);
      return out; }, {initial: F.workflow, empty: ' '});
    let lastWf = F.workflow;
    const keep = el('div'); keep.hidden = true; host.append(keep);
    bind(keep, 'workflow', (wf, env) => { lastWf = env; return null; }, {initial: F.workflow});
  }

  /* ---------------- 02 contextual response (Bible V4 page 4): core left, the answer's facts on the right ---------------- */
  const srcLine = x => { const r = el('span', 'j-srcitem'); r.append(link(x.title, x.url)); const m = [x.publisher, x.date].filter(Boolean).join(' · '); if (m) r.append(el('small', 'j-text-2', ' ' + m)); return r; };
  function context(d, host) {
    const w = el('div', 'jw jw-ctx');
    const hero = el('div', 'j-panel j-ctx-hero');
    if (d.eyebrow) hero.append(el('div', 'j-eyebrow', d.eyebrow));
    hero.append(el('h2', 'j-ctx-title', d.title || ''));
    if (d.subtitle) hero.append(el('p', 'j-text-2', d.subtitle));
    if (d.objective) { hero.append(el('hr', 'j-ctx-rule'), el('div', 'j-eyebrow', 'Objective'), el('p', 'j-text', d.objective)); }
    if (d.status) { const st = el('p', 'j-text-2 j-ctx-status', d.status); hero.append(st); }
    if (d.facts && d.facts.length) { const g = el('div', 'j-ctx-facts');
      for (const f of d.facts) { const c = el('div'); c.append(el('span', null, f.label), el('b', null, f.value)); if (f.disputed) { c.dataset.s = 'disputed'; c.append(U().badge('Sources disagree', 'warn')); } g.append(c); } hero.append(g); }
    w.append(hero);
    if (d.status && d.steps) {                       // Task Progress: real steps as they finish (pushed by the engine)
      w.append(P({icon: 'spinner', title: 'So far', body: [d.steps.length ? U().rows(d.steps.map(t => ({icon: 'check', text: t}))) : empty('Starting…')]}));
    }
    if (d.sections && d.sections.length) { const g = el('div', 'j-ctx-secs');
      d.sections.forEach((x, i) => { const c = el('div', 'j-panel j-ctx-sec');
        const h = el('div', 'j-eyebrow'); h.append(el('span', 'j-num-tag', String(i + 1).padStart(2, '0')), doc.createTextNode(' / ' + x.title));
        const ul = el('ul'); (x.points || []).forEach(p => ul.append(el('li', null, p))); c.append(h, ul); g.append(c); });
      w.append(g); }
    if (d.recommendations && d.recommendations.length) {
      w.append(P({icon: 'check', title: 'Recommendations', body: [U().rows(d.recommendations.map(r => ({icon: 'check', text: r.action, meta: r.why})))]}));
    }
    if ((d.sources && d.sources.length) || (d.follow_up && d.follow_up.length)) {
      const foot = el('div', 'j-ctx-foot');
      if (d.sources && d.sources.length) { const r = el('div', 'j-ctx-src j-src'); r.append(el('span', 'j-eyebrow', 'Sources')); d.sources.forEach(x => r.append(srcLine(x))); foot.append(r); }
      if (d.follow_up && d.follow_up.length) { const r = el('div', 'j-ctx-next'); r.append(el('span', 'j-eyebrow', 'Next'));
        d.follow_up.forEach(t => r.append(btn(t, () => ask(t)))); foot.append(r); }
      w.append(foot);
    }
    host.append(w);
  }

  /* ---------------- 09 Communication & Calendar: Communication Context replaces the fixed Sending panel ---------------- */
  function communication(d, host) {
    const F = d.feeds || {};
    const {L, M, R} = three(host);
    const ctxHost = el('div');
    const ctxP = P({icon: 'file', title: 'Communication context', body: [ctxHost]});
    const showCtx = (kind, x) => {
      const box = el('div'); box.style.cssText = 'display:flex;flex-direction:column;gap:8px';
      if (kind === 'mail') {
        box.append(el('div', 'j-eyebrow', `${x.account || ''} · ${x.received || ''}`), el('h3', 'j-h1', x.subject), el('p', 'j-text-2', `From ${x.from}`));
        if (x.reason) box.append(el('small', 'j-text-2', `${x.reason} (Jarvis's reading of the subject: a suggestion, not a confirmed request)`));
        box.append(btn('Summarise this email', () => ask(`Summarise the email "${x.subject}" from ${x.from}`)), btn('Draft a reply', () => ask(`Draft a reply to the email "${x.subject}" from ${x.from}. Show me the draft before anything is sent.`)));
      } else if (kind === 'event') {
        box.append(el('div', 'j-eyebrow', x.day), el('h3', 'j-h1', x.title), el('p', 'j-text-2', [x.time + (x.end ? ' – ' + String(x.end).slice(-5) : ''), x.location].filter(Boolean).join(' · ')));
        if (x.conflict) box.append(el('small', 'j-text-2', 'Overlaps another meeting.'));
        box.append(btn('Help me prepare', () => ask(`Help me prepare for "${x.title}" on ${x.day} at ${x.time}`)));
      }
      box.append(el('small', 'j-text-2', 'Nothing is sent without your approval on screen.'));
      ctxHost.replaceChildren(box); };
    ctxHost.append(empty('Select an email or a meeting, or ask me about one.'));
    bind(L, 'agenda', (ag) => {
      const out = [];
      if (ag.calendar_state !== 'ready') out.push(P({icon: 'alert', title: 'Calendar', body: [ag.calendar_state === 'unavailable' ? 'Outlook calendar not connected · reminders only' : `Calendar didn't answer: ${ag.calendar_error || ''}`]}));
      for (const day of ag.days) {
        const items = [...day.events.map(e => ({...e, kind: 'event'})), ...day.reminders.map(r => ({time: r.time, title: r.title, kind: 'reminder'}))];
        const shown = items.slice(0, 4), t = el('div', 'j-tl');
        for (const it of shown) { const r = el('div'); r.tabIndex = 0; r.dataset.fid = `${day.date}-${it.title}`;
          r.append(el('time', null, it.time || ''), el('span', null, it.title + (it.conflict ? ' · overlaps' : '')), el('small', null, it.kind === 'reminder' ? 'Reminder' : it.location || ''));
          if (it.kind === 'event') { r.style.cursor = 'pointer'; r.onclick = r.onkeydown = ev => { if (ev.type === 'click' || ev.key === 'Enter') showCtx('event', {...it, day: `${day.label} ${day.date}`}); }; }
          t.append(r); }
        const pn = P({icon: 'calendar', title: day.label, meta: day.date, body: [items.length ? t : empty(ag.calendar_state === 'ready' ? 'Nothing scheduled.' : 'No reminders.'), more(items.length - 4)]});
        if (day.conflicts && day.conflicts.length) pn.querySelector('.j-head').append(U().badge(`${day.conflicts.length} clash`, 'warn'));
        out.push(pn);
      }
      return out; }, {initial: F.agenda, empty: 'Nothing scheduled in the next three days.'});
    const sum = el('div'); M.append(P({body: [sum]}));
    const counts = {unread: null, meet: null, rem: null, partial: false};
    const paint = () => sum.replaceChildren(nums([[counts.unread == null ? '—' : counts.unread + (counts.partial ? '+' : ''), counts.partial ? 'Unread (partial)' : 'Unread'],
                                                  [counts.meet == null ? '—' : counts.meet, 'Meetings today'], [counts.rem == null ? '—' : counts.rem, 'Reminders today']]));
    paint();
    const h1 = el('div'); h1.hidden = true; M.append(h1);
    bind(h1, 'inbox', m => { counts.unread = m.messages.length; counts.partial = !!m.partial; paint(); return null; }, {initial: F.inbox});
    const h2 = el('div'); h2.hidden = true; M.append(h2);
    bind(h2, 'agenda', a => { const t = a.days[0] || {events: [], reminders: []}; counts.meet = a.calendar_state === 'ready' ? t.events.length : null; counts.rem = t.reminders.length; paint(); return null; }, {initial: F.agenda});
    M.append(ctxP);
    R.append(live({icon: 'file', title: 'Unread email'}, F, 'inbox', (m, env, head) => {
      const acc = Object.entries(m.accounts || {}).map(([k, a]) => `${k[0].toUpperCase() + k.slice(1)}: ${a.state === 'ready' ? a.count : a.state === 'empty' ? 0 : a.state === 'unavailable' ? 'not connected' : a.state === 'denied' ? 'refused' : 'no answer'}`);
      head.meta(acc.join(' · '));
      const list = el('div', 'j-rows'), top = m.messages.slice(0, 6);
      for (const x of top) { const r = el('div', 'j-mail'); r.tabIndex = 0; r.dataset.fid = 'm' + x.id; r.style.cursor = 'pointer';
        const l1 = el('div'); l1.append(el('span', 'j-text', x.subject)); if (x.reason) l1.append(U().badge(x.reason, x.reason.startsWith('Urgent') ? 'warn' : 'unknown'));
        r.append(l1, el('small', 'j-text-2', `${x.from} · ${x.received} · ${x.account}`));
        r.onclick = r.onkeydown = ev => { if (ev.type === 'click' || ev.key === 'Enter') showCtx('mail', x); }; list.append(r); }
      const fu = m.messages.filter(x => x.reason === 'Possible request');
      const out = [list, more(m.messages.length - top.length, 'more unread')];
      if (fu.length) { const f = el('div', 'j-suggest'); f.append(el('div', 'j-eyebrow', 'May need a reply · suggestion')); f.append(U().rows(fu.slice(0, 3).map(x => ({icon: 'clock', text: x.subject, meta: x.from})))); out.push(f); }
      return out; }, {empty: 'No unread email.'}));
  }

  /* ---------------- 10 Knowledge & Learning Centre: eight approved categories (read-only classification) ---------------- */
  function knowledge(d, host) {
    const F = d.feeds || {};
    const {L, M, R} = three(host);
    let selCat = null;
    bind(L, 'memory', (mem) => {
      const out = [P({body: [nums([[mem.approved, 'Approved'], [mem.pending_count, 'To review'], [mem.sources.length, 'Sources']])]})];
      if (mem.locked) out.push(P({icon: 'shield', title: 'Memory locked', body: ['Unlock to see what I keep. Counts only while locked.']}));
      const list = el('div', 'j-catlist');
      const cats = Object.keys(mem.category_counts);
      if (!selCat || !mem.category_counts[selCat]) selCat = cats.find(c => mem.category_counts[c]) || cats[0];
      for (const c of cats) { const b = el('button', 'j-cat'); b.type = 'button'; b.dataset.fid = 'cat-' + c; b.setAttribute('aria-pressed', String(c === selCat));
        const t = el('span'); t.append(doc.createTextNode(c), el('small', null, `${mem.category_counts[c]} item${mem.category_counts[c] === 1 ? '' : 's'}`));
        b.append(U().icon('layers'), t, U().icon('chevron', 'j-i j-chev')); if (!mem.category_counts[c]) b.dataset.zero = '';
        b.onclick = () => { selCat = c; paintSel(mem); list.querySelectorAll('.j-cat').forEach(x => x.setAttribute('aria-pressed', String(x === b))); }; list.append(b); }
      out.push(P({icon: 'layers', title: 'Knowledge categories', body: [list]}));
      const wfs = el('div', 'j-rows');
      for (const w of mem.workflows.slice(0, 3)) { const r = el('div'); r.append(el('p', 'j-text', `${w.name.replace(/_/g, ' ')} · v${w.version}`),
        el('small', 'j-text-2', [w.triggers.length ? `When: ${w.triggers.join(', ')}` : null, w.inputs.length ? `Needs: ${w.inputs.join(', ')}` : null, `${w.steps.length} steps`, w.approvals.length ? `${w.approvals.length} approval point${w.approvals.length > 1 ? 's' : ''}` : null, w.status].filter(Boolean).join(' · ')));
        r.title = w.steps.map((x, k) => `${k + 1}. ${x}`).join('\n'); wfs.append(r); }
      out.push(P({icon: 'layers', title: 'Saved workflows', body: [mem.workflows.length ? wfs : empty('None yet.'), more(mem.workflows.length - 3)]}));
      setTimeout(() => paintSel(mem), 0);
      return out; }, {initial: F.memory, empty: 'Nothing approved or waiting yet.'});
    const selHost = el('div'); selHost.style.cssText = 'display:contents'; M.append(selHost);
    /* v0.29.1: complete access (no 5/4-item caps), search across the category, side-by-side revision comparison */
    const diff = (a, b, la, lb) => { const g = el('div', 'j-diff'); const c1 = el('div'), c2 = el('div');
      c1.append(el('small', 'j-eyebrow', la), el('p', 'j-text', a)); c2.append(el('small', 'j-eyebrow', lb), el('p', 'j-text', b)); g.append(c1, c2); return g; };
    const search = (ph, onq, init) => { const q = el('input', 'j-search'); q.type = 'search'; q.value = init || ''; q.placeholder = ph; q.setAttribute('aria-label', ph); q.oninput = () => onq(q.value.trim().toLowerCase()); return q; };
    let selQ = '';
    const paintSel = mem => {
      const all = (mem.categories[selCat] || []);
      const rows = el('div', 'j-rows');
      const draw = () => { rows.replaceChildren(); let n = 0;
        for (const m of all) { if (selQ && !(m.content + ' ' + (m.title || '')).toLowerCase().includes(selQ)) continue; n++;
          const r = el('div', 'j-mem'); r.append(el('p', 'j-text', m.content),
            el('small', 'j-text-2', [m.logical_id && `${m.logical_id} v${m.version}`, m.source && `Source: ${m.source}`, m.learned && `learned ${m.learned}`, m.approved ? `approved ${m.approved}` : m.status].filter(Boolean).join(' · ')));
          if ((m.history || []).length) { const h = el('details', 'j-dir-more'); const prev = m.history[m.history.length - 1];
            h.append(el('summary', 'j-text-2', `Revision history (${m.history.length} earlier version${m.history.length > 1 ? 's' : ''})`), diff(prev.content, m.content, `v${prev.version} · ${prev.when || ''}`, `v${m.version} · current`));
            if (m.history.length > 1) h.append(U().rows(m.history.slice(0, -1).reverse().map(v => ({text: v.content, meta: `v${v.version} · ${v.status}`}))));
            r.append(h); }
          const del = btn('Remove', () => api() && api().memory_action('delete', m.id).then(res => { if (res === 'locked') r.append(el('small', 'j-text-2', 'Unlock first')); else r.remove(); }));
          r.append(del); rows.append(r); }
        if (!n) rows.append(empty(selQ ? 'Nothing matches.' : 'Nothing in this category yet.')); };
      const body = mem.locked ? [empty('Locked.')] : [all.length > 4 ? search(`Search ${all.length} in ${selCat}…`, q => { selQ = q; draw(); }, selQ) : null, rows];
      draw();
      selHost.replaceChildren(P({icon: 'file', title: selCat, meta: `${all.length}`, body})); };
    let pendQ = '', pendCat = '';
    R.append(live({icon: 'shield', title: 'Waiting for your review'}, F, 'memory', (mem, env, head) => {
      head.meta(mem.pending_count ? `${mem.pending_count}` : null);
      if (mem.locked) return empty('Unlock memory to review.');
      if (!mem.pending.length) return empty('Nothing to review.');
      const pend = el('div', 'j-rows');
      const cats = [...new Set(mem.pending.map(m => m.category))];
      const draw = () => { pend.replaceChildren(); let n = 0;
        for (const m of mem.pending) { if (pendCat && m.category !== pendCat) continue; if (pendQ && !m.content.toLowerCase().includes(pendQ)) continue; n++;
          const r = el('div', 'j-mem'); r.append(el('p', 'j-text', m.content),
            el('small', 'j-text-2', [m.category, m.source && `from ${m.source}`, m.proposed && `proposed ${m.proposed}`, m.relation && m.relation !== 'new' ? m.relation.replace('_', ' ') : (m.update ? 'updates an entry' : 'new entry')].filter(Boolean).join(' · ')));
          if (m.target) r.append(diff(m.target.content, m.content, `Now · ${m.target.id} v${m.target.version}`, 'Proposed'));
          const acts = el('span'); acts.style.cssText = 'display:flex;gap:6px';
          const act = op => () => api() && api().memory_action(op, m.id).then(res => { if (res === 'locked') r.append(el('small', 'j-text-2', 'Unlock first')); else { r.remove(); api().refresh_feed('memory'); } });
          const edit = btn('Edit', () => { if (r.querySelector('textarea')) return; const ta = el('textarea', 'j-prompt'); ta.value = m.content; ta.rows = 3;
            ta.setAttribute('aria-label', 'Edit proposed memory'); const save = btn('Save & keep', () => { const v = ta.value.trim(); if (v && api()) api().ask_text(`Update memory ${m.id} to: ${v}`); });
            r.insertBefore(ta, acts); r.insertBefore(save, acts); ta.focus(); });
          acts.append(btn('Reject', act('reject')), edit, btn('Keep', act('approve'), 'primary')); r.append(acts); pend.append(r); }
        if (!n) pend.append(empty('Nothing matches.')); };
      const tools = el('div', 'j-filter');
      if (mem.pending.length > 4) tools.append(search(`Search ${mem.pending.length} waiting…`, q => { pendQ = q; draw(); }, pendQ));
      if (cats.length > 1) { const sel = el('select', 'j-search'); sel.setAttribute('aria-label', 'Filter by category'); sel.append(new Option('All categories', ''));
        cats.forEach(c => sel.append(new Option(c, c))); sel.value = pendCat; sel.onchange = () => { pendCat = sel.value; draw(); }; tools.append(sel); }
      draw();
      return [tools.children.length ? tools : null, pend]; }));
    R.append(live({icon: 'file', title: 'Knowledge sources'}, F, 'memory', (mem) =>
      mem.sources.length ? [U().rows(mem.sources.slice(0, 5).map(x => ({text: x.source, meta: `${x.namespace} · ${x.chunks} chunks${x.checked ? ' · ' + x.checked : ''}`, badge: x.status && x.status !== 'ok' ? {text: x.status, s: 'warn'} : null}))), more(mem.sources.length - 5)]
                         : empty('No documents added yet.')));
  }

  /* ---------------- 05 Research & Discovery: claims linked to sources, per-claim evidence, optional extras ---------------- */
  const EV_S = {verified: ['Verified', 'ok'], 'single-source': ['Single source', 'unknown'], disputed: ['Disputed', 'warn'], unverified: ['Unverified', 'warn']};
  const evB = e => U().badge((EV_S[e] || EV_S.unverified)[0], (EV_S[e] || EV_S.unverified)[1]);
  function research(d, host) {
    const w = el('div', 'jw jw-res'), L = el('div', 'col'), M = el('div', 'mid'), R = el('div', 'col');
    const n = d.categories.length, pad = i => String(i + 1).padStart(2, '0') + ' / ' + String(n).padStart(2, '0');
    const ob = [];
    if (d.question) ob.push(el('p', 'j-text', `“${d.question}”`));
    if (d.objective) ob.push(el('p', 'j-text-2', d.objective));
    if (d.deliverable) ob.push(el('small', 'j-text-2', `Deliverable: ${d.deliverable}`));
    if (ob.length) L.append(P({icon: 'search', title: 'Objective', badge: d.status && d.status !== 'complete' ? {text: d.status === 'partial' ? 'Partial' : 'In progress', s: 'warn'} : null, body: ob}));
    const head = el('div', 'j-topic'); head.append(el('div', 'j-eyebrow', 'Research'), el('h2', 'j-h1', d.topic || 'Findings')); M.append(head);
    const cards = d.categories.map((c, i) => { const node = el('div', 'j-rcard');
      const foot = el('div', 'j-rfoot'); foot.append(el('small', 'j-text-2', `${c.sources.length} source${c.sources.length === 1 ? '' : 's'} · ${c.findings.length} finding${c.findings.length === 1 ? '' : 's'}`), evB(c.evidence));
      node.append(el('div', 'j-eyebrow', pad(i)), el('h3', 'j-h1', c.name), el('p', 'j-text-2', c.summary || ''), foot); return {title: c.name, node}; });
    const list = el('div', 'j-catlist'), catBtns = [];
    const detail = el('div'); detail.style.cssText = 'display:contents';
    const select = i => { const c = d.categories[i]; catBtns.forEach((b, j) => b.setAttribute('aria-pressed', j === i));
      const fl = el('div', 'j-rows');
      for (const f of c.findings.slice(0, 5)) { const r = el('div', 'j-finding'); const l1 = el('div'); l1.append(el('span', 'j-text', f.claim), evB(f.evidence)); r.append(l1);
        const meta = [f.value, f.date, f.sources.length ? 'Sources ' + f.sources.map(k => k + 1).join(', ') : 'No source'].filter(Boolean).join(' · ');
        r.append(el('small', 'j-text-2', meta)); fl.append(r); }
      const src = el('div', 'j-rows j-src');
      c.sources.slice(0, 4).forEach((x, k) => { const r = el('div', 'j-finding'); const l1 = el('div'); const t = el('span', 'j-text'); t.append(el('span', 'j-num-tag', String(k + 1) + ' '), link(x.title, x.url)); l1.append(t);
        if (x.type) l1.append(U().badge(x.type, 'unknown')); r.append(l1, el('small', 'j-text-2', [x.publisher, x.date || 'publication date not shown'].filter(Boolean).join(' · '))); src.append(r); });
      detail.replaceChildren(
        P({icon: 'file', title: c.name, badge: {text: (EV_S[c.evidence] || EV_S.unverified)[0], s: (EV_S[c.evidence] || EV_S.unverified)[1]}, body: [c.findings.length ? fl : empty('No findings listed.'), more(c.findings.length - 5, 'more findings')]}),
        P({icon: 'layers', title: 'Sources', body: [c.sources.length ? src : empty('No sources: treat this as unverified.'), more(c.sources.length - 4, 'more sources')]})); };
    const sp = U().spatial(cards, {onSelect: select});
    const nav = el('div', 'j-rnav'); nav.append(btn('‹ Previous', () => sp.prev()), el('span', 'j-text-2', 'Swipe or use the arrow keys'), btn('Next ›', () => sp.next()));
    M.append(sp.el, nav);
    d.categories.forEach((c, i) => { const b = el('button', 'j-cat'); b.type = 'button'; const t = el('span');
      t.append(doc.createTextNode(c.name), el('small', null, `${c.findings.length} findings · ${(EV_S[c.evidence] || EV_S.unverified)[0].toLowerCase()}`));
      b.append(el('span', 'j-num-tag', String(i + 1).padStart(2, '0')), t); b.onclick = () => sp.go(i); list.append(b); catBtns.push(b); });
    L.append(P({icon: 'layers', title: 'Categories', meta: `${n}`, body: [list]}));
    const X = d.extras || {};
    if (X.timeline) L.append(P({icon: 'clock', title: 'Timeline', body: [timeline(X.timeline.map(t => ({time: t.date, title: t.event})))]}));
    if (X.statistics) L.append(P({icon: 'activity', title: 'Statistics', body: [U().rows(X.statistics.map(t => ({text: t.label, meta: [t.value + (t.unit ? ' ' + t.unit : ''), t.period, t.source].filter(Boolean).join(' · ')})))]}));
    R.append(detail);
    if (d.insights && d.insights.length) { const ins = el('div'); ins.style.cssText = 'display:flex;flex-direction:column;gap:8px';
      for (const x of d.insights) { const r = el('div', 'j-insight'); r.append(el('span', null, x.text), el('small', 'j-text-2', x.basis === 'evidence' ? ' · from the evidence' : ' · interpretation')); ins.append(r); }
      R.append(P({icon: 'activity', title: 'Key insights', body: [ins]})); }
    if (X.competitors) R.append(P({icon: 'layers', title: 'Competitor comparison', body: [U().rows(X.competitors.map(c => ({text: c.name, meta: (c.points || []).join(' · ')})))]}));
    if (X.trends) R.append(P({icon: 'activity', title: 'Trends', body: [U().rows(X.trends.map(t => ({icon: 'activity', text: t})))]}));
    if (X.opportunities) R.append(P({icon: 'check', title: 'Opportunities', body: [U().rows(X.opportunities.map(o => ({icon: 'check', text: o.text, meta: o.rationale})))]}));
    if (X.recommendations) R.append(P({icon: 'check', title: 'Recommendations', body: [U().rows(X.recommendations.map(t => ({icon: 'check', text: t})))]}));
    w.append(L, M, R); host.append(w);
    select(sp.index);
  }

  /* ---------------- 06 Creative Intelligence: task-adaptive panels around the artwork; never every panel at once ---------------- */
  /* creative directions as visual concept cards: swatches from colours actually named in the direction, a rough layout
     sketch drawn only from the positions the layout text states (nothing invented), detail on demand, and "Brief me" to
     get the full brief for the chosen one. No images are generated or fetched. */
  function directionCards(dirs) {
    const wrap = el('div', 'j-dirs');
    const POS = [['top', /\b(top|above|header)\b/i], ['middle', /\b(cent(?:re|er)|middle|central)\b/i], ['bottom', /\b(bottom|below|footer|base)\b/i]];
    dirs.forEach((x, i) => {
      const c = el('section', 'j-panel j-dir'); c.setAttribute('aria-label', x.name || `Direction ${i + 1}`);
      const h = el('header', 'j-head'); h.append(el('span', 'j-dir-n', String(i + 1)), el('h3', null, x.name || `Direction ${i + 1}`)); c.append(h);
      const hex = String(x.palette || '').match(/#[0-9a-f]{6}\b|#[0-9a-f]{3}\b/gi) || [];
      if (hex.length) { const sw = el('div', 'j-swatches'); hex.slice(0, 6).forEach(hx => { const s = el('span', 'j-swatch'); s.style.background = hx; s.title = hx; s.setAttribute('aria-label', 'colour ' + hx); sw.append(s, el('small', 'j-text-2', hx.toUpperCase())); }); c.append(sw); }
      const parts = String(x.layout || '').split(/[,;.]| and | with /i).map(t => t.trim()).filter(Boolean);
      const placed = parts.map(t => { const pos = POS.find(([, rx]) => rx.test(t)); return pos ? {pos: pos[0], t} : null; }).filter(Boolean);
      if (placed.length >= 2) { const sk = el('div', 'j-sketch'); sk.setAttribute('aria-label', 'Layout sketch from the description');
        for (const [pos] of POS) { const zone = el('div', 'j-sk-' + pos); placed.filter(p => p.pos === pos).forEach(p => zone.append(el('span', null, p.t.replace(/\b(at the |in the |on the )?(top|bottom|cent(?:re|er)|middle|above|below)\b/ig, '').trim() || p.t))); sk.append(zone); }
        c.append(sk); }
      if (x.focal) c.append(el('p', 'j-text', x.focal));
      const more = el('details', 'j-dir-more'); more.append(el('summary', 'j-text-2', 'Details'));
      more.append(U().rows(['layout', 'palette', 'why'].filter(k => x[k]).map(k => ({text: x[k], meta: k})))); c.append(more);
      c.append(btn('Brief me on this one', () => api() && api().ask_text(`Give me the detailed brief for direction ${i + 1}${x.name ? ' (' + x.name + ')' : ''}.`)));
      wrap.append(c); });
    return wrap;
  }
  function creative(d, host) {
    const imgs = d.images || [];
    const w = el('div', 'jw jw-cre' + (imgs.length || d.mode === 'generate' ? '' : ' noart')), L = el('div', 'col'), A = el('div', 'art'), R = el('div', 'col');
    const modeName = {compare: 'Comparison', suggest: 'Creative suggestions', generate: 'Image generation', review: 'Design review'}[d.mode] || 'Design review';
    const head = el('div', 'jw-head'); head.append(el('div', 'j-eyebrow', modeName), el('h2', 'j-h1', d.title || (imgs[0] && imgs[0].label) || ''));
    L.append(head);
    if (imgs.length && d.document) {          // one compact line for a document, not a block per page
      const im = imgs[0], fl = el('div');
      fl.append(el('p', 'j-text', d.document.name), el('small', 'j-text-2', [`${d.document.pages} page${d.document.pages > 1 ? 's' : ''}`, im.width && `${im.width}×${im.height} px`, im.aspect, im.orientation,
        d.document.image_only ? 'no text layer' : `${d.document.text_pages} page(s) with text`].filter(Boolean).join(' · ')));
      L.append(P({icon: 'file', title: 'Document', body: [fl]}));
    } else if (imgs.length) { const fl = el('div', 'j-rows');
      for (const im of imgs) { const r = el('div'); r.append(el('p', 'j-text', im.label),
        el('small', 'j-text-2', [im.width && `${im.width}×${im.height} px`, im.aspect, im.orientation, im.type, im.size_kb != null && `${im.size_kb} KB`, im.colour, im.dpi ? `${im.dpi} dpi` : 'dpi not stored', im.modified && `modified ${im.modified}`].filter(Boolean).join(' · '))); fl.append(r); }
      L.append(P({icon: 'image', title: d.mode === 'compare' ? 'Version details' : 'File information', body: [fl]})); }
    // numbered notes <-> pins
    const notes = d.notes || [];
    const hl = id => { w.querySelectorAll('[data-nid]').forEach(x => x.toggleAttribute('data-hl', x.dataset.nid === String(id))); };
    const CLS = {confirmed: ['Confirmed', 'ok'], estimated: ['Estimated', 'unknown'], subjective: ['Subjective', 'unknown'], brand_violation: ['Brand rule', 'warn'], unverified: ['Unverified', 'unknown']};
    const notesPanel = () => { if (!notes.length) return;
      const ul = el('ul', 'notes j-notes j-notes-id');      // one number per note: the marker's own (no "1. 1.")
      notes.forEach(n => { const li = el('li'); li.dataset.nid = n.id; li.tabIndex = 0; if (n.severity === 'blocking') li.dataset.s = 'blocking';
        const tag = el('b', 'j-note-tag', String(n.id)); const tx = el('span', null, n.note); li.append(tag, tx);
        const meta = el('small', 'j-text-2', [d.document && n.page ? `page ${n.page}` : null, n.x == null ? 'not pinned' : null, n.confidence ? `${n.confidence} confidence` : null].filter(Boolean).join(' · '));
        const c = CLS[n.classification] || CLS.unverified; li.append(U().badge(c[0], c[1])); if (meta.textContent) li.append(meta);
        li.onclick = li.onfocus = () => { if (goPage && n.image != null) goPage(n.image); hl(n.id); }; ul.append(li); });
      L.append(P({icon: 'image', title: 'Notes on the artwork', meta: String(notes.length), body: [ul]})); };
    const pinned = i => notes.filter(n => (n.image || 0) === i && n.x != null);
    const wirePins = (fig, ps) => fig.querySelectorAll('.j-annot b').forEach((b, k) => { if (!ps[k]) return; b.textContent = ps[k].id; b.dataset.nid = ps[k].id;
      b.tabIndex = 0; b.onclick = b.onfocus = () => hl(ps[k].id); });
    let goPage = null;
    // zoom: fit <-> actual size (scrollable); markers can be hidden to see the artwork clean
    const tools = el('div', 'j-art-tools');
    const zb = btn('Zoom 100%', () => { const on = !A.classList.contains('zoomed'); A.classList.toggle('zoomed', on); zb.textContent = on ? 'Fit to view' : 'Zoom 100%'; });
    const mb = btn('Hide markers', () => { const off = !A.classList.contains('nomarks'); A.classList.toggle('nomarks', off); mb.textContent = off ? 'Show markers' : 'Hide markers'; });
    if (imgs.length) tools.append(zb); if (notes.some(n => n.x != null)) tools.append(mb);
    if (imgs.length && d.document) {                 // v0.29: one PDF = one document; each page rendered on its own, notes pinned to their page
      const stage = el('div', 'j-docpage'), strip = el('div', 'j-thumbs'); strip.setAttribute('role', 'tablist'); strip.setAttribute('aria-label', 'Pages');
      let cur = 0; const tb = [];
      const show = i => { cur = Math.max(0, Math.min(imgs.length - 1, i)); const fig = U().preview(imgs[cur].src, {alt: `${d.document.name} page ${cur + 1}`, annotations: pinned(cur)});
        wirePins(fig, pinned(cur)); stage.replaceChildren(fig); tb.forEach((b, k) => { b.setAttribute('aria-selected', k === cur); b.toggleAttribute('data-sel', k === cur); });
        pc.textContent = `Page ${cur + 1} of ${d.document.pages}`; };
      imgs.forEach((im, i) => { const b = el('button', 'j-thumb'); b.type = 'button'; b.setAttribute('role', 'tab'); b.setAttribute('aria-label', 'Page ' + (i + 1));
        const t = el('img'); t.src = im.src; t.alt = ''; t.loading = 'lazy'; const n = notes.filter(x => x.image === i).length;
        const lab = el('small', null, String(i + 1)); if (n) { lab.append(' · ', el('b', null, `${n} note${n > 1 ? 's' : ''}`)); b.setAttribute('aria-label', `Page ${i + 1}, ${n} note${n > 1 ? 's' : ''}`); }
        b.append(t, lab); b.onclick = () => show(i); strip.append(b); tb.push(b); });
      const pc = el('span', 'j-text-2'); const nav = el('div', 'j-docnav'); nav.append(btn('‹', () => show(cur - 1)), pc, btn('›', () => show(cur + 1)), tools);
      A.append(stage, nav, strip); show(0); goPage = show;
      if (d.document.shown < d.document.pages) A.append(el('small', 'j-text-2', `Showing the first ${d.document.shown} of ${d.document.pages} pages.`));
      w.style.setProperty('--art', '2.2fr');
    } else if (imgs.length) {
      if (imgs.length === 1) A.append(U().preview(imgs[0].src, {alt: imgs[0].label, annotations: pinned(0)}));
      else A.append(U().compare(imgs.map((im, i) => ({src: im.src, label: im.label, annotations: pinned(i)}))));
      A.querySelectorAll('.j-preview').forEach((fig, i) => wirePins(fig, pinned(imgs.length === 1 ? 0 : i)));
      A.prepend(tools);                               // controls sit right above the artwork they act on
      w.style.setProperty('--art', imgs.length > 1 ? '2.4fr' : imgs[0].orientation === 'portrait' ? '1.3fr' : '2fr');
    }
    notesPanel();
    if (d.document && d.document.image_only) L.append(P({icon: 'info', title: 'Image-only PDF', collapse: 'closed', key: 'cre:imgonly', body: ['There is no text layer, so any wording was read from the picture. Check proofreading by eye.']}));
    if (d.skipped && d.skipped.length) L.append(P({icon: 'alert', title: "Couldn't open", body: [U().rows(d.skipped.map(x => ({icon: 'alert', text: x})))]}));
    if (d.mode === 'generate' && d.request) {         // v0.29: the request record, its real state and the exact prompt (copy-ready)
      const r = d.request, RS = {'awaiting approval': 'warn', generating: 'active', approved: 'active', completed: 'ok', failed: 'crit',
                                  rejected: 'unknown', expired: 'warn', cancelled: 'unknown', interrupted: 'warn'};
      const ta = el('textarea', 'j-prompt'); ta.value = r.prompt + (r.avoid ? `\nAvoid: ${r.avoid}` : ''); ta.rows = 6; ta.spellcheck = false;
      ta.setAttribute('aria-label', 'Prompt (editable copy)');
      const cp = btn('Copy prompt', () => { try { navigator.clipboard.writeText(ta.value); cp.textContent = 'Copied'; } catch (e) { ta.select(); } });
      const rows = [{text: `${r.provider || '—'} · ${r.model || '—'}`, meta: 'Provider'}, {text: `${r.size || r.format} · ${r.quality} quality · ${r.count} image`, meta: 'Output'},
        {text: r.estimate == null ? 'not estimated' : `about $${Number(r.estimate).toFixed(3)}${r.cap != null ? ` (monthly cap $${Number(r.cap).toFixed(2)})` : ''}`, meta: 'Estimated cost'},
        {text: r.requested, meta: 'Requested'}];
      if (r.state === 'awaiting approval' && r.expires) rows.push({text: r.expires, meta: 'Approval expires'});
      if (r.decided) rows.push({text: r.decided, meta: r.state === 'expired' ? 'Expired' : 'Decided'});
      if (r.submitted) rows.push({text: r.submitted, meta: 'Sent'});
      if (r.finished) rows.push({text: r.finished, meta: 'Finished'});
      if (r.linked_from) rows.push({text: r.linked_from, meta: 'Retry of'});
      const body = [el('p', 'j-text-2', r.note || ''), U().rows(rows), ta, cp];
      if (r.retry) body.push(btn('Retry with the same prompt', () => api() && api().ask_text(`retry image request ${r.id}`)));
      // the request record lives beside the preview; the preview area itself shows the real state (never placeholder art)
      (imgs.length ? L : R).append(P({icon: 'image', title: 'Image request', meta: r.id, badge: {text: r.state[0].toUpperCase() + r.state.slice(1), s: RS[r.state] || 'unknown'}, body}));
      if (!imgs.length) { const pv = el('div', 'j-genpreview'); pv.dataset.s = r.state; pv.setAttribute('role', 'status');
        const ic = {'awaiting approval': 'shield', generating: 'spinner', approved: 'spinner', failed: 'x', rejected: 'x', expired: 'clock', cancelled: 'x', interrupted: 'alert'}[r.state] || 'image';
        const fr = el('div', 'j-genframe'); fr.style.aspectRatio = (r.size || '1024x1024').replace('x', ' / ');
        fr.append(U().icon(ic), el('b', null, r.state[0].toUpperCase() + r.state.slice(1)), el('p', 'j-text-2', r.note || ''));
        pv.append(fr, el('small', 'j-text-2', `${r.size || r.format} · ${r.quality} quality · nothing is shown until a real image exists`)); A.append(pv); }
    }
    if (d.mode === 'generate') {
      const g = d.generator || {state: 'unavailable', reason: 'No image service connected.'};
      if (g.state === 'ready') {
        const usd = v => v == null ? 'not recorded' : '$' + Number(v).toFixed(3);
        L.append(P({icon: 'image', title: 'Generation', badge: {text: g.quality === 'low' ? 'Draft' : 'Final quality', s: g.quality === 'low' ? 'unknown' : 'ok'}, body: [U().rows([
          {text: `${g.quality} quality · ${g.format} · ${g.size}`, meta: 'Settings'},
          {text: `${usd(g.cost)}${g.basis === 'estimate' ? ' (estimated)' : ''}`, meta: 'This image'},
          {text: `$${Number(g.spent).toFixed(2)} of $${Number(g.cap).toFixed(2)} · ${g.count} image${g.count === 1 ? '' : 's'}`, meta: 'This month'},
          {text: g.folder, meta: 'Saved in'}])]}));
        if ((g.history || []).length > 1) L.append(P({icon: 'clock', title: 'Versions', meta: String(g.history.length), body: [U().rows(g.history.map(h => ({text: `v${h.version} · ${h.quality}`, meta: [h.created, usd(h.cost)].join(' · ')})))]}));
      } else if (!d.request) A.append(P({icon: 'image', title: 'Generated artwork', body: [stateView({feed: 'generator', state: g.state, reason: g.reason}, () => null)]}));
    }
    const ul = (arr, cls) => { const u = el('ul', 'notes' + (cls ? ' ' + cls : '')); arr.forEach(x => u.append(typeof x === 'string' ? el('li', null, x) : x)); return u; };
    /* v0.29.1 progressive disclosure: what she must act on is open (fixes, recommendation); supporting categories are
       collapsible; nothing appears twice (a section with the same title as a built-in category is merged away). */
    const B = Object.fromEntries(Object.entries(d.brief || {}).filter(([k]) => !(d.request && k === 'prompt')));   // the request panel already shows the prompt
    const seen = new Set(), add = (title, o) => { const k = title.trim().toLowerCase(); if (seen.has(k)) return; seen.add(k); R.append(P({title, key: 'cre:' + k, ...o})); };
    if (Object.keys(B).length) {
      const bp = {icon: 'file', collapse: 'open', body: [U().rows(Object.entries(B).map(([k, v]) => ({text: v, meta: k})))]}, bt = d.mode === 'generate' ? 'Generation brief' : 'Creative brief';
      if (!imgs.length && d.mode === 'suggest') L.append(P({title: bt, key: 'cre:brief', ...bp}));   // no artwork: the brief sits with the title, directions get the room
      else add(bt, bp); }
    if (d.fixes && d.fixes.length) add('Required fixes', {icon: 'alert', meta: String(d.fixes.length), body: [U().rows(d.fixes.map(f => ({icon: f.severity === 'blocking' ? 'alert' : 'activity', text: `${f.issue}${f.location ? ' (' + f.location + ')' : ''}`,
      meta: f.fix, badge: f.severity === 'blocking' ? {text: 'Fix first', s: 'warn'} : null})))]});
    // one recommendation panel: the direction sentence and its steps together (they used to be two panels saying the same thing)
    if (d.recommendation || (d.recommendations && d.recommendations.length))
      add(d.mode === 'compare' ? 'Recommendation' : 'Recommended direction', {icon: 'check', active: true, body: [d.recommendation || null, (d.recommendations || []).length ? ul(d.recommendations) : null]});
    if (d.differences && d.differences.length) add('Key differences', {icon: 'layers', collapse: 'open', meta: String(d.differences.length), body: [U().rows(d.differences.map(x => ({text: x.change, meta: [x.category, x.versions].filter(Boolean).join(' · ')})))]});
    if (d.proofreading && d.proofreading.length) add('Proofreading', {icon: 'file', collapse: 'open', meta: String(d.proofreading.length), body: [U().rows(d.proofreading.map(p => ({text: p.correction ? `“${p.text}” → “${p.correction}”` : `“${p.text}”`,
      meta: p.reason, badge: p.uncertain ? {text: 'Check by eye', s: 'warn'} : null})))]});
    if (d.brand && d.brand.length) add('Brand consistency', {icon: 'shield', collapse: 'closed', meta: `${d.brand.filter(b => b.status === 'mismatch').length} off-brand`, body: [U().rows(d.brand.map(b => ({text: b.element, meta: b.guideline,
      badge: {text: b.status === 'match' ? 'Matches' : b.status === 'mismatch' ? 'Off-brand' : 'Not checked', s: b.status === 'match' ? 'ok' : b.status === 'mismatch' ? 'warn' : 'unknown'}})))]});
    if (d.rules && d.rules.length) add('Approved rules applied', {icon: 'shield', collapse: 'closed', meta: String(d.rules.length), body: [U().rows(d.rules.map(r => ({text: r.text, meta: `${r.id} v${r.version} · ${r.category === 'jarvis_ui' ? 'JARVIS interface' : r.category}`})))]});
    const confirmed = notes.filter(n => n.classification === 'confirmed' || n.classification === 'brand_violation'), unverified = notes.filter(n => n.classification === 'unverified');
    if (confirmed.length && notes.length > 3) add('Confirmed issues', {icon: 'alert', collapse: 'closed', meta: String(confirmed.length), body: [U().rows(confirmed.map(n => ({text: n.note, meta: `note ${n.id}${n.page ? ' · page ' + n.page : ''}`})))]});
    if (unverified.length) add('Unverified', {icon: 'info', collapse: 'closed', meta: String(unverified.length), body: ['These could not be confirmed from the file. Check them by eye.', U().rows(unverified.map(n => ({text: n.note, meta: `note ${n.id}`})))]});
    if (d.what_works && d.what_works.length) add('What works', {icon: 'check', collapse: 'closed', meta: String(d.what_works.length), body: [ul(d.what_works)]});
    for (const v of d.versions || []) add(v.label, {icon: 'image', collapse: 'open', body: [ul([...v.strengths.map(x => '+ ' + x), ...v.weaknesses.map(x => '– ' + x)])]});
    if ((d.directions || []).length) R.append(directionCards(d.directions));
    if (d.copy && d.copy.length) add('Copy options · drafts', {icon: 'file', collapse: 'open', body: [U().rows(d.copy.map(c => ({text: c.headline, meta: [c.sub, c.cta && 'CTA: ' + c.cta].filter(Boolean).join(' · ')})))]});
    for (const x of d.sections || []) add(x.heading, {icon: 'layers', collapse: 'closed', body: [ul(x.points || [])]});
    if (!R.children.length && (d.mode === 'review' || d.mode === 'compare')) R.append(P({icon: 'clock', title: 'Review', body: [empty('Reviewing… the notes appear here when ready.')]}));
    w.append(L); if (imgs.length || d.mode === 'generate') w.append(A); w.append(R); host.append(w);
  }

  const R = {dashboard, command, diagnostics, workflow, communication, knowledge, research, creative, context};
  const TASK = {dashboard: 'dashboard', command: 'command', diagnostics: 'diagnostics', workflow: 'workflow', communication: 'communication', knowledge: 'knowledge', research: 'research', creative: 'creative', context: 'conversation'};

  /* v0.29.1 adaptive placement: the core's position follows the space available, not only the view type. A centred core
     needs ~34vh; on a short or narrow window it moves to the corner so task content keeps its reserved area. */
  function placeFor(kind) {
    const base = PLACE[kind] || 'corner';
    if (base === 'center' && (innerHeight < 760 || innerWidth < 1100)) return 'corner';
    return base;
  }
  let placeT = null;
  addEventListener('resize', () => { clearTimeout(placeT); placeT = setTimeout(() => {
    if (root.dataset.jWs && root.dataset.jPlace !== placeFor(root.dataset.jWs)) root.dataset.jPlace = placeFor(root.dataset.jWs); }, 120); });

  /* ---------------- open / close ---------------- */
  function open(p) {
    if (!window.JF || !p || !R[p.kind]) return;
    const extra = p.kind === 'command' && p.data && p.data.counts ? [{label: 'Tasks', value: `${p.data.counts.active} active`, s: p.data.counts.active ? 'ok' : 'unknown'}] : [];
    if (last.kind === p.kind && JF.shell.mounted && doc.querySelector('.j-shell .j-stage')) {
      const st = doc.querySelector('.j-shell .j-stage'); st.replaceChildren(); doc.querySelectorAll('.jw-greet').forEach(n => n.remove());
      try { R[p.kind](p.data || {}, st); } catch (e) { st.replaceChildren(P({icon: 'alert', title: 'This view hit a problem', body: [String(e && e.message || e)]})); }
      busy = p.kind === 'context' && !!(p.data && p.data.status); return;
    }
    if (last.kind && last.kind !== p.kind) unbindAll();   // a different view: stop the old one's live data
    const stage = JF.shell.mount({task: TASK[p.kind], title: p.title, inline: inlineRow(), status: strip(p.status, extra)});
    root.dataset.jWs = p.kind; root.dataset.jPlace = placeFor(p.kind); delete root.dataset.jCtx;
    const shellEl = stage.parentNode;
    const x = el('button', 'j-close'); x.type = 'button'; x.setAttribute('aria-label', 'Close ' + (p.title || 'workspace')); x.append(U().icon('x'), el('span', null, 'Close'));
    x.onclick = () => { api() ? api().close_workspace() : close(); }; shellEl.append(x);
    try { R[p.kind](p.data || {}, stage); }
    catch (e) { stage.replaceChildren(P({icon: 'alert', title: 'This view hit a problem', body: [String(e && e.message || e)]})); }
    last.kind = p.kind; busy = p.kind === 'context' && !!(p.data && p.data.status); active();
    if (window.PM) PM.cancelDismiss && PM.cancelDismiss();
  }
  function close() {
    if (!window.JF) return;
    unbindAll();
    JF.shell.unmount(); delete root.dataset.jWs; delete root.dataset.jPlace;
    last.kind = null;
    doc.querySelectorAll('.jw-greet').forEach(n => n.remove());
  }

  /* ---------------- shared live data: feed binding + availability states (approved 28 Nov 2026) ----------------
     bind(host, feed, render): host shows the feed's state; only host is re-rendered when that feed updates —
     no remount, no animation restart; scroll position and the focused control are kept. */
  const binds = new Map();            // feed -> [{host, render, opts}]
  let watchT = 0;
  const ago = s => s == null ? '' : s < 60 ? 'just now' : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`;
  const STATE_TXT = {loading: 'Loading…', empty: 'Nothing to show', unavailable: 'Not available', denied: 'Access denied', failed: "Couldn't load"};
  function stateView(env, render, opts = {}) {
    const name = env.feed, st = env.state;
    if ((st === 'ready' || st === 'stale') && env.data != null) {
      const frag = el('div', 'j-fed'); let out;
      try { out = render(env.data, env); }
      catch (e) { console.error('panel render', name, e); return stateView({feed: name, state: 'failed', reason: "Couldn't display this data"}, render, opts); }
      if (out) (Array.isArray(out) ? out : [out]).forEach(n => n && frag.append(n));
      if (st === 'stale') {
        const f = el('div', 'j-fresh'); f.dataset.s = 'stale';
        f.append(el('span', 'j-upd', `Updated ${ago(env.age_s)}${env.reason ? ' · last refresh failed' : ''}`));
        f.append(btn('Retry', () => api() && api().refresh_feed(name))); frag.append(f);
      }
      return frag;
    }
    const box = el('div', 'j-state'); box.dataset.s = st; box.setAttribute('role', 'status');
    if (st === 'loading') { box.setAttribute('aria-busy', 'true'); box.append(el('i', 'j-skel'), el('i', 'j-skel'), el('span', null, STATE_TXT.loading)); return box; }
    const msg = st === 'empty' ? (opts.empty || env.reason || STATE_TXT.empty) : (env.reason || STATE_TXT[st] || st);
    box.append(U().icon(st === 'empty' ? 'check' : st === 'unavailable' ? 'layers' : 'alert'), el('span', null, msg));
    if (st === 'failed' || st === 'denied') box.append(btn('Retry', () => api() && api().refresh_feed(name)));
    return box;
  }
  function paint(b, env) {
    // v0.29 flicker root cause: every refresh (telemetry every 6 s) rebuilt the panel even when nothing had changed, restarting
    // its animations and focus. Identical data now only updates the "Updated …" text in place; the panel keeps its identity.
    const sig = JSON.stringify([env.state, env.data, env.reason || '']);
    if (b.sig === sig && b.host.firstChild) {
      b.env = env;
      const u = b.host.querySelector('.j-upd'); if (u) u.textContent = `Updated ${ago(env.age_s)}${env.reason ? ' · last refresh failed' : ''}`;
      const a = b.host.querySelector('.j-age'); if (a && env.age_s != null) a.textContent = `Updated ${ago(env.age_s)}`;
      return;
    }
    b.sig = sig;
    const sc = b.host.closest('.j-scroll, .col, .cc-col, .jw') || b.host, top = sc.scrollTop;
    const fid = doc.activeElement && b.host.contains(doc.activeElement) ? doc.activeElement.dataset.fid : null;
    b.host.replaceChildren(stateView(env, b.render, b.opts)); b.env = env;
    b.host.dataset.feed = env.feed; b.host.dataset.state = env.state;
    sc.scrollTop = top;
    if (fid) { const f = b.host.querySelector(`[data-fid="${fid}"]`); if (f) f.focus(); }
  }
  function bind(host, feed, render, opts = {}) {
    const b = {host, render, opts, view: last.kind || opts.view || 'view'};
    if (!binds.has(feed)) binds.set(feed, []);
    binds.get(feed).push(b);
    paint(b, opts.initial || {feed, state: 'loading', data: null});
    clearTimeout(watchT);
    watchT = setTimeout(() => {                 // one watch call per view, after its panels have bound
      for (const [k, v] of binds) { const live = v.filter(x => x.host.isConnected); if (live.length) binds.set(k, live); else binds.delete(k); }
      const a = api(); if (!a || !a.watch_feeds || !binds.size) return;
      a.watch_feeds(last.kind || b.view, [...binds.keys()]).then(envs => (envs || []).forEach(feedIn)).catch(() => {});
    }, 0);
    return b;
  }
  function feedIn(env) {
    if (!env || !binds.has(env.feed)) return;
    for (const b of binds.get(env.feed)) { if (b.host.isConnected) paint(b, env); }
    binds.set(env.feed, binds.get(env.feed).filter(b => b.host.isConnected));
  }
  function unbindAll() { binds.clear(); clearTimeout(watchT); const a = api(); if (a && a.unwatch_feeds) a.unwatch_feeds(); }

  /* ---------------- 11 permission overlay ---------------- */
  const open11 = new Map();
  function permission(p) {
    if (!window.JF || !p || !p.token) return;
    if (open11.has(p.token)) return;
    const done = () => { const o = open11.get(p.token); if (o) clearTimeout(o.t); open11.delete(p.token); };
    const closeFn = U().permission({title: p.title, action: p.action, target: p.target, scope: p.scope, consequences: p.consequences,
                                    preview: p.preview, risk: p.risk || 'consequential', needsStrongAuth: !!p.needsStrongAuth},
      {onApprove: () => { done(); api() && api().approve(p.token); }, onReject: () => { done(); api() && api().decline(p.token); }});
    const t = setTimeout(() => { closeFn(); open11.delete(p.token); }, Math.max(5, p.expires || 120) * 1000);
    open11.set(p.token, {close: closeFn, t});
  }
  function permissionClose(token) { const o = open11.get(token); if (!o) return; clearTimeout(o.t); o.close(); open11.delete(token); }

  /* ---------------- 02 contextual response layout ----------------
     While talking, a long answer or any task panel moves the core left and gives the content the right side. */
  function ctx() {
    const talking = root.classList.contains('talking'), long = root.dataset.rlen === 'long', panels = root.hasAttribute('data-pany');
    let on = talking && !root.dataset.jWs && (long || panels) && !['orb', 'compact'].includes(root.dataset.mode);
    if (on) {          // room left between the panel columns decides the core column; too little room -> keep the normal layout
      const cs = getComputedStyle(root), px = v => parseFloat(cs.getPropertyValue(v)) || 0;
      const free = innerWidth - px('--plw') - px('--prw') - 84, want = innerWidth * .28;
      if (free - want >= 480) root.style.setProperty('--j-ctx-w', want + 'px');
      else if (free >= 640) root.style.setProperty('--j-ctx-w', Math.max(170, free - 480) + 'px');
      else on = false;
    }
    if (on) root.dataset.jCtx = ''; else { delete root.dataset.jCtx; root.style.removeProperty('--j-ctx-w'); }
  }
  new MutationObserver(ctx).observe(root, {attributes: true, attributeFilter: ['class', 'data-rlen', 'data-pany', 'data-mode', 'data-j-ws', 'data-pl', 'data-pr']});

  /* a workspace leaves on its own once the conversation has been idle for the owner's dismiss time */
  let idleT = 0, busy = false;
  const idle = ms => { clearTimeout(idleT); if (!last.kind || !ms) return; idleT = setTimeout(() => { if (busy || doc.querySelector('.j-shell:hover')) return idle(ms);
    if (!api()) return close();
    Promise.resolve(api().close_workspace('idle')).then(ok => { if (ok === false) idle(ms); }); }, ms); };   // held: try again later
  const active = () => clearTimeout(idleT);

  window.JW = Object.freeze({open, close, permission, permissionClose, idle, active, bind, feed: feedIn, stateView, ago, ambient: a => { last.ambient = a; }, get kind() { return last.kind; }, renderers: R});
})();
