"""Content rules for interfaces 02–10 (Approved Panel Inventory + Detailed Panel Content & Behaviour, approved 28 Nov 2026).

Pure functions over real data: ranking, limits, due-date parsing, conflicts, service health, knowledge classification.
Nothing here invents a value: unknown stays None and is labelled by the UI.
"""
from __future__ import annotations

from panels import plain as _plain
import datetime as dt
import re
import time

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


# ---------------------------------------------------------------- dates
def parse_day(text: str, today: dt.date) -> dt.date | None:
    """First explicit date in text: '28 Nov', '28 November 2026', 'Nov 28', '2026-11-28', '28/11', 'today', 'tomorrow', 'Friday'."""
    t = (text or "").lower()
    if re.search(r"\btoday\b|\btonight\b|\beod\b", t):
        return today
    if re.search(r"\btomorrow\b", t):
        return today + dt.timedelta(days=1)
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        try: return dt.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError: return None
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:[-–]\s*\d{1,2}\s*)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?(?:\s+(\d{4}))?", t) \
        or re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?", t)
    if m:
        a, b, y = m.groups()
        day, mon = (int(a), MONTHS[b[:3]]) if a.isdigit() else (int(b), MONTHS[a[:3]])
        year = int(y) if y else today.year
        try:
            d = dt.date(year, mon, day)
        except ValueError:
            return None
        if not y and d < today - dt.timedelta(days=180):        # "12 Jan" in late November means next January
            d = d.replace(year=year + 1)
        return d
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)                   # Indian/UK order: day/month
    if m:
        y = int(m[3]) + (2000 if m[3] and len(m[3]) == 2 else 0) if m[3] else today.year
        try: return dt.date(y, int(m[2]), int(m[1]))
        except ValueError: return None
    m = re.search(r"\b(?:by|on|due|this|next)\s+(" + "|".join(WEEKDAYS) + r")\b", t)
    if m:
        ahead = (WEEKDAYS.index(m[1]) - today.weekday()) % 7
        return today + dt.timedelta(days=ahead or 7 if "next" in m[0] else ahead)
    return None


DUE_RX = re.compile(r"\b(?:due|by|before|deadline|on)\b[^,;]*", re.I)


def task_due(text: str, today: dt.date) -> dt.date | None:
    """Due date only when the task says so ('due Fri', 'by 28 Nov', 'today'); the '(25 Nov)' added-on stamp is not a due date."""
    body = re.sub(r"\s*\(\d{1,2} \w{3}\)\s*$", "", text or "")
    m = DUE_RX.search(body)
    if m:
        return parse_day(m[0], today)
    if re.search(r"\btoday\b|\btomorrow\b|\beod\b|\btonight\b", body, re.I):
        return parse_day(body, today)
    return None


# ---------------------------------------------------------------- 03 dashboard
def focus(open_tasks: list[str], done_today: list[str], today: dt.date, limit=5):
    """Today's Focus. Confirmed tasks only; overdue first, then due today, then dated soon, then undated.
    Ring = done today / (done today + open tasks due today or overdue). 0/0 means no tasks for today."""
    rows = []
    for t in open_tasks:
        due = task_due(t, today)
        state = "overdue" if due and due < today else "today" if due == today else "soon" if due and (due - today).days <= 7 else "later" if due else "undated"
        rows.append({"title": re.sub(r"\s*\(\d{1,2} \w{3}\)\s*$", "", t).strip(), "due": due.isoformat() if due else None,
                     "due_label": None if not due else "Today" if due == today else f"{due:%a %d %b}", "state": state, "source": "notes.md"})
    order = {"overdue": 0, "today": 1, "soon": 2, "later": 3, "undated": 4}
    rows.sort(key=lambda r: (order[r["state"]], r["due"] or "9999"))
    todays = [r for r in rows if r["state"] in ("overdue", "today")]
    total = len(todays) + len(done_today)
    return {"items": rows[:limit], "more": max(0, len(rows) - limit), "overdue": sum(r["state"] == "overdue" for r in rows),
            "due_today": sum(r["state"] == "today" for r in rows), "open": len(rows),
            "ring": {"done": len(done_today), "total": total, "pct": round(len(done_today) / total * 100) if total else None}}


