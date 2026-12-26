"""Headless render of every V4 workspace with sample payloads (shape = what jarvis_desktop.py sends).
Screens go to /tmp/wsr; the script fails on any JS error or on content that spills out of its panel."""
import asyncio, json, os, sys
from pathlib import Path
from playwright.async_api import async_playwright
HERE = Path(__file__).resolve().parent
UI = Path(os.environ.get("JARVIS_UI", HERE.parent / "ui" / "desktop.html"))
OUT = Path(os.environ.get("WSR_OUT", "/tmp/wsr")); OUT.mkdir(exist_ok=True)
ST = {"assistant": "Available", "mic": "Active", "speaker": "Voice ID not set up"}
SYS = {"available": True, "cpu": 23.5, "cores": 8, "cpu_history": [12, 18, 25, 31, 22, 19, 27, 40, 33, 24, 21, 23], "ram_pct": 61, "ram_used_gb": 9.7,
       "ram_total_gb": 15.8, "gpu": None, "cpu_temp": None, "disks": [{"name": "C:", "used_pct": 72, "free_gb": 131.2, "total_gb": 475},
       {"name": "D:", "used_pct": 41, "free_gb": 550.0, "total_gb": 931}, {"name": "E:", "used_pct": 88, "free_gb": 55.1, "total_gb": 466}],
       "battery": {"pct": 84, "plugged": True}, "net_sent_mb": 412, "net_recv_mb": 3120,
       "processes": [{"name": "chrome.exe", "mb": 2210}, {"name": "Photoshop.exe", "mb": 1880}, {"name": "python.exe", "mb": 940}, {"name": "msedgewebview2.exe", "mb": 610}, {"name": "OUTLOOK.EXE", "mb": 380}], "uptime_h": 6.2}
JOBS = [{"text": "Research exhibitors for Arab Health 2027 and summarise the top 10", "minutes": 3, "steps": ["Searching the web", "Reading 4 pages", "Comparing booth builders"], "status": "running"}]
DONE = [{"text": "Find the Dubai Boat Show artwork on D:", "minutes_ago": 14, "status": "complete"}]
INBOX = {"messages": [{"id": "outlook:1", "from": "Edwin", "subject": "Booth renders for GITEX – final round", "received": "Today 10:42", "account": "outlook"},
                      {"id": "outlook:2", "from": "Deepali", "subject": "Content calendar review", "received": "Today 09:15", "account": "outlook"}], "notes": [], "connected": ["outlook"]}
AG = {"days": [{"label": "Today", "date": "27 Nov", "events": [{"time": "11:00", "end": "11:30", "title": "Design sync", "location": "Teams"}],
                "reminders": [{"time": "4:30 PM", "title": "Send the boat show banners"}]},
               {"label": "Tomorrow", "date": "28 Nov", "events": [], "reminders": []},
               {"label": "Saturday", "date": "29 Nov", "events": [{"time": "All day", "end": "", "title": "Weekend", "location": ""}], "reminders": []}], "calendar_connected": True}
KN = {"approved": 18, "pending": [{"id": "m-1a2b3c4d", "content": "Prefers British spelling in captions", "category": "preference", "source": "chat"}], "pending_count": 1,
      "categories": {"preference": [{"id": "m-1", "content": "Address her as ma'am", "source": "owner"}, {"id": "m-2", "content": "Voice-first replies", "source": "owner"}],
                     "work": [{"id": "m-3", "content": "Creative designer and social lead at 10x10 Booths", "source": "owner"}]},
      "category_counts": {"preference": 2, "work": 1}, "sources": [{"namespace": "brand", "source": "Brand Guidelines.pdf", "version": 1, "chunks": 42, "ingested": 0, "status": "ok"}],
      "workflows": [{"name": "Monthly performance review", "version": 2, "status": "approved", "steps": 6}]}
CONN = [{"name": "Outlook (classic)", "status": "available", "note": ""}, {"name": "Gmail", "status": "disconnected", "note": "add it in Settings"},
        {"name": "Web search", "status": "available", "note": ""}, {"name": "Files on D: and E:", "status": "available", "note": ""},
        {"name": "Weather", "status": "available", "note": "Open-Meteo"}, {"name": "Teams", "status": "unsupported", "note": ""}, {"name": "Adobe apps", "status": "unsupported", "note": ""}]
