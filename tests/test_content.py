"""Content rules for 02–10: Today's Focus ranking and ring, suggestions kept apart, schedule overlaps, mail importance,
upcoming events, knowledge classification (non-destructive), service health from real checks."""
import datetime as dt, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content as C
T = dt.date(2026, 11, 28)
assert C.parse_day("28 Nov", T) == T and C.parse_day("Nov 30", T) == dt.date(2026, 11, 30) and C.parse_day("12 Jan", T) == dt.date(2027, 1, 12)
assert C.parse_day("2026-12-01", T) == dt.date(2026, 12, 1) and C.parse_day("tomorrow", T) == dt.date(2026, 11, 29) and C.parse_day("by Monday", T) == dt.date(2026, 11, 30)
assert C.task_due("Backload  (25 Nov)", T) is None, "the added-on stamp is not a due date"
assert C.task_due("Send banners by 27 Nov", T) == dt.date(2026, 11, 27) and C.task_due("Calendar draft due today", T) == T
f = C.focus(["Portfolio case study (20 Nov)", "Calendar draft due today", "Send banners by 27 Nov", "Deck due 3 Dec"], ["Reply to Edwin"], T)
assert [x["state"] for x in f["items"]] == ["overdue", "today", "soon", "undated"], f["items"]
assert f["ring"] == {"done": 1, "total": 3, "pct": 33}, f["ring"]                       # today's list only: overdue + due today + done today
assert C.focus(["Someday task"], [], T)["ring"] == {"done": 0, "total": 0, "pct": None}  # 0/0 = no tasks today, not 0 %
ev = C.events_upcoming(["Event", "Dates", "City"], [["Old show", "2 Nov 2026", "Dubai"], ["Arab Health", "26-29 Jan 2027", "Dubai"], ["Gulfood", "16 Feb 2027", "Dubai"], ["TBC show", "TBC", ""]], T)
assert [e["name"] for e in ev] == ["Arab Health", "Gulfood", "TBC show"] and ev[0]["days"] == 59 and ev[2]["days"] is None
sg = C.suggestions(ev, f["items"], T); assert sg and sg[0]["kind"] == "suggestion" and "Arab Health" in sg[0]["title"]
assert f["ring"]["total"] == 3, "suggestions never change the ring"
day = {"events": [{"time": "10:00", "end": "Sat 28 Nov 11:00", "title": "A"}, {"time": "10:30", "end": "Sat 28 Nov 11:30", "title": "B"},
                  {"time": "All day", "end": "", "title": "Holiday"}, {"time": "08:00", "end": "Sat 28 Nov 08:30", "title": "Past"}], "reminders": [{"time": "4:30 PM", "title": "Send"}]}
sc = C.schedule_today(day, dt.datetime(2026, 11, 28, 10, 15))
assert [x["title"] for x in sc["items"]][:2] == ["A", "Holiday"] or sc["items"][0]["state"] == "ongoing", sc
assert "Past" not in [x["title"] for x in sc["items"]] and len(sc["conflicts"]) == 1 and all(x["conflict"] for x in sc["items"] if x["title"] in ("A", "B"))
mail = C.rank_mail([{"subject": "Your daily summary", "from": "Hubstaff"}, {"subject": "Can you review the deck?", "from": "Deepali"},
                    {"subject": "URGENT: renders due today", "from": "Edwin"}, {"subject": "Security alert: one-time code", "from": "GoDaddy"}], limit=3)
assert [m["from"] for m in mail] == ["Edwin", "Deepali", "Hubstaff"] and mail[1]["reason"] == "Possible request"
assert C.classify({"content": "Address the owner as ma'am only", "category": "preference"}) == "Interaction Preferences"
assert C.classify({"content": "Jarvis's own interface must not use the 10x10 Booths brand red", "category": "preference"}) == "System Preferences"
assert C.classify({"content": "Brand colours: red #E22901", "category": "fact"}) == "Brand Knowledge"
assert C.classify({"content": "Lives in Bangalore", "category": "fact"}) == "Personal Profile"
assert C.classify({"content": "Monthly performance review deck every month", "category": "work"}) in ("Workflows & Processes", "Project Knowledge")
for m in ({"content": "x", "category": "weird"}, {"content": "", "category": None}):
    assert C.classify(m) in C.CATEGORIES
class E: pass
e = E(); e.client = object(); e.oww = object(); e.stream = object(); e.mic_off = False; e.asr_engine = "parakeet"; now = time.time()
e.health = {"ai": {"ok": now - 120}, "tts": {"ok": now - 60}}
rep = [{"status": "available"}] * 30 + [{"status": "unsupported"}] * 5
conns = [{"name": "Outlook (classic)", "status": "available"}, {"name": "Gmail", "status": "disconnected"}, {"name": "Teams", "status": "unsupported"}]
s = {x["name"]: x for x in C.service_status(e, conns, rep, now)}
assert [s[k]["state"] for k in ("AI intelligence", "Voice services", "Agents & tools", "Integrations")] == ["Available"] * 4, s
e.health["ai"]["err"] = (now - 30, "APIConnectionError: timed out"); assert C.service_status(e, conns, rep, now)[0]["state"] == "Degraded"
e.client = None; assert C.service_status(e, conns, rep, now)[0]["state"] == "Offline"
e.client = object(); e.health = {}; assert C.service_status(e, conns, rep, now)[0]["state"] == "Unknown"      # no evidence yet -> Unknown, not Available
e.stream = None; assert C.service_status(e, conns, rep, now)[1]["state"] == "Offline"
r = C.research({"topic": "t", "categories": [{"name": "A", "summary": "s", "sources": [{"title": "Org", "url": "u", "type": "organiser"}, {"title": "News", "url": "v"}],
    "findings": [{"claim": "two", "sources": [0, 1], "evidence": "verified"}, {"claim": "official", "sources": [0], "evidence": "verified"},
                 {"claim": "conflict", "sources": [0, 1], "evidence": "disputed"}, "plain string finding"]}]})
assert [f["evidence"] for f in r["categories"][0]["findings"]] == ["verified", "verified", "disputed", "unverified"] and r["categories"][0]["evidence"] == "disputed"
print("CONTENT TESTS PASSED")
