"""Jarvis self-check (v0.29.0): verifies the Phase 1 fixes on THIS Windows PC, on disposable files only.

What it does (nothing else):
- Word / PowerPoint: creates test files in D:\\JARVIS_UAT\\selfcheck, reopens them, reads the UAT Word fixture.
- PDF / Illustrator: installs the free pypdfium2 package if missing (owner-approved 10 Dec 2026), renders test pages.
- Files: copy into a new folder, unclear-destination question, move + undo, all inside D:\\JARVIS_UAT\\selfcheck.
- Analytics: recalculates the UAT analytics fixture and compares with the expected figures.
- Logs: counts (never prints) lines of conversation text still in the old logs; checks new lines carry none.
- Speed / wake: summarises the numbers-only measurements in state\\voice_stats.json.
- v0.29: app resolution (Calculator etc., nothing is launched), database schema and memory versions (read-only),
  multi-page PDF rendering (each page distinct).
It does not touch real work files, memories, email, Google or the AI service, and sends nothing anywhere.
Report: state\\selfcheck\\report.json and report.txt (no conversation text, no keys).
"""
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
STAMP = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
UAT = Path(os.environ.get("JARVIS_UAT_DIR", r"D:\JARVIS_UAT")) / "selfcheck" / STAMP
OUT = BASE / "state" / "selfcheck"
FIX = BASE / "uat_fixtures"
R = {"version": None, "when": dt.datetime.now().isoformat(timespec="seconds"), "python": sys.version.split()[0],
     "windows": platform.platform(), "results": []}


def safe(e):
    s = f"{type(e).__name__}: {e}"
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", s)
    return s[:300]


def check(cid, name, fn):
    t = time.time()
    try:
        detail = fn()
        R["results"].append({"id": cid, "name": name, "result": "PASS", "detail": detail, "s": round(time.time() - t, 2)})
    except AssertionError as e:
        R["results"].append({"id": cid, "name": name, "result": "FAIL", "detail": safe(e), "s": round(time.time() - t, 2)})
    except Exception as e:
        R["results"].append({"id": cid, "name": name, "result": "ERROR", "detail": safe(e),
                             "where": traceback.format_exc().strip().splitlines()[-3:], "s": round(time.time() - t, 2)})


UAT.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
import localtools as L
import officefiles as OF
import analytics as AN
import privacy as PV
try:
    R["version"] = re.search(r'VERSION = "([^"]+)"', (BASE / "jarvis_desktop.py").read_text(encoding="utf-8")).group(1)
except Exception:
    pass
pol = L.FilePolicy([str(UAT.parents[1])], [str(UAT.parents[1]), str(BASE)], BASE / "_program_guard", [])


# ---------------------------------------------------------------- DEF-002
def lib_status():
    out = {}
    for mod in ("lxml.etree", "docx", "pptx"):
        try:
            __import__(mod)
            out[mod] = "loads"
        except Exception as e:
            out[mod] = "blocked by Windows Application Control" if ("policy" in str(e).lower() or "DLL" in str(e)) else safe(e)
    return out


def def002_write():
    libs = lib_status()
    sections = [{"heading": "Summary", "paragraphs": ["Self-check paragraph."], "bullets": ["Point one", "Point two"],
                 "table": {"columns": ["Platform", "Impressions"], "rows": [["LinkedIn", "6035"]]}}]
    slides = [{"title": "Results", "bullets": ["Instagram 9.23%"]}, {"title": "Plan", "bullets": ["3 posts a week"]}]
    m1, ok1, p1 = L.make_document(pol, "docx", "Self-check Word", {"sections": sections}, folder=str(UAT))
    e1 = L.LAST_ENGINE
    m2, ok2, p2 = L.make_document(pol, "pptx", "Self-check deck", {"slides": slides}, folder=str(UAT))
    e2 = L.LAST_ENGINE
    assert ok1, m1
    assert ok2, m2
    for p in (p1, p2):
        shutil.copy2(p, OUT / Path(p).name)
    heads = [t for k, sid, t in OF.read_docx(p1) if sid.lower().startswith("heading")]
    sl = OF.read_pptx(p2)
    assert heads == ["Summary"] and len(sl) == 3 and sl[1][1][0] == "Results"
    return {"libraries": libs, "word": f"{m1} [engine: {e1}]", "powerpoint": f"{m2} [engine: {e2}]"}


