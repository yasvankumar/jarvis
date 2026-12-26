"""Phase 1 defect fixes (v0.28.0): DEF-002, -003, -004, -005, -006/-001 instrumentation, -007, -008, -014.
Everything runs on disposable files in a temporary folder. Simulated: no Windows, no Google, no AI calls."""
import builtins, csv, json, logging, os, shutil, sqlite3, subprocess, sys, tempfile, time, types, zipfile
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="jarvis_uat_p1_"))
FIX = ROOT / "uat_fixtures"

import foundation as F
import localtools as L
import officefiles as OF
import privacy as PV
import analytics as AN
import sheets as SH

RECYCLED = []
L._recycle = lambda p: (RECYCLED.append(str(p)), shutil.rmtree(p) if Path(p).is_dir() else Path(p).unlink())

# ============================================================ DEF-003 copy / move destinations
root = TMP / "drive"; (root / "work").mkdir(parents=True)
for n in ("a.png", "b.png", "c.txt"):
    (root / "work" / n).write_bytes(n.encode() * 100)
(root / "existing").mkdir()
pol = L.FilePolicy([str(root)], [str(root)], TMP / "jarvis_program", [])
store = F.Store(TMP / "t.db")
fo = L.FileOps(pol, store)
src = root / "work" / "a.png"

# 1 ambiguous: one file, a destination that doesn't exist, no dest_type -> ask, nothing changes
try:
    fo.copy(str(src), str(root / "newfolder")); assert False
except L.NeedsAnswer as e:
    assert "new folder" in str(e) and "new name" in str(e)
assert not (root / "newfolder").exists()
# 2 dest_type=folder creates the folder and puts the file inside (the old bug made a FILE called newfolder)
out, ok = fo.copy(str(src), str(root / "newfolder"), dest_type="folder")
assert ok and (root / "newfolder").is_dir() and (root / "newfolder" / "a.png").read_bytes() == src.read_bytes() and "created the new folder" in out, out
assert src.exists()                                                  # source preserved
# 3 undo removes the copy AND the folder it created
out, ok = fo.undo_last(); assert ok and not (root / "newfolder").exists(), out
# 4 dest_type=file: a new name in an existing folder
out, ok = fo.copy(str(src), str(root / "existing" / "final"), dest_type="file")
assert ok and (root / "existing" / "final").is_file(), out
# 5 same file type as a new name, no dest_type: clearly a new file name
out, ok = fo.copy(str(src), str(root / "existing" / "renamed.png"))
assert ok and (root / "existing" / "renamed.png").is_file(), out
# 6 existing folder destination, with and without trailing slash
out, ok = fo.copy(str(src), str(root / "existing")); assert ok and (root / "existing" / "a.png").exists(), out
# 7 collision: never overwrite, numbered copy
out, ok = fo.copy(str(src), str(root / "existing")); assert ok and (root / "existing" / "a (2).png").exists(), out
# 8 multiple files (pattern) into a new folder: folder is implied, created
out, ok = fo.copy(str(root / "work"), str(root / "batch"), pattern="*.png")
assert ok and sorted(p.name for p in (root / "batch").iterdir()) == ["a.png", "b.png"], out
# 9 several files can't become one file
try:
    fo.copy(str(root / "work"), str(root / "one.png"), pattern="*.png", dest_type="file"); assert False
except ValueError:
    pass
# 10 dest_type=file into a parent that doesn't exist: ask
try:
    fo.copy(str(src), str(root / "nope" / "x.png"), dest_type="file"); assert False
except L.NeedsAnswer as e:
    assert "doesn't exist" in str(e)
# 11 an existing FILE as a folder destination: refused
try:
    fo.copy(str(src), str(root / "existing" / "final"), dest_type="folder"); assert False
except ValueError:
    pass
# 12 move into a new folder, then undo: file back, created folder removed
out, ok = fo.move(str(root / "work" / "c.txt"), str(root / "moved"), dest_type="folder")
assert ok and (root / "moved" / "c.txt").exists() and not (root / "work" / "c.txt").exists(), out
out, ok = fo.undo_last(); assert ok and (root / "work" / "c.txt").exists() and not (root / "moved").exists(), out
# 13 failed operation: missing source changes nothing
try:
    fo.copy(str(root / "work" / "missing.png"), str(root / "existing")); assert False
except FileNotFoundError:
    pass
# 14 permission: outside the approved drive, or into Jarvis's program folder: refused before anything happens
for bad in (str(TMP / "elsewhere"), str(TMP / "jarvis_program" / "x")):
    try:
        fo.copy(str(src), bad, dest_type="folder"); assert False
    except L.PolicyError:
        pass
