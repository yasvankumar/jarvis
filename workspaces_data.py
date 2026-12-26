"""Data for the V4 workspaces (interfaces 03, 04, 07, 08, 09, 10). Real data only.

Every builder reads live application state. When something isn't connected or measurable it says so
(status "unavailable" / value None); nothing is filled in to match a mockup.
"""
import datetime as dt
import os
import re
import subprocess
import threading
import time
from collections import deque

_CPU = deque(maxlen=60)          # CPU % samples every 5 s → 5-minute history for charts
_SAMPLER = {"on": False}


def start_sampler():
    if _SAMPLER["on"]:
        return
    _SAMPLER["on"] = True

    def run():
        try:
            import psutil
        except Exception:
            return
        psutil.cpu_percent(None)
        while True:
            time.sleep(5)
            try:
                _CPU.append(round(psutil.cpu_percent(None), 1))
            except Exception:
                pass
    threading.Thread(target=run, daemon=True).start()


def _clock12(t):
    return t.strftime("%I:%M %p").lstrip("0")


def _gpu():
    """NVIDIA GPUs report through nvidia-smi; others aren't measurable here (shown as unavailable)."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if out.returncode == 0 and out.stdout.strip():
            name, util, temp, mu, mt = [x.strip() for x in out.stdout.strip().splitlines()[0].split(",")]
            return {"name": name, "util": float(util), "temp": float(temp), "mem_used": float(mu), "mem_total": float(mt)}
    except Exception:
        pass
    return None


_ADAPTERS = {"t": 0, "v": None}      # graphics adapters change rarely: cached 10 min
_PROCS = {}                          # pid -> psutil.Process, so per-program CPU % is a real delta between readings


def _cpu_model():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except Exception:
        import platform
        return platform.processor() or None


def _adapters():
    """Every display adapter Windows reports (not only NVIDIA). Memory is Windows' AdapterRAM (capped at 4 GB by WMI): labelled as reported."""
    if _ADAPTERS["v"] is not None and time.time() - _ADAPTERS["t"] < 600:
        return _ADAPTERS["v"]
    out = []
    if os.name == "nt":
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name + '|' + $_.AdapterRAM + '|' + $_.Status }"],
                               capture_output=True, text=True, timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in r.stdout.splitlines():
                parts = line.strip().split("|")
                if len(parts) >= 2 and parts[0]:
                    ram = int(parts[1]) if parts[1].isdigit() else None
                    out.append({"name": parts[0], "mem_mb": round(ram / 2**20) if ram else None, "status": parts[2] if len(parts) > 2 else ""})
        except Exception:
            pass
    _ADAPTERS.update(t=time.time(), v=out)
    return out


def _findings(cpu_hist, ram_pct, disks, bat, ncpu_samples=6):
    """Observed symptoms from real readings over a window, never a single spike; stated as symptoms, not causes."""
    out = []
    recent = list(cpu_hist)[-ncpu_samples:]
    if len(recent) == ncpu_samples and min(recent) >= 85:
        out.append({"kind": "performance", "text": f"CPU has stayed above 85% for the last {ncpu_samples * 5} seconds", "level": "warn"})
    if ram_pct is not None and ram_pct >= 90:
        out.append({"kind": "performance", "text": f"Memory is {ram_pct}% used", "level": "warn"})
    for d in disks:
        if d["used_pct"] >= 90:
            out.append({"kind": "storage", "text": f"{d['name']} is {d['used_pct']}% full ({d['free_gb']} GB free)", "level": "warn"})
    if bat and bat.get("pct") is not None and not bat["plugged"] and bat["pct"] <= 20:
        out.append({"kind": "battery", "text": f"Battery at {bat['pct']}% and not charging", "level": "warn"})
    return out


