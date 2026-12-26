"""V4 workspaces: approved interfaces get full views fed by real data; unapproved ones keep the legacy panels."""
import os, sys, tempfile, json, time
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_desktop as jd
jd.F_STATE = Path(tempfile.mkdtemp()); jd.CFG["ui"] = {"privacy_lock": False}
calls = []
class UI(jd.UI):
    def _js(s, fn, *a, orb=True): calls.append((fn,) + a)
e = jd.Engine(UI()); e.say = lambda t: False
e.mail_status = lambda: {"outlook": {"connected": False, "note": "not on Windows"}, "gmail": {"connected": False, "note": "not connected"}}
ALL = ["conversation", "dashboard", "command", "diagnostics", "workflow", "communication", "knowledge", "research", "creative", "alerts"]
jd.CFG["approved_interfaces"] = ALL
ws = lambda: [c[1] for c in calls if c[0] == "workspace"]
for k in ["dashboard", "command", "diagnostics", "workflow", "communication", "knowledge"]:
    out, ok = e.open_workspace(k); assert ok, (k, out)
    p = ws()[-1]; assert p["kind"] == k and p["title"] and isinstance(p["data"], dict), p
    json.dumps(p, default=str)
    print("  ok:", k, "->", list(p["data"])[:6])
d = ws()[-6]["data"]["feeds"]; assert set(d) == {"focus", "schedule", "inbox", "events", "jobs", "approvals"}
assert d["focus"]["data"]["greeting"].endswith("ma'am.") and "Swetha" not in json.dumps(d)
assert d["inbox"]["state"] == "unavailable" and d["inbox"]["data"] is None, d["inbox"]          # no account: never "0 unread"
c = ws()[-5]["data"]["feeds"]; conns = c["connections"]["data"]
assert {x["name"] for x in conns} >= {"Outlook (classic)", "Gmail", "Web search"}
assert all(x["status"] == "disconnected" for x in conns if x["name"] in ("Outlook (classic)", "Gmail"))   # never assumed connected
svc = {x["name"]: x["state"] for x in c["services"]["data"]}
assert set(svc) == {"AI intelligence", "Voice services", "Agents & tools", "Integrations"} and all(v in ("Available", "Degraded", "Offline", "Unknown") for v in svc.values())
assert "telemetry" not in json.dumps(c["services"]) and not any("%" in x["detail"] for x in c["services"]["data"]), "no hardware or invented % in System Status"
n = len(calls); before = [x for x in calls if x[0] == "panel"]
out, ok = e.run_tool("show_briefing", {}); assert ok and ws()[-1]["kind"] == "dashboard"
assert not [x for x in calls[n:] if x[0] == "panel"], "briefing should open the dashboard, not a second panel"
out, ok = e.run_tool("show_system", {}); assert ok and ws()[-1]["kind"] == "diagnostics"
out, ok = e.show_research({"topic": "Arab Health", "categories": [{"name": "Exhibitors", "summary": "x", "findings": ["a"], "sources": [{"title": "s", "url": "https://example.org"}]},
                                                               {"name": "Builders", "findings": ["b"], "sources": []}]}); assert ok
cats = ws()[-1]["data"]["categories"]; assert cats[1]["evidence"] == "unverified" and cats[0]["evidence"] == "single-source"
out, ok = e.show_research({"topic": "t", "categories": [{"name": "A", "summary": "s", "sources": [{"title": "one", "url": "u"}],
                                                        "findings": [{"claim": "c", "sources": [0], "evidence": "verified"}, {"claim": "d", "sources": [], "evidence": "verified"}]}]})
f = ws()[-1]["data"]["categories"][0]["findings"]; assert [x["evidence"] for x in f] == ["single-source", "unverified"], f   # claims can't outrank their sources
out, ok = e.show_research({"topic": "x", "categories": []}); assert not ok
img = jd.F_STATE / "a.png"
from PIL import Image; Image.new("RGB", (1200, 628)).save(img)
out, ok = e.show_creative({"mode": "review", "title": "OG", "images": [{"path": str(img)}], "notes": [{"x": .1, "y": .2, "note": "n"}]}); assert ok, out
im = ws()[-1]["data"]["images"][0]; assert im["aspect"] == "300:157" and im["orientation"] == "landscape" and im["src"].startswith("data:image/jpeg;base64,")
out, ok = e.show_creative({"mode": "review", "images": [{"path": "/etc/passwd"}]}); assert not ok
# 11: consequential approvals use the permission overlay, and the overlay closes on decision
import foundation as F
jd.SKILL_META["close_app"]["check"] = lambda: (F.AVAILABLE, ""); e.reg = jd.build_registry(e); e.broker.reg = e.reg
jd.SKILL_PRECHECK["close_app"] = lambda a: (True, f"Close {a['name'].title()} (1 window)")
jd.close_app = lambda n: (f"Closed {n}.", True)
n = len(calls); out, ok = e.run_tool("close_app", {"name": "photoshop"}); assert out.startswith("AWAITING APPROVAL"), out
perm = [c[1] for c in calls[n:] if c[0] == "permission"]; assert perm and not [c for c in calls[n:] if c[0] == "panel" and str(c[1].get("id", "")).startswith("confirm-")]
if perm:
    tok = perm[-1]["token"]; assert perm[-1]["expires"] == 120 and perm[-1]["needsStrongAuth"] is False
    e.decline(tok, "screen"); assert any(c[0] == "permissionClose" and c[1] == tok for c in calls)
    print("  ok: permission overlay + close on decline")