assert not (TMP / "elsewhere").exists()
print("  ok DEF-003: new folders only when asked/implied, ambiguity asks first, collisions numbered, undo removes created folder, policy enforced")

# ============================================================ DEF-002 Word / PowerPoint without lxml
sections = [{"heading": "Summary", "paragraphs": ["November was strong on Instagram.", "Ünïcode & <symbols> \"quotes\""],
             "bullets": ["Engagement 8.16%", "CTR 2.06%"], "table": {"columns": ["Platform", "Impressions"], "rows": [["LinkedIn", "6035"], ["Instagram", "12910"]]}},
            {"heading": "Next month", "paragraphs": ["Arab Health countdown."]}]
slides = [{"title": "Results", "bullets": ["Instagram 9.23%", "LinkedIn 5.87%"], "notes": "Say the headline first"}, {"title": "Plan", "bullets": ["3 posts a week"]}]
outdir = root / "docs"
real_import = builtins.__import__
def blocked_import(name, *a, **k):                   # simulate Windows Application Control blocking lxml
    if name in ("docx", "pptx", "lxml") or name.startswith(("docx.", "pptx.", "lxml.")):
        raise ImportError("DLL load failed while importing etree: An Application Control policy has blocked this file.")
    return real_import(name, *a, **k)
builtins.__import__ = blocked_import
try:
    for m in [m for m in list(sys.modules) if m.split(".")[0] in ("docx", "pptx", "lxml")]:
        sys.modules.pop(m)
    assert L._office_lib("docx") is None and L._office_lib("pptx") is None and not OF.lxml_available()
    msg, ok, p_docx = L.make_document(pol, "docx", "November report", {"sections": sections}, folder=str(outdir))
    assert ok and L.LAST_ENGINE == "built-in" and "2 headings" in msg, msg
    msg, ok, p_pptx = L.make_document(pol, "pptx", "November deck", {"subtitle": "10x10 Booths", "slides": slides}, folder=str(outdir))
    assert ok and L.LAST_ENGINE == "built-in" and "3 slides" in msg, msg
    # reading Word / PowerPoint with lxml blocked
    import knowledge as K
    secs = K.read_document(Path(p_docx))
    assert secs[0][0] == "November report" or any(h == "Summary" for h, _ in secs), secs
    assert any("Ünïcode & <symbols>" in b for _, b in secs)
    ps = K.read_document(Path(p_pptx)); assert ps[1][0] == "Slide 2" and "Instagram 9.23%" in ps[1][1]
finally:
    builtins.__import__ = real_import
# independent check: the built-in files open in python-docx / python-pptx (when available here) and in LibreOffice
from docx import Document
d = Document(p_docx)
assert d.paragraphs[0].text == "November report" and d.paragraphs[0].style.name == "Title"
assert [p.text for p in d.paragraphs if p.style.name == "Heading 1"] == ["Summary", "Next month"]
assert [p.text for p in d.paragraphs if p.style.name == "List Bullet"] == ["Engagement 8.16%", "CTR 2.06%"]
assert d.tables[0].cell(2, 1).text == "12910"
from pptx import Presentation
pr = Presentation(p_pptx)
assert len(pr.slides) == 3 and pr.slides[1].shapes.title.text == "Results" and pr.slide_width == 12191695
assert "Instagram 9.23%" in pr.slides[1].placeholders[1].text_frame.text
if shutil.which("soffice"):
    for p_ in (p_docx, p_pptx):
        r = subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(TMP / "lo"), p_], capture_output=True, timeout=180)
        pdf = TMP / "lo" / (Path(p_).stem + ".pdf")
        assert pdf.exists() and pdf.read_bytes()[:5] == b"%PDF-", (p_, r.stderr[-300:])
    print("  ok DEF-002: LibreOffice opened both built-in files and converted them to PDF")