MODELS = [{"name": "claude-sonnet-5-5", "role": "Thinking (Claude)", "status": "available"}, {"name": "Parakeet TDT 0.6B", "role": "Hearing", "status": "available"},
          {"name": "hey_jarvis (openWakeWord)", "role": "Wake word", "status": "available"}, {"name": "Edge neural voice", "role": "Voice", "status": "available"}]
SVG = "data:image/svg+xml;utf8," + "<svg xmlns='http://www.w3.org/2000/svg' width='1200' height='628'><defs><linearGradient id='g'><stop offset='0' stop-color='%23222'/><stop offset='1' stop-color='%23555'/></linearGradient></defs><rect width='1200' height='628' fill='url(%23g)'/><text x='80' y='300' font-size='72' fill='white' font-family='sans-serif'>Sample banner</text></svg>"
def env(feed, data, state="ready", age=3, reason=""):
    return {"feed": feed, "state": state, "data": data, "age_s": age, "reason": reason, "source": "test"}
SYS.update({"cpu_model": "Intel(R) Core(TM) i7-1255U", "cpu_mhz": 2600, "cores_physical": 10, "ram_avail_gb": 6.1,
            "adapters": [{"name": "Intel(R) Iris(R) Xe Graphics", "mem_mb": 1024, "status": "OK"}], "net_up": ["Wi-Fi"],
            "findings": [{"kind": "storage", "text": "E: is 88% full (55.1 GB free)", "level": "warn"}]})
SYS["processes"] = [dict(p, pid=1000 + i, cpu=[12.5, 4.1, None, 1.2, 0.4][i]) for i, p in enumerate(SYS["processes"])]
AG["calendar_state"] = "ready"
for _d in AG["days"]: _d["conflicts"] = []
INBOX2 = {"messages": [dict(INBOX["messages"][0], reason="Urgent or dated"), dict(INBOX["messages"][1], reason="Possible request"),
                       {"id": "g:3", "from": "GoDaddy", "subject": "Security alert: new sign-in", "received": "Today 08:02", "account": "gmail", "reason": None, "automated": True}],
          "accounts": {"outlook": {"state": "ready", "count": 2}, "gmail": {"state": "ready", "count": 1}}, "partial": False}
FOCUS = {"greeting": "Good afternoon, ma'am.", "items": [{"title": "Boat show banners to Edwin", "due": "2026-11-27", "due_label": "Fri 27 Nov", "state": "overdue"},
                                                        {"title": "Content calendar draft due today", "due": "2026-11-28", "due_label": "Today", "state": "today"},
                                                        {"title": "Portfolio case study", "due": None, "due_label": None, "state": "undated"}],
         "more": 0, "overdue": 1, "due_today": 1, "open": 3, "done_today": 2, "ring": {"done": 2, "total": 4, "pct": 50},
         "suggestions": [{"title": "Plan pre-event posts for Arab Health", "reason": "Starts in 59 days (26 Jan 2027)"}]}
SCHED = {"items": [{"time": "11:00", "end": "11:30", "title": "Design sync", "location": "Teams", "kind": "meeting", "state": "ongoing", "conflict": False},
                   {"time": "4:30 PM", "title": "Send the boat show banners", "kind": "reminder", "state": "upcoming", "conflict": False}],
         "more": 0, "conflicts": [], "calendar_state": "ready", "calendar_note": ""}
EVENTS = [{"name": "Arab Health", "when": "26–29 Jan 2027", "days": 59, "venue": "Dubai", "source": "events.xlsx"},
          {"name": "Gulfood", "when": "16–20 Feb 2027", "days": 80, "venue": "Dubai", "source": "events.xlsx"}]
SERVICES = [{"name": "AI intelligence", "state": "Available", "detail": "Claude answered 2 min ago"},
            {"name": "Voice services", "state": "Available", "detail": "Wake word, parakeet and voice ready"},
            {"name": "Agents & tools", "state": "Degraded", "detail": "41 available · 2 need attention"},
            {"name": "Integrations", "state": "Available", "detail": "5 of 9 connected"}]
