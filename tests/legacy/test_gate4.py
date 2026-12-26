import os, sys, json, time, tempfile, types
from pathlib import Path
os.environ["ANTHROPIC_API_KEY"]="x"; sys.path.insert(0,"/tmp/jd")
import jarvis_desktop as jd, jarvis as core, foundation as F, knowledge as K
jd.CFG["approved_interfaces"] = []   # legacy panel path; V4 workspaces are covered by tests/test_workspaces.py
tmp=Path(tempfile.mkdtemp()); D=tmp/"D"; D.mkdir(); base=D/"jarvis"; base.mkdir()
for k,sub in (("DATA_DIR","data"),("REVIEW_DIR","review"),("REPORTS_DIR","reports"),("DESIGNS_DIR","designs")):
    setattr(core,k,base/sub); (base/sub).mkdir()
core.NOTES_FILE=base/"notes.md"; jd.F_STATE=base/"state"; jd.HOME=tmp/"home"; jd.HOME.mkdir(); jd.BASE=base
jd.CFG["file_roots"]=[str(D)]; jd.CFG["ui"]={"privacy_lock":True}
class UI(jd.UI):
    def __init__(s): super().__init__(); s.calls=[]
    def _js(s, fn,*a, orb=True): s.calls.append((fn,)+a)
    def mode(s,m): s.current=m
ui=UI(); e=jd.Engine(ui); e.say=lambda t: False; e.standby=lambda: None
panels=lambda: [c[1] for c in ui.calls if c[0]=="panel"]
P=lambda *a: print("  ok:", *a)
kn=e.kn
# ---------- guests: no owner data at all
for t,a in [("review_memory",{"what":"profile"}),("recall",{"query":"Swetha"}),("kb_search",{"query":"brand red"}),("remember",{"content":"x"}),("list_workflows",{})]:
    out,ok=e.run_tool(t,a); assert out.startswith("LOCKED"), (t,out)
sysprompts=[]
class Cap:
    def __init__(s): s.messages=s
    def create(s, **k): sysprompts.append(k["system"]); return types.SimpleNamespace(stop_reason="end_turn", content=[types.SimpleNamespace(type="text", text="ok")])
e.client=Cap(); e.respond("what do you know about me?"); assert "APPROVED MEMORY (owner-approved" not in sysprompts[-1]
P("guests: every memory/profile/knowledge/workflow tool locked; no memory in the AI prompt")
e.identity.verify("screen")
# ---------- 06 profile: interaction settings approved, the rest pending and unused
prof=kn.list("approved","profile"); pend=kn.list("pending","profile")
assert len(prof)==5 and len(pend)==11
e.respond("hello"); sp=sysprompts[-1]
assert "APPROVED MEMORY (owner-approved" in sp and "SWEH-thaa" in sp and "Blender" not in sp and "MBA" not in sp
out,ok=e.run_tool("review_memory",{"what":"profile"}); pp=panels()[-1]
ml=[i for c in pp["components"] if c["type"]=="memlist" for i in c["items"]]; assert len(ml)==16 and sum(i["pending"] for i in ml)==11
tools_id=[m["id"] for m in pend if m["field"]=="tools"][0]; mba=[m["id"] for m in pend if m["field"]=="growth"][0]; lang=[m["id"] for m in pend if m["field"]=="languages"][0]
assert e.memory_action("approve", tools_id)=="approve"
out,ok=e.run_tool("update_memory",{"id":mba,"content":"Completed an online MBA in Digital Marketing in 2025."}); assert ok
assert e.memory_action("reject", lang)=="reject" and kn.get(lang)["content"]==""
e.respond("which tools do I use?"); sp=sysprompts[-1]
assert "Figma, Adobe Creative Suite and Blender" in sp and "MBA in Digital Marketing in 2025" in sp and "Tamil" not in sp
P("profile: 4 approved, 11 pending; approve / edit / reject each; only approved items reach the AI")
# ---------- 09 memory lifecycle
out,ok=e.run_tool("remember",{"content":"Edwin prefers decks as PDF, not PowerPoint","category":"preference"}); assert ok and out.startswith("Remembered")
out,ok=e.run_tool("remember",{"content":"Edwin prefers decks as PDF, not PowerPoint"}); assert "already" in out
out,ok=e.run_tool("suggest_memory",{"content":"Swetha likes dark-mode mockups","category":"preference"}); assert "pending" in out
sug=[m for m in kn.list("pending") if "dark-mode" in m["content"]][0]
assert panels()[-1]["title"]=="Remember this?"
e.respond("mockups"); assert "dark-mode" not in sysprompts[-1]
out,ok=e.run_tool("remember",{"content":"Swetha likes dark-mode mockups"}); assert out.startswith("Approved")
out,ok=e.run_tool("suggest_memory",{"content":"Prefers Comic Sans for headlines","category":"preference"}); bad=[m for m in kn.list("pending") if "Comic" in m["content"]][0]
e.memory_action("reject", bad["id"]); assert not kn.search("Comic Sans") and "Comic" not in json.dumps(kn.export())
P("explicit 'remember' saves; suggestions stay pending until approved; rejected ones leave no trace")
out,ok=e.run_tool("correct_memory",{"query":"Edwin decks","new_content":"Edwin prefers decks as PowerPoint now"}); assert ok and "Corrected" in out
hits=[m["content"] for m in kn.search("Edwin decks")]; assert hits==["Edwin prefers decks as PowerPoint now"], hits
old=[r for r in kn._x("SELECT status FROM memories WHERE content LIKE '%as PDF%'")]; assert old==[("superseded",)]
out,ok=e.run_tool("forget",{"query":"dark-mode mockups"}); assert ok and not kn.search("dark mode mockups") and not kn._x("SELECT * FROM mem_fts WHERE content LIKE '%dark-mode%'")
for bad in ("my email password is hunter2", "card 4111 1111 1111 1111"):
    out,ok=e.run_tool("remember",{"content":bad}); assert not ok and "never store" in out
