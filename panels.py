"""
Contextual panels for Jarvis Desktop.

Everything that appears on screen passes through clean_payload(): a fixed set of
component types, plain strings only, size limits. The model never sends markup or
code to the interface; it sends structured data that this module validates.
All data helpers return real readings or say plainly that something is unavailable.
"""
import base64
import csv
import ctypes
import datetime as dt
import io
import os
import re
import shutil
import socket
import subprocess
from pathlib import Path

KINDS = {"briefing", "calendar", "tasks", "design", "events", "email", "research",
         "system", "files", "info", "notice", "reminder"}
PRIVATE_KINDS = {"briefing", "calendar", "tasks", "events", "email", "files", "design"}
DEFAULT_SIDE = {"briefing": "left", "calendar": "left", "events": "left", "tasks": "right",
                "system": "right", "files": "right", "email": "right", "info": "right",
                "notice": "right", "reminder": "right", "design": "right", "research": "right"}
TITLES = {"briefing": "Today", "calendar": "Schedule", "tasks": "Tasks", "design": "Design review",
          "events": "Exhibitions & events", "email": "Email", "research": "Research", "system": "System",
          "files": "Files", "info": "Notes", "notice": "Notice", "reminder": "Reminder"}
SIZES = {"small", "medium", "workspace"}
SIDES = {"auto", "left", "right", "bottom"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
DO_ACTIONS = {"unlock", "close", "pin", "expand", "resume"}       # buttons that run a fixed client action


_MD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|`([^`]+)`")


def plain(x):
    """Panel fields are plain text: Markdown emphasis markers from the model are removed, never shown literally (v0.29)."""
    t = _MD.sub(lambda m: m.group(1) or m.group(2) or m.group(3), str(x if x is not None else ""))
    return re.sub(r"^\s*#{1,4}\s+", "", t)


def _s(x, n=300):
    return " ".join(plain(x).split())[:n]


def _num(x, lo=None, hi=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def image_data_url(path, max_side=1100):
    from PIL import Image
    img = Image.open(path)
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _allowed(path: Path, roots):
    try:
        p = path.expanduser().resolve()
    except Exception:
        return False
    return any(p == r or r in p.parents for r in roots)


def clean_component(c, roots=(), newest_image=None):
    """One component -> validated dict, or None. Unknown types are dropped."""
    if not isinstance(c, dict):
        return None
    t = c.get("type")
    if t == "text":
        return {"type": "text", "text": _s(c.get("text"), 1500)} if c.get("text") else None
    if t == "doc":
        txt = str(c.get("text") or "")[:12000]
        return {"type": "doc", "text": txt} if txt.strip() else None
    if t == "list":
        items = [_s(x, 240) for x in (c.get("items") or [])[:12] if _s(x)]
        return {"type": "list", "items": items} if items else None
    if t == "checklist":
        out = []
        for it in (c.get("items") or [])[:20]:
            if isinstance(it, str):
                it = {"text": it}
            if not isinstance(it, dict) or not _s(it.get("text")):
                continue
            row = {"text": _s(it["text"], 200), "done": bool(it.get("done"))}
            if isinstance(it.get("note"), int) and it["note"] >= 0:
                row["note"] = it["note"]                     # real index in notes.md: ticking it completes the note
            out.append(row)
        return {"type": "checklist", "items": out} if out else None
    if t == "timeline":
        out = [{"time": _s(i.get("time"), 24), "title": _s(i.get("title"), 140), "detail": _s(i.get("detail"), 200)}
               for i in (c.get("items") or [])[:16] if isinstance(i, dict) and _s(i.get("title"))]
        return {"type": "timeline", "items": out} if out else None
    if t == "table":
        cols = [_s(x, 40) for x in (c.get("columns") or [])[:6]]
        rows = [[_s(v, 160) for v in (r or [])[:len(cols) or 6]] for r in (c.get("rows") or [])[:40] if isinstance(r, list)]
        return {"type": "table", "columns": cols, "rows": rows} if rows else None
    if t == "stats":
        out = []
        for i in (c.get("items") or [])[:10]:
            if not isinstance(i, dict) or not _s(i.get("label")):
                continue
            row = {"label": _s(i["label"], 40), "value": _s(i.get("value"), 60)}
            pct = _num(i.get("pct"), 0, 100)
            if pct is not None:
                row["pct"] = round(pct, 1)
            out.append(row)
        return {"type": "stats", "items": out} if out else None
    if t == "bars":
        out = [{"label": _s(i.get("label"), 40), "value": v} for i in (c.get("items") or [])[:14]
               if isinstance(i, dict) and (v := _num(i.get("value"))) is not None]
        return {"type": "bars", "items": out, "unit": _s(c.get("unit"), 12)} if out else None
    if t == "palette":
        out = []
        for i in (c.get("colors") or [])[:10]:
            if isinstance(i, str):
                i = {"hex": i}
            hx = _s((i or {}).get("hex"), 9)
            if len(hx) in (4, 7) and hx.startswith("#") and all(ch in "0123456789abcdefABCDEF" for ch in hx[1:]):
                out.append({"hex": hx, "name": _s(i.get("name"), 40)})
        return {"type": "palette", "colors": out} if out else None
    if t == "fonts":
        out = [{"name": _s(i.get("name"), 50), "role": _s(i.get("role"), 80)} for i in (c.get("items") or [])[:8]
               if isinstance(i, dict) and _s(i.get("name"))]
        return {"type": "fonts", "items": out} if out else None
    if t == "sources":
        out = []
        for i in (c.get("items") or [])[:10]:
            if isinstance(i, dict) and str(i.get("url", "")).startswith(("https://", "http://")):
                out.append({"title": _s(i.get("title") or i["url"], 120), "url": str(i["url"])[:500]})
        return {"type": "sources", "items": out} if out else None
    if t == "files":
        out = []
        for i in (c.get("items") or [])[:20]:
            if isinstance(i, str):
                i = {"path": i}
            p = Path(str((i or {}).get("path", "")))
            if p.name and _allowed(p, roots) and p.exists():
                out.append({"name": _s(i.get("name") or p.name, 120), "path": str(p), "meta": _s(i.get("meta"), 80)})
        return {"type": "files", "items": out} if out else None
    if t == "gallery":
        paths = []
        if c.get("from") == "latest_review" and newest_image:
            paths.append(Path(newest_image))
        paths += [Path(str(x)) for x in (c.get("paths") or [])[:6]]
        imgs = []
        for p in paths[:6]:
            if p.suffix.lower() in IMAGE_TYPES and _allowed(p, roots) and p.exists():
                try:
                    imgs.append({"src": image_data_url(p), "caption": _s(p.name, 80), "path": str(p)})
                except Exception:
                    pass
        if c.get("images"):                                       # already-built previews (from Jarvis itself)
            imgs += [i for i in c["images"] if isinstance(i, dict) and str(i.get("src", "")).startswith("data:image/")][:6]
        return {"type": "gallery", "images": imgs} if imgs else None
    if t == "progress":
        v = _num(c.get("value"), 0, 1)
        return {"type": "progress", "label": _s(c.get("label"), 80), **({"value": v} if v is not None else {})}
    if t == "memlist":                       # review list: each item with Approve / Edit / Reject (or Delete)
        out = []
        for i in (c.get("items") or [])[:300]:    # v0.29: every pending item (the count shown must be the real count)
            if isinstance(i, dict) and re.fullmatch(r"m-[0-9a-f]{8}", str(i.get("id", ""))) and _s(i.get("text")):
                out.append({"id": i["id"], "label": _s(i.get("label"), 40), "text": _s(i["text"], 600), "pending": bool(i.get("pending")),
                            "meta": _s(i.get("meta"), 120)})
        return {"type": "memlist", "items": out} if out else None
    if t == "notice":
        tone = c.get("tone") if c.get("tone") in ("info", "warn", "lock", "error") else "info"
        return {"type": "notice", "tone": tone, "text": _s(c.get("text"), 400)} if c.get("text") else None
    if t == "actions":
        out = []
        for i in (c.get("items") or [])[:5]:
            if not isinstance(i, dict) or not _s(i.get("label")):
                continue
            if re.fullmatch(r"mem:edit:m-[0-9a-f]{8}", str(i.get("do", ""))):
                out.append({"label": _s(i["label"], 40), "do": i["do"], "say": str(i.get("say", ""))[:640]})
            elif i.get("do") in DO_ACTIONS or re.fullmatch(r"(?:approve|decline):[0-9a-f]{12}|mem:(?:approve|reject|delete):m-[0-9a-f]{8}", str(i.get("do", ""))):
                out.append({"label": _s(i["label"], 40), "do": i["do"]})
            elif _s(i.get("say")):
                out.append({"label": _s(i["label"], 40), "say": _s(i["say"], 300)})
        return {"type": "actions", "items": out} if out else None
    return None


def clean_payload(raw, roots=(), newest_image=None):
    kind = raw.get("kind") if raw.get("kind") in KINDS else "info"
    comps = [x for x in (clean_component(c, roots, newest_image) for c in (raw.get("components") or [])[:12]) if x]
    size = raw.get("size") if raw.get("size") in SIZES else "small"
    side = raw.get("side") if raw.get("side") in SIDES else "auto"
    return {"kind": kind, "title": _s(raw.get("title") or TITLES.get(kind, "Info"), 80), "size": size,
            "side": side, "components": comps, "private": kind in PRIVATE_KINDS,
            "subtitle": _s(raw.get("subtitle"), 80)}


# ----------------------------------------------------------- real readings ---
def _mem_windows():
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS(); m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullTotalPhys, m.ullTotalPhys - m.ullAvailPhys


def _battery_windows():
    class PS(ctypes.Structure):
        _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte), ("BatteryLifePercent", ctypes.c_byte),
                    ("SystemStatusFlag", ctypes.c_byte), ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
    s = PS()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return None
    if s.BatteryFlag & 128 or (s.BatteryLifePercent & 0xFF) == 255:
        return None                                        # no battery (desktop PC)
    return (s.BatteryLifePercent & 0xFF), s.ACLineStatus == 1


def _gb(b):
    return f"{b / 1024 ** 3:.1f} GB"


def system_snapshot(extra_tasks=()):
    """Genuine readings only. Anything that can't be measured is reported as unavailable."""
    stats, notes = [], []
    try:
        import psutil
    except Exception:
        psutil = None
    if psutil:
        cpu = psutil.cpu_percent(interval=0.6)
        stats.append({"label": "CPU", "value": f"{cpu:.0f}%", "pct": cpu})
        vm = psutil.virtual_memory()
        stats.append({"label": "Memory", "value": f"{_gb(vm.used)} of {_gb(vm.total)}", "pct": vm.percent})
    else:
        notes.append("CPU reading needs one extra package; Jarvis is installing it in the background.")
        if os.name == "nt":
            total, used = _mem_windows()
            stats.append({"label": "Memory", "value": f"{_gb(used)} of {_gb(total)}", "pct": used / total * 100})
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        name, util, mu, mt = [x.strip() for x in out.stdout.strip().splitlines()[0].split(",")]
        stats.append({"label": "GPU", "value": f"{util}% · {name}", "pct": float(util)})
    except Exception:
        notes.append("GPU usage isn't available from this graphics driver.")
    bat = None
    if psutil and getattr(psutil, "sensors_battery", None):
        b = psutil.sensors_battery()
        bat = (b.percent, b.power_plugged) if b else None
    elif os.name == "nt":
        bat = _battery_windows()
    if bat:
        stats.append({"label": "Battery", "value": f"{bat[0]:.0f}%{' · charging' if bat[1] else ''}", "pct": bat[0]})
    drives = [f"{c}:\\" for c in "CDEF"] if os.name == "nt" else ["/"]
    for d in drives:
        if os.path.exists(d):
            u = shutil.disk_usage(d)
            stats.append({"label": f"Drive {d[:2]}" if os.name == "nt" else "Disk",
                          "value": f"{_gb(u.free)} free of {_gb(u.total)}", "pct": u.used / u.total * 100})
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=1.5).close()
        stats.append({"label": "Network", "value": "Online"})
    except OSError:
        stats.append({"label": "Network", "value": "Offline"})
    comps = [{"type": "stats", "items": stats}]
    if extra_tasks:
        comps.append({"type": "list", "items": list(extra_tasks)})
    for n in notes:
        comps.append({"type": "notice", "tone": "info", "text": n})
    summary = "; ".join(f"{s['label']} {s['value']}" for s in stats)
    return comps, summary + ("" if not notes else " (" + " ".join(notes) + ")")


def recent_files(roots, limit=12):
    found = []
    for root in roots:
        if not root.exists():
            continue
        for base, dirs, files in os.walk(root):
            depth = len(Path(base).relative_to(root).parts)
            dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and d not in ("node_modules", "AppData")] if depth < 2 else []
            for f in files:
                if f.startswith(("~$", ".")) or f.lower().endswith((".lnk", ".ini", ".tmp")):
                    continue
                p = Path(base) / f
                try:
                    found.append((p.stat().st_mtime, p))
                except OSError:
                    pass
            if len(found) > 4000:
                break
    found.sort(reverse=True)
    return [p for _, p in found[:limit]]


def when_label(ts):
    d = dt.datetime.fromtimestamp(ts)
    today = dt.date.today()
    if d.date() == today:
        return f"today {d:%H:%M}"
    if d.date() == today - dt.timedelta(days=1):
        return f"yesterday {d:%H:%M}"
    return f"{d:%d %b}"


def events_table(data_dir: Path):
    """Exhibition list the user keeps in data/events.csv or events.xlsx. Never invented."""
    for name in ("events.csv", "events.xlsx", "exhibitions.csv", "exhibitions.xlsx"):
        p = data_dir / name
        if not p.exists():
            continue
        if p.suffix == ".csv":
            with open(p, newline="", encoding="utf-8-sig", errors="replace") as fh:
                rows = [r for r in csv.reader(fh) if any(c.strip() for c in r)]
        else:
            import openpyxl
            ws = openpyxl.load_workbook(p, read_only=True, data_only=True).worksheets[0]
            rows = [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True) if r and any(c is not None for c in r)]
        if rows:
            return p.name, rows[0][:6], [r[:6] for r in rows[1:41]]
    return None, None, None