def def002_read():
    import knowledge as K
    p = FIX / "UAT_term_paper_outline.docx"
    secs = K.read_document(p)
    words = sum(len(b.split()) for _, b in secs)
    assert secs and words > 5, "no text read"
    return f"read {len(secs)} section(s), {words} words from {p.name} without lxml"


def def002_builtin():
    """The fallback writer Jarvis uses when Windows blocks python-docx/pptx, forced on so it's checked on this PC too."""
    os.environ["JARVIS_BUILTIN_OFFICE"] = "1"
    try:
        sections = [{"heading": "Summary", "paragraphs": ["Built-in writer check."], "bullets": ["Point one"],
                     "table": {"columns": ["Platform", "Impressions"], "rows": [["Instagram", "12910"]]}}]
        m1, ok1, p1 = L.make_document(pol, "docx", "Built-in Word", {"sections": sections}, folder=str(UAT))
        e1 = L.LAST_ENGINE
        m2, ok2, p2 = L.make_document(pol, "pptx", "Built-in deck", {"slides": [{"title": "Results", "bullets": ["9.23%"]}]}, folder=str(UAT))
        e2 = L.LAST_ENGINE
    finally:
        os.environ.pop("JARVIS_BUILTIN_OFFICE", None)
    assert ok1 and ok2 and e1 == e2 == "built-in", f"{m1} / {m2}"
    for p in (p1, p2):
        shutil.copy2(p, OUT / Path(p).name)
    extra = "python-docx/pptx not loadable here, so only Jarvis's own check was used"
    try:                                               # independent check with the other library, if Windows allows it
        from docx import Document
        from pptx import Presentation
        d = Document(p1); pr = Presentation(p2)
        assert d.paragraphs[0].text == "Built-in Word" and len(pr.slides) == 2
        extra = "also opened correctly by python-docx / python-pptx"
    except ImportError:
        pass
    return {"word": m1, "powerpoint": m2, "independent_check": extra}


def def016_017():
    import numpy as np
    import voicelab as VL
    lab = VL.VoiceLab(UAT / "voicelab")
    lab.keep = lambda: True
    lab.save_sample("utter", np.zeros(1600, dtype=np.int16), "a private sentence that must not be stored")
    labels = list((UAT / "voicelab" / "voice_samples" / "utter").glob("*.txt"))
    folder = lab.report([("You", "a private sentence that must not be stored"), ("Jarvis", "a private reply")], None)
    txt = (folder / "report.txt").read_text(encoding="utf-8")
    assert not labels and "private" not in txt and "[8 words]" in txt, "text still stored"
    left = PV.scan_private(BASE / "state")
    return {"new_recordings_have_text_labels": bool(labels), "new_problem_report_has_text": "private" in txt,
            "old_items_with_text_on_this_PC (counts, nothing changed)": left}


def cleanup_scope():
    """Owner asked to see the cleanup scope before it runs. Read only: file names and counts, never contents."""
    sc = PV.cleanup_scope(BASE / "state", BASE / "state" / "jarvis.db")
    (OUT / "cleanup_scope.json").write_text(json.dumps(sc, indent=1), encoding="utf-8")
    return {k: {kk: vv for kk, vv in v.items() if kk not in ("what", "action", "items")} if isinstance(v, dict) else len(v)
            for k, v in sc.items()}