MEM = {"approved": 18, "pending_count": 6, "locked": False,
       "pending": [{"id": "m-1a2b3c4d", "content": "Prefers British spelling in captions", "category": "Interaction Preferences", "source": "chat", "proposed": "27 Nov 2026", "update": False},
                   {"id": "m-1a2b3c4e", "content": "LEARNTEC posts use the LEARNTEC green; 10x10 red only in the logo and CTA", "category": "Brand Knowledge", "source": "suggested by Jarvis",
                    "proposed": "11 Dec 2026", "update": True, "relation": "scope_exception", "target": {"id": "L-80c8b177", "version": 2, "content": "Event posts use the event's own brand colours; 10x10 red only in the logo"}}]
                  + [{"id": f"m-2a2b3c{i:02d}", "content": t, "category": "Personal Profile", "source": "Spec 06 starter profile", "proposed": "24 Nov 2026", "update": False}
                     for i, t in enumerate(["Creative designer at 10x10 Booths", "Handles social media marketing", "Designs in Adobe tools", "Works across UAE and US markets"])],
       "categories": {"Personal Profile": [{"id": "m-1", "content": "Lives in Bangalore", "source": "owner", "learned": "24 Nov 2026", "approved": "24 Nov 2026"}],
                      "Interaction Preferences": [{"id": "m-2", "content": "Address her as ma'am", "source": "owner", "learned": "24 Nov 2026", "approved": "24 Nov 2026",
                                                   "logical_id": "L-0d1e2f3a", "version": 2, "history": [{"version": 1, "status": "superseded", "content": "Call her Swetha in casual chats, ma'am at work", "when": "24 Nov 2026"}]}],
                      "Professional Knowledge": [], "Brand Knowledge": [], "Project Knowledge": [], "Workflows & Processes": [], "Reference Knowledge": [], "System Preferences": []},
       "category_counts": {"Personal Profile": 1, "Professional Knowledge": 0, "Brand Knowledge": 0, "Project Knowledge": 0, "Workflows & Processes": 0,
                           "Interaction Preferences": 1, "Reference Knowledge": 0, "System Preferences": 0},
       "sources": [{"namespace": "brand", "source": "Brand Guidelines.pdf", "chunks": 42, "checked": "25 Nov 2026", "status": "ok"}],
       "workflows": [{"name": "monthly_report", "version": 1, "status": "approved", "steps": ["Pull metrics", "Build deck"], "triggers": ["monthly review"], "inputs": ["month"], "approvals": []}]}
JOBS2 = {"live": [dict(JOBS[0])], "finished": DONE}
ACT = [{"time": "15:12", "text": "Web search: arab health exhibitors", "status": "complete", "error": False},
       {"time": "14:02", "text": "Email send: edwin@…", "status": "failed", "error": True}]
WF = {"id": "WF-3F2A9C", "title": "Arab Health Exhibitor Research", "eyebrow": "Task run · running in the background · WF-3F2A9C", "state": "running", "started": "15:12",
      "stages": [{"name": "Research the web", "status": "complete", "detail": "3 actions: 3 done.", "time": "15:14",
                  "calls": [{"label": "Search the web", "status": "completed", "detail": "", "time": "15:12"}, {"label": "Search the web", "status": "completed", "detail": "", "time": "15:13"},
                            {"label": "Search the web", "status": "completed", "detail": "", "time": "15:14"}]},
                 {"name": "Read sources", "status": "complete", "detail": "4 actions: 3 done, 1 not done. Recovered after a failed attempt.", "time": "15:17",
                  "calls": [{"label": "Read a web page", "status": "failed", "detail": "page did not load (timed out)", "time": "15:15"},
                            {"label": "Read a web page", "status": "completed", "detail": "", "time": "15:16"}]},
                 {"name": "Find files", "status": "failed", "detail": "1 action: 0 done, 1 not done.", "time": "15:18",
                  "calls": [{"label": "Find files", "status": "failed", "detail": "D:\\Projects isn't in the allowed folders", "time": "15:18"}]},
                 {"name": "Create document", "status": "running", "detail": "1 action: 0 done.", "time": "15:19", "calls": [{"label": "Create a document", "status": "running", "detail": "", "time": "15:19"}]},
                 {"name": "Email draft", "status": "pending", "detail": "Not started.", "time": "", "calls": []}], "selected": 3,
      "record": [{"time": "15:12", "text": "Request received", "status": "complete"}, {"time": "15:12", "text": "Search the web: completed", "status": "complete"},
                 {"time": "15:15", "text": "Read a web page: failed", "status": "failed"}, {"time": "15:16", "text": "Read a web page: completed", "status": "complete"},
                 {"time": "15:18", "text": "Find files: failed", "status": "failed"}],
      "waiting": [], "deliverables": [], "errors": [{"stage": "Find files", "call": "Find files", "detail": "D:\\Projects isn't in the allowed folders"}],
      "runs": [{"id": "WF-3F2A9C", "title": "Arab Health Exhibitor Research", "status": "running", "time": "15:12"},
               {"id": "WF-77B1D0", "title": "MWC Content Brief", "status": "completed", "time": "13:40"},
               {"id": "WF-19C4E2", "title": "LEARNTEC Pre-Event Image", "status": "expired", "time": "12:05"}],
      "finished": DONE, "workflows": [], "controls": "Say “cancel task WF-3F2A9C” to stop it. Stopping my voice never cancels it.", "job": {"text": "x"}}