# python-docx / python-pptx path still works where lxml is allowed, and the stdlib reader reads its files
msg, ok, p2 = L.make_document(pol, "docx", "Normal path", {"sections": sections}, folder=str(outdir))
assert ok and L.LAST_ENGINE == "python-docx", msg
assert OF.docx_sections(p2)[0][0] == "Normal path" or any(h == "Summary" for h, _ in OF.docx_sections(p2))
msg, ok, p3 = L.make_document(pol, "pptx", "Normal deck", {"slides": slides}, folder=str(outdir))
assert ok and L.LAST_ENGINE == "python-pptx" and OF.read_pptx(p3)[1][2] == "Say the headline first", msg
# a damaged file is reported, not trusted
bad = outdir / "broken.docx"; bad.write_bytes(b"PK\x03\x04 not really")
ok_, why = L._verify_docx(bad, "x", []); assert not ok_ and "can't be opened" in why
# the UAT fixture (made by python-docx) reads without lxml
assert any("outline" in (h + b).lower() or b for h, b in OF.docx_sections(FIX / "UAT_term_paper_outline.docx"))
print("  ok DEF-002: Word/PowerPoint written and read with lxml blocked; verified by reopening; damaged files reported")

# ============================================================ DEF-005 PDF / Illustrator
import jarvis_desktop as J
from reportlab.pdfgen import canvas
pdf = root / "three_pages.pdf"
c = canvas.Canvas(str(pdf))
for i in range(3):
    c.drawString(100, 700, f"Page {i + 1} of the flyer"); c.showPage()
c.save()
for pg in (1, 3):
    p_, im, info = J.load_design(pol, str(pdf), page=pg)
    assert info["pages"] == 3 and im.size[0] > 100
try:
    J.load_design(pol, str(pdf), page=5); assert False
except RuntimeError as e:
    assert "has 3 pages; there's no page 5" in str(e)
ai = root / "artwork.ai"; shutil.copy(pdf, ai)                      # Illustrator saved with PDF compatibility
p_, im, info = J.load_design(pol, str(ai), page=2); assert info["pages"] == 3
legacy = root / "old.ai"; legacy.write_bytes(b"%!PS-Adobe-3.0\n%%Creator: Adobe Illustrator\n")
try:
    J.load_design(pol, str(legacy)); assert False
except RuntimeError as e:
    assert "without PDF compatibility" in str(e)
psd = FIX / "UAT_fake_photoshop.psd"
try:
    J.load_design(None, str(psd)); assert False
except RuntimeError as e:
    assert "isn't an image or PDF" in str(e)
real_import = builtins.__import__
builtins.__import__ = lambda n, *a, **k: (_ for _ in ()).throw(OSError("[WinError 4551] An Application Control policy has blocked this file")) if n == "pypdfium2" else real_import(n, *a, **k)
try:
    sys.modules.pop("pypdfium2", None)
    try:
        J.load_design(pol, str(pdf)); assert False
    except RuntimeError as e:
        assert "Windows blocked the PDF renderer" in str(e)
finally:
    builtins.__import__ = real_import
txt = J.read_file(pol, str(pdf)); assert "Page 2 of the flyer" in txt                 # text extraction (pypdf, pure Python)
print("  ok DEF-005: PDF pages chosen correctly, out-of-range page reported, PDF-compatible .ai renders, legacy .ai/PSD refused clearly, blocked renderer explained")

# ============================================================ DEF-004 diagnostic-log privacy
logdir = TMP / "state"; logdir.mkdir()
cap = []
class H(logging.Handler):
    def emit(self, r): cap.append(r.getMessage())
J.DIAG.addHandler(H())
secret = "remind me to call Wanshan about the Arab Health quote of 45000"
PV.configure(logdir, 0, 3)
J.DIAG.info("heard (%s): %s", "owner", PV.said("heard", secret))
assert not any("Wanshan" in m for m in cap) and "[12 words]" in cap[-1]
assert not (logdir / PV.TRANSCRIPT_NAME).exists()
PV.configure(logdir, time.time() + 3600, 3)                     # owner switched debug transcripts on for 1 h
J.DIAG.info("heard (%s): %s", "owner", PV.said("heard", secret))
assert "Wanshan" not in cap[-1] and "debug transcript" in cap[-1]
for h in PV.TLOG.handlers: h.flush()
assert "Wanshan" in (logdir / PV.TRANSCRIPT_NAME).read_text(encoding="utf-8")
old = time.time() - 5 * 86400
os.utime(logdir / PV.TRANSCRIPT_NAME, (old, old))
for h in list(PV.TLOG.handlers): h.close(); PV.TLOG.removeHandler(h)
assert PV.purge() == 1 and not (logdir / PV.TRANSCRIPT_NAME).exists()  # retention: deleted after the set days
PV.configure(logdir, 0, 3)
assert PV.error("Gmail said: auth failed for swetha.k@gmail.com using sk-abcdefghijklmnop") == "Gmail said: auth failed for [email] using [secret]"
# audit / task records keep identifiers, not content
st = F.Store(TMP / "p.db")
tid = st.task("recall", "what did Edwin say about the pricing", "read", "owner", "d")
st.set(tid, "completed", result="Edwin said the turnkey price is 45000 AED and the client agreed")
st.audit("owner", "yes", "email_send", "client@example.com", "allow", "completed",
         F.redact({"to": "client@example.com", "subject": "Quote for Arab Health booth", "body": "Dear…", "account": "gmail"}, "to"), tid)
