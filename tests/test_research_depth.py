"""Research depth is judged from the request; deep work gets the full search budget, the page reader and the research guide.
Work stays on screen after a conversation until she says "standby"."""
import os, sys, types, threading
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_desktop as J

D = J.research_depth
for t in ["I need to do research for my term paper on Valorant's social media marketing", "Do a thorough competitor analysis of Expo Stands Dubai",
          "Research the exhibition industry in Saudi for a report", "Find sources for my essay on UGC", "deep dive into Arab Health exhibitors"]:
    assert D(t) == "deep", t
for t in ["Research what's new at Arab Health 2027", "Find out who is exhibiting at Intersec", "Look into trending booth designs"]:
    assert D(t) == "standard", t
for t in ["What time is it?", "Open the dashboard", "Remind me at five", "What's the weather?"]:
    assert D(t) == "quick", t

base = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}, {"name": "set_reminder", "input_schema": {}}]
q = J.research_tools(base, "quick"); assert q[0]["max_uses"] == 5 and not any(t["name"] == "web_fetch" for t in q)
d = J.research_tools(base, "deep"); assert d[0]["max_uses"] == 30
f = [t for t in d if t["name"] == "web_fetch"][0]; assert f["max_uses"] == 16 and f["max_content_tokens"] == 12000
assert base[0]["max_uses"] == 8                                   # the shared tool list is never changed
for g in ("sub-questions", "peer-reviewed", "web_fetch", "two independent sources", "at least 10", "Never invent sources"):
    assert g in J.DEEP_GUIDE, g

# a refused page reader falls back to search only, once
calls = []
class E400(Exception):
    status_code = 400
def create(**k):
    names = [t.get("name") for t in k["tools"]]; calls.append(names)
    if "web_fetch" in names: raise E400("tools.2: web_fetch is not enabled for this organization")
    return types.SimpleNamespace(stop_reason="end_turn", content=[], usage=None)
eng = types.SimpleNamespace(client=types.SimpleNamespace(messages=types.SimpleNamespace(create=create)), _tl=threading.local(),
                            history=[{"role": "user", "content": "research my term paper"}], usage_log=[])
eng._tl.model, eng._tl.depth = J.MODEL, "deep"
J.Engine._create_inner(eng, "S", base)
assert "web_fetch" in calls[0] and "web_fetch" not in calls[1] and J._FETCH_OFF[0]
J._FETCH_OFF[0] = False

# standby: silence keeps the work; "standby" clears it
held, states = [], []
E = J.Engine.__new__(J.Engine)
E.ui = types.SimpleNamespace(hold=held.append, state=states.append, heard=lambda t: None)
E.mic_off, cleared = False, []
E.session = types.SimpleNamespace(conversation="active", clear=lambda: cleared.append(1))
E.present = lambda: None
E.standby()
assert held == [True] and cleared == [] and E.session.conversation == "idle"
E._clear_on_end = True; E.standby()
assert held == [True, False] and cleared == [1]
E.standby(explicit=True); assert held[-1] is False
print("RESEARCH DEPTH TESTS PASSED")