P = {
 "dashboard": {"feeds": {"focus": env("focus", FOCUS), "schedule": env("schedule", SCHED), "inbox": env("inbox", INBOX2), "events": env("events", EVENTS),
                         "jobs": env("jobs", JOBS2), "approvals": env("approvals", [])}},
 "command": {"feeds": {"services": env("services", SERVICES), "jobs": env("jobs", JOBS2), "telemetry": env("telemetry", SYS), "approvals": env("approvals", [{"token": "t9", "summary": "Close Photoshop (1 window)", "expires": 98}]),
                       "activity": env("activity", ACT), "connections": env("connections", CONN), "models": env("models", MODELS), "memory": env("memory", MEM)}},
 "diagnostics": {"feeds": {"telemetry": env("telemetry", SYS)}},
 "workflow": {"feeds": {"workflow": env("workflow", WF)}},
 "communication": {"feeds": {"agenda": env("agenda", AG), "inbox": env("inbox", INBOX2)}},
 "knowledge": {"feeds": {"memory": env("memory", MEM)}},
 "context": {"eyebrow": "Event research", "title": "WHX Dubai 2027 (formerly Arab Health)", "subtitle": "Rundown and what we should post", "status": "",
             "objective": "Reach overseas exhibitors who need a local booth builder in Dubai.",
             "facts": [{"label": "Dates", "value": "25–28 Jan 2027"}, {"label": "Days to go", "value": "59"}, {"label": "Venues", "value": "Expo City + Dubai World Trade Centre"},
                       {"label": "Exhibitors", "value": "4,200+", "disputed": True}, {"label": "Countries", "value": "190+"}],
             "sections": [{"title": "Post sequence", "points": ["Typographic: Arab Health is now WHX Dubai", "Map-led two-venue post", "Countdown with build-slot angle"]},
                          {"title": "Caveats", "points": ["Round the exhibitor numbers"]}],
             "recommendations": [{"action": "Lead with the name change", "why": "Many exhibitors still search for Arab Health"}],
             "follow_up": ["Draft the first post", "Write the captions"],
             "sources": [{"title": "WHX Dubai (organiser)", "url": "https://example.org", "publisher": "Informa", "date": "Oct 2026"}]},
 "research": {"topic": "Arab Health 2027 exhibitors", "question": "Who's exhibiting at WHX Dubai 2027 and where could we pitch?", "objective": "Find overseas exhibitors likely to need a Dubai booth builder.", "status": "complete",
              "categories": [{"name": "Exhibitor mix", "summary": "Large share of first-time international pavilions.", "evidence": "single-source",
                              "findings": [{"claim": "Over 3,800 exhibitors listed last edition", "value": "3,800+", "sources": [0], "evidence": "single-source"},
                                           {"claim": "Strong German and US pavilions", "sources": [0, 1], "evidence": "verified"}],
                              "sources": [{"title": "Arab Health — exhibitor list", "url": "https://www.arabhealthonline.com", "publisher": "Informa", "date": "Sep 2026", "type": "organiser"},
                                          {"title": "Trade press", "url": "https://example.org", "type": "news"}]},
                             {"name": "Competitor builders", "summary": "Three builders dominate pavilion work.", "evidence": "unverified", "findings": [{"claim": "Most offer design + build packages", "sources": [], "evidence": "unverified"}], "sources": []},
                             {"name": "Country pavilions", "summary": "German and US pavilions confirmed.", "evidence": "disputed", "findings": [{"claim": "18 pavilions", "sources": [0], "evidence": "disputed"}], "sources": [{"title": "x", "url": "https://example.org"}]},
                             {"name": "Timing", "summary": "Contracts usually close 10–12 weeks out.", "evidence": "single-source", "findings": [{"claim": "Shell scheme deadlines in November", "sources": [0], "evidence": "single-source"}], "sources": [{"title": "Organiser manual", "url": "https://example.org"}]}],
              "insights": [{"text": "Lead with turnkey pricing for overseas exhibitors", "basis": "interpretation"}],
              "extras": {"timeline": [{"date": "Nov 2026", "event": "Space allocation closes"}, {"date": "26 Jan 2027", "event": "Show opens"}]}},
 "creative": {"mode": "review", "title": "Dubai Boat Show OG image", "images": [{"src": SVG, "label": "og_boatshow_v3.png", "width": 1200, "height": 628, "aspect": "300:157", "orientation": "landscape"}],
              "notes": [{"id": 1, "x": .12, "y": .45, "note": "Headline is about 20% smaller than the brand minimum", "image": 0, "severity": "blocking", "classification": "estimated", "confidence": "medium"},
                        {"id": 2, "x": .8, "y": .8, "note": "No contact line or URL in the lower right", "image": 0, "classification": "confirmed", "confidence": "high"},
                        {"id": 3, "x": None, "y": None, "note": "Background photo may be stock; can't tell from the file", "classification": "unverified", "confidence": "low"}],
              "what_works": ["Clear single message"], "fixes": [{"issue": "Headline too small", "location": "left", "fix": "Scale 20%", "severity": "blocking"}],
              "proofreading": [{"text": "Booth bulder", "correction": "Booth builder", "reason": "spelling"}], "brand": [{"element": "Headline font", "status": "match", "guideline": "Plus Jakarta Sans"}],
              "recommendations": ["Scale the headline", "Add a CTA"],
              "sections": [{"heading": "What works", "points": ["Clear single message", "Good contrast"]}, {"heading": "Fixes", "points": ["Scale headline", "Add CTA", "Tighten left margin"]}],
              "recommendation": "Scale the headline, add a CTA bottom-right, then export at 1200×628."},
 "generate": {"mode": "generate", "title": "Arab Health 2027", "images": [{"src": SVG, "label": "Arab Health 2027 · v2", "width": 1024, "height": 1024, "aspect": "1:1", "orientation": "square", "type": "PNG"}], "notes": [],
              "brief": {"prompt": "Dubai skyline at dusk behind a modular exhibition booth, red accents, space for a headline"},
              "generator": {"state": "ready", "quality": "low", "format": "square", "size": "1024×1024", "cost": 0.0059, "basis": "actual", "spent": 0.42, "cap": 5, "count": 9,
                            "folder": "D:\\jarvis\\designs\\generated\\Arab Health 2027", "history": [{"version": 2, "quality": "low", "cost": 0.0059, "created": "2026-12-07 23:40"}, {"version": 1, "quality": "low", "cost": 0.0061, "created": "2026-12-07 23:38"}]}},
}
TITLES = {"context": "", "generate": "CREATIVE INTELLIGENCE", "dashboard": "PERSONAL INTELLIGENCE DASHBOARD", "command": "COMMAND CENTRE", "diagnostics": "SYSTEM DIAGNOSTICS", "workflow": "WORKFLOW EXECUTION",
          "communication": "COMMUNICATION & CALENDAR", "knowledge": "KNOWLEDGE & LEARNING CENTRE", "research": "RESEARCH & DISCOVERY", "creative": "CREATIVE INTELLIGENCE"}

