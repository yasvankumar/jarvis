"""Task-driven presentation (Design Bible V4, Phase 1 foundation).

The foreground task decides what the screen shows. This module only *decides*; it never invents data and it
never opens an interface that the owner has not approved yet (config "approved_interfaces", empty in Phase 1).

  route(text)         -> which kind of task a request is (keyword rules: free, local, instant)
  Session             -> separated concerns: conversation state, foreground task, background work, display mode,
                         accent, status. Background work never overrides the foreground.
  presentation()      -> what the UI should do now, given what is approved
  capabilities_for()  -> the real capability status a task depends on (from the existing registry)
  provenance(), compare_texts(), compare_images() -> shared retrieval/comparison hooks with provenance
"""
import difflib
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

# interface atlas (Bible V4). "palette" = functional accent family in ui/foundation/tokens.css
INTERFACES = {
    "standby":       {"id": "01", "name": "Ambient Standby", "palette": None},
    "conversation":  {"id": "02", "name": "Activation & Conversation", "palette": "conversation"},
    "dashboard":     {"id": "03", "name": "Personal Intelligence Dashboard", "palette": "dashboard"},
    "command":       {"id": "04", "name": "Command Centre", "palette": "command"},
    "research":      {"id": "05", "name": "Research & Discovery", "palette": "research"},
    "creative":      {"id": "06", "name": "Creative Intelligence", "palette": "creative"},
    "diagnostics":   {"id": "07", "name": "System Diagnostics", "palette": "diagnostics"},
    "workflow":      {"id": "08", "name": "Workflow Execution", "palette": "workflow"},
    "communication": {"id": "09", "name": "Communication & Calendar", "palette": "communication"},
    "knowledge":     {"id": "10", "name": "Knowledge & Learning Centre", "palette": "knowledge"},
    "alerts":        {"id": "11", "name": "Alerts & Permissions", "palette": None},      # semantic colours only
    "compact":       {"id": "12", "name": "Compact Mode", "palette": None},             # inherits foreground
    "orb":           {"id": "13", "name": "Orb Mode", "palette": None},                 # inherits foreground
}

# order matters: the first matching rule wins; phrases are deliberately specific to avoid hijacking chat
RULES = [
    ("diagnostics",   r"\b(cpu|gpu|ram|memory usage|disk space|storage space|temperature|overheat|(?:pc|laptop|computer|system) (?:health|performance|slow|lag)|running slow|processes|task manager|diagnos)"),
    ("command",       r"\b(command cent(?:re|er)|what are you (?:doing|working on)|what(?:'s| is) connected|operational overview|system status|your status|which (?:apps|models) are connected)\b"),
    ("workflow",      r"\b(workflow|progress (?:on|of)|how far (?:along|are you)|stages?|execution|pipeline|where are you with)\b"),
    ("communication", r"\b(calendar|schedule|meeting|meetings|agenda|appointment|email|emails|inbox|message from|reply to|draft (?:a |an )?(?:reply|email|message))\b"),
    ("knowledge",     r"\b(what do you know|what you know|your memory|memories|remember about me|knowledge base|preferences|learned|learnt|forget (?:that|what))\b"),
    ("creative",      r"\b(banner|poster|flyer|creative|artwork|design review|review (?:this|my) (?:design|post|creative|artwork|banner)|og image|thumbnail|carousel post|social post|caption|mockup|compare (?:these|the) (?:versions|designs))\b"),
    ("research",      r"\b(research|investigate|competitor|competitors|market trends?|industry|find out about|look into|event (?:research|intel)|trade show|exhibitors?)\b"),
    ("dashboard",     r"\b(brief me|briefing|my day|today'?s (?:focus|priorities)|my priorities|what'?s on (?:today|my plate)|good morning|daily overview)\b"),
]
_RX = [(k, re.compile(rx, re.I)) for k, rx in RULES]


def route(text, context=None):
    """Task kind for a request, or None for plain conversation. Keeps the current task for short follow-ups."""
    t = (text or "").strip()
    if not t:
        return None
    for kind, rx in _RX:
        if rx.search(t):
            return kind
    if context and context.get("task") and len(t.split()) <= 8:      # "and the next one?", "make it shorter"
        return context["task"]
    return None