def suggestions(events: list[dict], focus_items: list[dict], today: dt.date, limit=2):
    """Jarvis's suggestions — labelled, never counted in the ring. Only from real upcoming events."""
    out, titles = [], " ".join(r["title"].lower() for r in focus_items)
    for e in events:
        if e.get("days") is not None and 0 <= e["days"] <= 75 and e["name"].lower().split()[0] not in titles:
            out.append({"title": f"Plan pre-event posts for {e['name']}", "reason": f"Starts in {e['days']} days ({e['when']})", "kind": "suggestion"})
    return out[:limit]


def events_upcoming(cols: list[str], rows: list[list[str]], today: dt.date, limit=3):
    """Upcoming events from the owner's events sheet: name, date, venue, countdown. Past rows skipped; unparseable dates kept last."""
    if not rows:
        return []
    low = [c.lower() for c in cols]
    pick = lambda *keys: next((i for i, c in enumerate(low) if any(k in c for k in keys)), None)
    ni, di, vi = pick("event", "show", "name", "exhibition"), pick("date", "when", "start"), pick("venue", "city", "location", "where")
    ni = 0 if ni is None else ni
    out = []
    for r in rows:
        name = (r[ni] if ni < len(r) else "").strip()
        if not name:
            continue
        raw = r[di] if di is not None and di < len(r) else " ".join(r)
        d = parse_day(str(raw), today)
        if d and d < today:
            continue
        out.append({"name": name[:60], "when": str(raw)[:40] if di is not None else (f"{d:%d %b %Y}" if d else ""), "date": d.isoformat() if d else None,
                    "days": (d - today).days if d else None, "venue": (r[vi] if vi is not None and vi < len(r) else "")[:60]})
    out.sort(key=lambda e: (e["days"] is None, e["days"] if e["days"] is not None else 0))
    return out[:limit]


URGENT_RX = re.compile(r"\b(urgent|asap|today|eod|deadline|by (?:mon|tue|wed|thu|fri|sat|sun|tomorrow|\d)|action required|reminder|overdue|immediately)\b", re.I)
REQUEST_RX = re.compile(r"\?|\b(can you|could you|please|kindly|let me know|confirm|approve|review|feedback|send (?:me|us|over))\b", re.I)
AUTOMATED_RX = re.compile(r"no-?reply|noreply|notification|newsletter|digest|summary|security alert|one-time|sign-in|quarantine|receipt", re.I)


def rank_mail(messages: list[dict], limit=3):
    """Important unread first: explicit urgency/deadline, then requests from people, then recent. Automated mail last.
    Reasons are shown; 'request' is a suggestion, not a confirmed obligation."""
    out = []
    for i, m in enumerate(messages):
        text = f"{m.get('subject', '')}"
        auto = bool(AUTOMATED_RX.search(text + " " + m.get("from", "")))
        why = "Urgent or dated" if URGENT_RX.search(text) and not auto else "Possible request" if REQUEST_RX.search(text) and not auto else None
        score = (0 if why == "Urgent or dated" else 1 if why else 3 if auto else 2, i)
        out.append(dict(m, reason=why, automated=auto, _s=score))
    out.sort(key=lambda m: m["_s"])
    for m in out:
        m.pop("_s", None)
    return out[:limit] if limit else out


# ---------------------------------------------------------------- schedule
def _mins(hhmm: str):
    m = re.match(r"(\d{1,2}):(\d{2})", hhmm or "")
    return int(m[1]) * 60 + int(m[2]) if m else None