PAGEIMG = lambda c, t: ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='600' height='800'><rect width='600' height='800' fill='%23" + c +
                        "'/><text x='40' y='120' font-size='54' fill='white' font-family='sans-serif'>" + t + "</text></svg>")
P["review_pdf"] = {"mode": "review", "title": "LEARNTEC 2027 pre-event deck", "document": {"name": "Learntec 2027 1.pdf", "pages": 3, "shown": 3, "image_only": True, "text_pages": 0},
    "images": [{"src": PAGEIMG(c, t), "label": f"Page {k + 1}", "page": k + 1, "file": "Learntec 2027 1.pdf", "width": 1255, "height": 1568, "aspect": "4:5", "orientation": "portrait"}
               for k, (c, t) in enumerate([("1d6b4f", "LEARNTEC"), ("23324a", "Your stand"), ("4a2323", "Book now")])],
    "notes": [{"id": 1, "uid": "A1", "x": .2, "y": .15, "note": "Headline uses LEARNTEC green as the approved rule says", "image": 0, "page": 1, "classification": "confirmed", "confidence": "high"},
              {"id": 2, "uid": "A2", "x": .5, "y": .6, "note": "Body text looks under 24 px at phone size", "image": 1, "page": 2, "classification": "estimated", "confidence": "medium"},
              {"id": 3, "uid": "A3", "x": .3, "y": .2, "note": "10x10 red used in the headline, not only the logo", "image": 2, "page": 3, "classification": "brand_violation", "confidence": "high"}],
    "fixes": [{"issue": "Red headline on page 3", "location": "page 3", "fix": "Switch to LEARNTEC green", "severity": "blocking"}],
    "proofreading": [{"text": "Booth bulder", "correction": "Booth builder", "reason": "spelling", "uncertain": True}],
    "rules": [{"id": "L-80c8b177", "version": 2, "category": "brand", "text": "Event posts use the event's own brand colours; 10x10 red only in the logo"}],
    "what_works": ["Clear page sequence"], "recommendation": "Fix the page-3 headline colour, then export all three pages at 1080×1350."}
