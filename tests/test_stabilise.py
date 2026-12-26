"""v0.29 UAT Phase 1 corrections: execution contract, approvals lifecycle, task runs, context isolation, app launch,
image request lifecycle (MOCKED provider: no paid request is ever made here)."""
import io, json, os, sqlite3, sys, tempfile, threading, time
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
import foundation as F
import runs as RN
import applaunch as AL

# ---------- 1. schema migration: backup first, additive, existing rows untouched ----------
tmp = Path(tempfile.mkdtemp()); (tmp / "state").mkdir()
db = tmp / "state" / "jarvis.db"
con = sqlite3.connect(str(db))
con.executescript("""
CREATE TABLE tasks(id TEXT PRIMARY KEY, created REAL, updated REAL, tool TEXT, status TEXT, target TEXT, tier TEXT, role TEXT,
    progress REAL, result TEXT, error TEXT, digest TEXT);
CREATE TABLE audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, role TEXT, verified TEXT, tool TEXT, target TEXT, decision TEXT,
    outcome TEXT, detail TEXT, task TEXT);
CREATE TABLE reminders(id TEXT PRIMARY KEY, due REAL, text TEXT, created REAL, fired INTEGER DEFAULT 0, repeat TEXT);
""")
con.execute("INSERT INTO tasks VALUES('t-old',1,2,'recall','completed','x','read','owner',1,'ok (5 chars)',NULL,'d')")
con.execute("INSERT INTO audit(ts, role, verified, tool, target, decision, outcome, detail, task) VALUES(1,'owner','yes','recall','x','allow','completed',NULL,'t-old')")
con.execute("INSERT INTO reminders VALUES('r1', 9999999999, 'call Edwin', 1, 0, NULL)")
con.commit(); con.close()
st = F.Store(db)
assert st.backup and st.backup.exists(), "a backup is taken before the schema change"
b = sqlite3.connect(str(st.backup)); assert b.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1; b.close()
assert st.task_row("t-old")["status"] == "completed" and st.task_row("t-old")["run_id"] is None      # no invented metadata
assert st._x("SELECT text FROM reminders")[0][0] == "call Edwin"
assert st._x("PRAGMA user_version")[0][0] == F.SCHEMA_VERSION
st2 = F.Store(db); assert getattr(st2, "backup", None) is None, "no second backup once migrated"
print("  ok: migration backs up first, is additive, keeps rows, and runs once")

# ---------- 2. run status is derived from execution evidence ----------
S = RN.RunManager.status
assert S([{"tool": "web_search", "status": "completed"}, {"tool": "open_app", "status": "failed"}]) == "partially completed"
assert S([{"tool": "open_app", "status": "failed"}]) == "failed"
assert S([{"tool": "generate_image", "status": "expired"}]) == "expired"
assert S([{"tool": "open_app", "status": "failed"}, {"tool": "open_app", "status": "completed"}]) == "completed"       # recovered retry
assert S([{"tool": "show_panel", "status": "completed"}, {"tool": "open_app", "status": "failed"}]) == "failed"        # UI steps don't count
assert S([{"tool": "email_send", "status": "waiting approval"}], final=True) == "waiting approval"
assert RN.heuristic_title("Jarvis, can you please prepare the MWC content brief and then email it") == "Prepare the MWC content brief"
print("  ok: run status only from real outcomes; titles are readable")

# ---------- 3. engine: approvals lifecycle, isolation, claim check ----------
import jarvis_desktop as jd
jd.F_STATE = Path(tempfile.mkdtemp()); jd.CFG["ui"] = {"privacy_lock": False}
jd.CFG["approved_interfaces"] = ["conversation", "workflow", "creative", "alerts"]
jd.CFG["run_titles"] = False
calls = []
class UI(jd.UI):
    def _js(s, fn, *a, orb=True): calls.append((fn,) + a)
e = jd.Engine(UI()); e.say = lambda t: False
class Sec(dict):
    def set(self, k, v): self[k] = v