row = st._x("SELECT target, result FROM tasks WHERE id=?", (tid,))[0]
assert row[0] == "[7 words]" and row[1].startswith("ok (") and "45000" not in row[1]
det = json.loads(st._x("SELECT detail FROM audit ORDER BY id DESC LIMIT 1")[0][0])
assert det["to"] == "client@example.com" and det["subject"] == "[5 words]" and det["account"] == "gmail" and det["body"].startswith("[")
# old logs: scan (read only), then cleanup the owner approves -> originals to the Recycle Bin, technical lines kept
oldlog = logdir / "jarvis.log"
oldlog.write_text("2026-12-01 10:00:00 INFO heard (owner): what's on my calendar\n2026-12-01 10:00:05 INFO reply: You have a call with Edwin at 3, ma'am.\n"
                  "2026-12-01 10:00:05 INFO response time 4.2 s\n2026-12-01 10:00:09 INFO ui: Heard: what's on my calendar\n"
                  "2026-12-01 10:01:00 INFO wake second chance (0.21): 'hey jarvis' -> wake\n", encoding="utf-8")
assert PV.scan_logs(logdir) == {"jarvis.log": 4}
assert oldlog.read_text(encoding="utf-8").count("Edwin") == 1              # scanning changed nothing
# a record written before v0.28 (free text in target/result/detail), and memories/workflows that must survive
con = sqlite3.connect(str(TMP / "p.db"))
with con:
    con.execute("INSERT INTO tasks(id, created, updated, tool, status, target, tier, role, progress, result, error, digest) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ("old1", 1.0, 2.0, "recall", "completed", "what did Edwin quote",
                "read", "owner", 1.0, "Edwin quoted 45000 AED for the booth", None, "d"))
    con.execute("INSERT INTO audit(ts, role, verified, tool, target, decision, outcome, detail, task) VALUES(?,?,?,?,?,?,?,?,?)",
                (1.0, "owner", "yes", "email_send", "x@y.com", "allow", "completed", json.dumps({"subject": "Quote 45000 AED", "account": "gmail"}), "old1"))
con.close()
scope = PV.cleanup_scope(logdir, TMP / "p.db")
assert scope["logs"]["lines"] == {"jarvis.log": 4} and scope["database"]["rows"]["task_results"] == 1 and "Approved memories (knowledge.db)" in scope["kept"]
assert "Edwin" in oldlog.read_text(encoding="utf-8")                                          # previewing changed nothing
RECYCLED.clear()
rep = PV.clean_old_logs(logdir, TMP / "p.db", L._recycle)
t = oldlog.read_text(encoding="utf-8")
assert "Edwin" not in t and "calendar" not in t and "response time 4.2 s" in t and "heard (owner): [removed]" in t and "-> wake" in t, t
assert rep["logs"]["jarvis.log"] == 4 and any("before-cleanup" in r for r in RECYCLED) and rep["db"]["tasks"] >= 1
con = sqlite3.connect(str(TMP / "p.db"))
r_ = con.execute("SELECT tool, status, created, target, result FROM tasks WHERE id='old1'").fetchone()
a_ = json.loads(con.execute("SELECT detail FROM audit WHERE task='old1'").fetchone()[0])
con.close()
assert r_[:3] == ("recall", "completed", 1.0) and r_[3] == "[4 words]" and r_[4].startswith("ok (") and "45000" not in str(r_)   # technical facts kept
assert a_ == {"subject": "[3 words]", "account": "gmail"}
assert PV.scan_logs(logdir) == {"jarvis.log": 0}
with open(oldlog, "a", encoding="utf-8") as fh:                 # lines written by v0.28 are counts, never flagged as "text"
    fh.write("2026-12-10 18:30:48 INFO heard (owner): [6 words]\n2026-12-10 18:31:00 INFO reply: [43 words; text in debug transcript]\n")
assert PV.scan_logs(logdir) == {"jarvis.log": 0}
print("  ok DEF-004: no spoken text/replies/content in routine logs or task records; opt-in debug transcripts in a separate file with retention; old-log cleanup only on request, originals recycled")