P["generate_request"] = {"mode": "generate", "title": "LEARNTEC 2027", "images": [], "notes": [], "brief": {"prompt": "x"},
    "request": {"id": "c1a2b3c4d5e6", "state": "awaiting approval", "note": "Waiting for your approval on the card. Nothing has been generated or charged.",
                "prompt": "Modular exhibition booth at LEARNTEC Karlsruhe, green event accents, empty headline space top-left, no people", "avoid": "people's faces, text in the image",
                "provider": "OpenAI", "model": "gpt-image-1-mini", "size": "1024x1024", "format": "square", "quality": "low", "count": 1, "estimate": 0.006, "cap": 5,
                "requested": "11 Dec 21:02:10", "expires": "11 Dec 21:04:10", "linked_from": None, "retry": False},
    "generator": {"state": "empty", "reason": "Waiting for your approval on the card. Nothing has been generated or charged."}}
P["suggest"] = {"mode": "suggest", "title": "GITEX 2027 pre-event post", "images": [], "notes": [],
    "brief": {"purpose": "Pitch booth builds to overseas exhibitors", "audience": "Exhibitors without a Dubai team"},
    "directions": [{"name": "Countdown grid", "focal": "Big day count beside a booth render", "layout": "Headline at the top, booth render in the centre, CTA at the bottom", "palette": "#E22901, #0F0F0F, #E2E2E2", "why": "Deadline urgency for late planners"},
                   {"name": "Map pin", "focal": "Dubai World Trade Centre pin with travel lines", "layout": "Map in the centre with the pin, short line below", "palette": "#0F0F0F, #F42F02", "why": "Speaks to exhibitors flying in"},
                   {"name": "Before / after", "focal": "Empty hall vs finished stand", "layout": "Split left and right", "palette": "", "why": "Shows the transformation"}],
    "copy": [{"headline": "No team in Dubai? We build it for you.", "sub": "Design, build, install in 21 days", "cta": "Get a quote"}]}
for k in ("review_pdf", "generate_request", "suggest"):
    TITLES[k] = "CREATIVE INTELLIGENCE"