e.secrets = Sec(openai_api_key="sk-" + "t" * 30)
PAID = []
buf = io.BytesIO(); Image.new("RGB", (64, 64), (226, 41, 1)).save(buf, "PNG")
def mock_generate(key, prompt, q, fmt, model=None):
    PAID.append(prompt)                                   # mocked provider: records the call, never touches the network
    return buf.getvalue(), {"output_tokens": 196, "input_tokens": 20}
jd.IG.generate = mock_generate
e.GEN_DIR = jd.F_STATE / "generated"
ws = lambda: [c[1] for c in calls if c[0] == "workspace"]

def in_request(text, fn):
    req = {"id": "R-" + str(len(calls)), "text": text, "steps": [], "run": None, "bg": False}
    e._tl.req = req
    try:
        return fn(), req
    finally:
        e._tl.req = None

PROMPT = {"prompt": "Exhibition booth at MWC Barcelona, red accents, no faces", "event": "MWC 2027", "format": "square", "quality": "low",
          "avoid": "people's faces"}
(out, ok), req = in_request("make an MWC image", lambda: e.run_tool("generate_image", PROMPT))
assert ok and out.startswith("AWAITING APPROVAL"), out
ap = e.store.approvals_list(1, tool="generate_image")[0]
assert ap["status"] == "waiting approval" and ap["params"]["prompt"] == PROMPT["prompt"] and ap["params"]["avoid"] == "people's faces"
assert ap["cost"] and ap["params"]["model"] and ap["params"]["size"] == "1024x1024" and ap["run_id"] == req["run"] and ap["request_id"] == req["id"]
v = ws()[-1]["data"]; assert v["request"]["state"] == "awaiting approval" and v["request"]["prompt"] == PROMPT["prompt"] and not v["images"], v
assert v["generator"]["state"] == "empty", "no fabricated artwork while awaiting approval"
# expiry: record, task, audit, run and screen all say expired; nothing stays 'waiting'
n = len(calls)
e.approvals.pending[ap["id"]].expires = time.time() - 1
e.expire_approval(ap["id"])
ap = e.store.approval(ap["id"])
assert ap["status"] == "expired" and ap["decided"] and e.store.task_row(ap["task_id"])["status"] == "expired"
assert ("permissionClose", ap["id"]) in [c[:2] for c in calls[n:]], "the overlay closes on expiry"
ev = [x["event"] for x in e.store.events(ref=ap["id"])]; assert ev == ["confirm requested", "expired"], ev
assert e.store.run(req["run"])["status"] in ("expired", "waiting approval", "running")
e.runs.finish(req["run"]); assert e.store.run(req["run"])["status"] == "expired"
assert ws()[-1]["data"]["request"]["state"] == "expired" and ws()[-1]["data"]["request"]["retry"]
assert not PAID, "nothing was submitted"
print("  ok: expired image request recorded as expired everywhere; overlay closed; nothing charged")
# retry: a NEW linked request with the exact prompt
time.sleep(0.01)
(out, ok), req2 = in_request("retry it", lambda: e.run_tool("retry_image_request", {"id": ap["id"]}))
assert ok and "AWAITING APPROVAL" in out, out
ap2 = e.store.approvals_list(1, tool="generate_image")[0]
assert ap2["id"] != ap["id"] and ap2["linked_from"] == ap["id"] and ap2["params"]["prompt"] == PROMPT["prompt"] and ap2["status"] == "waiting approval"
# a second pending request must not be approved by approving the first
(out, ok), _ = in_request("another", lambda: e.run_tool("generate_image", dict(PROMPT, prompt="Booth at Arab Health with red light", event="AH")))
ap3 = e.store.approvals_list(1, tool="generate_image")[0]
msg = e.approve(ap2["id"], speak=False)
assert "OK: image saved" in msg and len(PAID) == 1 and PAID[0].startswith(PROMPT["prompt"]) and "Avoid: people's faces" in PAID[0]
assert e.store.approval(ap2["id"])["status"] == "completed" and e.store.approval(ap2["id"])["submitted"]
assert e.store.approval(ap3["id"])["status"] == "waiting approval", "an unrelated request stays pending"
assert "already" in e.approve(ap2["id"], speak=False).lower() or "doesn't exist" in e.approve(ap2["id"], speak=False), "no double submit"
assert len(PAID) == 1
g = ws()[-1]["data"]; assert g["generator"]["state"] == "ready" and g["request"]["id"] == ap2["id"] and g["request"]["state"] == "completed"
e.decline(ap3["id"]); assert e.store.approval(ap3["id"])["status"] == "rejected" and e.store.task_row(ap3["task_id"])["status"] == "rejected"
print("  ok: retry links to the original with the exact prompt; approvals are independent; no duplicate submission (mocked provider)")

