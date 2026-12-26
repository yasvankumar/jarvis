"""Shared data foundation: the seven states, ages, backoff, visible-only polling, coalescing, adapters."""
import os, sys, tempfile, threading, time, imaplib
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import datastate as DS
import feeds_jarvis as FJ

class Clock:
    t = 1000.0
    def __call__(self): return self.t
clk = Clock()
pushed = []
F = DS.Feeds({"telemetry": 4, "mail": 180, "max_backoff": 60}, push=pushed.append, clock=clk)

# ---- ready / empty / zero is not unknown
F.register("cpu", lambda: {"cpu": 0.0}, "telemetry", "psutil")
e = F.refresh("cpu"); assert e["state"] == "ready" and e["data"] == {"cpu": 0.0}, e      # a real 0 % stays a value
F.register("none", lambda: [], "telemetry", "x"); assert F.refresh("none")["state"] == "empty"
def emp(): raise DS.Empty("No unread email")
F.register("emp", emp, "mail", "x"); e = F.refresh("emp"); assert e["state"] == "empty" and e["reason"] == "No unread email"

# ---- loading is pushed before the first fetch only
pushed.clear(); F.register("slow", lambda: [1], "telemetry", "x"); F.refresh("slow")
assert [p["state"] for p in pushed] == ["loading", "ready"], pushed
pushed.clear(); F.refresh("slow"); assert [p["state"] for p in pushed] == ["ready"]

# ---- unavailable / denied are never zero, denied never retried automatically
def un(): raise DS.Unavailable("No email account connected")
F.register("un", un, "mail", "x"); e = F.refresh("un"); assert e["state"] == "unavailable" and e["data"] is None and e["reason"]
calls = {"n": 0}
def den():
    calls["n"] += 1
    if calls["n"] < 3: raise DS.Denied("Sign-in refused")
    return ["ok"]
F.register("den", den, "mail", "x"); e = F.refresh("den"); assert e["state"] == "denied" and e["data"] is None
clk.t += 10_000; F.watch("v", ["den"]); F.tick(); assert calls["n"] == 1, "denied must not be re-tried by the scheduler"
F.refresh("den"); assert calls["n"] == 1                                  # automatic refresh also held
F.refresh("den", manual=True); assert calls["n"] == 2                      # owner's Retry does try (still denied)
assert F.refresh("den", manual=True)["state"] == "ready"
F.unwatch("v")

# ---- failed (nothing cached) vs stale (cached kept, with age), exponential backoff capped
n = {"k": 0}
def flaky():
    n["k"] += 1
    if n["k"] == 1: return {"v": 1}
    raise RuntimeError("timeout")
F.register("fl", flaky, "telemetry", "x")
F.refresh("fl"); clk.t += 30
e = F.refresh("fl"); assert e["state"] == "stale" and e["data"] == {"v": 1} and e["age_s"] == 30 and "timeout" in e["reason"], e
waits = []
for _ in range(6):
    clk.t = F.feeds["fl"].next_at; F.refresh("fl"); waits.append(round(F.feeds["fl"].next_at - clk.t))
assert waits == sorted(waits) and max(waits) == 60, waits                 # grows, capped at max_backoff
def boom(): raise RuntimeError("Outlook didn't answer")
F.register("bm", boom, "mail", "x"); e = F.refresh("bm"); assert e["state"] == "failed" and e["data"] is None and e["retry"]

# ---- stale by age: ready data older than interval x stale_after
F.register("old", lambda: [1], "telemetry", "x"); F.refresh("old"); clk.t += 4 * 3 + 1
assert F.envelope("old")["state"] == "stale"

