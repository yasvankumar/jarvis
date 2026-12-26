"""Jarvis's real data sources, wrapped as datastate feeds (shared foundation, approved 28 Nov 2026).

Each adapter returns real data or raises the matching state: Unavailable (not connected / not installed),
Denied (access refused), Empty (answered with nothing) or any other exception (failed -> stale if cached).
No adapter ever substitutes sample values or turns "unknown" into zero.
"""
from __future__ import annotations

import imaplib
import mail as M
import re
import time

import datetime as dt

import content as C
import datastate as DS
import workspaces_data as WD

AUTH_RX = re.compile(r"auth|credential|password|login|invalid.*(user|pass)|application-specific", re.I)

# which feeds each view needs (Standby uses none; 11–13 out of scope)
VIEW_FEEDS = {
    "dashboard": ["focus", "schedule", "inbox", "events", "jobs", "approvals"],
    "command": ["services", "jobs", "telemetry", "approvals", "activity", "connections", "models", "memory"],
    "diagnostics": ["telemetry"],
    "workflow": ["workflow"],
    "communication": ["agenda", "inbox"],
    "knowledge": ["memory"],
    "context": ["jobs"],
    "research": [], "creative": [],
}


def _system(eng):
    d = WD.system(eng)
    if not d.get("available"):
        raise DS.Unavailable(d.get("note") or "System readings aren't available on this PC")
    return d


def _jobs(eng):
    live, done = WD.jobs(eng)
    return {"live": live, "finished": done}


def _approvals(eng):
    now = time.time()
    with eng.approvals.lock:
        return [{"token": a.token, "summary": a.summary[:120], "expires": int(a.expires - now)}
                for a in eng.approvals.pending.values() if now <= a.expires]


def _inbox(eng, limit=6):
    """Per-account result so a disconnected or refused account is never counted as zero mail."""
    st = eng.mail_status()
    accounts, msgs = {}, []
    for key, conn in (("outlook", eng.outlook), ("gmail", eng._gmail())):
        if not st[key]["connected"] or conn is None:
            accounts[key] = {"state": "unavailable", "reason": st[key].get("note") or "Not connected"}
            continue
        last = getattr(eng, "_mail_last_ok", {}).get(key)
        try:
            got = conn.inbox(unread_only=True, limit=limit)
            msgs += got
            eng._mail_last_ok = {**getattr(eng, "_mail_last_ok", {}), key: time.time()}
            accounts[key] = {"state": "ready" if got else "empty", "count": len(got), "detail": "connected", "last_sync": time.time()}
        except (imaplib.IMAP4.error, PermissionError) as ex:
            accounts[key] = {"state": "denied", "detail": "auth_required", "reason": "Sign-in refused: check the app password in Settings", "last_sync": last}
        except Exception as ex:                                   # noqa: BLE001
            detail, reason = M.classify_error(ex, "Outlook" if key == "outlook" else "Gmail")
            denied = detail in ("auth_required", "permission_unavailable") or bool(AUTH_RX.search(str(ex)))
            accounts[key] = {"state": "denied" if denied else "failed", "detail": detail, "reason": reason, "last_sync": last}
    live = [k for k, a in accounts.items() if a["state"] in ("ready", "empty")]
    if not live:
        states = {a["state"] for a in accounts.values()}
        if states <= {"unavailable"}:
            raise DS.Unavailable("No email account connected")
        if "denied" in states and "failed" not in states:
            raise DS.Denied(next(a["reason"] for a in accounts.values() if a["state"] == "denied"))
        raise RuntimeError("; ".join(a["reason"] for a in accounts.values() if a["state"] != "unavailable"))
    who = lambda f: re.sub(r"\s*<[^>]*>", "", f).strip(' "') or f
    return {"messages": [{"id": m["id"], "from": who(m["from"])[:40], "subject": m["subject"][:90], "received": m["received"],
                          "account": m["account"]} for m in msgs[:limit * 2]],
            "accounts": accounts, "partial": len(live) < len([a for a in accounts.values() if a["state"] != "unavailable"])}