# restart: anything still waiting becomes expired, never 'waiting' forever
(out, ok), _ = in_request("x", lambda: e.run_tool("generate_image", dict(PROMPT, prompt="Booth render with red neon accents", event="X")))
pend = e.store.approvals_list(1)[0]["id"]
e.store.recover()
assert e.store.approval(pend)["status"] == "expired"
print("  ok: approvals pending at a restart are recorded as expired")

# ---------- 4. claim check: no false completion ----------
req = {"id": "R-c", "text": "open calculator", "steps": [{"tool": "open_app", "task": "t1", "status": "failed", "detail": "not found"}], "run": None}
out = e._claim_check("I've opened Calculator for you, ma'am.", req)
assert "Correction" in out and "failed" in out, out
req["steps"][0]["status"] = "completed"
assert "Correction" not in e._claim_check("I've opened Calculator for you, ma'am.", req)
assert "Correction" not in e._claim_check("Here are three directions for the post.", {"steps": []})
assert "Correction" in e._claim_check("Done — I've sent the email to Edwin.", {"steps": [{"tool": "email_send", "status": "waiting approval", "task": "x", "detail": ""}]})
print("  ok: a claimed action without a successful tool is corrected")

# ---------- 5. background completion never hijacks the current conversation ----------
e._main_history = [{"role": "user", "content": "open the calculator"}, {"role": "assistant", "content": "Opening it."}]
job = {"text": "MWC content brief", "req": {"id": "R-bg", "text": "MWC content brief", "steps": [], "run": None, "bg": True},
       "cancel": threading.Event(), "user_msg": {"role": "user", "content": "prepare the MWC brief"}}
e._tl.req = job["req"]; e._req_step("web_search", "t-x", "completed"); e._tl.req = None
assert job["req"]["run"]
e.runs.finish(job["req"]["run"], answer="Here is the MWC brief: ...")
while not e.proactive.empty(): e.proactive.get_nowait()
n = len(calls); before = list(e._main_history)
e._bg_done_notice(job, "Here is the MWC brief: long content", moved_on=True)
assert e._main_history == before, "the old result is not spliced into the live conversation"
spoken = e.proactive.get_nowait(); assert "MWC" not in spoken or "brief:" not in spoken
assert job["req"]["run"] in spoken and "long content" not in spoken, spoken
assert not [c for c in calls[n:] if c[0] == "workspace"], "no full-screen takeover"
assert any("EARLIER request" in x for x in e.notes_for_ai)
print("  ok: finished background work is a labelled notice with its ID, not part of the current answer")

# ---------- 6. per-run cancel, and the workflow view by ID ----------
j1 = {"req": {"run": "WF-AAAAAA"}, "cancel": threading.Event(), "text": "a", "started": time.time()}
j2 = {"req": {"run": "WF-BBBBBB"}, "cancel": threading.Event(), "text": "b", "started": time.time()}
for rid in ("WF-AAAAAA", "WF-BBBBBB"):
    e.store.run_new(rid, "T " + rid, "t", "", True, None)