SPILL = """() => { const bad = []; for (const p of document.querySelectorAll('.j-shell .j-panel')) { const r = p.getBoundingClientRect();
  let sc = p.parentElement; while (sc && !['auto','scroll'].includes(getComputedStyle(sc).overflowY)) sc = sc.parentElement;
  const lim = sc ? sc.getBoundingClientRect() : {right: innerWidth, bottom: innerHeight, left: 0};
  if (sc ? (lim.right > innerWidth + 1 || lim.bottom > innerHeight + 1) : (r.right > innerWidth + 1 || r.bottom > innerHeight + 1 || r.left < -1)) bad.push((p.getAttribute('aria-label') || '?') + ' off-screen');
  for (const c of p.querySelectorAll('.j-row span, p, h3')) { if (c.scrollWidth > c.clientWidth + 2 && getComputedStyle(c).overflow === 'visible' && getComputedStyle(c).whiteSpace === 'nowrap') bad.push('clipped text in ' + (p.getAttribute('aria-label') || '?')); } }
  const st = document.querySelector('.j-stage').getBoundingClientRect(), core = document.querySelector('.core').getBoundingClientRect();
  return {bad, stage: [st.x, st.y, st.width, st.height].map(Math.round), core: [core.x, core.y, core.width, core.height].map(Math.round)}; }"""