def _agenda(eng, days=3):
    """09: three days, up to 4 items a day on screen (the rest on expansion), overlaps marked. Calendar state kept apart from reminders."""
    d = WD.agenda(eng, days)
    d["calendar_state"] = ("failed" if d.get("calendar_error") else "ready") if d["calendar_connected"] else "unavailable"
    for day in d["days"]:
        cl = C.conflicts(day["events"])
        names = {c["a"] for c in cl} | {c["b"] for c in cl}
        for e in day["events"]:
            e["conflict"] = e["title"] in names
        day["conflicts"] = cl
    return d


def _schedule(eng):
    """03 Schedule: today only — ongoing first, then upcoming; up to 4; overlaps marked."""
    d = WD.agenda(eng, 1)
    out = C.schedule_today(d["days"][0], dt.datetime.now())
    out["calendar_state"] = ("failed" if d.get("calendar_error") else "ready") if d["calendar_connected"] else "unavailable"
    out["calendar_note"] = d.get("calendar_error") or ("" if d["calendar_connected"] else "Outlook calendar not connected · reminders only")
    return out


def _focus(eng):
    """03 Today's Focus: confirmed tasks from notes, overdue and due-today first; ring over today's list only;
    Jarvis's suggestions separate and never counted."""
    if not hasattr(eng, "read_notes"):
        raise DS.Unavailable("Notes aren't set up")
    today = dt.date.today()
    open_tasks = eng.read_notes()
    lines = eng.notes_lines() if hasattr(eng, "notes_lines") else []
    done = [l[6:].split(" · done")[0].strip() for l in lines if l.startswith("- [x] ") and l.rstrip().endswith(f"· done {today:%d %b}")]
    f = C.focus(open_tasks, done, today)
    try:
        ev = _events(eng)
    except Exception:
        ev = []
    f["suggestions"] = C.suggestions(ev, f["items"], today)
    hour = dt.datetime.now().hour
    f["greeting"] = f"{'Good morning' if hour < 12 else 'Good afternoon' if hour < 17 else 'Good evening'}, ma'am."
    f["done_today"] = len(done)
    return f


def _events(eng):
    """03 Upcoming Events: next 3 from the owner's events sheet with a countdown; never invented."""
    import panels as P
    name, cols, rows = P.events_table(eng.data_dir())
    if not rows:
        raise DS.Unavailable("No events list yet (add events.xlsx or events.csv to the data folder)")
    up = C.events_upcoming(cols, rows, dt.date.today(), limit=3)
    for e in up:
        e["source"] = name
    return up


def _notes(eng):
    if not hasattr(eng, "read_notes"):
        raise DS.Unavailable("Notes aren't set up")
    return WD.tasks(eng)


def _memory(eng):
    """10 + 04: the eight approved categories through a read-only classification layer; stored entries untouched."""
    kn = eng.kn
    approved = kn.list("approved", limit=1000)
    pending = sorted(kn.list("pending", limit=300), key=lambda m: m.get("created") or 0)     # oldest actionable first; all of them
    cats = {c: [] for c in C.CATEGORIES}

    def history(m):        # earlier versions of the same logical memory (deleted/rejected versions carry no text)
        if (m.get("version") or 1) <= 1 or not hasattr(kn, "versions"):
            return []
        return [{"version": v["version"], "status": v["status"], "content": v["content"], "when": C.when(v["created"])}
                for v in kn.versions(m["id"]) if v["id"] != m["id"] and v["content"]][-4:]

    for m in approved:
        cats[C.classify(m)].append({"id": m["id"], "title": m.get("field") or "", "content": m["content"], "source": m.get("source") or "",
                                    "learned": C.when(m.get("created")), "approved": C.when(m.get("approved_at")), "status": m.get("status"),
                                    "original_category": m.get("category"), "sensitivity": m.get("sensitivity"),
                                    "logical_id": m.get("logical_id"), "version": m.get("version") or 1, "history": history(m)})

    def target(m):         # what a pending refinement/correction would change: shown side by side
        to = m.get("relates_to")
        t = kn.get(to) if to and hasattr(kn, "get") else None
        return {"id": t.get("logical_id") or t["id"], "version": t.get("version") or 1, "content": t["content"]} if t and t.get("content") else None
    sources = [{"namespace": r[0], "source": r[1], "version": r[2], "chunks": r[3], "checked": C.when(r[4]), "status": r[5]} for r in kn.kb_sources()]
    wfs = []
    for name in kn.workflow_names():
        w = kn.workflow(name)
        if w:
            dfn = w["definition"] or {}
            steps = [st.get("do") if isinstance(st, dict) else str(st) for st in dfn.get("steps", [])]
            wfs.append({"name": w["name"], "version": w["version"], "status": w["status"], "steps": steps, "triggers": dfn.get("triggers", []),
                        "inputs": dfn.get("inputs", []), "approvals": [st.get("do") for st in dfn.get("steps", []) if isinstance(st, dict) and st.get("checkpoint")],
                        "approved": C.when(w.get("approved_at"))})
    locked = bool(getattr(eng, "memory_locked", False))
    if locked:                                     # counts only; no contents while memory is locked
        return {"approved": len(approved), "pending_count": len(pending), "pending": [], "categories": {c: [] for c in C.CATEGORIES},
                "category_counts": {k: len(v) for k, v in cats.items()}, "sources": sources, "workflows": wfs, "locked": True}
    return {"approved": len(approved), "pending_count": len(pending),
            "pending": [{"id": m["id"], "content": m["content"], "category": C.classify(m), "source": m.get("source") or "",
                         "proposed": C.when(m.get("created")), "sensitivity": m.get("sensitivity"), "update": bool(m.get("field") or m.get("relates_to")),
                         "relation": m.get("relation"), "target": target(m)} for m in pending],
            "categories": {k: v for k, v in cats.items()}, "category_counts": {k: len(v) for k, v in cats.items()},
            "sources": sources, "workflows": wfs, "locked": bool(getattr(eng, "memory_locked", False))}