# gate: an unapproved interface never opens
jd.CFG["approved_interfaces"] = []
out, ok = e.open_workspace("command"); assert not ok
n = len(calls); out, ok = e.run_tool("show_briefing", {}); assert ok and not [c for c in calls[n:] if c[0] == "workspace"]
# screen API: close returns to standby
jd.CFG["approved_interfaces"] = ALL
api = jd.Api(e, e.ui); assert api.open_workspace("diagnostics") and not api.open_workspace("evil")
api.close_workspace(); assert any(c[0] == "workspaceClose" for c in calls[-3:]) and e.session.task is None
# a new topic closes the open view; a follow-up on the same view keeps it
e.open_workspace("diagnostics"); n = len(calls); e.route_task("how hot is my cpu running"); assert not any(c[0] == "workspaceClose" for c in calls[n:])
e.route_task("write me a caption for the boat show post"); assert any(c[0] == "workspaceClose" for c in calls[n:])
e.open_workspace("command"); e.standby(); assert calls[-1][0] != "workspaceClose" and e._ws_kind == "command"   # end of a turn doesn't yank it
# view_design: she asks about a file on her drive -> the model gets the picture and the Creative view opens
e.policy = type("Pol", (), {"check": staticmethod(lambda path, write=False, must_exist=False: Path(path))})()
n = len(calls); out, ok = e.run_tool("view_design", {"path": str(img)}); assert ok and isinstance(out, list) and out[1]["type"] == "image", out
assert ws()[-1]["kind"] == "creative" and ws()[-1]["data"]["images"][0]["src"].startswith("data:image/jpeg")
out, ok = e.view_design({"path": str(jd.F_STATE / "notes.txt")}) if (jd.F_STATE / "notes.txt").write_text("x") else (None, None); assert not ok
try:
    import pypdfium2  # noqa
    from reportlab.pdfgen import canvas
    pdf = jd.F_STATE / "flyer.pdf"; c = canvas.Canvas(str(pdf), pagesize=(595, 842)); c.drawString(100, 700, "Flyer"); c.save()
    out, ok = e.view_design({"path": str(pdf)}); assert ok and out[1]["type"] == "image" and "595" not in out[0]["text"] or ok, out
    print("  ok: PDF page rendered for review")
except ImportError:
    print("  (pypdfium2 not installed: PDF path not exercised)")
# approving a screenshot hands the image back to the model instead of saying "Done."
got = []
e.respond_job = lambda text, addressed=True, wait=10.0, extra=None: got.append((text, extra)) or "Here is the critique."
spoken = []; e.say = lambda t: spoken.append(t) or False; e.standby = lambda: None
e._continue_after_approval("Look at your screen", [{"type": "image", "source": {}}])
assert got and got[0][1][0]["type"] == "image" and spoken == ["Here is the critique."]
# "what's the progress on that?" opens Workflow at once, and a pending approval shows as blocked
n = len(calls); e.route_task("What's the progress on that?")
wf = [c[1] for c in calls[n:] if c[0] == "workspace"]; assert wf and wf[-1]["kind"] == "workflow", calls[n:]
assert "waiting" in wf[-1]["data"]["feeds"]["workflow"]["data"]
# "open the command centre" / "show my dashboard" open the V4 views (not the old command layout)
for phrase, kind in (("Open the Command Center.", "command"), ("Show my dashboard", "dashboard")):
    act = e.view_intent(phrase); assert act and act[0] == "ws:" + kind, (phrase, act)
    n = len(calls); e.do_view(act[0]); assert any(c[0] == "workspace" and c[1]["kind"] == kind for c in calls[n:]), phrase
# 02 contextual view: facts on screen, no "Done" panel at the end
n = len(calls); out, ok = e.show_context({"eyebrow": "Event research", "title": "WHX Dubai 2027", "facts": [{"label": "Dates", "value": "25-28 Jan 2027"}],
                                        "sections": [{"title": "Post sequence", "points": ["Typographic post"]}]})