def system(eng):
    """07 System Diagnostics + 04 resources. Unsupported readings are None (shown as 'not reported'), never 0."""
    try:
        import psutil
    except Exception:
        return {"available": False, "note": "psutil isn't installed yet"}
    vm = psutil.virtual_memory()
    disks = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = psutil.disk_usage(part.mountpoint)
            disks.append({"name": part.mountpoint.rstrip("\\"), "used_pct": round(u.percent), "free_gb": round(u.free / 1e9, 1), "total_gb": round(u.total / 1e9),
                          "used_gb": round(u.used / 1e9, 1), "state": "ok"})
        except PermissionError:
            disks.append({"name": part.mountpoint.rstrip("\\"), "used_pct": None, "state": "denied"})
        except Exception:
            disks.append({"name": part.mountpoint.rstrip("\\"), "used_pct": None, "state": "offline"})
    disks.sort(key=lambda d: d["name"])
    temps = None
    try:
        t = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
        vals = [x.current for v in (t or {}).values() for x in v if x.current]
        temps = round(max(vals)) if vals else None
    except Exception:
        pass
    # per-program CPU % needs two readings of the same process: first sight shows None, not 0
    seen, rows = set(), []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            pid = p.info["pid"]; seen.add(pid)
            proc = _PROCS.get(pid)
            if proc is None:
                _PROCS[pid] = p; p.cpu_percent(None); cpu = None
            else:
                cpu = round(proc.cpu_percent(None) / (psutil.cpu_count() or 1), 1)
            mi = p.info.get("memory_info")
            if mi:
                rows.append({"pid": pid, "name": p.info["name"] or "?", "mb": round(mi.rss / 1e6), "cpu": cpu})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        except Exception:
            continue
    for pid in list(_PROCS):
        if pid not in seen:
            _PROCS.pop(pid, None)
    rows.sort(key=lambda r: -r["mb"])
    bat = None
    try:
        b = psutil.sensors_battery()
        if b:
            pct = b.percent
            # UAT: "0% while charging". Windows reports 0 (or >100) when the charge can't be read (no battery fitted, firmware
            # not reporting, or a UPS/dock). That is "not reported", never a real 0% on mains power.
            if pct is None or pct > 100 or (pct <= 0 and b.power_plugged):
                bat = {"pct": None, "plugged": bool(b.power_plugged), "state": "unreliable",
                       "note": "Windows didn't report a usable charge level (common on desktops, docks and some laptops while charging)"}
            else:
                bat = {"pct": round(pct), "plugged": bool(b.power_plugged), "state": "ok"}
    except Exception:
        pass
    net = psutil.net_io_counters()
    up = []
    try:
        for name, st in psutil.net_if_stats().items():
            if st.isup and not re.search(r"^lo$|loopback|pseudo|vethernet|virtual|bluetooth", name, re.I):
                up.append(name)
    except Exception:
        pass
    try:
        fr = psutil.cpu_freq()
        freq = round(fr.current) if fr and fr.current else None
    except Exception:
        freq = None
    gpu = _gpu()
    adapters = _adapters()
    cpu_hist = list(_CPU)
    ram_pct = round(vm.percent)
    return {"available": True, "cpu": psutil.cpu_percent(interval=0.3), "cores": psutil.cpu_count(), "cores_physical": psutil.cpu_count(logical=False),
            "cpu_model": _cpu_model(), "cpu_mhz": freq,
            "cpu_history": cpu_hist, "ram_pct": ram_pct, "ram_used_gb": round(vm.used / 1e9, 1), "ram_total_gb": round(vm.total / 1e9, 1),
            "ram_avail_gb": round(vm.available / 1e9, 1),
            "gpu": gpu, "adapters": adapters, "cpu_temp": temps, "disks": disks, "battery": bat,
            "net_sent_mb": round(net.bytes_sent / 1e6), "net_recv_mb": round(net.bytes_recv / 1e6), "net_up": up,
            "processes": rows[:5], "uptime_h": round((time.time() - psutil.boot_time()) / 3600, 1),
            "findings": _findings(cpu_hist, ram_pct, [d for d in disks if d.get("used_pct") is not None], bat),
            "sampled_at": time.time(), "source": "Windows performance counters via psutil, sampled every 5 s on this PC",
            "limitations": [x for x in (
                None if temps is not None else "CPU temperature: Windows doesn't give it to ordinary programs (vendor or admin tools needed), so it isn't shown.",
                "Memory: 'used' includes cache Windows hands back when apps need it; 'available' is the number that matters.",
                None if gpu else "GPU load: not reported by this PC's drivers to ordinary programs; only the adapter name and memory are known.",
                "Warnings need a sustained reading (CPU over 85% for 30 s), never a single spike.") if x]}