def _activity(eng):
    rows = eng.store.activity(limit=12, since=time.time() - 3 * 86400)
    out = []
    for ts, role, ver, tool, target, decision, outcome in rows:
        failed = decision != "allow" or str(outcome or "").startswith(("failed", "cancelled"))
        out.append({"time": dt.datetime.fromtimestamp(ts).strftime("%H:%M"), "ts": ts,
                    "text": tool.replace("_", " ").capitalize() + (f": {str(target)[:40]}" if target else ""),
                    "status": "failed" if str(outcome or "").startswith("failed") else "blocked" if decision != "allow" else "complete",
                    "error": bool(failed)})
    return out


def _services(eng):
    return C.service_status(eng, WD.connections(eng), eng.reg.report())


def register(feeds: DS.Feeds, eng) -> DS.Feeds:
    feeds.register("telemetry", lambda: _system(eng), "telemetry", "psutil on this PC")
    feeds.register("jobs", lambda: _jobs(eng), "tasks", "Jarvis task registry", is_empty=lambda d: not d["live"] and not d["finished"])
    feeds.register("approvals", lambda: _approvals(eng), "tasks", "Approval registry")
    feeds.register("workflow", lambda: eng._ws_workflow(), "tasks", "Jarvis execution records", is_empty=lambda d: not d["stages"] and not d["finished"])
    feeds.register("activity", lambda: _activity(eng), "tasks", "Jarvis activity log")
    feeds.register("services", lambda: _services(eng), "services", "Live service checks")
    feeds.register("connections", lambda: WD.connections(eng), "services", "Tool registry and account status")
    feeds.register("models", lambda: WD.models(eng, getattr(eng, "model_name", "claude")), "services", "Runtime configuration")
    feeds.register("inbox", lambda: _inbox_ranked(eng), "mail", "Outlook (classic) and Gmail", is_empty=lambda d: not d["messages"])
    feeds.register("agenda", lambda: _agenda(eng), "calendar", "Outlook calendar and Jarvis reminders",
                   is_empty=lambda d: not any(x["events"] or x["reminders"] for x in d["days"]))
    feeds.register("schedule", lambda: _schedule(eng), "calendar", "Outlook calendar and Jarvis reminders", is_empty=lambda d: not d["items"])
    feeds.register("focus", lambda: _focus(eng), "notes", "notes.md", is_empty=lambda d: False)
    feeds.register("events", lambda: _events(eng), "notes", "events list")
    feeds.register("notes", lambda: _notes(eng), "notes", "notes.md")
    feeds.register("memory", lambda: _memory(eng), "memory", "Jarvis memory registry",
                   is_empty=lambda d: not d["approved"] and not d["pending_count"])
    return feeds


def _inbox_ranked(eng):
    d = _inbox(eng, limit=8)
    d["messages"] = C.rank_mail(d["messages"], limit=0)
    return d