# ---- visible-only polling
cnt = {"n": 0}
def ctr(): cnt["n"] += 1; return [cnt["n"]]
F.register("ctr", ctr, "telemetry", "x")
F.unwatch(); F.tick(); assert cnt["n"] == 0, "nothing visible: no fetch"
envs = F.watch("diagnostics", ["ctr", "not-a-feed"]); assert [x["feed"] for x in envs] == ["ctr"]
F.tick(); assert cnt["n"] == 1; F.tick(); assert cnt["n"] == 1             # not due yet
clk.t += 4; F.tick(); assert cnt["n"] == 2                                 # due after its interval
F.unwatch("diagnostics"); clk.t += 100; F.tick(); assert cnt["n"] == 2    # closed view: polling stops

# ---- coalescing: concurrent refreshes of one feed make one fetch
gate = threading.Event(); hits = {"n": 0}
def slow(): hits["n"] += 1; gate.wait(1); return [1]
F.register("co", slow, "telemetry", "x")
ts = [threading.Thread(target=F.refresh, args=("co",)) for _ in range(5)]
[t.start() for t in ts]; time.sleep(0.1); gate.set(); [t.join() for t in ts]
assert hits["n"] == 1, hits

# ---- configurable intervals
G = DS.Feeds({"telemetry": 9, "bogus": -1}, clock=clk); assert G.cfg["telemetry"] == 9 and "bogus" not in G.cfg

# ---- inbox adapter: per-account truth
class Conn:
    def __init__(s, out=None, exc=None): s.out, s.exc = out, exc
    def inbox(s, unread_only=True, limit=6):
        if s.exc: raise s.exc
        return s.out
class Eng:
    def __init__(s, o, g, oc=True, gc=True): s.outlook, s.g, s.oc, s.gc = o, g, oc, gc
    def mail_status(s): return {"outlook": {"connected": s.oc, "note": "x"}, "gmail": {"connected": s.gc, "note": "not connected"}}
    def _gmail(s): return s.g
msg = {"id": "1", "from": "Edwin <e@x.com>", "subject": "Renders", "received": "27 Nov 10:42", "account": "outlook"}
try: FJ._inbox(Eng(None, None, False, False)); raise SystemExit("expected unavailable")
except DS.Unavailable: pass
try: FJ._inbox(Eng(None, Conn(exc=imaplib.IMAP4.error("AUTHENTICATIONFAILED")), False, True)); raise SystemExit("expected denied")
except DS.Denied: pass
d = FJ._inbox(Eng(Conn([msg]), Conn(exc=TimeoutError("timed out"))))
assert d["partial"] and d["accounts"]["gmail"]["state"] == "failed" and d["accounts"]["outlook"]["count"] == 1 and d["messages"][0]["from"] == "Edwin"
try: FJ._inbox(Eng(Conn(exc=OSError("rpc")), Conn(exc=TimeoutError("t")))); raise SystemExit("expected failure")
except RuntimeError: pass
d = FJ._inbox(Eng(Conn([]), None, True, False)); assert d["messages"] == [] and d["accounts"]["gmail"]["state"] == "unavailable"

# ---- engine wiring: feeds registered, nothing polled until a view asks, envelopes reach the UI
import jarvis_desktop as jd
jd.F_STATE = Path(tempfile.mkdtemp()); jd.CFG["ui"] = {"privacy_lock": False}
got = []
class UI(jd.UI):
    def _js(s, fn, *a, orb=True): pass
    def feed(s, env): got.append(env)
e = jd.Engine(UI())
assert set(FJ.VIEW_FEEDS["command"]) <= set(e.feeds.feeds), e.feeds.feeds.keys()
assert e.feeds.watched() == set() and e.feeds.fetches == 0, "nothing polls in the background"
api = jd.Api(e, e.ui)
envs = api.watch_feeds("diagnostics", ["telemetry", "nope"]); assert [x["feed"] for x in envs] == ["telemetry"]
e.feeds.tick(); assert got and got[-1]["feed"] == "telemetry" and got[-1]["state"] in ("ready", "unavailable")
api.unwatch_feeds(); assert e.feeds.watched() == set()
assert jd.CFG["refresh"]["telemetry"] == 4 and jd.CFG["refresh"]["mail"] == 180
e.feeds.stop()
print("DATASTATE TESTS PASSED")