async def main():
    errs, fails = [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--allow-file-access-from-files"])
        pg = await b.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        for w, h in [(1380, 855), (1920, 1080), (1024, 640)]:
            await pg.set_viewport_size({"width": w, "height": h})
            for k, d in P.items():
                await pg.goto(UI.as_uri()); await pg.wait_for_timeout(500)
                await pg.evaluate("a => J.ambient(a)", {"weather": {"city": "Bengaluru", "temp": 24, "condition": "Partly cloudy", "icon": "partly", "high": 28, "low": 19, "rain": 10, "updated": 0}})
                await pg.evaluate("p => { J.presentation({task: p.kind, title: p.title}); J.workspace(p); }", {"kind": "creative" if k in ("generate", "review_pdf", "generate_request", "suggest") else k, "title": TITLES[k], "status": ST, "data": d})
                await pg.wait_for_timeout(900)
                r = await pg.evaluate(SPILL)
                if k not in ("dashboard", "command"):
                    hit = await pg.evaluate("""() => { const c = document.querySelector('.core').getBoundingClientRect();
                        const st = document.querySelector('.j-stage').getBoundingClientRect();
                        return [...document.querySelectorAll('.j-shell .j-panel')].some(p => { const b = p.getBoundingClientRect(); const r = {left: b.left, right: b.right, top: b.top, bottom: Math.min(b.bottom, st.bottom)};
                          return r.left < c.right - 4 && r.right > c.left + 4 && r.top < c.bottom - 4 && r.bottom > c.top + 4; }); }""")
                    if hit: fails.append(f"{k} {w}x{h}: core hidden under a panel")
                if r["bad"]: fails.append(f"{k} {w}x{h}: {r['bad']}")
                await pg.screenshot(path=str(OUT / f"{k}_{w}x{h}.png"))
        # research carousel: wrapping forward from the last card brings the next card in from the right
        await pg.set_viewport_size({"width": 1380, "height": 855}); await pg.goto(UI.as_uri()); await pg.wait_for_timeout(400)
        await pg.evaluate("p => J.workspace(p)", {"kind": "research", "title": "RESEARCH & DISCOVERY", "status": ST, "data": P["research"]}); await pg.wait_for_timeout(600)
        ks = await pg.evaluate("""async () => { const nxt = [...document.querySelectorAll('.j-rnav button')].pop(); const seen = [];
            for (let i = 0; i < 5; i++) { nxt.click(); await new Promise(r => setTimeout(r, 80));
              seen.push([...document.querySelectorAll('.j-card')].map(c => +c.style.getPropertyValue('--k'))); } return seen; }""")
        for frame in ks:
            if not ({-1, 0, 1} <= set(frame)): fails.append(f"carousel frame without a left neighbour: {frame}")
        eyebrows = await pg.evaluate("() => [...document.querySelectorAll('.j-rcard .j-eyebrow')].map(e => e.textContent)")
        if eyebrows[:2] != ["01 / 04", "02 / 04"]: fails.append(f"card numbers: {eyebrows}")
        cw = await pg.evaluate("() => { const r = document.querySelector('.core').getBoundingClientRect(); return [r.width, r.height]; }")
        if abs(cw[0] - cw[1]) > 2: fails.append(f"corner core not round: {cw}")
        # 11 permission, 02 contextual, close
        await pg.set_viewport_size({"width": 1380, "height": 855}); await pg.goto(UI.as_uri()); await pg.wait_for_timeout(500)
        await pg.evaluate("""() => J.permission({token: 't1', title: 'Send this email?', action: 'Send email from Gmail', target: 'edwin@10x10booths.com',
            consequences: 'The message leaves your account and cannot be unsent.', risk: 'consequential', expires: 120})""")
        await pg.wait_for_timeout(500); await pg.screenshot(path=str(OUT / "permission_1380x855.png"))
        await pg.evaluate("() => J.permissionClose('t1')")
        if await pg.evaluate("() => !!document.querySelector('.j-overlay')"): fails.append("permission overlay did not close")
        await pg.evaluate("""() => { J.state('listening'); }"""); await pg.wait_for_timeout(200)
        if await pg.evaluate("() => document.getElementById('said').textContent") != "Listening…": fails.append("no Listening… placeholder")
        await pg.evaluate("""() => { J.heard('Give me a full rundown of the Arab Health show and what we should post'); J.state('speaking');
            J.reply('Arab Health runs from the 26th to the 29th of January. ' .repeat(12)); }""")
        await pg.wait_for_timeout(900); await pg.screenshot(path=str(OUT / "conversation_ctx_1380x855.png"))
        if not await pg.evaluate("() => document.documentElement.hasAttribute('data-j-ctx')"): fails.append("02 contextual layout not applied for a long reply")
        # owner's screenshot: panels on both sides + a long answer -> the answer must stay readable
        await pg.evaluate("""() => { const rows = [['Intersec','Dubai','12 to 14 Jan 2027','Likely'],['AEEDC','Dubai','19 to 21 Jan','Confirmed']];
            J.panel({id: 'radar', kind: 'research', title: 'Pitch-post radar', size: 'medium', side: 'left', components: [{type: 'table', columns: ['Show','City','Dates','Confidence'], rows}]});
            J.panel({id: 'cal', kind: 'calendar', title: 'Calendar', size: 'small', side: 'left', components: [{type: 'table', columns: ['When','What','Where'], rows: [['11:30','Marketing stand-up','Teams']]}]});
            J.panel({id: 'd1', kind: 'info', title: 'Done', size: 'medium', side: 'right', components: [{type: 'text', text: 'Brief sneak. '.repeat(30)}]});
            J.panel({id: 'd2', kind: 'notice', title: 'Done', size: 'medium', side: 'right', components: [{type: 'text', text: 'Me. '.repeat(40)}]});
            J.state('speaking'); J.reply('I found the flyer on your E drive, ma am. '.repeat(14)); }""")
        await pg.wait_for_timeout(1200); await pg.screenshot(path=str(OUT / "conversation_panels_1380x855.png"))
        rw = await pg.evaluate("() => document.getElementById('reply').getBoundingClientRect().width")
        if rw < 380: fails.append(f"answer squeezed to {rw:.0f}px between panels")
        th = await pg.evaluate("() => Math.min(...[...document.querySelectorAll('.cp .c-scroll')].map(x => x.getBoundingClientRect().height))")
        if th < 40: fails.append(f"a panel table collapsed to {th:.0f}px")
        await pg.evaluate("() => J.panelCmd('clear', 'all')"); await pg.wait_for_timeout(600)
        await pg.evaluate("p => J.workspace(p)", {"kind": "command", "title": "COMMAND CENTRE", "status": ST, "data": P["command"]}); await pg.wait_for_timeout(300)
        await pg.evaluate("() => J.workspaceClose()"); await pg.wait_for_timeout(1200)
        left = await pg.evaluate("() => [!!document.querySelector('.j-shell'), document.documentElement.dataset.jWs || null, document.documentElement.dataset.jPlace || null]")
        if any(left): fails.append(f"workspace close left state: {left}")
        await b.close()
    for e in errs: print("JS error:", e)
    for f in fails: print("FAIL:", f)
    print("render_workspaces:", "OK" if not errs and not fails else "FAILED", f"({len(P) * 3 + 2} screens in {OUT})")
    return 1 if errs or fails else 0
sys.exit(asyncio.run(main()))
