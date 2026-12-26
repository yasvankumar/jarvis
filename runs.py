"""Task runs (workflow engine records), v0.29.

One persistent record per request that does real work (two or more tool steps, a consequential action, or anything moved
to the background). Its status and stages are derived ONLY from execution evidence: the task records of the tools that
actually ran (completed / failed / waiting approval / expired / rejected / cancelled). A spoken answer is never treated as
proof that the requested action happened.
"""
from __future__ import annotations

import re
import threading
import time
import uuid

# tool -> meaningful stage (several tool calls of one kind form one stage; the calls stay visible inside it)
STAGE_OF = {
    "web_search": "Research the web", "web_fetch": "Read sources", "show_research": "Present research",
    "kb_search": "Search stored knowledge", "kb_sources": "Search stored knowledge", "recall": "Check memories", "review_memory": "Check memories",
    "suggest_memory": "Propose a memory", "remember": "Save a memory", "update_memory": "Update a memory", "correct_memory": "Update a memory",
    "forget": "Remove a memory",
    "find_files": "Find files", "list_folder": "Find files", "search_in_files": "Find files", "show_files": "Find files",
    "read_file": "Read documents", "read_data_file": "Read data", "list_data_files": "Read data", "analyze_data": "Calculate figures",
    "make_document": "Create document", "save_report": "Create document", "save_svg": "Create design file",
    "open_path": "Open the result", "open_url": "Open a web page",
    "view_design": "Look at the artwork", "show_creative": "Review / present creative work", "resize_for_socials": "Resize artwork",
    "generate_image": "Generate image",
    "open_app": "Open application", "switch_to_app": "Switch application", "close_app": "Close application", "arrange_window": "Arrange windows",
    "email_inbox": "Check email", "email_read": "Read email", "email_draft": "Draft email", "email_send": "Send email",
    "calendar_events": "Check calendar", "show_schedule": "Check calendar", "set_reminder": "Set reminder", "cancel_reminder": "Cancel reminder",
    "list_reminders": "Check reminders",
    "sheet_read": "Read Google Sheet", "sheets_list": "Find Google Sheets", "sheet_add_rows": "Update Google Sheet",
    "sheet_update": "Update Google Sheet", "sheet_create": "Create Google Sheet", "sheet_access": "Change sheet access",
    "copy_files": "Copy files", "move_files": "Move files", "rename_file": "Rename file", "zip_files": "Zip files",
    "recycle_files": "Remove files", "undo_file_change": "Undo file change",
    "add_note": "Update notes", "read_notes": "Read notes", "update_task": "Update to-dos", "show_tasks": "Check to-dos",
    "take_screenshot": "Look at the screen", "show_system": "Check the PC",
}
# tools that only change what's on screen: recorded inside a stage's details, never a stage of their own
UI_ONLY = {"show_panel", "open_workspace", "close_workspace", "set_mode", "list_capabilities", "show_context", "show_activity", "panel",
           "task_runs", "task_run"}
DONE, FAILED, RUNNING, BLOCKED, CANCELLED, EXPIRED = "complete", "failed", "running", "blocked", "cancelled", "expired"


def heuristic_title(text: str) -> str:
    """A short readable title from the request, until a better one is set. Never the raw prompt truncated mid-word."""
    t = re.sub(r"^\W*(?:hey |ok |okay )?(?:jarvis[, ]+)?", "", str(text or ""), flags=re.I).strip()
    t = re.sub(r"^(?:can|could|would) you (?:please )?|^please |^i (?:want|need) (?:you )?to |^let'?s ", "", t, flags=re.I)
    t = re.split(r"[.?!\n]| and then | then |, then ", t)[0]
    words = t.split()
    if len(words) > 7:
        words = words[:7]
        while words and words[-1].lower() in {"a", "an", "the", "for", "of", "to", "and", "on", "in", "with", "about"}:
            words.pop()
    title = " ".join(words).strip(" ,;:")
    return (title[:1].upper() + title[1:]) if title else "Task"