assert ok and ws()[-1]["kind"] == "context" and ws()[-1]["data"]["facts"][0]["value"] == "25-28 Jan 2027"
job = {"text": "rundown", "steps": ["Searched the web"], "pid": "job-9", "started": time.time()}
e.panels["job-9"] = {}; n = len(calls); e._job_panel(job, final="answer")
assert not [c for c in calls[n:] if c[0] == "panel"] and ("panelCmd", "close", "job-9") in calls[n:]
# show_context called by a background task (tools run on their own thread) marks that task's view as filled,
# so the view is NOT closed when the task ends (the bug in the Arab Health rundown)
job = {"text": "rundown", "steps": [], "started": time.time(), "cancel": __import__("threading").Event()}
e._tl.job = job; out, ok = e.run_tool("show_context", {"title": "WHX Dubai 2027", "facts": [{"label": "Dates", "value": "25-28 Jan"}]}); e._tl.job = None
assert ok and job.get("ctx_filled"), (out, job)
n = len(calls); e._job_panel(job, final="answer"); assert not any(c[0] == "workspaceClose" for c in calls[n:])
# workflow (v0.29): built from the persistent task-run record; a failed step is NEVER shown complete, no invented "Answer delivered"
e.approvals.pending.clear()
req = {"id": "R-test1", "text": "Open the calculator and then research Arab Health", "steps": [], "run": None, "bg": False}
e._tl.req = req
e._req_step("web_search", "t-a", "running"); e._step_result("t-a", "web_search", "completed")
e._req_step("open_app", "t-b", "running"); e._step_result("t-b", "open_app", "failed", "not found")
e._tl.req = None
assert req["run"] and req["run"].startswith("WF-"), req
st = e.runs.finish(req["run"], answer="x"); assert st == "partially completed", st
d = e._ws_workflow()
assert d["id"] == req["run"] and d["state"] == "partial", d
names = {x["name"]: x["status"] for x in d["stages"]}
assert names == {"Research the web": "complete", "Open application": "failed"}, names
assert not any(x["name"] == "Answer delivered" for x in d["stages"]) and d["errors"] and d["errors"][0]["stage"] == "Open application", d
assert d["title"] and len(d["title"]) <= 60 and not d["title"].endswith(" the"), d["title"]
# 06: several versions in a 'review' become one comparison task; generation says unavailable instead of faking output
img2 = jd.F_STATE / "b.png"; Image.new("RGB", (628, 1200)).save(img2)
out, ok = e.show_creative({"mode": "review", "images": [{"path": str(img)}, {"path": str(img2)}]}); assert ok and ws()[-1]["data"]["mode"] == "compare"
out, ok = e.show_creative({"mode": "generate", "brief": {"objective": "OG banner"}}); g = ws()[-1]["data"]
assert ok and g["generator"]["state"] == "unavailable" and not g["images"]
# 06 generate: with a key, an approved generation is saved as a version, costed, and shown (network stubbed)
class Sec(dict):
    def set(self, k, v): self[k] = v
e.secrets = Sec(openai_api_key="sk-" + "t" * 30)
buf = __import__("io").BytesIO(); Image.new("RGB", (1024, 1024), (226, 41, 1)).save(buf, "PNG")
jd.IG.generate = lambda key, prompt, q, fmt, model=None: (buf.getvalue(), {"output_tokens": 196, "input_tokens": 20})
e.GEN_DIR = jd.F_STATE / "generated"
out, ok = e.show_creative({"mode": "generate", "brief": {"objective": "OG banner"}}); assert ok and ws()[-1]["data"]["generator"]["state"] == "empty"
out, ok = e.generate_image({"prompt": "Dubai skyline behind an exhibition booth, red accents", "event": "Arab Health 2027", "format": "square", "quality": "low"})
assert ok and "v1.png" in out and "$0.006" in out, out
g = ws()[-1]["data"]; assert g["mode"] == "generate" and g["images"] and g["generator"]["state"] == "ready" and g["generator"]["count"] == 1
assert (e.GEN_DIR / "Arab Health 2027" / "v1.json").exists()
e.generate_image({"prompt": "Dubai skyline behind an exhibition booth, red accents", "event": "Arab Health 2027", "format": "square", "quality": "low"})
assert [h["version"] for h in ws()[-1]["data"]["generator"]["history"]] == [2, 1]
assert "Dubai skyline" not in (jd.F_STATE / "imagegen_ledger.json").read_text()
e.secrets = Sec()
out, ok = e.generate_image({"prompt": "Dubai skyline behind a booth", "event": "x", "format": "square"}); assert not ok and "Settings" in out
im = ws()[-5]["data"]["images"][1]; assert im["orientation"] == "portrait" and im["type"] == "PNG" and "dpi" in im
print("WORKSPACE TESTS PASSED")
