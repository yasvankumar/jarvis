import os, sys, json, time, datetime as dt, tempfile
from pathlib import Path
os.environ["ANTHROPIC_API_KEY"]="x"; sys.path.insert(0,"/tmp/jd")
import jarvis_desktop as jd, jarvis as core, panels as P
jd.CFG["approved_interfaces"] = []   # legacy panel path; V4 workspaces are covered by tests/test_workspaces.py
tmp=Path(tempfile.mkdtemp()); core.DATA_DIR=tmp/"data"; core.DATA_DIR.mkdir(); core.REVIEW_DIR=tmp/"review"; core.REVIEW_DIR.mkdir()
core.NOTES_FILE=tmp/"notes.md"; core.NOTES_FILE.write_text("- [ ] Finish Arab Health post  (24 Nov)\n- [ ] Export banners  (25 Nov)\n")
jd.HOME=tmp; jd.BASE=tmp
class UI(jd.UI):
    def __init__(s): super().__init__(); s.calls=[]
    def _js(s, fn,*a, orb=True): s.calls.append((fn,)+a)
    def mode(s,m): s.calls.append(("MODE",m)); s.current = m if m!="back" else "immersive"
ui=UI(); e=jd.Engine(ui); jd.CFG["ui"]={"privacy_lock":True,"auto_switch":True}
panels=lambda: [c[1] for c in ui.calls if c[0]=="panel"]
# 1 locked by default: private tool blocked, lock panel shown, nothing private leaked
e.last_request="what do I need to finish today"
out,ok=e.run_tool("show_tasks",{}); assert out.startswith("LOCKED") and "Arab" not in out; assert panels()[-1]["id"]=="lock"
out,ok=e.run_tool("find_files",{"query":"x"}); assert out.startswith("LOCKED")
# 2 unlock re-runs the pending request
ran=[]; e.text_command=lambda t,a=None: ran.append(t); e.unlock(); assert ran==["what do I need to finish today"] and "lock" not in e.panels
out,ok=e.run_tool("show_tasks",{}); assert "Arab Health" in out; p=panels()[-1]; assert p["kind"]=="tasks" and p["components"][0]["items"][0]["note"]==0
# 3 briefing: two panels, honest about calendar
out,ok=e.run_tool("show_briefing",{}); ks=[x["kind"] for x in panels()[-2:]]; assert ks==["briefing","tasks"], ks
assert json.loads(out)["not_connected"]
# 4 schedule tomorrow from real reminders
e.reminders=[(dt.datetime.now().replace(hour=9,minute=0)+dt.timedelta(days=1),"Send deck")]
out,ok=e.run_tool("show_schedule",{"day":"tomorrow"}); assert "Send deck" in out and json.loads(out)["calendar_connected"] is False
# 5 events: not set up -> no invention; then with a file
out,ok=e.run_tool("show_events",{}); assert "NOT SET UP" in out and out.startswith("<<UNTRUSTED")
(core.DATA_DIR/"events.csv").write_text("Event,Dates,Location\nArab Health,26-29 Jan 2027,Dubai\n")
out,ok=e.run_tool("show_events",{}); assert "Arab Health" in out and panels()[-1]["components"][0]["type"]=="table"
# 6 email not connected
out,ok=e.run_tool("check_email",{}); assert "outlook" in out and "gmail" in out  # v0.16: real connection status
# 7 system: genuine readings only
out,ok=e.run_tool("show_system",{}); assert "Memory" in out; print("system:",out)
# 8 show_panel validation: junk/markup never passes through
out,ok=e.run_tool("show_panel",{"kind":"info","title":"<b>x</b>","components":[{"type":"html","html":"<script>alert(1)</script>"},{"type":"list","items":["a","<img onerror=1>"]},{"type":"sources","items":[{"title":"bad","url":"javascript:alert(1)"},{"title":"ok","url":"https://example.com"}]},{"type":"actions","items":[{"label":"Run","do":"rm -rf"},{"label":"Brief me","say":"Brief me"}]}]})
p=panels()[-1]; types=[c["type"] for c in p["components"]]; assert types==["list","sources","actions"], types
assert p["components"][1]["items"]==[{"title":"ok","url":"https://example.com"}] and p["components"][2]["items"]==[{"label":"Brief me","say":"Brief me"}]
out,ok=e.run_tool("show_panel",{"kind":"info","title":"x","components":[{"type":"files","items":["/etc/passwd"]}]}); assert out.startswith("Nothing valid")
# 9 workspace from orb -> immersive; small from orb -> compact
ui.current="orb"; e.run_tool("show_panel",{"kind":"research","title":"R","size":"workspace","components":[{"type":"text","text":"t"}]}); assert ("MODE","immersive") in ui.calls and panels()[-1]["side"]=="workspace"
ui.current="orb"; e.run_tool("show_panel",{"kind":"info","title":"S","components":[{"type":"text","text":"t"}]}); assert ui.calls[-2]==("MODE","compact")
# 10 voice navigation + registry
e.panel_closed("research-1") if "research-1" in e.panels else None
n=len(e.panels); ack=e.do_view("panel:close:last"); assert ack is None and ui.calls[-1]==("panelCmd","close","last")
e.panel_closed(list(e.panels)[-1]); assert len(e.panels)==n-1
e.do_view("panel:pin:tasks"); assert e.panels["tasks"]["pinned"]
e.do_view("panel:clear:all"); assert list(e.panels)==["tasks"], list(e.panels)
ack=e.do_view("panel:previous:last"); assert ack is None and panels()[-1]["id"]!="tasks"
# fall-through when nothing on screen
e.panels.clear(); assert e.view_intent("open that") is None and e.view_intent("close this") is None
assert e.view_intent("show me the previous result")[0]=="panel:previous:last"
assert e.do_view("panel:back:last") is None and ui.calls[-1]==("MODE","back")
# 11 design: preview first, feedback keeps the image
from PIL import Image; Image.new("RGB",(400,400),"red").save(core.REVIEW_DIR/"post.png")
e.design_preview(); p=panels()[-1]; assert p["kind"]=="design" and p["components"][0]["type"]=="gallery" and p["components"][0]["images"][0]["src"].startswith("data:image/jpeg")
e.run_tool("show_panel",{"kind":"design","title":"Design review","components":[{"type":"list","items":["Bigger headline"]}]})
p=panels()[-1]; assert [c["type"] for c in p["components"]]==["gallery","list"] and p["side"]=="workspace"
# 12 reminder notification
jd.CFG["ui"]["notify"]=True; e.fire_reminder("Call Edwin"); p=panels()[-1]; assert p["kind"]=="reminder" and p["components"][1]["items"][0]["say"].startswith("Remind me again")
# 13 privacy toggle off -> no lock
jd.CFG["ui"]["privacy_lock"]=False; e.unlocked_until=0; out,_=e.run_tool("show_tasks",{}); assert not out.startswith("LOCKED")
# 14 ticking a task refreshes the open checklist
e.panels["tasks"]={"id":"tasks","kind":"tasks"}; before=len(panels()); e.complete_note(0); assert len(panels())==before+1 and "Arab" not in json.dumps(panels()[-1])
print("CONTEXT TESTS PASSED")