e.jobs[:] = [j1, j2]
out, ok = e.cancel_run("WF-AAAAAA")
assert ok and j1["cancel"].is_set() and not j2["cancel"].is_set()
e.jobs[:] = []
assert e.view_intent("open task WF-BBBBBB")[0] == "run:WF-BBBBBB" and e.view_intent("cancel task wf-aaaaaa")[0] == "runcancel:WF-AAAAAA"
d = e.do_view("run:WF-BBBBBB"); assert e._ws_run == "WF-BBBBBB" and e._ws_workflow()["id"] == "WF-BBBBBB"
print("  ok: one run cancelled by ID, others untouched; runs reopen by ID")

# ---------- 7. app launch: resolution + verification ----------
info = AL.resolve("Calculator"); assert info and info["kind"] == "builtin" and info["target"] == "calc.exe"
seen = {"n": 0}
def wins():
    seen["n"] += 1
    return [("calculator", "applicationframehost")] if seen["n"] > 1 else []
out, ok, state = AL.launch("calculator", wait=1.5, windows=wins, starter=lambda i: None)
assert ok and state == "opened" and out == "Opened Calculator.", (out, state)
out, ok, state = AL.launch("calculator", wait=0.9, windows=lambda: [], starter=lambda i: None)
assert ok and state == "started_unverified" and "can't confirm" in out
out, ok, state = AL.launch("definitely not an app xyz", wait=0.5, windows=lambda: [], starter=lambda i: None)
assert not ok and state == "not_found"
def boom(i): raise OSError("nope")
out, ok, state = AL.launch("calculator", wait=0.5, windows=lambda: [], starter=boom)
assert not ok and state == "launch_failed"
assert AL._best("photoshop", ["Adobe Photoshop 2026", "Photoshop Uninstall", "Adobe Bridge"]) == 0
print("  ok: Calculator resolves as a built-in app; failed or unknown launches are never reported as success")

# ---------- 8. memory: logical ids + versions, no silent in-place claims, forget wipes history ----------
import knowledge as K
kdir = Path(tempfile.mkdtemp()); (kdir / "state").mkdir(); kp = kdir / "state" / "knowledge.db"
con = sqlite3.connect(str(kp))
con.executescript("""CREATE TABLE memories(id TEXT PRIMARY KEY, owner TEXT, category TEXT, field TEXT, content TEXT, source TEXT, scope TEXT,
    status TEXT, sensitivity TEXT, created REAL, updated REAL, approved_at REAL, expires REAL, supersedes TEXT, last_verified REAL);""")