# ============================================================ DEF-014 deterministic analytics
r = AN.analyze(FIX / "UAT_analytics_Nov2026.csv", rates=[{"name": "engagement rate", "numerator": "engagements", "denominator": "impressions"},
                                                       {"name": "CTR", "numerator": "clicks", "denominator": "impressions"}],
               group_by="platform", rank_by="engagement rate")
g = {x["group"]: x for x in r["groups"]}
assert g["LinkedIn"]["metrics"]["impressions"]["total"] == 6035 and g["Instagram"]["metrics"]["engagements"]["total"] == 1191
assert abs(g["LinkedIn"]["rates"]["engagement rate"]["value"] - 354 / 6035) < 1e-12 and g["Instagram"]["rates"]["CTR"]["shown"] == "1.49%"
assert r["overall"]["metrics"]["impressions"]["total"] == 18945 and r["overall"]["rates"]["engagement rate"]["shown"] == "8.16%"
assert [x["group"] for x in r["ranking"]] == ["Instagram", "LinkedIn"]
# messy data: blanks, invalid, thousands separators, percent, parentheses negatives, zero denominators, inconsistent names
messy = root / "messy.csv"
with open(messy, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerows([["Date", "Platform", "Impressions", "Engagements", "Growth"],
                 ["2026-10-02", "LinkedIn", "1,000", "50", "5%"], ["2026-10-09", "linkedin ", "", "20", "(2%)"],
                 ["2026-10-15", "Instagram", "abc", "30", "1.5%"], ["2026-11-03", "Instagram", "0", "0", ""],
                 ["2026-11-10", "TikTok", "0", "12", "10%"], ["2026-11-20", "LinkedIn", "2000", "120", "3%"]])
m = AN.analyze(messy, rates=[{"name": "ER", "numerator": "engagements", "denominator": "impressions"}], group_by="platform", rank_by="ER")
gm = {x["group"]: x for x in m["groups"]}
assert set(gm) == {"LinkedIn", "Instagram", "TikTok"} and any("Grouped spellings" in i for i in m["data_issues"])
assert gm["LinkedIn"]["metrics"]["Impressions"] == {"total": 3000.0, "average": 1500.0, "values_used": 2, "missing": 1, "invalid": 0}
assert gm["Instagram"]["metrics"]["Impressions"]["invalid"] == 1 and any("'abc' isn't a number" in i for i in m["data_issues"])
assert gm["TikTok"]["rates"]["ER"]["value"] is None and gm["TikTok"]["rates"]["ER"]["shown"] == "n/a (denominator is 0)"
assert abs(gm["LinkedIn"]["metrics"]["Growth"]["total"] - 0.06) < 1e-12           # 5% - 2% + 3%
assert [x["group"] for x in m["ranking"]] == ["LinkedIn"] and sorted(m["ranking_excluded"]) == ["Instagram", "TikTok"], m["ranking"]
# period comparison and % change, including a zero base
c = AN.analyze(messy, metrics=["impressions", "engagements"], compare={"periods": [{"label": "Oct", "from": "2026-10-01", "to": "2026-10-31"},
                                                                            {"label": "Nov", "from": "2026-11-01", "to": "2026-11-30"}]})
ch = {k.lower(): v for k, v in c["comparison"]["changes"].items()}
assert ch["engagements"]["before"] == 100 and ch["engagements"]["after"] == 132 and abs(ch["engagements"]["percent_change"] - 0.32) < 1e-12
assert ch["impressions"]["before"] == 1000 and ch["impressions"]["after"] == 2000 and ch["impressions"]["shown"] == "100.00%"
assert AN.pct_change(5, 0) is None and AN.pct_change(None, 3) is None and AN.number("1.2k") == 1200 and AN.number("(12)") == -12
# file vs older file
older = root / "oct.csv"
older.write_text("date,platform,post,impressions,clicks,engagements\n2026-10-01,LinkedIn,x,1000,10,50\n2026-10-02,Instagram,y,3000,20,150\n", encoding="utf-8")
c2 = AN.analyze(FIX / "UAT_analytics_Nov2026.csv", metrics=["impressions"], rates=[{"name": "ER", "numerator": "engagements", "denominator": "impressions"}],
                compare_path=older)
assert c2["comparison"]["changes"]["impressions"]["before"] == 4000 and c2["comparison"]["changes"]["impressions"]["after"] == 18945
assert abs(c2["comparison"]["changes"]["ER"]["points_change"] - (1545 / 18945 - 200 / 4000) * 100) < 1e-9
txt = AN.to_text(m); assert "Calculated by code" in txt and "n/a (denominator is 0)" in txt
# through the app tool
J.core.DATA_DIR = FIX
E = J.Engine.__new__(J.Engine)
out, ok = J.Engine.analyze_data(E, {"filename": "UAT_analytics_Nov2026.csv", "group_by": "platform",
                                    "rates": [{"name": "engagement rate", "numerator": "engagements", "denominator": "impressions"}]})
assert ok and "engagement rate: 9.23%" in out and "OVERALL" in out, out
out, ok = J.Engine.analyze_data(E, {"filename": "../secrets.txt"}); assert not ok
assert any(t["name"] == "analyze_data" for t in J.TOOLS) and "analyze_data" in J.SKILL_META
print("  ok DEF-014: totals, averages, rates from totals, % change, rankings in code; blanks/invalid/zero denominators/spelling variants reported")

# ============================================================ DEF-008 Sheets read-back
class FakeSheets:
    def __init__(self, stored, raw=None): self.stored, self.raw = stored, raw or stored
    def read(self, sid, tab, rng=None, render="FORMATTED_VALUE"): return self.raw if render == "UNFORMATTED_VALUE" else self.stored
want = [["20 Jan 2027", "LinkedIn", "=SUM(A1)", 5]]
v = SH.verify_report(FakeSheets([["20 Jan 2027", "LinkedIn", "=SUM(A1)", "5"]]), "id", "Jan", "'Jan'!A7:D7", want)
assert v["ok"] and "all 4 cell(s)" in v["text"], v
v = SH.verify_report(FakeSheets([["1/20/2027", "LinkedIn", "=SUM(A1)", "5"]], [[46407, "LinkedIn", "=SUM(A1)", 5]]), "id", "Jan", "Jan!A7:D7", want)
assert v["ok"] and "became dates/numbers" in v["text"], v                           # Google turned the date into a real date: fine
v = SH.verify_report(FakeSheets([["20 Jan 2027", "", "=SUM(A1)", "5"]]), "id", "Jan", "Jan!A7:D7", want)
assert not v["ok"] and v["partial"] and "B7: wanted 'LinkedIn', sheet has ''" in v["text"], v
v = SH.verify_report(FakeSheets([]), "id", "Jan", "Feb!A7:D7", want); assert not v["ok"] and "not 'Jan'" in v["text"]
v = SH.verify_report(FakeSheets([]), "id", "Jan", "", want); assert not v["ok"] and "didn't confirm" in v["text"]
assert SH.split_range("'Content Calendar'!B12:D14") == ("Content Calendar", "B12:D14", 2, 12)
print("  ok DEF-008: written cells compared after reading back; wrong tab, partial writes and missing confirmation reported")

# ============================================================ DEF-001 / DEF-006 measurements (numbers only)
import voicelab as VL
lab = VL.VoiceLab(TMP / "vl")
for k, vv in (("asr", 0.4), ("model", 2.1), ("tools", 0.8), ("first_audible", 3.6), ("first_audible", 5.0), ("wake_name_check", 0.3)):
    lab.timing(k, vv)
tm = lab.timings()
assert tm["first_audible"]["n"] == 2 and tm["first_audible"]["median"] == 4.3 and tm["asr"]["max"] == 0.4
raw = (TMP / "vl" / "voice_stats.json").read_text()
assert "Wanshan" not in raw and "heard" not in raw
assert "wake_name" in VL.COUNTERS and "wake_no_request" in VL.COUNTERS
print("  ok DEF-001/006: per-stage timings and wake counters recorded as numbers only")

# ============================================================ DEF-007 sign-in expiry shown
eng = types.SimpleNamespace(sheets=lambda: types.SimpleNamespace(email="me@x.com", robot=False))
J.CFG["google_signed_in_at"] = 1_000_000.0; J.CFG["google_oauth_testing"] = True
st_ = J.Engine.sheets_status(eng)
assert st_["testing"] and st_["expires"] == 1_000_000.0 + 7 * 86400
J.CFG["google_oauth_testing"] = False
assert J.Engine.sheets_status(eng)["expires"] is None
print("  ok DEF-007: Settings shows when a Testing-mode sign-in will end")
# app level: an unclear destination comes back to the AI as a question, with nothing changed
E3 = J.Engine.__new__(J.Engine); E3.policy = pol; E3.store = store; E3.fops = fo
out, ok = J.Engine._execute(E3, "copy_files", {"source": str(src), "destination": str(root / "brandnew")})
assert not ok and out.startswith("Not done yet; nothing changed. Ask the owner:") and not (root / "brandnew").exists(), out
print("  ok DEF-003 (app): unclear destination returns a question to ask her")

# ============================================================ DEF-016 / DEF-017 (v0.28.1)
import numpy as np
lab2 = VL.VoiceLab(TMP / "vl2"); lab2.keep = lambda: True
lab2.save_sample("utter", np.zeros(1600, dtype=np.int16), "remind me to call Wanshan about the quote")
lab2.save_sample("near", np.zeros(1600, dtype=np.int16), "score 0.21")
assert not list((TMP / "vl2" / "voice_samples" / "utter").glob("*.txt"))                 # no transcript label
assert (list((TMP / "vl2" / "voice_samples" / "near").glob("*.txt"))[0]).read_text() == "score 0.21"   # numbers kept
f2 = lab2.report([("You", "call Wanshan about the quote"), ("Jarvis", "Done, ma'am.")], None, {"version": "0.28.1"})
t2 = (f2 / "report.txt").read_text(encoding="utf-8")
assert "Wanshan" not in t2 and "You: [5 words]" in t2 and "version: 0.28.1" in t2
f3 = lab2.report([("You", "call Wanshan")], None, include_text=True)                     # debug transcripts on: owner chose
assert "Wanshan" in (f3 / "report.txt").read_text(encoding="utf-8")
# old reports / labels: counted read-only, cleaned only on request
st2 = TMP / "st2"; (st2 / "problem_reports" / "r1").mkdir(parents=True); (st2 / "voice_samples" / "utter").mkdir(parents=True)
(st2 / "problem_reports" / "r1" / "report.txt").write_text("Problem report\n\nRecent conversation:\n  You: call Wanshan now\n  Jarvis: Done\n\nSettings:\n  version: 0.27.1\n", encoding="utf-8")
(st2 / "problem_reports" / "r1" / "utter_x.txt").write_text("call Wanshan now", encoding="utf-8")
(st2 / "voice_samples" / "utter" / "a.txt").write_text("call Wanshan now", encoding="utf-8")
(st2 / "voice_samples" / "utter" / "a.wav").write_bytes(b"RIFF")
assert PV.scan_private(st2) == {"log_lines": 0, "report_lines": 3, "sample_labels": 1, "recordings": 1, "db_rows": 0}
assert (st2 / "voice_samples" / "utter" / "a.txt").exists()                                 # scanning changes nothing
RECYCLED.clear()
rep2 = PV.clean_old_logs(st2, st2 / "none.db", L._recycle)
rt = (st2 / "problem_reports" / "r1" / "report.txt").read_text(encoding="utf-8")
assert "Wanshan" not in rt and "You: [removed]" in rt and "version: 0.27.1" in rt and not (st2 / "voice_samples" / "utter" / "a.wav").exists()
assert rep2["recordings"] == 1 and any(r.endswith("a.wav") for r in RECYCLED)              # routine recordings -> Recycle Bin
assert not (st2 / "voice_samples" / "utter" / "a.txt").exists() and rep2["sample_labels"] == 1 and any("before-cleanup" in r for r in RECYCLED)
assert PV.scan_private(st2) == {"log_lines": 0, "report_lines": 0, "sample_labels": 0, "recordings": 0, "db_rows": 0}
print("  ok DEF-016/017: no text in new problem reports or recording labels (unless debug transcripts on); old ones cleaned only on request")

# ============================================================ DEF-018 reproduction (investigation, behaviour unchanged)
long_req = "can you stop listening to the music in the background and tell me what's on my calendar today please"
assert not J.MIC_OFF.match(long_req)      # v0.28.2 fix: inside a longer request the phrase no longer mutes the mic (was matched before)
assert J.MIC_OFF.match("stop listening")
# the 10 Dec 18:31 event: 'heard (owner)' is logged inside respond(), which the voice mic-off path never reaches,
# so that mute came from the mic button or the tray menu, not from speech. v0.28.1 logs which control was used:
logs = []
class H2(logging.Handler):
    def emit(self, r): logs.append(r.getMessage())
J.DIAG.addHandler(H2())
eng = types.SimpleNamespace(cancel=False, _stop_play=types.SimpleNamespace(set=lambda: None), mic_off=False,
                            ui=types.SimpleNamespace(mic=lambda on: None, state=lambda s: None, log=lambda t: None))
J.Engine.set_mic(eng, False, source="mic button")
assert "microphone off (by mic button)" in logs and eng.mic_off
# wake measurement: why a spoken-name check didn't wake (numbers only)
assert [J.name_check_outcome(t, False) for t in ("", "so the meeting is at three", "okay so Jarvis what's up", "Hey Travis what's the time")] == \
       ["name_empty", "name_absent", "name_not_first", "name_lookalike_first"]
print("  ok DEF-018: phrase inside long requests no longer mutes (fixed v0.28.2); 10 Dec mute came from a button/tray; source logged")
# ============================================================ v0.28.2: DEF-018 fix, command audit, recording sessions
def route(t):
    """What a spoken request would do, without running anything."""
    tt = t.strip().rstrip(".!?")
    if J.QUIET.match(t): return "stop speaking"
    if J.MIC_OFF.match(t): return "microphone off"
    if J.EMERGENCY_RX.match(tt): return "emergency stop"
    if J.DISMISS.match(t) and len(t.split()) <= 8: return "standby" if "standby" in t.lower().replace(" ", "") else "end conversation"
    acts = [a for rx, a, _ in J.VIEW_INTENTS if rx.search(tt)] if len(tt.split()) <= 9 else []
    return acts[0] if acts else "answer (AI)"
OWNER = {"Stop listening.": "microphone off", "Why did you stop listening earlier?": "answer (AI)",
         "Don't stop listening while I explain.": "answer (AI)", "Explain what the stop listening command means.": "answer (AI)",
         "Stop speaking.": "stop speaking", "Standby.": "standby"}
for t, want in OWNER.items():
    assert route(t) == want, (t, route(t))
MORE = {"can you stop listening to the music in the background and tell me what's on my calendar today please": "answer (AI)",
        "Jarvis, turn off the mic please": "microphone off", "why did you stop everything": "answer (AI)", "Stop everything!": "emergency stop",
        "stop everything you're doing": "emergency stop", "delete my recordings from yesterday's call": "answer (AI)",
        "delete my voice samples": "delete_samples", "cancel the background task about Arab Health": "answer (AI)",
        "cancel the background tasks": "jobs_cancel", "be quiet": "stop speaking", "go to standby": "standby",
        "why did you go to standby": "answer (AI)", "use the new speech model": "use_parakeet",
        "use the new speech model for the Tamil words": "answer (AI)"}
for t, want in MORE.items():
    assert route(t) == want, (t, route(t))
assert J.RESUME_RX.match("resume") and not J.RESUME_RX.match("resume writing the report")
# recording sessions: off by default; recordings only while a session runs; retention to the Recycle Bin
assert J.DEFAULTS["keep_voice_samples"] is False and J.DEFAULTS["voice_recording"]["until"] == 0
J.CFG["voice_recording"] = {"until": 0, "retention_days": 7}
assert not J.recording_session_on()
J.CFG["voice_recording"] = {"until": time.time() + 3600, "retention_days": 7}
assert J.recording_session_on()
J.CFG["voice_recording"] = {"until": 0, "retention_days": 7}
lab3 = VL.VoiceLab(TMP / "vl3", keep=J.recording_session_on)
lab3.save_sample("utter", np.zeros(1600, dtype=np.int16))
assert lab3.sample_info()[0] == 0                                                   # no session: nothing recorded
J.CFG["voice_recording"]["until"] = time.time() + 60
lab3.save_sample("utter", np.zeros(1600, dtype=np.int16)); lab3.save_sample("near", np.zeros(1600, dtype=np.int16), "score 0.2")
assert lab3.sample_info()[0] == 2
old_f = lab3._sample_files()[0]; os.utime(old_f, (time.time() - 9 * 86400,) * 2)
RECYCLED.clear()
assert lab3.expire(7, L._recycle) == 1 and lab3.sample_info()[0] == 1 and any(str(old_f) == r for r in RECYCLED)
assert lab3.delete_samples(L._recycle) == 1 and lab3.sample_info()[0] == 0          # "Remove…" -> Recycle Bin
J.CFG["voice_recording"]["until"] = 0
# migration: an existing config with keep_voice_samples=true is switched off once
cfgf = TMP / "cfg.json"; cfgf.write_text(json.dumps({"keep_voice_samples": True, "interfaces_rev": 1}), encoding="utf-8")
old_cf = J.CONFIG_FILE; J.CONFIG_FILE = cfgf
try:
    c2 = J.load_cfg()
finally:
    J.CONFIG_FILE = old_cf
assert c2["keep_voice_samples"] is False and json.loads(cfgf.read_text())["privacy_rev"] == 1
print("  ok v0.28.2: commands act only as whole requests (owner's 6 phrases + 14 more); recordings only in a session, with retention")
print("PHASE 1 TESTS PASSED")
