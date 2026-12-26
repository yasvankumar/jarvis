"""Application launching with resolution and verification (v0.29).

Root cause of the UAT Calculator failure: the old open_app only searched Start-menu shortcuts (.lnk) and PATH. Windows'
built-in Calculator is a packaged (UWP) app with no shortcut file, so it was "not found"; and nothing verified a launch.

Resolution order (first hit wins): known aliases for built-in apps -> Start-menu shortcuts -> App Paths registry ->
registered Start apps (Get-StartApps: includes packaged/UWP apps, launched by their AppUserModelID) -> PATH.
The requested name is only ever MATCHED against these lists; it is never placed into a command line.

Outcome states: opened (window seen) | started_unverified (launch call succeeded, no window seen in time) |
not_found | launch_failed | unsupported (not Windows).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

# built-in Windows apps: spoken names -> (display name, launch target, window-title hints, process hints)
BUILTIN = {
    "calculator": ("Calculator", "calc.exe", ("calculator",), ("calculatorapp", "calculator", "calc")),
    "calc": ("Calculator", "calc.exe", ("calculator",), ("calculatorapp", "calculator", "calc")),
    "notepad": ("Notepad", "notepad.exe", ("notepad",), ("notepad",)),
    "paint": ("Paint", "mspaint.exe", ("paint",), ("mspaint",)),
    "ms paint": ("Paint", "mspaint.exe", ("paint",), ("mspaint",)),
    "snipping tool": ("Snipping Tool", "snippingtool.exe", ("snipping tool",), ("snippingtool",)),
    "task manager": ("Task Manager", "taskmgr.exe", ("task manager",), ("taskmgr",)),
    "file explorer": ("File Explorer", "explorer.exe", ("file explorer", "home", "this pc"), ()),
    "explorer": ("File Explorer", "explorer.exe", ("file explorer", "home", "this pc"), ()),
    "wordpad": ("WordPad", "write.exe", ("wordpad",), ("wordpad",)),
    "clock": ("Clock", "ms-clock:", ("clock",), ("time",)),
    "alarms": ("Clock", "ms-clock:", ("clock",), ("time",)),
    "camera": ("Camera", "microsoft.windows.camera:", ("camera",), ("windowscamera",)),
    "photos": ("Photos", "ms-photos:", ("photos",), ("photos",)),
    "settings": ("Settings", "ms-settings:", ("settings",), ("systemsettings",)),
}
_START_CACHE = {"t": 0.0, "apps": []}
_LOCK = threading.Lock()


def _win():
    return os.name == "nt"


def _norm(x):
    return re.sub(r"[^a-z0-9 ]+", " ", str(x or "").lower()).strip()


def start_apps(refresh=False):
    """Registered Start apps (name, AppUserModelID), from PowerShell Get-StartApps; cached for 10 minutes."""
    if not _win():
        return []
    with _LOCK:
        if not refresh and time.time() - _START_CACHE["t"] < 600 and _START_CACHE["apps"]:
            return _START_CACHE["apps"]
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                              "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
                             capture_output=True, text=True, timeout=12, creationflags=0x08000000)
        data = json.loads(out.stdout or "[]")
        data = [data] if isinstance(data, dict) else data
        apps = [(d.get("Name") or "", d.get("AppID") or "") for d in data if d.get("Name") and d.get("AppID")]
    except Exception:
        apps = []
    with _LOCK:
        _START_CACHE.update(t=time.time(), apps=apps)
    return apps


def _app_paths(q):
    if not _win():
        return None
    try:
        import winreg
    except Exception:
        return None
    key = q.replace(" ", "") + ".exe"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\App Paths\\" + key) as k:
                v = winreg.QueryValue(k, None)
                if v and Path(v.strip('"')).exists():
                    return v.strip('"')
        except OSError:
            continue
    return None


def _best(q, names):
    """Best name match: exact, then word-prefix, then substring; shortest wins. Returns index or None."""
    qn = _norm(q)
    scored = []
    for i, n in enumerate(names):
        nn = _norm(n)
        if not nn or "uninstall" in nn or "readme" in nn:
            continue
        if nn == qn:
            scored.append((0, len(nn), i))
        elif nn.startswith(qn + " ") or (" " + qn) in (" " + nn):
            scored.append((1, len(nn), i))
        elif qn in nn:
            scored.append((2, len(nn), i))
    return min(scored)[2] if scored else None


def resolve(name, start_menus=()):
    """-> dict(display, kind, target, titles, procs) or None. kind: builtin | shortcut | apppath | startapp | path."""
    q = _norm(name)
    if not q:
        return None
    if q in BUILTIN:
        d, t, ti, pr = BUILTIN[q]
        return {"display": d, "kind": "builtin", "target": t, "titles": ti, "procs": pr}
    lnks = []
    for root in start_menus:
        try:
            if Path(root).exists():
                lnks += list(Path(root).rglob("*.lnk"))
        except Exception:
            pass
    k = _best(q, [p.stem for p in lnks])
    if k is not None:
        p = lnks[k]
        return {"display": p.stem, "kind": "shortcut", "target": str(p), "titles": (_norm(p.stem),), "procs": ()}
    ap = _app_paths(q)
    if ap:
        return {"display": Path(ap).stem, "kind": "apppath", "target": ap, "titles": (q,), "procs": (Path(ap).stem.lower(),)}
    apps = start_apps()
    k = _best(q, [a[0] for a in apps])
    if k is not None:
        n, aid = apps[k]
        return {"display": n, "kind": "startapp", "target": aid, "titles": (_norm(n),), "procs": ()}
    exe = shutil.which(q) or shutil.which(q + ".exe")
    if exe:
        return {"display": Path(exe).stem, "kind": "path", "target": exe, "titles": (q,), "procs": (Path(exe).stem.lower(),)}
    return None


def _windows():
    """[(title, process-name)] of visible top-level windows."""
    try:
        import ctypes
        from ctypes import wintypes
        import psutil
    except Exception:
        return None
    user32 = ctypes.windll.user32
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0 and not user32.GetWindow(hwnd, 4):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            try:
                pn = psutil.Process(pid.value).name().lower().replace(".exe", "")
            except Exception:
                pn = ""
            out.append((buf.value.lower(), pn))
        return True

    user32.EnumWindows(each, 0)
    return out


def _seen(info, wins):
    for title, proc in wins or []:
        if any(h and h in title for h in info["titles"]) or any(p and p == proc for p in info["procs"]):
            return True
    return False


def launch(name, start_menus=(), wait=6.0, windows=_windows, starter=None):
    """-> (message, ok, state). ok is True only when the launch call succeeded; state says whether a window was seen."""
    if not _win() and starter is None:
        return "Opening apps only works on Windows.", False, "unsupported"
    info = resolve(name, start_menus)
    if not info:
        return (f"I couldn't find an app called '{name}' on this PC (checked built-in apps, the Start menu, registered apps "
                "and installed programs)."), False, "not_found"
    before = windows() or []
    already = _seen(info, before)
    try:
        if starter is not None:
            starter(info)
        elif info["kind"] == "startapp":
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + info["target"]])
        elif info["kind"] in ("apppath", "path"):
            subprocess.Popen([info["target"]])
        else:
            os.startfile(info["target"])
    except Exception as e:
        return f"I found {info['display']} but Windows refused to start it ({type(e).__name__}).", False, "launch_failed"
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.4)
        now = windows()
        if now is None:
            break
        if _seen(info, now) and (not already or len(now) != len(before)):
            return f"Opened {info['display']}.", True, "opened"
    if already:
        return f"{info['display']} was already open; I asked Windows to open it again.", True, "opened"
    return (f"I asked Windows to start {info['display']}, but I couldn't see its window within {int(wait)} seconds, "
            "so I can't confirm it opened."), True, "started_unverified"