def commands():
    import jarvis_desktop as J
    def route(t):
        tt = t.strip().rstrip(".!?")
        if J.QUIET.match(t): return "stop speaking"
        if J.MIC_OFF.match(t): return "microphone off"
        if J.EMERGENCY_RX.match(tt): return "emergency stop"
        if J.DISMISS.match(t) and len(t.split()) <= 8: return "standby" if "standby" in t.lower().replace(" ", "") else "end conversation"
        acts = [a for rx, a, _ in J.VIEW_INTENTS if rx.search(tt)] if len(tt.split()) <= 9 else []
        return acts[0] if acts else "answer (AI)"
    want = {"Stop listening.": "microphone off", "Why did you stop listening earlier?": "answer (AI)",
            "Don't stop listening while I explain.": "answer (AI)", "Explain what the stop listening command means.": "answer (AI)",
            "Stop speaking.": "stop speaking", "Standby.": "standby", "why did you stop everything": "answer (AI)",
            "delete my recordings from yesterday's call": "answer (AI)"}
    got = {t: route(t) for t in want}
    bad = {t: g for t, g in got.items() if g != want[t]}
    assert not bad, f"unexpected: {bad}"
    return got


def recordings():
    import jarvis_desktop as J
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    assert J.CFG.get("keep_voice_samples") is False and not J.recording_session_on(), "recordings still on"
    vs = BASE / "state" / "voice_samples"
    newest = max((f.stat().st_mtime for f in vs.rglob("*.wav")), default=None) if vs.exists() else None
    return {"keep_voice_samples": J.CFG.get("keep_voice_samples"), "privacy_rev": cfg.get("privacy_rev"),
            "session_on": J.recording_session_on(), "existing_clips": sum(1 for _ in vs.rglob("*.wav")) if vs.exists() else 0,
            "newest_clip": dt.datetime.fromtimestamp(newest).isoformat(timespec="minutes") if newest else None}


# ---------------------------------------------------------------- DEF-005
def def005():
    import importlib.util
    installed = importlib.util.find_spec("pypdfium2") is not None
    note = "already installed"
    if not installed:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdfium2"], capture_output=True, text=True, timeout=600)
        importlib.invalidate_caches()
        note = "installed now" if r.returncode == 0 else "install failed: " + (r.stderr or r.stdout)[-200:]
    import jarvis_desktop as J
    from reportlab.pdfgen import canvas
    pdf = UAT / "three_pages.pdf"
    c = canvas.Canvas(str(pdf))
    for i in range(3):
        c.drawString(100, 700, f"Self-check page {i + 1}"); c.showPage()
    c.save()
    got = {}
    for pg in (1, 3):
        p, im, info = J.load_design(pol, str(pdf), page=pg)
        im.convert("RGB").save(OUT / f"pdf_page{pg}.png")
        got[pg] = f"{info['width']}x{info['height']}, {info['pages']} pages"
    try:
        J.load_design(pol, str(pdf), page=7); wrong = "NOT reported"
    except RuntimeError as e:
        wrong = str(e)
    ai = UAT / "pdf_compatible.ai"; shutil.copy(pdf, ai)
    _, _, ai_info = J.load_design(pol, str(ai), page=2)
    flyer = FIX / "UAT_event_flyer.pdf"
    p, im, info = J.load_design(None, str(flyer))
    im.convert("RGB").save(OUT / "flyer_page1.png")
    txt = J.read_file(L.FilePolicy([], [str(BASE)], BASE / "_g", []), str(flyer))
    assert "out of range" not in wrong.lower() and "no page 7" in wrong
    return {"pypdfium2": note, "pages_rendered": got, "page_7_of_3": wrong, "ai_pdf_compatible": f"page 2 of {ai_info['pages']} rendered",
            "flyer": f"{info['width']}x{info['height']}", "pdf_text_chars": len(txt)}


