"""Headless check of the shared state display: every state renders, a live update re-renders only its own panel
(shell, other panels, core and scroll position untouched), Retry asks for a refresh, closing a view stops its feeds."""
import asyncio, os, sys
from pathlib import Path
from playwright.async_api import async_playwright
UI = Path(os.environ.get("JARVIS_UI", Path(__file__).resolve().parent.parent / "ui" / "desktop.html"))
OUT = Path(os.environ.get("WSR_OUT", "/tmp/wsr")); OUT.mkdir(exist_ok=True)
STUB = """window.__calls = []; window.pywebview = {api: new Proxy({}, {get: (_, k) => (...a) => { window.__calls.push([k, ...a]);
  return Promise.resolve(k === 'watch_feeds' ? [{feed: 'telemetry', state: 'ready', data: {cpu: 21}, age_s: 1}] : true); }})};"""
async def main():
    fails, errs = [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1380, "height": 855}); pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(STUB); await pg.goto(UI.as_uri()); await pg.wait_for_timeout(600)
        await pg.evaluate("p => J.workspace(p)", {"kind": "context", "title": "", "status": {"assistant": "Available", "mic": "Active"},
                                                  "data": {"title": "Feed state harness", "facts": [], "sections": []}})
        await pg.wait_for_timeout(500)
        # mount two bound panels inside the open view (as refined interfaces will)
        await pg.evaluate("""() => { const st = document.querySelector('.j-shell .j-stage');
            const a = document.createElement('div'); a.id = 'pa'; a.style.cssText = 'height:80px;overflow:auto'; const b = document.createElement('div'); b.id = 'pb';
            st.append(a, b);
            window.__renders = 0;
            JW.bind(a, 'telemetry', d => { window.__renders++; const x = document.createElement('div'); x.style.height = '400px'; x.textContent = 'CPU ' + d.cpu + '%'; return x; });
            JW.bind(b, 'inbox', d => { const x = document.createElement('div'); x.textContent = d.messages.length + ' unread'; return x; }, {empty: 'No unread email'}); }""")
        await pg.wait_for_timeout(200)
        w = await pg.evaluate("() => window.__calls.filter(c => c[0] === 'watch_feeds')")
        if not w or sorted(w[-1][2]) != ["inbox", "telemetry"]: fails.append(f"watch call: {w}")
        if "CPU 21%" not in await pg.inner_text("#pa"): fails.append("watch envelope not painted")
        if await pg.get_attribute("#pb", "data-state") != "loading": fails.append("loading state missing before first data")
        await pg.screenshot(path=str(OUT / "feedstates_loading.png"))
        shell = await pg.evaluate("() => { window.__shell = document.querySelector('.j-shell'); window.__core = document.querySelector('.core'); return 1; }")
        await pg.evaluate("() => { document.getElementById('pa').scrollTop = 60; }")
        cases = [("ready", {"messages": [1, 2]}, "2 unread"), ("empty", None, "No unread email"), ("unavailable", None, "No email account connected"),
                 ("denied", None, "Sign-in refused"), ("failed", None, "Outlook didn't answer"), ("stale", {"messages": [1]}, "Updated 12 min ago")]
        for st, data, want in cases:
            reason = {"unavailable": "No email account connected", "denied": "Sign-in refused", "failed": "Outlook didn't answer", "stale": "timeout"}.get(st, "")
            await pg.evaluate("e => JW.feed(e)", {"feed": "inbox", "state": st, "data": data, "age_s": 720, "reason": reason})
            txt = await pg.inner_text("#pb")
            if want not in txt: fails.append(f"{st}: '{want}' not in '{txt}'")
            if st in ("unavailable", "denied", "failed") and "0 unread" in txt: fails.append(f"{st} shown as zero")
            await pg.screenshot(path=str(OUT / f"feedstates_{st}.png"), clip={"x": 0, "y": 0, "width": 1380, "height": 855})
        # a renderer that throws shows "Couldn't display", not a broken view
        await pg.evaluate("""() => { const c = document.createElement('div'); c.id = 'pc'; document.querySelector('.j-shell .j-stage').append(c);
            JW.bind(c, 'boom', d => { throw new Error('bad'); }); }""")
        await pg.evaluate("e => JW.feed(e)", {"feed": "boom", "state": "ready", "data": {}, "age_s": 0})
        if "Couldn't display" not in await pg.inner_text("#pc"): fails.append("render error not contained")
        # Retry on failed asks Python to refresh that feed
        await pg.evaluate("e => JW.feed(e)", {"feed": "inbox", "state": "failed", "data": None, "reason": "Outlook didn't answer"})
        await pg.click("#pb .j-btn")
        r = await pg.evaluate("() => window.__calls.filter(c => c[0] === 'refresh_feed')")
        if r != [["refresh_feed", "inbox"]]: fails.append(f"retry: {r}")
        # an update to inbox must not touch telemetry's panel, the shell, the core or the scroll position
        before = await pg.evaluate("() => window.__renders")
        await pg.evaluate("e => JW.feed(e)", {"feed": "inbox", "state": "ready", "data": {"messages": []}, "age_s": 1})
        same = await pg.evaluate("() => [window.__shell === document.querySelector('.j-shell'), window.__core === document.querySelector('.core'), window.__renders]")
        if not (same[0] and same[1] and same[2] == before): fails.append(f"update leaked beyond its panel: {same}, renders before {before}")
        await pg.evaluate("e => JW.feed(e)", {"feed": "telemetry", "state": "ready", "data": {"cpu": 35}, "age_s": 0})
        top = await pg.evaluate("() => document.getElementById('pa').scrollTop")
        if top != 60: fails.append(f"scroll position lost on refresh ({top})")
        # closing the view stops its feeds
        await pg.evaluate("() => J.workspaceClose()"); await pg.wait_for_timeout(300)
        u = await pg.evaluate("() => window.__calls.filter(c => c[0] === 'unwatch_feeds').length")
        if not u: fails.append("close did not stop the feeds")
        await b.close()
    for e in errs: print("JS error:", e)
    for f in fails: print("FAIL:", f)
    print("render_feedstates:", "OK" if not errs and not fails else "FAILED")
    return 1 if errs or fails else 0
sys.exit(asyncio.run(main()))
