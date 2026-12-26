"""Diagnostic-log privacy (DEF-004, owner chose Option A on 10 Dec 2026).

Routine logs keep technical facts only: times, task ids, tool names, durations, success/failure,
sanitised errors, approval and security events. They never keep what the owner said, what Jarvis
replied, document or email contents, or credentials.

Optional debug transcripts: off by default. When the owner turns them on in Settings (1 hour or
24 hours), conversation text goes to a SEPARATE file, state\\debug_transcripts.log, which is deleted
automatically after `retention_days`. When the time runs out the mode switches itself off.
This is not memory and not conversation history: Jarvis never reads this file back.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import sqlite3
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

TLOG = logging.getLogger("jarvis.transcripts")
TLOG.propagate = False
TLOG.setLevel(logging.INFO)
TRANSCRIPT_NAME = "debug_transcripts.log"
_S = {"until": 0.0, "days": 3, "folder": None}

EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
SECRET_RX = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{20,}|ya29\.[0-9A-Za-z_-]+|1//[0-9A-Za-z_-]{20,}"
                       r"|GOCSPX-[0-9A-Za-z_-]+|\b[a-z]{4} [a-z]{4} [a-z]{4} [a-z]{4}\b|Bearer\s+\S+)")
QUOTED_RX = re.compile(r"(['\"“‘])(?:(?!\1).){25,}?\1")


def configure(folder, until=0.0, days=3):
    _S["folder"] = Path(folder)
    _S["until"] = float(until or 0)
    _S["days"] = max(1, min(30, int(days or 3)))
    purge()


def on():
    return time.time() < _S["until"]


def until():
    return _S["until"]


def _words(t):
    return len(str(t or "").split())


def _handler():
    if not TLOG.handlers and _S["folder"]:
        _S["folder"].mkdir(parents=True, exist_ok=True)
        h = RotatingFileHandler(_S["folder"] / TRANSCRIPT_NAME, maxBytes=2_000_000, backupCount=1, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        TLOG.addHandler(h)


def said(label, text):
    """What goes into the routine log instead of conversation text."""
    text = str(text or "")
    if on():
        try:
            _handler()
            TLOG.info("%s: %s", label, text[:4000])
            return f"[{_words(text)} words; text in debug transcript]"
        except Exception:
            pass
    return f"[{_words(text)} words]"


def error(e, limit=200):
    """Sanitised technical error text: no secrets, no addresses, no long quoted content."""
    s = str(e or "")
    s = SECRET_RX.sub("[secret]", s)
    s = EMAIL_RX.sub("[email]", s)
    s = QUOTED_RX.sub(lambda m: m.group(1) + "[text]" + m.group(1), s)
    return s[:limit]


def purge(now=None):
    """Delete debug transcripts older than the retention period (the owner configured this deletion)."""
    folder = _S["folder"]
    if not folder or not folder.exists():
        return 0
    now = now or time.time()
    n = 0
    for f in folder.glob(TRANSCRIPT_NAME + "*"):
        try:
            if now - f.stat().st_mtime > _S["days"] * 86400:
                f.unlink(); n += 1
        except OSError:
            pass
    return n


# ---------------------------------------------------------- old logs (cleanup the owner may approve) ---
# Lines written before v0.28.0 that carry conversation or private text. Everything after the marker is removed.
OLD_MARKERS = [
    ("heard (", r"(heard \([^)]*\): ).*"),
    ("reply: ", r"(INFO reply: ).*"),
    ("ui: Heard: ", r"(ui: Heard: ).*"),
    ("wake second chance", r"(wake second chance \([\d.]+\): ).*?( -> \w+)$"),
    ("ignored (not addressed", r"(ignored \(not addressed to Jarvis\): ).*"),
    ("moved to background: ", r"(moved to background: ).*"),
    ("background job finished after", r"(background job finished after \d+ min: ).*"),
    ("speech correction added", r"(speech correction added: ).*"),
    ("training ", r"(INFO training \d+: ).*"),
    ("speech model comparison", r"(speech model comparison: ).*"),
]


ALREADY_SAFE = re.compile(r"^(?:\[\d+ words?[^\]]*\]|\[removed\])")


def scrub_line(line):
    for key, rx in OLD_MARKERS:
        if key in line:
            m = re.search(rx, line)
            if m and ALREADY_SAFE.match(line[m.end(1):].strip()):
                return line                              # written by v0.28+: a word count, no text
            if m:
                tail = m.group(2) if m.lastindex and m.lastindex >= 2 else ""
                return line[:m.start()] + m.group(1) + "[removed]" + tail + ("\n" if line.endswith("\n") else "")
    return SECRET_RX.sub("[secret]", line)


REPORT_LINE = re.compile(r"^(  (?:You|Jarvis): )(?!\[\d+ words\]|\[removed\]).+")


def _report_files(folder):
    pr = Path(folder) / "problem_reports"
    return sorted(pr.glob("*/report.txt")) + sorted(pr.glob("*/log_tail.txt")) + sorted(pr.glob("*/utter_*.txt"))


def _report_audio(folder):
    return sorted((Path(folder) / "problem_reports").glob("*/*.wav"))


def _routine_audio(folder):
    vs = Path(folder) / "voice_samples"
    return sorted(vs.rglob("*.wav")) if vs.exists() else []


def _labels(folder):
    u = Path(folder) / "voice_samples" / "utter"
    return sorted(u.glob("*.txt")) if u.exists() else []


def _report_text_lines(f):
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    if f.name == "report.txt":
        return sum(1 for l in lines if REPORT_LINE.match(l))
    return sum(1 for l in lines if scrub_line(l) != l)


def _db_rows(db_path):
    """Task/audit rows still holding free text (from before v0.28). Read only."""
    import sqlite3
    import foundation as F
    out = {"task_results": 0, "task_targets": 0, "task_errors": 0, "audit_details": 0, "audit_targets": 0}
    db = Path(db_path)
    if not db.exists():
        return out
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        for tool, target, result, error in con.execute("SELECT tool, target, result, error FROM tasks"):
            out["task_results"] += bool(result) and not str(result).startswith("ok (")
            out["task_targets"] += bool(target) and F.safe_target(tool, target) != target
            out["task_errors"] += bool(error) and error_clean(error) != error
        for tool, target, detail in con.execute("SELECT tool, target, detail FROM audit"):
            out["audit_targets"] += bool(target) and F.safe_target(tool, target) != target
            out["audit_details"] += bool(detail) and _redetail(detail) != detail
    finally:
        con.close()
    return out


def error_clean(e):
    return error(e, 500)


def _redetail(detail):
    import foundation as F
    try:
        d = json.loads(detail)
    except Exception:
        return None
    if not isinstance(d, dict):
        return detail
    out = {}
    for k, v in d.items():
        if isinstance(v, str) and not v.startswith("[") and k.lower() not in F.ID_KEYS:
            out[k] = f"[{len(v.split())} words]"
        else:
            out[k] = v
    return json.dumps(out, ensure_ascii=False) if out != d else detail


def cleanup_scope(folder, db_path=None):
    """Exactly what the owner-approved cleanup would change, as counts, file names and sizes. Changes nothing."""
    folder = Path(folder)
    logs = scan_logs(folder)
    rep_txt = {f"{f.parent.name}/{f.name}": n for f in _report_files(folder) if (n := (1 if f.name.startswith("utter_") else _report_text_lines(f)))}
    rep_wav = _report_audio(folder)
    rec = _routine_audio(folder)
    lab = _labels(folder)
    dbg = sorted(folder.glob(TRANSCRIPT_NAME + "*"))
    mb = lambda fs: round(sum(f.stat().st_size for f in fs) / 1e6, 1)
    return {
        "logs": {"what": "Lines holding what you said / his replies in jarvis.log* (the technical lines stay)", "lines": logs,
                 "action": "redacted copy replaces each file; original copy to Recycle Bin"},
        "problem_report_text": {"what": "Conversation lines and old log tails inside problem reports", "items": rep_txt,
                                "action": "redacted in place; original copy to Recycle Bin"},
        "problem_report_recordings": {"what": "Voice clips copied into problem reports", "files": len(rep_wav), "mb": mb(rep_wav),
                                      "action": "to Recycle Bin"},
        "routine_recordings": {"what": "Voice clips kept from everyday use (the old 'Keep voice samples' setting)", "files": len(rec), "mb": mb(rec),
                               "by_kind": {k: sum(1 for f in rec if f.parent.name == k) for k in sorted({f.parent.name for f in rec})},
                               "action": "to Recycle Bin"},
        "recording_labels": {"what": "Text files of what was heard, next to recordings", "files": len(lab), "action": "to Recycle Bin"},
        "debug_transcripts": {"what": "Debug transcript files (only if you switched them on)", "files": [f.name for f in dbg], "action": "to Recycle Bin"},
        "database": {"what": "Task and audit records with free text from before v0.28 (timestamps, tool names, status, durations kept)",
                     "rows": _db_rows(db_path) if db_path else {}, "action": "text replaced by '[N words]' / 'ok (N chars)'; a copy of the database to Recycle Bin first"},
        "kept": ["Technical log lines: times, tool names, durations, response and speech timings, errors (sanitised)",
                 "Error statistics and voice_stats.json numbers", "Approved memories (knowledge.db)", "Saved workflows",
                 "Settings (config.json) and preferences", "Speech corrections you taught", "Voice training recordings (explicit sessions)",
                 "Memories and conversation history you chose to keep"],
    }


def scan_private(folder):
    """Counts for the Settings row. Reads only; changes nothing."""
    folder = Path(folder)
    sc = cleanup_scope(folder, folder / "jarvis.db")
    return {"log_lines": sum(sc["logs"]["lines"].values()), "report_lines": sum(sc["problem_report_text"]["items"].values()),
            "sample_labels": sc["recording_labels"]["files"], "recordings": sc["routine_recordings"]["files"] + sc["problem_report_recordings"]["files"],
            "db_rows": sum(sc["database"]["rows"].values()) if sc["database"]["rows"] else 0}


def scan_logs(folder):
    """How many lines in the existing logs carry conversation text. Reads only; changes nothing."""
    out = {}
    for f in sorted(Path(folder).glob("jarvis.log*")):
        n = 0
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if scrub_line(line) != line:
                    n += 1
        out[f.name] = n
    return out


def clean_old_logs(folder, db_path, recycle):
    """Owner-approved cleanup of private content in diagnostics. Everything removed goes to the Recycle Bin (restorable);
    nothing is permanently deleted. Memories, workflows, settings, preferences and technical numbers are untouched."""
    import sqlite3
    import foundation as F
    folder = Path(folder)
    report = {"logs": {}, "db": None}
    for f in sorted(folder.glob("jarvis.log*")):
        if "before-cleanup" in f.name:
            continue
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        clean = [scrub_line(x) for x in lines]
        changed = sum(1 for a, b in zip(lines, clean) if a != b)
        if not changed:
            continue
        tmp = f.with_name(f.name + ".clean")
        tmp.write_text("".join(clean), encoding="utf-8")
        orig = f.with_name(f.name.replace("jarvis.log", "jarvis-before-cleanup.log"))
        shutil.copy2(f, orig)
        recycle(orig)
        tmp.replace(f)
        report["logs"][f.name] = changed
    rep_n = 0
    for f in _report_files(folder):
        if f.name.startswith("utter_"):
            recycle(f); rep_n += 1
            continue
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        if f.name == "report.txt":
            clean = [(REPORT_LINE.match(l).group(1) + "[removed]" + ("\n" if l.endswith("\n") else "")) if REPORT_LINE.match(l) else l
                     for l in lines]
        else:
            clean = [scrub_line(l) for l in lines]
        changed = sum(1 for a, b in zip(lines, clean) if a != b)
        if changed:
            orig = f.with_name(f.stem + "-before-cleanup" + f.suffix)
            shutil.copy2(f, orig); recycle(orig)
            f.write_text("".join(clean), encoding="utf-8")
            rep_n += changed
    report["problem_reports"] = rep_n
    labels = _labels(folder)
    moved = 0
    for f in _report_audio(folder) + _routine_audio(folder):
        recycle(f); moved += 1
        sc = f.with_suffix(".txt")
        if sc.exists() and sc not in labels:
            recycle(sc)                                   # numeric score label of that clip
    report["recordings"] = moved
    for f in labels:
        recycle(f)
    report["sample_labels"] = len(labels)
    dbg = sorted(folder.glob(TRANSCRIPT_NAME + "*"))
    for h in list(TLOG.handlers):
        h.close(); TLOG.removeHandler(h)
    for f in dbg:
        recycle(f)
    report["debug_transcripts"] = len(dbg)
    db = Path(db_path)
    if db.exists():
        con = sqlite3.connect(str(db))
        try:
            con.execute("PRAGMA wal_checkpoint(FULL)")
        except Exception:
            pass
        con.close()
        copy = db.with_name("jarvis-before-cleanup.db")
        shutil.copy2(db, copy)
        recycle(copy)
        con = sqlite3.connect(str(db))
        n = {"tasks": 0, "audit": 0}
        with con:
            for rid, tool, target, result, err in con.execute("SELECT id, tool, target, result, error FROM tasks").fetchall():
                new = (F.safe_target(tool, target) if target else target,
                       (result if (not result or str(result).startswith("ok (")) else f"ok ({len(str(result))} chars)"),
                       (error_clean(err) if err else err))
                if new != (target, result, err):
                    con.execute("UPDATE tasks SET target=?, result=?, error=? WHERE id=?", (*new, rid)); n["tasks"] += 1
            for rid, tool, target, detail, outcome in con.execute("SELECT id, tool, target, detail, outcome FROM audit").fetchall():
                new = (F.safe_target(tool, target) if target else target, _redetail(detail) if detail else detail,
                       error(outcome, 300) if outcome else outcome)
                if new != (target, detail, outcome):
                    con.execute("UPDATE audit SET target=?, detail=?, outcome=? WHERE id=?", (*new, rid)); n["audit"] += 1
        con.close()
        report["db"] = n
    return report