# ---------------------------------------------------------------- DEF-003
def def003():
    import foundation as F
    from send2trash import send2trash  # noqa: F401  (undo of a copy uses the Recycle Bin)
    work = UAT / "files"; work.mkdir()
    src = work / "post.png"; src.write_bytes(b"x" * 2048)
    fo = L.FileOps(pol, F.Store(UAT / "fileops.db"))
    try:
        fo.copy(str(src), str(UAT / "newfolder")); asked = "NOT asked"
    except L.NeedsAnswer as e:
        asked = "asked first: " + str(e)[:80]
    assert not (UAT / "newfolder").exists(), "unclear destination created something"
    m, ok = fo.copy(str(src), str(UAT / "newfolder"), dest_type="folder")
    assert ok and (UAT / "newfolder" / "post.png").is_file(), m
    m2, ok = fo.copy(str(src), str(UAT / "newfolder"))
    assert ok and (UAT / "newfolder" / "post (2).png").is_file(), m2
    m3, ok = fo.move(str(UAT / "newfolder" / "post (2).png"), str(UAT / "moved"), dest_type="folder")
    assert ok and (UAT / "moved" / "post (2).png").is_file()
    u, ok = fo.undo_last()
    assert ok and (UAT / "newfolder" / "post (2).png").is_file() and not (UAT / "moved").exists(), u
    assert src.is_file()
    return {"unclear": asked, "new_folder": m, "collision": m2, "move_undo": u}


# ---------------------------------------------------------------- DEF-014
def def014():
    r = AN.analyze(FIX / "UAT_analytics_Nov2026.csv", group_by="platform",
                   rates=[{"name": "ER", "numerator": "engagements", "denominator": "impressions"}])
    g = {x["group"]: x for x in r["groups"]}
    assert g["LinkedIn"]["metrics"]["impressions"]["total"] == 6035 and g["Instagram"]["rates"]["ER"]["shown"] == "9.23%"
    assert r["overall"]["metrics"]["impressions"]["total"] == 18945
    return "fixture totals and engagement rates match the hand-checked values"


# ---------------------------------------------------------------- DEF-004
def def004():
    state = BASE / "state"
    counts = PV.scan_logs(state) if state.exists() else {}
    new_bad = 0
    log = state / "jarvis.log"
    if log.exists():
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max((i for i, l in enumerate(lines) if "Jarvis v0.28" in l), default=None)
        if start is not None:
            new_bad = sum(1 for l in lines[start:] if PV.scrub_line(l + "\n") != l + "\n")
    return {"old_log_lines_with_text": counts, "lines_with_text_since_v0_28_started": new_bad,
            "v0_28_has_run": log.exists() and "Jarvis v0.28" in log.read_text(encoding="utf-8", errors="replace")}


# ---------------------------------------------------------------- DEF-001 / DEF-006
def perf():
    import voicelab as VL
    lab = VL.VoiceLab(BASE / "state")
    s = lab.summary(days=7)
    keep = {k: s.get(k) for k in ("wake", "wake_second_chance", "wake_name", "wake_name_request", "name_checked", "near_miss",
                                  "wake_clap", "wake_no_request", "name_empty", "name_absent", "name_not_first", "name_lookalike_first",
                                  "name_lookalike_later", "mic_off_voice", "turns", "followup_turns", "latency_median", "latency_p80", "replies_timed")}
    return {"last_7_days": keep, "stage_timings": lab.timings(days=7)}


def applaunch():
    import applaunch as AL
    info = AL.resolve("calculator")
    assert info and info["kind"] == "builtin", f"Calculator not resolved: {info}"
    calc = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "calc.exe"
    assert calc.exists(), "calc.exe is missing from System32"
    apps = AL.start_apps(refresh=True)
    names = {n.lower() for n, _ in apps}
    return {"calculator": "built-in (calc.exe present)", "registered_start_apps": len(apps),
            "calculator_registered": any("calculator" in n for n in names), "launched": "nothing (resolution only)"}


def ro(db):
    import sqlite3
    return sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)


def db_schema():
    db = BASE / "state" / "jarvis.db"
    assert db.exists(), "no jarvis.db yet"
    con = ro(db)
    try:
        ver = con.execute("PRAGMA user_version").fetchone()[0]
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        runs = con.execute("SELECT count(*) FROM runs").fetchone()[0] if "runs" in tables else None
        waiting = con.execute("SELECT count(*) FROM approvals WHERE status='waiting approval' AND expires < ?", (time.time(),)).fetchone()[0] if "approvals" in tables else None
    finally:
        con.close()
    backups = sorted(p.name for p in (BASE / "backups").glob("db_*_pre_schema2")) if (BASE / "backups").exists() else []
    assert ver >= 2 and {"approvals", "runs"} <= tables, f"schema {ver}: start Jarvis v0.29 once, then run this again"
    assert not waiting, f"{waiting} approval(s) past expiry still marked waiting"
    return {"schema": ver, "task_runs": runs, "stale_waiting_approvals": waiting, "backup_before_migration": backups[-1] if backups else "none found"}