def conflicts(events: list[dict]):
    """Pairs of timed events that actually overlap (all-day events excluded)."""
    timed = []
    for e in events:
        s, en = _mins(e.get("time", "")), _mins((e.get("end") or "")[-5:])
        if s is not None and en is not None and en > s:
            timed.append((s, en, e))
    out = []
    for i in range(len(timed)):
        for j in range(i + 1, len(timed)):
            a, b = timed[i], timed[j]
            if a[0] < b[1] and b[0] < a[1]:
                out.append({"a": a[2]["title"], "b": b[2]["title"], "time": f"{a[2]['time']}–{b[2]['time']}"})
    return out


def schedule_today(day: dict, now: dt.datetime, limit=4):
    """Ongoing first, then upcoming, chronological; past timed events dropped; conflicts marked."""
    cur = now.hour * 60 + now.minute
    rows = []
    for e in day.get("events", []):
        s, en = _mins(e.get("time", "")), _mins((e.get("end") or "")[-5:])
        state = "allday" if s is None else "ongoing" if s <= cur < (en or s + 1) else "past" if (en or s) <= cur else "upcoming"
        if state != "past":
            rows.append(dict(e, kind="meeting", state=state, _k=(0 if state == "ongoing" else 1, s if s is not None else -1)))
    for r in day.get("reminders", []):
        rows.append({"time": r["time"], "title": r["title"], "kind": "reminder", "state": "upcoming", "_k": (1, _mins(_to24(r["time"])) or 0)})
    rows.sort(key=lambda r: r["_k"])
    clash = conflicts(day.get("events", []))
    names = {c["a"] for c in clash} | {c["b"] for c in clash}
    for r in rows:
        r.pop("_k", None); r["conflict"] = r["title"] in names
    return {"items": rows[:limit], "more": max(0, len(rows) - limit), "conflicts": clash}


def _to24(t: str):
    m = re.match(r"(\d{1,2}):(\d{2})\s*([AP]M)", t or "", re.I)
    if not m:
        return t
    h = int(m[1]) % 12 + (12 if m[3].upper() == "PM" else 0)
    return f"{h:02d}:{m[2]}"


# ---------------------------------------------------------------- 04 service health
def service_status(eng, connections: list[dict], report: list[dict], now: float | None = None):
    """Four System Status slots from real checks only: Available / Degraded / Offline / Unknown + the reason."""
    now = now or time.time()
    h = getattr(eng, "health", {}) or {}
    def recent(key, within=900):
        x = h.get(key) or {}
        ok, err = x.get("ok") or 0, x.get("err") or (0, "")
        return ok, err[0], err[1], (err[0] > ok and now - err[0] < within)
    out = []
    # AI intelligence
    ok, et, emsg, bad = recent("ai")
    if not getattr(eng, "client", None):
        out.append({"name": "AI intelligence", "state": "Offline", "detail": "No API key: answers are off"})
    elif bad:
        out.append({"name": "AI intelligence", "state": "Degraded", "detail": f"Last request failed: {emsg[:60]}"})
    elif ok:
        out.append({"name": "AI intelligence", "state": "Available", "detail": f"Claude answered {_ago(now - ok)}"})
    else:
        out.append({"name": "AI intelligence", "state": "Unknown", "detail": "No request since start-up"})
    # Voice services: wake word, microphone, speech recognition, voice
    parts, issues = [], []
    if getattr(eng, "oww", None) is None: issues.append("wake word not loaded")
    if getattr(eng, "stream", None) is None: issues.append("microphone not open")
    if getattr(eng, "mic_off", False): issues.append("microphone switched off")
    if not getattr(eng, "asr_engine", None) and getattr(eng, "whisper", None) is None: issues.append("speech recognition not loaded")
    tok, tet, temsg, tbad = recent("tts")
    if tbad: issues.append("voice output failing")
    if len(issues) >= 3 or "microphone not open" in issues:
        out.append({"name": "Voice services", "state": "Offline", "detail": "; ".join(issues).capitalize()})
    elif issues:
        out.append({"name": "Voice services", "state": "Degraded", "detail": "; ".join(issues).capitalize()})
    else:
        out.append({"name": "Voice services", "state": "Available", "detail": f"Wake word, {getattr(eng, 'asr_engine', None) or 'speech'} and voice ready"})
    # Agents & tools: registry + recent tool failures
    counts = {}
    for r in report:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    fails = h.get("tool_fail") or []
    fails = [f for f in fails if now - f[0] < 3600]
    avail, deg = counts.get("available", 0), counts.get("degraded", 0) + counts.get("permission required", 0)
    if not report:
        out.append({"name": "Agents & tools", "state": "Unknown", "detail": "Tool registry not loaded"})
    elif avail == 0:
        out.append({"name": "Agents & tools", "state": "Offline", "detail": "No tools available"})
    elif deg or len(fails) >= 2:
        out.append({"name": "Agents & tools", "state": "Degraded", "detail": f"{avail} available · {deg} need attention" + (f" · {len(fails)} failed in the last hour" if fails else "")})
    else:
        out.append({"name": "Agents & tools", "state": "Available", "detail": f"{avail} tools available"})
    # Connected integrations
    st = [c["status"] for c in connections]
    con, bad_i = st.count("available"), [c["name"] for c in connections if c["status"] in ("degraded", "failed", "permission required")]
    if not connections:
        out.append({"name": "Integrations", "state": "Unknown", "detail": "No integrations checked"})
    elif con == 0:
        out.append({"name": "Integrations", "state": "Offline", "detail": "Nothing connected"})
    elif bad_i:
        out.append({"name": "Integrations", "state": "Degraded", "detail": f"{', '.join(bad_i)} need attention"})
    else:
        out.append({"name": "Integrations", "state": "Available", "detail": f"{con} of {len(connections)} connected"})
    return out