@dataclass
class Session:
    conversation: str = "idle"          # idle | listening | processing | speaking
    task: str = None                    # foreground task kind (routed)
    title: str = ""
    display: str = "immersive"          # immersive | command | compact | orb | fullscreen (existing display modes)
    background: list = field(default_factory=list)   # [{"text":..., "started":...}] never takes over the foreground
    status: dict = field(default_factory=dict)       # assistant / mic / speaker: real runtime values only
    started: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    history: list = field(default_factory=list)      # recent foreground tasks, for continuity

    def focus(self, kind, title=""):
        if kind and kind != self.task:
            if self.task:
                self.history = (self.history + [self.task])[-6:]
            self.task, self.title = kind, title
        self.last_activity = time.time()

    def clear(self):
        if self.task:
            self.history = (self.history + [self.task])[-6:]
        self.task, self.title = None, ""


def presentation(session, approved, voice_state="standby"):
    """What the screen should do. Unapproved interfaces fall back to the current, approved behaviour."""
    task = session.task
    iface = INTERFACES.get(task) if task else None
    allowed = bool(iface) and task in set(approved or [])
    out = {"conversation": session.conversation, "display": session.display, "status": session.status,
           "background": [{"text": b.get("text", "")[:80], "since": b.get("started")} for b in session.background],
           "routed": task, "routed_interface": iface["id"] if iface else None, "approved": allowed,
           "task": None, "interface": None, "title": "", "core": {}}
    if allowed:
        out.update(task=task, interface=iface["id"], title=iface["name"].upper() if task != "conversation" else "",
                   core={"position": "left", "scale": .82, "brightness": 1.0})
    return out


def capabilities_for(task, registry_status):
    """Real status (available / disconnected / permission required / unsupported / degraded) of what a task needs.
    registry_status: {tool_name: status} from the existing capability registry. Nothing is assumed connected."""
    needs = {
        "research": ["web_search", "find_files", "search_in_files", "read_file", "kb_search", "show_events"],
        "creative": ["review_latest_design", "save_svg", "resize_for_socials", "read_style", "find_files"],
        "diagnostics": ["show_system", "take_screenshot"],
        "communication": ["calendar_events", "email_inbox", "email_read", "email_draft", "email_send", "list_reminders", "set_reminder", "teams"],
        "knowledge": ["recall", "review_memory", "kb_search", "kb_sources", "list_workflows"],
        "workflow": ["list_workflows", "show_workflow", "run_workflow", "show_activity"],
        "dashboard": ["show_briefing", "show_tasks", "list_reminders", "show_schedule"],
        "command": ["list_capabilities", "show_system", "show_activity", "list_workflows"],
    }.get(task, [])
    return {n: registry_status.get(n, "unsupported") for n in needs}


# ------------------------------------------------------------------ shared retrieval / comparison hooks
def provenance(path):
    """Where a piece of context came from: shown next to anything taken from the owner's files."""
    p = Path(path)
    try:
        st = p.stat()
        return {"path": str(p), "name": p.name, "folder": str(p.parent), "size": st.st_size, "modified": st.st_mtime}
    except OSError:
        return {"path": str(p), "name": p.name, "folder": str(p.parent), "missing": True}


def compare_texts(a_text, b_text, a_label="A", b_label="B", max_lines=40):
    """Line-level comparison of two documents (shared by Creative review, Knowledge corrections, Research)."""
    a, b = (a_text or "").splitlines(), (b_text or "").splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    changes = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        changes.append({"op": op, a_label: a[i1:i2][:5], b_label: b[j1:j2][:5]})
        if len(changes) >= max_lines:
            break
    return {"similarity": round(sm.ratio() * 100, 1), "changes": changes, "labels": [a_label, b_label]}


def compare_images(paths):
    """Facts about artwork versions for side-by-side review: true size and aspect ratio. No scores are invented."""
    out = []
    for p in paths:
        info = provenance(p)
        try:
            from PIL import Image
            with Image.open(p) as im:
                w, h = im.size
            g = _gcd(w, h)
            info.update(width=w, height=h, aspect=f"{w // g}:{h // g}", orientation="portrait" if h > w else "landscape" if w > h else "square")
        except Exception:
            info.update(readable=False)
        out.append(info)
    return out


def _gcd(a, b):
    while b:
        a, b = b, a % b
    return a or 1
