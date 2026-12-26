"""One answer, one set of panels: a new request's panels replace the previous request's (pinned stay); capabilities don't double up."""
import os, sys, types, json
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_desktop as J

closed, shown = [], []
E = J.Engine.__new__(J.Engine)
E.panels, E.panel_seq, E._turn = {}, 0, 1
E._ws_quiet = types.SimpleNamespace(on=False)
E.prefs = lambda: {"auto_panels": True, "auto_switch": False}
E.ui = types.SimpleNamespace(panel=lambda p: shown.append(p["id"]), panel_cmd=lambda a, t: closed.append((a, t)), current="immersive", mode=lambda m: None)
def info(title): return J.P.clean_payload({"kind": "info", "title": title, "components": [{"type": "text", "text": "x"}]})
a = E._place(info("What I can do"))
b = E._place(info("Details"))                        # same request: both stay
assert closed == [] and len(E.panels) == 2
E.panels[b["id"]]["pinned"] = True
E._turn = 2
c = E._place(info("Design tasks I can handle"))     # next request: the earlier unpinned panel makes way
assert closed == [("close", a["id"])] and b["id"] in E.panels and c["id"] in E.panels

# capabilities: nothing on screen unless the full table is asked for
E.reg = types.SimpleNamespace(report=lambda: [{"label": "Add a note", "status": "available", "reason": "", "tier": "scoped"}])
shown.clear()
out = E.list_capabilities()
assert shown == [] and "show ONE short panel" in out and "Add a note" in out
out = E.list_capabilities(True)
assert len(shown) == 1 and "don't show another panel" in out
print("PANEL TURN TESTS PASSED")