con.execute("INSERT INTO memories VALUES('m-80c8b177','owner','brand',NULL,'Event posts use 10x10 red','owner','owner','superseded','normal',100,100,100,NULL,NULL,100)")
con.execute("INSERT INTO memories VALUES('m-8004c31f','owner','brand',NULL,'Event posts use the event brand colours; 10x10 red only in the logo','owner correction','owner','approved','normal',200,200,200,NULL,'m-80c8b177',200)")
con.execute("INSERT INTO memories VALUES('m-11111111','owner','profile','role','Creative designer (starter profile)','Spec 06 starter profile','owner','pending','normal',50,50,NULL,NULL,NULL,NULL)")
con.execute("INSERT INTO memories VALUES('m-22222222','owner','profile','city','Bangalore (starter profile)','Spec 06 starter profile','owner','pending','normal',50,50,NULL,NULL,NULL,NULL)")
con.commit(); con.close()
kn = K.Knowledge(kp)
assert kn.backup and kn.backup.exists(), "knowledge.db backed up before the versioning migration"
new, old = kn.get("m-8004c31f"), kn.get("m-80c8b177")
assert new["logical_id"] == old["logical_id"] == "L-80c8b177" and (old["version"], new["version"]) == (1, 2), (old, new)
assert new["created"] == 200 and old["created"] == 100, "no invented timestamps"
assert kn.get("L-80c8b177")["id"] == "m-8004c31f", "logical id resolves to the current version"
assert [v["version"] for v in kn.versions("L-80c8b177")] == [1, 2]
# pending starter-profile items stay pending; approving one never approves another
assert kn.get("m-11111111")["status"] == kn.get("m-22222222")["status"] == "pending"
kn.approve("m-11111111"); assert kn.get("m-22222222")["status"] == "pending"
kn.approve("m-11111111")
assert "Bangalore" not in kn.prompt_context("which city do I live in"), "pending proposals are never used"
# a brand rule is applied for a design task even when the words don't match, and is cited by its logical id
ctx = kn.prompt_context("review this LEARNTEC post", categories=("brand",))
assert "L-80c8b177 v2" in ctx and "event brand colours" in ctx and "10x10 red'" not in ctx
# correction -> new version of the same logical memory
nid, st = kn.correct("L-80c8b177", "Event posts use the event's brand colours; 10x10 red only in the logo and CTA")
assert st == "approved" and kn.get(nid)["logical_id"] == "L-80c8b177" and kn.get(nid)["version"] == 3 and kn.get("m-8004c31f")["status"] == "superseded"
# forget wipes every version's text
n = kn.delete("L-80c8b177"); assert n == 3
assert all(v["content"] == "" and v["status"] == "deleted" for v in kn.versions("m-80c8b177"))
assert not kn.search("event brand colours")
print("  ok: memory versions keep one logical id; pending stays pending; forget removes the whole history")

# engine-level: update_memory reports a new version, review_memory returns the records to the AI
mid, _ = e.kn.add_memory("Pre-event posts speak to overseas exhibitors", "brand", "owner", approved=True)
out, ok = e.run_tool("update_memory", {"id": mid, "content": "Pre-event posts speak to overseas exhibitors who need a local booth builder"})
r = json.loads(out); assert ok and r["version"] == 2 and r["previous_record"] == mid and "NEW version" in r["result"] and "not deleted" in r["result"], r
p1, _ = e.kn.add_memory("Prefers short captions", "preference", "suggested by Jarvis", approved=False)
p2, _ = e.kn.add_memory("Uses Plus Jakarta Sans for headlines", "brand", "suggested by Jarvis", approved=False)
out, ok = e.run_tool("review_memory", {"what": "pending"}); r = json.loads(out)
assert ok and r["counts"]["pending"] >= 2 and {x["record_id"] for x in r["items"]} >= {p1, p2} and all(x["content"] for x in r["items"]), r
e.memory_action("approve", p1); assert e.kn.get(p2)["status"] == "pending"
out, ok = e.run_tool("suggest_memory", {"content": "For LEARNTEC only, use the LEARNTEC green", "category": "brand", "relation": "scope_exception",
                                         "relates_to": e.kn.get(mid)["logical_id"]})
sx = json.loads(out); assert ok and sx["relation"] == "scope_exception" and "NOT active" in sx["status"]
assert e.kn.get(e.kn.get(mid)["logical_id"])["status"] == "approved", "a scope exception never replaces the general rule"
out, ok = e.run_tool("suggest_memory", {"content": "x y z rule", "relation": "correction"}); assert not ok
print("  ok: the AI gets real memory records and versions; one approval never approves another")