def _ago(s):
    s = int(s)
    return "just now" if s < 60 else f"{s // 60} min ago" if s < 3600 else f"{s // 3600} h ago"


# ---------------------------------------------------------------- 10 knowledge classification (non-destructive)
CATEGORIES = ["Personal Profile", "Professional Knowledge", "Brand Knowledge", "Project Knowledge",
              "Workflows & Processes", "Interaction Preferences", "Reference Knowledge", "System Preferences"]
_RULES = [
    ("Interaction Preferences", r"\b(address|call me|ma'?am|tone|reply|replies|concise|language|voice[- ]first|speak|spelling|british|style of (?:writing|speech)|prefers? (?:short|concise|detailed))"),
    ("System Preferences", r"\b(setting|automation|auto[- ]?|shortcut|hotkey|permission|approve before|privacy|jarvis'?s own interface|interface must|panel|ui\b)"),
    ("Brand Knowledge", r"\b(brand|logo|typeface|font|colou?r|#[0-9a-f]{6}|guideline|plus jakarta|bai jamjuree|10x10 (?:red|brand))"),
    ("Workflows & Processes", r"\b(workflow|process|procedure|every (?:month|week|monday)|steps?|checklist|routine|how (?:i|she) (?:do|does))"),
    ("Project Knowledge", r"\b(campaign|project|roadmap|deck|event|exhibition|show|booth|portfolio|launch|deadline|post(?:s)? for)"),
    ("Professional Knowledge", r"\b(role|job|designer|marketing|social media|manager|team|colleague|works? (?:at|on|with)|responsib|adobe|photoshop|illustrator|tools?)"),
    ("Reference Knowledge", r"\b(source|reference|research|article|report|link|statistic|data)"),
    ("Personal Profile", r"\b(name|city|lives?|bangalore|bengaluru|born|family|birthday|hobby|likes?|personal)"),
]
_CAT_MAP = {"preference": "Interaction Preferences", "profile": "Personal Profile", "personal": "Personal Profile", "work": "Professional Knowledge",
            "brand": "Brand Knowledge", "project": "Project Knowledge", "workflow": "Workflows & Processes", "process": "Workflows & Processes",
            "reference": "Reference Knowledge", "research": "Reference Knowledge", "system": "System Preferences", "setting": "System Preferences"}