class RunManager:
    def __init__(self, store, labels=None, titler=None):
        self.store = store
        self.labels = labels or {}
        self.titler = titler            # optional callable(text) -> short title (quick model); failures fall back
        self.lock = threading.Lock()
        self.live = {}                  # run_id -> {"steps": [...], "answer": None}

    def new_id(self):
        return "WF-" + uuid.uuid4().hex[:6].upper()

    def start(self, request_id, text, background=False, kind=None):
        rid = self.new_id()
        self.store.run_new(rid, heuristic_title(text), text, kind or "", background, request_id)
        with self.lock:
            self.live[rid] = {"steps": []}
        if self.titler:
            threading.Thread(target=self._better_title, args=(rid, text), daemon=True).start()
        return rid

    def _better_title(self, rid, text):
        try:
            t = (self.titler(text) or "").strip().strip('"').strip()
            if 2 <= len(t) <= 60 and "\n" not in t:
                self.store.run_set(rid, title=t)
        except Exception:
            pass

    def set_background(self, rid):
        self.store.run_set(rid, background=1)

    def step(self, rid, tool, task_id, status, detail=""):
        """Record one execution in the run (status: completed / failed / waiting approval / expired / rejected / cancelled)."""
        with self.lock:
            st = self.live.setdefault(rid, {"steps": []})["steps"]
            for s in st:                       # an approval's task resolving later updates the same step
                if s["task"] == task_id:
                    s.update(status=status, detail=detail or s["detail"], t=time.time())
                    break
            else:
                st.append({"tool": tool, "task": task_id, "status": status, "detail": detail, "t": time.time()})
            steps = list(st)
        self.store.run_set(rid, stages=self.stages(steps), status=self.status(steps, final=False))

    def stages(self, steps):
        """Meaningful stages in order of first occurrence; each stage's state comes from its executions."""
        out, index = [], {}
        for s in steps:
            name = STAGE_OF.get(s["tool"]) or ("Update the screen" if s["tool"] in UI_ONLY else self.labels.get(s["tool"], s["tool"]))
            if name not in index:
                index[name] = len(out)
                out.append({"name": name, "calls": [], "ui_only": s["tool"] in UI_ONLY})
            out[index[name]]["calls"].append({"tool": s["tool"], "label": self.labels.get(s["tool"], s["tool"]), "status": s["status"],
                                              "detail": (s.get("detail") or "")[:300], "t": s["t"], "task": s["task"]})
        for g in out:
            last = g["calls"][-1]["status"]
            g["status"] = {"completed": DONE, "failed": FAILED, "waiting approval": BLOCKED, "expired": EXPIRED, "rejected": CANCELLED,
                           "cancelled": CANCELLED, "running": RUNNING, "interrupted": FAILED}.get(last, RUNNING)
            g["recovered"] = g["status"] == DONE and any(c["status"] == "failed" for c in g["calls"])
            g["started"], g["ended"] = g["calls"][0]["t"], g["calls"][-1]["t"]
        return out

    @staticmethod
    def status(steps, final=True, cancelled=False):
        real = [s for s in steps if s["tool"] not in UI_ONLY]
        if cancelled:
            return "cancelled"
        if any(s["status"] == "waiting approval" for s in real):
            return "waiting approval"
        if not final:
            return "running"
        if not real:
            return "completed"
        last_by_tool = {}
        for s in real:
            last_by_tool[s["tool"]] = s["status"]
        states = list(last_by_tool.values())
        if all(x == "completed" for x in states):
            return "completed"
        if any(x == "completed" for x in states):
            return "partially completed"
        if all(x == "expired" for x in states):
            return "expired"
        if all(x in ("rejected", "cancelled") for x in states):
            return "cancelled"
        return "failed"

    def finish(self, rid, answer=None, cancelled=False, deliverables=None):
        with self.lock:
            steps = list(self.live.get(rid, {}).get("steps", []))
        stages = self.stages(steps)
        status = self.status(steps, final=True, cancelled=cancelled)
        errs = [{"stage": g["name"], "call": c["label"], "detail": c["detail"]} for g in stages for c in g["calls"]
                if c["status"] in ("failed", "expired") and not g["recovered"]]
        kw = dict(stages=stages, status=status, errors=errs, ended=time.time())
        if deliverables is not None:
            kw["deliverables"] = deliverables
        if answer:
            kw["cancel"] = None
        self.store.run_set(rid, **kw)
        if answer is not None:
            self.store.run_set(rid, result=str(answer)[:8000])
        return status

    def describe(self, run):
        """Structured, model-readable record (what the intelligence layer gets back)."""
        if not run:
            return None
        hm = lambda t: time.strftime("%d %b %H:%M", time.localtime(t)) if t else None
        return {"id": run["id"], "title": run["title"], "status": run["status"], "background": bool(run["background"]),
                "request": run["request"][:500], "started": hm(run["created"]), "updated": hm(run["updated"]), "ended": hm(run["ended"]),
                "stages": [{"name": g["name"], "status": g["status"], "calls": [f"{c['label']}: {c['status']}" for c in g["calls"]]}
                           for g in run["stages"] if not g.get("ui_only")],
                "errors": run["errors"], "deliverables": run["deliverables"], "result": (run.get("result") or "")[:1500]}