# ---------- 9. multi-page PDF: each page rendered separately, notes on their page, no double numbering ----------
pdf = jd.BASE / "designs" / "_t_learntec.pdf"; pdf.parent.mkdir(exist_ok=True)
pages = [Image.new("RGB", (600, 800), c) for c in ((200, 30, 30), (30, 160, 60), (30, 60, 200))]
pages[0].save(pdf, save_all=True, append_images=pages[1:])
try:
    out, ok = e.show_creative({"mode": "compare", "images": [{"path": str(pdf)}], "notes": [
        {"note": "1. 1. Headline too small", "page": 2, "x": 0.5, "y": 0.2, "classification": "estimated", "confidence": "medium"},
        {"note": "Logo off-brand", "page": 3, "x": 0.1, "y": 0.9, "classification": "weird"}]})
    d = ws()[-1]["data"]
    assert ok and d["mode"] == "review" and d["document"]["pages"] == 3 and len(d["images"]) == 3, (out, d.get("document"))
    assert len({im["src"] for im in d["images"]}) == 3 and [im["page"] for im in d["images"]] == [1, 2, 3], "three different pages, not the cover thrice"
    assert d["notes"][0]["note"] == "Headline too small" and d["notes"][0]["image"] == 1 and d["notes"][0]["page"] == 2
    assert d["notes"][1]["image"] == 2 and d["notes"][1]["classification"] == "unverified" and d["notes"][1]["uid"] == "A2"
    assert d["document"]["image_only"] is True and "image-only" in out
    out, ok = e.show_creative({"mode": "review", "images": [{"path": str(pdf), "page": 3}]}); d = ws()[-1]["data"]
    assert ok and d["images"][0]["page"] == 3 and not d["document"]
finally:
    pdf.unlink()
print("  ok: PDF pages render one by one (no repeated cover); notes map to their page; image-only PDFs are flagged")

# ---------- 10. Gmail rows keep subject/sender/time whatever order the server sends the parts; account states are specific ----------
import mail as M
HDR = b"From: Edwin <edwin@example.com>\r\nTo: me@example.com\r\nSubject: Booth renders\r\nDate: Fri, 11 Dec 2026 10:42:00 +0400\r\n\r\n"
class FakeIMAP:
    def uid(self, cmd, uid, what):
        return "OK", [(b"1 (UID 7 BODY[TEXT]<0> {12}", b"Hello ma'am."), (b" BODY[HEADER] {120}", HDR), b")"]
row = M.Gmail("me@example.com", "x")._fetch(FakeIMAP(), [b"7"])[0]
assert row["subject"] == "Booth renders" and row["from"].startswith("Edwin") and row["received"] and "Hello" in row["preview"], row
assert M.classify_error(OSError("[WinError -2147418111] Call was rejected by callee"))[0] == "temporarily_unavailable"
assert M.classify_error(Exception("(-2147024891, 'Access is denied.')"))[0] == "permission_unavailable"
assert M.classify_error(PermissionError("x"), "Gmail")[0] == "auth_required"
print("  ok: email headers parsed by section (no more '(no subject)'); account states say what is actually wrong")

# ---------- 11. battery: 0% on mains power is 'not reported', never a real 0% ----------
import workspaces_data as WD, types
psutil = __import__("psutil")
orig = psutil.sensors_battery
try:
    psutil.sensors_battery = lambda: types.SimpleNamespace(percent=0, power_plugged=True, secsleft=-2)
    b = WD.system(e)["battery"]; assert b["pct"] is None and b["state"] == "unreliable", b
    psutil.sensors_battery = lambda: types.SimpleNamespace(percent=64, power_plugged=False, secsleft=3600)
    t = WD.system(e); assert t["battery"]["pct"] == 64 and t["source"] and t["limitations"]
finally:
    psutil.sensors_battery = orig
print("  ok: diagnostics: unreadable battery isn't shown as 0%; source, time and limitations travel with the readings")

# ---------- 12. task boundaries: a restriction from one task isn't carried into the next ----------
e.notes_for_ai.clear(); e.session.focus("diagnostics", "x"); e._task_ended = False
e.route_task("research MWC exhibitors and make a brief")
assert any("NEW TASK BOUNDARY" in x for x in e.notes_for_ai), e.notes_for_ai
e.notes_for_ai.clear(); e.standby(explicit=True); e.route_task("open the calculator")
assert any("NEW TASK BOUNDARY" in x for x in e.notes_for_ai)
print("  ok: each new task starts with a boundary; earlier one-off restrictions don't carry over")
print("STABILISE TESTS PASSED")