def classify(mem: dict) -> str:
    """Map one memory entry into the eight approved categories. Read-only: the stored entry is never changed."""
    text = f"{mem.get('field') or ''} {mem.get('content') or ''}".lower()
    for cat, rx in _RULES:
        if re.search(rx, text):
            return cat
    return _CAT_MAP.get((mem.get("category") or "").lower(), "Reference Knowledge" if mem.get("source", "").startswith("kb") else "Personal Profile"
                        if (mem.get("category") or "").lower() in ("fact", "") else "Professional Knowledge")


def when(ts):
    return dt.datetime.fromtimestamp(ts).strftime("%d %b %Y") if ts else None


# ---------------------------------------------------------------- 05 research evidence (rules applied to whatever the model sends)
EVID = ("verified", "single-source", "disputed", "unverified")


def research(a: dict) -> dict:
    """Normalise a research payload: findings become claims with source links and an evidence state the sources can support.
    'verified' needs two linked sources (or the model's explicit verification with one authoritative primary source);
    no linked source -> unverified. Category evidence = the weakest material state among its findings."""
    clip = lambda x, n: _plain(x or "").strip()[:n]
    cats = []
    for c in (a.get("categories") or [])[:6]:
        if not c.get("name"):
            continue
        srcs = [{"title": clip(x.get("title") or x.get("url"), 100), "url": clip(x.get("url"), 400), "publisher": clip(x.get("publisher"), 60),
                 "date": clip(x.get("date"), 30) or None, "type": clip(x.get("type"), 30)}
                for x in (c.get("sources") or [])[:8] if isinstance(x, dict) and (x.get("title") or x.get("url"))]
        finds = []
        for f in (c.get("findings") or [])[:8]:
            if isinstance(f, str):
                f = {"claim": f}
            if not f.get("claim"):
                continue
            idx = [i for i in (f.get("sources") or []) if isinstance(i, int) and 0 <= i < len(srcs)]
            if not idx and len(srcs) == 1 and f.get("sources") is None:
                idx = [0]
            ev = f.get("evidence") if f.get("evidence") in EVID else None
            if not idx:
                ev = "unverified" if ev != "disputed" else "disputed"
            elif ev in (None, "verified") and len(idx) < 2 and srcs[idx[0]].get("type", "").lower() not in ("organiser", "official", "primary", "government"):
                ev = "single-source"
            elif ev is None:
                ev = "verified" if len(idx) >= 2 else "single-source"
            finds.append({"claim": clip(f["claim"], 240), "value": clip(f.get("value"), 60) or None, "date": clip(f.get("date"), 30) or None, "sources": idx, "evidence": ev})
        states = [f["evidence"] for f in finds]
        cat_ev = "disputed" if "disputed" in states else "unverified" if not states or all(x == "unverified" for x in states) else \
                 "verified" if all(x == "verified" for x in states) else "single-source"
        if not srcs:
            cat_ev = "unverified"
        cats.append({"name": clip(c["name"], 50), "summary": clip(c.get("summary"), 200), "findings": finds, "sources": srcs, "evidence": cat_ev})
    ins = []
    for x in (a.get("insights") or [])[:4]:
        x = {"text": x} if isinstance(x, str) else x
        if x.get("text"):
            ins.append({"text": clip(x["text"], 240), "basis": x.get("basis") if x.get("basis") in ("evidence", "interpretation") else "interpretation"})
    extras = {}
    for k, n in (("statistics", 8), ("competitors", 6), ("timeline", 10), ("trends", 6), ("opportunities", 5), ("recommendations", 5)):
        v = [x for x in (a.get(k) or [])[:n] if x]
        if v:
            extras[k] = v
    return {"topic": clip(a.get("topic"), 90), "question": clip(a.get("question"), 200), "objective": clip(a.get("objective"), 200),
            "deliverable": clip(a.get("deliverable"), 120), "status": a.get("status") if a.get("status") in ("complete", "partial", "in progress") else "complete",
            "categories": cats, "insights": ins, "extras": extras}