def memory_versions():
    db = BASE / "state" / "knowledge.db"
    assert db.exists(), "no knowledge.db yet"
    con = ro(db)
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(memories)")]
        assert "logical_id" in cols, "memory versions not migrated yet: start Jarvis v0.29 once"
        broken = con.execute("SELECT count(*) FROM memories a JOIN memories b ON a.supersedes=b.id WHERE a.logical_id != b.logical_id").fetchone()[0]
        chains = con.execute("SELECT count(DISTINCT logical_id) FROM memories WHERE version > 1").fetchone()[0]
        counts = dict(con.execute("SELECT status, count(*) FROM memories GROUP BY status").fetchall())
        leaked = con.execute("SELECT count(*) FROM memories WHERE status='deleted' AND content != ''").fetchone()[0]
    finally:
        con.close()
    assert broken == 0, f"{broken} corrected memories lost their logical id"
    assert leaked == 0, f"{leaked} deleted memories still hold text"
    return {"memories_with_history": chains, "by_status": counts, "deleted_with_text": leaked}


def pdf_pages():
    import hashlib
    from PIL import Image
    import pypdfium2 as pdfium
    f = UAT / "pages_test.pdf"
    pages = [Image.new("RGB", (400, 560), c) for c in ((200, 30, 30), (30, 160, 60), (30, 60, 200))]
    pages[0].save(f, save_all=True, append_images=pages[1:])
    doc = pdfium.PdfDocument(str(f))
    try:
        hs = [hashlib.md5(doc[i].render(scale=0.5).to_pil().tobytes()).hexdigest() for i in range(len(doc))]
    finally:
        doc.close()
    assert len(hs) == 3 and len(set(hs)) == 3, "pages rendered identically"
    return {"pages": 3, "distinct_renders": len(set(hs))}


check("SC-DEF002-WRITE", "Word & PowerPoint creation on this PC", def002_write)
check("SC-DEF002-READ", "Word reading on this PC", def002_read)
check("SC-DEF002-BUILTIN", "Built-in Word & PowerPoint writer on this PC", def002_builtin)
check("SC-DEF016-017", "Problem reports & recording labels keep no text", def016_017)
check("SC-DEF005", "PDF / Illustrator rendering on this PC", def005)
check("SC-DEF003", "Copy/move destinations on this PC", def003)
check("SC-DEF014", "Analytics calculation on this PC", def014)
check("SC-DEF004", "Log privacy status (counts only)", def004)
check("SC-PERF", "Wake and speed measurements (numbers only)", perf)
check("SC-DEF018-CMD", "Voice commands act only as whole requests", commands)
check("SC-REC-OFF", "No routine voice recordings", recordings)
check("SC-CLEANUP-SCOPE", "Cleanup scope preview (nothing changed)", cleanup_scope)
check("SC-APP-RESOLVE", "Apps resolve (Calculator; nothing launched)", applaunch)
check("SC-DB-SCHEMA", "Task runs & approvals records (read-only)", db_schema)
check("SC-MEM-VERSIONS", "Memory versions & forget (read-only)", memory_versions)
check("SC-PDF-PAGES", "Multi-page PDF renders each page", pdf_pages)

(OUT / "report.json").write_text(json.dumps(R, indent=1, default=str), encoding="utf-8")
lines = [f"Jarvis self-check {R['when']} (v{R['version']}, Python {R['python']})"]
for r in R["results"]:
    lines.append(f"{r['result']:5s} {r['id']}: {r['name']}")
(OUT / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
print(f"\nReport saved in {OUT}. Test files are in {UAT} (safe to delete).")