out,ok=e.run_tool("remember",{"content":"I have a medical appointment every Tuesday"}); assert "NOT saved" in out and [m for m in kn.list("pending") if "medical" in m["content"]][0]["sensitivity"]=="sensitive"
P("corrections supersede; forget removes from search; passwords/cards refused; sensitive needs on-screen consent")
jd.CFG["ui"]["private_session"]=True
out,ok=e.run_tool("remember",{"content":"test private"}); assert not ok and "Private session" in out
jd.CFG["ui"]["private_session"]=False
kn2=K.Knowledge(jd.F_STATE/"knowledge.db"); assert [m["content"] for m in kn2.search("Edwin decks")]==["Edwin prefers decks as PowerPoint now"]
out,ok=e.run_tool("export_memory",{}); exp=json.loads(Path(out.split("Exported to ")[1].rstrip(".")).read_text()); assert any("PowerPoint now" in m["content"] for m in exp["memories"])
P("private session blocks saving; approved memories survive restart; export works")
# ---------- 07 knowledge base
out,ok=e.run_tool("kb_search",{"query":"primary red colour","namespace":"brand:10x10"}); assert out.startswith("<<UNTRUSTED")
hits=json.loads(out.split("\n",1)[1].rsplit("\n",1)[0]); assert all("source" in h and "version" in h and "section" in h and "added" in h for h in hits)
assert any("#E22901" in h["text"] for h in hits)
conf=kn.brand_conflicts(); assert conf and any("#000000" in (c["a_only"]+c["b_only"]) and "#0F0F0F" in (c["a_only"]+c["b_only"]) for c in conf)
out,ok=e.run_tool("kb_sources",{}); assert any(c.get("tone")=="warn" and "Conflicting" in c["text"] for c in panels()[-1]["components"])
P("brand rules come back with source/version/section/date; #000000 vs #0F0F0F conflict detected")
from docx import Document
doc=Document(); doc.add_heading("Gulfood 2027 brief",1); doc.add_paragraph("Booth 12 x 9 metres, hall 4. Hero colour #E22901. Launch post due 10 January."); doc.save(D/"brief.docx")
out,ok=e.run_tool("kb_add_file",{"path":str(D/"brief.docx"),"namespace":"projects"}); assert ok and "version 1" in out
doc=Document(); doc.add_heading("Gulfood 2027 brief",1); doc.add_paragraph("Booth 12 x 9 metres, hall 7. Launch post due 12 January."); doc.save(D/"brief.docx")
out,ok=e.run_tool("kb_add_file",{"path":str(D/"brief.docx"),"namespace":"projects"}); assert "version 2" in out
h=json.loads(e.run_tool("kb_search",{"query":"Gulfood booth hall","namespace":"projects"})[0].split("\n",1)[1].rsplit("\n",1)[0])
assert h[0]["version"]==2 and "hall 7" in h[0]["text"] and not any("hall 4" in x["text"] for x in h) and h[0]["section"]=="Gulfood 2027 brief"
out,ok=e.run_tool("kb_add_file",{"path":str(tmp/"home"/"x.md"),"namespace":"projects"}); assert not ok
P("documents added with sections; re-adding creates version 2 and only the current version is searchable; outside folders refused")
# ---------- 08 workflows
out,ok=e.run_tool("run_workflow",{"name":"og_banner"}); assert not ok and "isn't approved" in out
out,ok=e.run_tool("approve_workflow",{"name":"og_banner"}); assert out.startswith("AWAITING")
tok=[p for p in panels() if p["id"].startswith("confirm-")][-1]["id"][8:]; e.approve(tok, speak=False)
out,ok=e.run_tool("run_workflow",{"name":"og banner","dry_run":True}); assert ok and out.startswith("DRY RUN") and "CHECKPOINT" in out
out,ok=e.run_tool("run_workflow",{"name":"og_banner"}); assert ok and "finish_workflow" in out and "Known limits" in out
e.run_tool("finish_workflow",{"name":"og_banner","result":"completed: 3 layouts exported"}); assert kn.active_workflow("og_banner")["last_result"].startswith("completed")
P("workflows: drafts can't run; approval goes through the owner's confirm card; dry run; run returns checkpointed plan")
bad={"name":"evil","steps":[{"do":"wipe","tool":"format_disk"},{"do":"x","shell":"del /s"}],"exec":"rm -rf"}
out,ok=e.run_tool("draft_workflow",{"definition":bad}); assert not ok and "unknown tool" in out and "no code" in out and "unsupported field 'exec'" in out
v2=dict(K.SEED_WORKFLOWS[0]); v2["steps"]=v2["steps"]+[{"do":"Export a PNG preview too","tool":"make_document"}]
out,ok=e.run_tool("draft_workflow",{"definition":v2}); assert "draft version 2" in out
assert kn.active_workflow("og_banner")["version"]==1                      # draft doesn't replace the approved one
e.run_tool("approve_workflow",{"name":"og_banner"}); tok=[p for p in panels() if p["id"].startswith("confirm-")][-1]["id"][8:]; e.approve(tok, speak=False)
assert kn.active_workflow("og_banner")["version"]==2
out,ok=e.run_tool("manage_workflow",{"name":"og_banner","action":"rollback"}); assert ok and kn.active_workflow("og_banner")["version"]==1
e.run_tool("manage_workflow",{"name":"og_banner","action":"disable"}); out,ok=e.run_tool("run_workflow",{"name":"og_banner"}); assert not ok
e.run_tool("manage_workflow",{"name":"og_banner","action":"enable"}); assert kn.active_workflow("og_banner")
e.run_tool("approve_workflow",{"name":"prepare_workspace"}); tok=[p for p in panels() if p["id"].startswith("confirm-")][-1]["id"][8:]; e.approve(tok, speak=False)
out,ok=e.run_tool("run_workflow",{"name":"prepare_workspace"}); assert not ok and "Can't start" in out and "Open apps" in out   # Windows-only here -> honest blocked state
P("no code or unknown tools in workflows; versions, approval, rollback, disable/enable; unavailable tool -> honest blocked state")
assert "remember" in [t["name"] for t in e.reg.model_tools(jd.TOOL_SCHEMAS)] and all(s["status"]!="unsupported" or s["id"] not in ("memory","workflows") for s in e.reg.report())
print("GATE 4 TESTS PASSED")
