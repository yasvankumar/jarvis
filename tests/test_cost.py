"""Running cost: quick turns use the smaller model, substantial ones the main model; prompt caching marks are placed right."""
import os, sys
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_desktop as J

Q, M = J.QUICK_MODEL, J.MODEL
assert Q != M and "haiku" in Q
for t in ["what time is it", "remind me at 5 to call Edwin", "open the dashboard", "thanks", "go to standby", "what's the weather", "set volume to 40"]:
    assert J.pick_model(t) == Q, t
for t in ["give me a rundown of Arab Health and what we should post", "review this banner", "draft an email to Edwin about the deck",
          "research booth builders in Riyadh", "make an image for Arab Health 2027", "why is my PC slow", "find the flyer on E drive",
          "compare these two versions", "plan next week's content"]:
    assert J.pick_model(t) == M, t
assert J.pick_model("ok", extra=[{"type": "image"}]) == M and J.pick_model("ok", background=True) == M
assert J.pick_model(" ".join(["word"] * 25)) == M                     # long requests stay on the main model
J.CFG["models"] = {"routing": False}; assert J.pick_model("thanks") == M; J.CFG["models"] = {}

tools = [{"name": "a", "input_schema": {}}, {"name": "b", "input_schema": {}}, {"type": "web_search_20250305", "name": "web_search"}]
hist = [{"role": "user", "content": "hello"}, {"role": "assistant", "content": [{"type": "text", "text": "hi"}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}]
sysb, tl, msgs = J._cached([{"type": "text", "text": "S", "cache_control": {"type": "ephemeral"}}, {"type": "text", "text": "memory"}], tools, hist)
assert tl[1]["cache_control"] and "cache_control" not in tl[0] and "cache_control" not in tl[2]
assert msgs[-1]["content"][-1]["cache_control"] and "cache_control" not in hist[-1]["content"][-1], "history itself is never modified"
_, _, msgs = J._cached("S", tools, [{"role": "user", "content": "hello"}])
assert msgs[0]["content"] == [{"type": "text", "text": "hello", "cache_control": {"type": "ephemeral"}}]
n = sum(1 for b in sysb if "cache_control" in b) + sum(1 for t in tl if "cache_control" in t) + sum(1 for b in msgs[-1]["content"] if "cache_control" in b)
assert n <= 4
# if the quick model is unavailable, the same request goes to the main model instead of failing
import types, threading
class Err(Exception):
    status_code = 404
used = []
def create(**k):
    used.append(k["model"])
    if k["model"] == Q: raise Err("not found")
    return types.SimpleNamespace(stop_reason="end_turn", content=[], usage=None)
eng = types.SimpleNamespace(client=types.SimpleNamespace(messages=types.SimpleNamespace(create=create)), _tl=threading.local(), history=[{"role": "user", "content": "thanks"}], usage_log=[])
eng._tl.model = Q
J.Engine._create_inner(eng, "S", [])
assert used == [Q, M], used
# the screen carries a version mark so an older cached copy is detected and reloaded after updates
import re as _re
mark = _re.search(r"window\.JARVIS_UI\s*=\s*'([^']+)'", (Path(J.BASE) / "ui" / "desktop.html").read_text(encoding="utf-8"))
assert mark and mark.group(1) == J.VERSION, "bump window.JARVIS_UI in ui/desktop.html with VERSION"
print("COST TESTS PASSED")