def jobs(eng):
    """Live background tasks (with elapsed time and latest real step) and today's finished ones."""
    with eng.jobs_lock:
        live = [{"text": j["text"][:90], "minutes": max(0, int((time.time() - j["started"]) // 60)), "steps": list(j.get("steps", []))[-6:],
                 "status": "running", "started": j["started"], "elapsed_s": int(time.time() - j["started"])} for j in eng.jobs]
    done = [{"text": t[:90], "minutes_ago": int((time.time() - t0) // 60), "status": "complete"} for t0, t in list(eng.finished)][::-1]
    return live, done


def connections(eng):
    rep = {r["id"]: r for r in eng.reg.report()}
    st = eng.mail_status()
    def s(ids):
        for i in ids:
            if i in rep:
                return rep[i]["status"], rep[i]["reason"]
        return "unsupported", ""
    items = [
        ("Outlook (classic)", ("available" if st["outlook"]["connected"] else "disconnected"), st["outlook"]["note"]),
        ("Gmail", ("available" if st["gmail"]["connected"] else "disconnected"), st["gmail"]["note"]),
        ("Web search", *s(["web_search"])),
        ("Files on D: and E:", *s(["find_files"])),
        ("Weather", ("available" if eng.wx.snapshot() and not (eng.wx.snapshot() or {}).get("unavailable") else "disconnected"),
         "Open-Meteo" if eng.wx.snapshot() else "set a city in Settings"),
        ("Teams", *s(["teams"])), ("Adobe apps", *s(["adobe"])), ("Figma", *s(["figma"])), ("Blender", *s(["blender"])),
    ]
    return [{"name": n, "status": stt, "note": why} for n, stt, why in items]


def models(eng, model_name):
    return [{"name": model_name, "role": "Thinking (Claude)", "status": "available" if eng.client else "disconnected"},
            {"name": "Parakeet TDT 0.6B" if getattr(eng, "asr_engine", "") == "parakeet" else "Whisper base", "role": "Hearing", "status": "available" if getattr(eng, "whisper", None) else "disconnected"},
            {"name": "hey_jarvis (openWakeWord)", "role": "Wake word", "status": "available" if getattr(eng, "oww", None) else "disconnected"},
            {"name": "Edge neural voice", "role": "Voice", "status": "available"}]


def knowledge(eng):
    kn = eng.kn
    approved = kn.list("approved", limit=500)
    pending = kn.list("pending", limit=100)
    cats = {}
    for m in approved:
        cats.setdefault(m["category"] or "fact", []).append(m)
    sources = [{"namespace": r[0], "source": r[1], "version": r[2], "chunks": r[3], "ingested": r[4], "status": r[5]} for r in kn.kb_sources()]
    wfs = []
    for name in kn.workflow_names():
        w = kn.workflow(name)
        if w:
            wfs.append({"name": w["name"], "version": w["version"], "status": w["status"], "steps": len(w["definition"].get("steps", []))})
    return {"approved": len(approved), "pending": [{"id": m["id"], "content": m["content"][:160], "category": m["category"], "source": m["source"]} for m in pending[:8]],
            "pending_count": len(pending),
            "categories": {k: [{"id": m["id"], "content": m["content"][:160], "source": m["source"]} for m in v[:8]] for k, v in cats.items()},
            "category_counts": {k: len(v) for k, v in cats.items()}, "sources": sources, "workflows": wfs}


def agenda(eng, days=3):
    now = dt.datetime.now()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    out = {"days": [], "calendar_connected": eng.mail_status()["outlook"]["connected"]}
    events = []
    if out["calendar_connected"]:
        try:
            events = eng.outlook.calendar(start, start + dt.timedelta(days=days))
        except Exception as ex:
            out["calendar_error"] = str(ex)[:120]
    for d in range(days):
        day = start + dt.timedelta(days=d)
        label = "Today" if d == 0 else "Tomorrow" if d == 1 else f"{day:%A}"
        key = f"{day:%a %d %b}"
        evs = [e for e in events if e["start"].startswith(key)]
        rems = [{"time": _clock12(w), "title": t} for w, t in sorted(eng.reminders) if w.date() == day.date() and w > now]
        out["days"].append({"label": label, "date": f"{day:%d %b}", "events": [{"time": e["start"][-5:] if not e["all_day"] else "All day", "end": e["end"],
                                                                                 "title": e["title"], "location": e["location"]} for e in evs],
                            "reminders": rems})
    return out


def inbox(eng, limit=6):
    st = eng.mail_status()
    msgs, notes = [], []
    for key, conn in (("outlook", eng.outlook), ("gmail", eng._gmail())):
        if not st[key]["connected"] or conn is None:
            continue
        try:
            msgs += conn.inbox(unread_only=True, limit=limit)
        except Exception as ex:
            notes.append(f"{key.title()} didn't answer")
    who = lambda f: re.sub(r"\s*<[^>]*>", "", f).strip(' "') or f
    return {"messages": [{"id": m["id"], "from": who(m["from"])[:40], "subject": m["subject"][:90], "received": m["received"], "account": m["account"]} for m in msgs[:limit * 2]],
            "notes": notes, "connected": [k for k in st if st[k]["connected"]]}


def tasks(eng):
    lines = eng.read_notes()
    return [re.sub(r"\s+\(\d{1,2} \w{3}\)$", "", t) for t in lines]


def activity(eng, n=6):
    rows = eng.store.activity(limit=n, since=time.time() - 3 * 86400)
    out = []
    for ts, role, ver, tool, target, decision, outcome in rows:
        mins = int((time.time() - ts) // 60)
        ago = f"{mins} min ago" if mins < 60 else f"{mins // 60} h ago" if mins < 1440 else f"{mins // 1440} d ago"
        out.append({"text": f"{tool.replace('_', ' ').capitalize()}" + (f": {str(target)[:40]}" if target else ""), "ago": ago,
                    "status": "complete" if decision == "allow" else "blocked"})
    return out
