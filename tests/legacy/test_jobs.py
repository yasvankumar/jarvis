import os, sys, time, threading
from types import SimpleNamespace as NS
os.environ["ANTHROPIC_API_KEY"]="x"; sys.path.insert(0,"/tmp/jd")
import jarvis_desktop as jd
jd.CFG["approved_interfaces"] = []   # legacy panel path; the 02 contextual view is covered by tests/test_workspaces.py
class UI(jd.UI):
    def __init__(s): super().__init__(); s.states=[]
    def _js(s,fn,*a,orb=True):
        if fn=="state": s.states.append(a[0])
e=jd.Engine(UI())
B=lambda t,**k: NS(type=t,**k)
delay={"v":0}
seen=[]
def create(**k):
    # prompt caching sends the newest message as one cached text block; read it back as plain text
    k["messages"]=[{**m,"content":m["content"][0]["text"]} if isinstance(m["content"],list) and len(m["content"])==1 and isinstance(m["content"][0],dict) and m["content"][0].get("type")=="text" else m for m in k["messages"]]
    q=[m["content"] for m in k["messages"] if m["role"]=="user" and isinstance(m["content"],str)][-1]
    q=__import__("re").sub(r"\[Since your last reply:.*?\]", "", q)   # v0.29: system notes ("background task … finished") aren't her words
    seen.append([m["content"] if isinstance(m["content"],str) else "…" for m in k["messages"]])
    if "calendar" in q and not any(isinstance(m["content"],list) for m in k["messages"]):
        time.sleep(delay["v"]); return NS(stop_reason="tool_use", content=[B("tool_use",id="t1",name="find_files",input={"query":"report"})])
    if "calendar" in q:
        time.sleep(delay["v"]); return NS(stop_reason="end_turn", content=[B("text",text="Your December to March calendar is saved in Documents.")])
    if "time" in q: return NS(stop_reason="end_turn", content=[B("text",text="It's nine.")])
    return NS(stop_reason="end_turn", content=[B("text",text="[ignore]")])
e.client=NS(messages=NS(create=create)); e.reg=NS(model_tools=lambda t: [])
tool_threads=[]
def run_tool(n,a): tool_threads.append(threading.current_thread().name); return ("found 3", True)
e.run_tool=run_tool; e.identity=NS(role=lambda: "owner"); e.kn=NS(prompt_context=lambda t: "")
# quick answer stays in the foreground
assert e.respond_job("what's the time") == "It's nine."
assert len(e.history)==2 and e.history[1]["content"]=="It's nine."
# slow task moves to background
delay["v"]=0.6
assert e.respond_job("make a content calendar", wait=0.3) is None and len(e.jobs)==1
assert "content calendar" in e.jobs_summary()
# meanwhile: a new question is answered, and you toggling the mic / stop doesn't kill the job
e.cancel=True; time.sleep(0.2); e.cancel=False          # mic off / stop pressed while it works
assert e.respond_job("what's the time now") == "It's nine."
spoken=[]; e.proactive=NS(put=lambda t: spoken.append(t))
for _ in range(50):
    if not e.jobs: break
    time.sleep(0.1)
# v0.29 (UAT context bleed): she has asked something else since, so the finished job is a short notice with its ID; its
# answer is NOT spliced into the live conversation (it is stored with the task run and fetched by ID if she asks)
assert not e.jobs and spoken and "finished" in spoken[0] and "WF-" in spoken[0] and "calendar is saved" not in spoken[0], spoken
hist=[m["content"] for m in e.history if isinstance(m["content"],str)]
assert not any("calendar is saved" in h for h in hist), hist
rid = spoken[0].split("open task ")[1].split("”")[0]
assert "calendar is saved" in (e.store.run(rid)["result"] or "") and e.store.run(rid)["background"] == 1
assert any("EARLIER request" in n for n in e.notes_for_ai)
assert all(not isinstance(m["content"],list) for m in e.history)       # background tool steps stay out of the main chat
# background job doesn't flip the orb
n=len(e.ui.states); delay["v"]=0.5
assert e.respond_job("another calendar please", wait=0.05) is None
time.sleep(1.5); assert "executing" not in e.ui.states[n:], e.ui.states[n:]
# cancel
delay["v"]=1.0; spoken.clear()
assert e.respond_job("big calendar job", wait=0.05) is None
assert "Stopped" in e.do_view("jobs_cancel"); time.sleep(2.5)
assert not spoken, spoken
# ignored follow-up never joins the history
k=len(e.history); assert e.respond_job("hmm what", addressed=False).startswith("[ignore"); assert len(e.history)==k
for t,a in [("what are you working on","jobs"),("cancel the background task","jobs_cancel")]:
    assert e.view_intent(t)[0]==a

# ---- working panel ----
panels=[]; e._place=lambda p: panels.append(p) or p
spoken=[]; e.proactive=NS(put=lambda t: spoken.append(t))
delay["v"]=0.4
assert e.respond_job("make a content calendar for Q1", wait=0.1) is None
for _ in range(40):
    if not e.jobs: break
    time.sleep(0.1)
ids={p["id"] for p in panels}; assert len(ids)==1, ids
assert panels[0]["title"]=="Working on it" and any(c["type"]=="progress" for c in panels[0]["components"])
assert not [p for p in panels if p["title"]=="Done"], "no Done panel: the answer is spoken; the working panel closes"
assert "Find files: report" in str(panels), panels
# quick single-tool answer: no panel
panels.clear(); assert e.respond_job("what's the time") == "It's nine." and not panels
print("  ok: working panel appears, lists steps, updates in place, closes at the end")
print("BACKGROUND JOB TESTS PASSED")
