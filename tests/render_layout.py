"""v0.29 layout probe: with several panels open on both sides and at the bottom, a long answer and the orb, nothing may
overlap the conversation text, the orb or the action bar; markdown is rendered (no literal **); scrollbars are dark."""
import asyncio, os, sys
from pathlib import Path
from playwright.async_api import async_playwright
HERE = Path(__file__).resolve().parent
UI = Path(os.environ.get("JARVIS_UI", HERE.parent / "ui" / "desktop.html"))
OUT = Path(os.environ.get("WSR_OUT", "/tmp/wsr")); OUT.mkdir(exist_ok=True)
LONG = ("**MWC 2027** is in Barcelona, 1–4 March.\n\n## What to post\n1. A **pre-event** teaser for overseas exhibitors\n2. A booth-build *timelapse*\n"
        "3. A `checklist` carousel\n\nSee [the official site](https://www.mwcbarcelona.com) for dates. " + "More detail follows. " * 30)
PANEL = lambda i, side, size="small": {"id": f"p{i}", "kind": "info", "title": f"Panel {i}", "size": size, "side": side,
                                      "components": [{"type": "text", "text": "Row " * 40}, {"type": "list", "items": [f"item {k}" for k in range(8)]}]}
PROBE = """() => {
  const R = e => e && e.getBoundingClientRect(), vis = e => e && getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility !== 'hidden' && R(e).width > 0;
  const hit = (a, b, m = 2) => a.left < b.right - m && a.right > b.left + m && a.top < b.bottom - m && a.bottom > b.top + m;
  const reply = document.getElementById('reply'), core = document.querySelector('.core'), dock = document.querySelector('.dock .nav');
  const out = [];
  for (const p of document.querySelectorAll('.cp')) { if (!vis(p)) continue; const r = R(p);
    if (vis(reply) && reply.textContent && hit(r, R(reply))) out.push(p.getAttribute('aria-label') + ' overlaps the answer');
    if (vis(core) && hit(r, R(core), 8)) out.push(p.getAttribute('aria-label') + ' overlaps the orb');
    if (vis(dock) && hit(r, R(dock))) out.push(p.getAttribute('aria-label') + ' overlaps the action bar'); }
  if (vis(reply) && vis(dock) && hit(R(reply), R(dock))) out.push('answer overlaps the action bar');
  const md = /\\*\\*|^##/m.test(reply.innerText);
  return {overlaps: out, literal_md: md, strong: reply.querySelectorAll('strong').length, ol: reply.querySelectorAll('ol li').length, a: reply.querySelectorAll('a').length}; }"""


async def main():
    fails, errs = [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--allow-file-access-from-files"])
        pg = await b.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        for w, h in [(1380, 855), (1920, 1080), (1024, 640)]:
            await pg.set_viewport_size({"width": w, "height": h})
            await pg.goto(UI.as_uri()); await pg.wait_for_timeout(400)
            await pg.evaluate("t => { J.state('speaking'); J.heard('What should we post for MWC?'); J.reply(t); }", LONG)
            for i, side in enumerate(["left", "right", "right", "left", "bottom"]):
                await pg.evaluate("p => J.panel(p)", PANEL(i, side, "medium" if i == 1 else "small"))
            await pg.wait_for_timeout(1500)
            r = await pg.evaluate(PROBE)
            for o in r["overlaps"]:
                fails.append(f"{w}x{h}: {o}")
            if r["literal_md"] or not (r["strong"] >= 2 and r["ol"] == 3 and r["a"] == 1):
                fails.append(f"{w}x{h}: markdown not rendered {r}")
            await pg.screenshot(path=str(OUT / f"layout_{w}x{h}.png"))
        sb = await pg.evaluate("() => getComputedStyle(document.querySelector('.cpbody') || document.body).scrollbarColor")
        if "130, 153, 170" not in sb: fails.append(f"scrollbar not dark: {sb}")
        await b.close()
    if errs: fails += ["JS error: " + e for e in errs]
    print("\n".join(fails) if fails else "render_layout: OK")
    sys.exit(1 if fails else 0)

asyncio.run(main())
