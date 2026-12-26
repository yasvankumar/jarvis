"""
Gate 2 local tools: files, documents, Windows control and on-request screenshots.

Safety rules here are enforced in code (spec 04):
- File changes only inside the owner's approved roots (D:\\ and E:\\ by default, config "file_roots"),
  never inside Jarvis's own program folder (except his output folders) or system folders.
- Canonical paths: symlinks / junctions / ".." are resolved before the root check.
- Nothing is ever permanently deleted: removal goes to the Recycle Bin.
- Nothing is overwritten unless explicitly requested (and that path needs the owner's confirmation).
- Every change is recorded so "undo that" can reverse moves, renames, copies, new folders and zips.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

import officefiles as OF

BLOCKED_NAMES = {"$recycle.bin", "system volume information", "windows", "program files", "program files (x86)",
                 "programdata", "recovery", "$windows.~bt", "$windows.~ws", "boot", "config.msi"}
SENSITIVE_APPS = {"1password", "keepass", "keepassxc", "bitwarden", "lastpass", "dashlane", "credentialuibroker",
                  "consent", "logonui", "lockapp", "securityhealthsystray", "keychain"}
MAX_BATCH = 500
CONFIRM_BATCH = 20


class PolicyError(PermissionError):
    pass


class FilePolicy:
    def __init__(self, write_roots, read_roots, jarvis_base: Path, own_dirs):
        self.write_roots = [Path(r) for r in write_roots]
        self.read_roots = [Path(r) for r in read_roots]
        self.base = Path(jarvis_base)
        self.own = [Path(d) for d in own_dirs]

    @staticmethod
    def _res(p):
        return Path(os.path.expanduser(str(p))).resolve(strict=False)

    @staticmethod
    def _inside(p, root):
        try:
            r = root.resolve()
        except OSError:
            return False
        return p == r or r in p.parents

    def available_write_roots(self):
        return [r for r in self.write_roots if r.exists()]

    def check(self, path, write=False, must_exist=False):
        if not str(path).strip():
            raise PolicyError("No path given.")
        p = self._res(path)
        roots = self.write_roots if write else self.read_roots + self.write_roots
        ok = [r for r in roots if r.exists() and self._inside(p, r)]
        if write:
            ok += [d for d in self.own if self._inside(p, d)]          # Jarvis's own output folders
        if not ok:
            where = ", ".join(str(r) for r in self.write_roots) if write else "your user folders and approved drives"
            raise PolicyError(f"That's outside the folders I'm allowed to {'change' if write else 'read'} ({where}).")
        if write:
            if self._inside(p, self.base) and not any(self._inside(p, d) for d in self.own):
                raise PolicyError("That's inside my own program folder, which I don't modify.")
            if any(p == r.resolve() for r in self.write_roots):
                raise PolicyError("I won't change a whole drive.")
        parts = {x.lower() for x in p.parts[1:]}
        if parts & BLOCKED_NAMES:
            raise PolicyError("That's a system folder, which I don't touch.")
        if must_exist and not p.exists():
            raise FileNotFoundError(f"{p} doesn't exist.")
        return p


def _unique(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suf = dest.stem, dest.suffix
    for i in range(2, 1000):
        c = dest.with_name(f"{stem} ({i}){suf}")
        if not c.exists():
            return c
    raise FileExistsError("Too many copies with that name already.")


def expand_sources(policy, source, pattern=None, write=True):
    """One path, or the files in a folder matching a pattern (non-recursive). Each one is policy-checked."""
    src = policy.check(source, write=write, must_exist=True)
    if pattern:
        if not src.is_dir():
            raise ValueError("A pattern needs a folder as the source.")
        items = [c for c in sorted(src.iterdir()) if fnmatch.fnmatch(c.name.lower(), pattern.lower())]
        if len(items) > MAX_BATCH:
            raise ValueError(f"That matches {len(items)} items; the limit is {MAX_BATCH} at a time.")
        return [policy.check(c, write=write) for c in items]
    return [src]


def count_sources(policy, source, pattern=None):
    try:
        return len(expand_sources(policy, source, pattern))
    except Exception:
        return 0


def _sz(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def _size(p: Path):
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


class NeedsAnswer(ValueError):
    """The request is ambiguous; ask the owner before doing anything."""


def plan_destination(policy, items, destination, dest_type=None):
    """Decide what a copy/move destination means, before anything changes.
    Returns (into_folder, dest_path, create_folder). Raises NeedsAnswer when it's genuinely unclear.
    dest_type: "folder" (put the items inside), "file" (the new name of the single item) or None (work it out)."""
    raw = str(destination).strip()
    dest = policy.check(raw, write=True)
    slash = raw.endswith(("\\", "/"))
    kind = (dest_type or "").lower() or None
    if kind not in (None, "folder", "file"):
        raise ValueError("dest_type must be 'folder' or 'file'.")
    if dest.exists():
        if dest.is_dir():
            if kind == "file":
                raise NeedsAnswer(f"{dest.name} is an existing folder, not a file name. Should I put it inside {dest.name}?")
            return True, dest, False
        if len(items) > 1 or kind == "folder" or slash:
            raise ValueError(f"{dest.name} is an existing file, so I can't put items inside it.")
        return False, dest, False                            # existing file: never overwritten, a numbered copy is made
    # destination doesn't exist yet
    if len(items) > 1 or slash or kind == "folder":
        if kind == "file":
            raise ValueError("Several items can't all become one file; give me a folder.")
        return True, dest, True
    src = items[0]
    if kind == "file":
        if not dest.parent.is_dir():
            raise NeedsAnswer(f"The folder {dest.parent} doesn't exist. Should I create it, or did you mean another place?")
        return False, dest, False
    # one item, unknown kind, new name: only treat it as a new name when it clearly reads like one
    if src.is_file() and dest.suffix and dest.suffix.lower() == src.suffix.lower() and dest.parent.is_dir():
        return False, dest, False                            # "copy v2.png to final.png" = same type, so a new file name
    raise NeedsAnswer(f"'{dest.name}' doesn't exist yet. Should I create a new folder called {dest.name} and put "
                      f"{src.name} inside, or save {src.name} under the new name {dest.name}?")


# ------------------------------------------------------------------ file ops ---
class FileOps:
    def __init__(self, policy: FilePolicy, store):
        self.policy = policy
        self.store = store
        store._x("""CREATE TABLE IF NOT EXISTS file_ops(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, op TEXT,
                    pairs TEXT, undone INTEGER DEFAULT 0)""")

    def _log(self, op, pairs):
        self.store._x("INSERT INTO file_ops(ts, op, pairs) VALUES(?,?,?)", (time.time(), op, json.dumps(pairs)))

    def list_folder(self, path):
        p = self.policy.check(path, must_exist=True)
        if not p.is_dir():
            raise NotADirectoryError(f"{p.name} is a file, not a folder.")
        rows = []
        for c in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:60]:
            try:
                st = c.stat()
                rows.append({"name": c.name + ("\\" if c.is_dir() else ""), "size": "" if c.is_dir() else _sz(st.st_size),
                             "modified": dt.datetime.fromtimestamp(st.st_mtime).strftime("%d %b %Y %H:%M")})
            except OSError:
                pass
        return str(p), rows

    def create_folder(self, path):
        p = self.policy.check(path, write=True)
        if p.exists():
            return f"{p} already exists.", True
        p.mkdir(parents=True)
        self._log("create", [[None, str(p)]])
        return f"Created folder {p}.", p.is_dir()

    def copy(self, source, destination, pattern=None, overwrite=False, dest_type=None):
        items = expand_sources(self.policy, source, pattern, write=False)
        if not items:
            return "Nothing matched, so nothing was copied.", True
        into, dest, made = plan_destination(self.policy, items, destination, dest_type)
        if made:
            dest.mkdir(parents=True)
        pairs, skipped = ([[None, str(dest)]] if made else []), []
        for s in items:
            target = (dest / s.name) if into else dest
            self.policy.check(target, write=True)
            if target.exists() and not overwrite:
                target = _unique(target)                      # never overwrite by default: make a new copy
            elif target.exists() and overwrite:
                skipped.append(target.name)                   # overwrite path: replaced file goes to Recycle Bin first
                _recycle(target)
            if s.is_dir():
                shutil.copytree(s, target)
            else:
                shutil.copy2(s, target)
            if not target.exists() or _size(target) != _size(s):
                self._log("copy", pairs)
                return f"Copy of {s.name} couldn't be verified; stopped after {len([p for p in pairs if p[0]])} item(s).", False
            pairs.append([str(s), str(target)])
        self._log("copy_over" if skipped else "copy", pairs)
        where = dest if into else dest.parent
        n = len([p for p in pairs if p[0]])
        note = f" Replaced {len(skipped)} existing file(s); the old versions are in the Recycle Bin." if skipped else ""
        made_note = f" I created the new folder {dest.name} for it." if made else ""
        named = "" if into else f" as {dest.name}" if dest.name != items[0].name else ""
        return f"Copied {n} item{'s' if n != 1 else ''} to {where}{named}.{made_note}{note}", True

    def move(self, source, destination, pattern=None, overwrite=False, dest_type=None):
        items = expand_sources(self.policy, source, pattern, write=True)
        if not items:
            return "Nothing matched, so nothing was moved.", True
        into, dest, made = plan_destination(self.policy, items, destination, dest_type)
        if made:
            dest.mkdir(parents=True)
        pairs, renamed = ([[None, str(dest)]] if made else []), 0
        for s in items:
            target = (dest / s.name) if into else dest
            self.policy.check(target, write=True)
            if target.exists():
                if overwrite:
                    _recycle(target)
                else:
                    target = _unique(target); renamed += 1
            shutil.move(str(s), str(target))
            if not target.exists() or s.exists():
                self._log("move", pairs)
                return f"Moving {s.name} couldn't be verified; stopped after {len([p for p in pairs if p[0]])} item(s).", False
            pairs.append([str(s), str(target)])
        self._log("move", pairs)
        n = len([p for p in pairs if p[0]])
        note = f" {renamed} had name clashes, so I kept both and numbered the new ones." if renamed else ""
        made_note = f" I created the new folder {dest.name} for it." if made else ""
        named = "" if into else f" as {dest.name}" if dest.name != items[0].name else ""
        return f"Moved {n} item{'s' if n != 1 else ''} to {dest if into else dest.parent}{named}.{made_note}{note}", True

    def rename(self, path, new_name):
        if re.search(r'[\\/:*?"<>|]', new_name) or new_name in (".", "..") or not new_name.strip():
            raise ValueError("The new name can't contain \\ / : * ? \" < > |.")
        p = self.policy.check(path, write=True, must_exist=True)
        if Path(new_name).suffix == "" and p.suffix and p.is_file():
            new_name += p.suffix                              # "rename to final" keeps .psd
        target = self.policy.check(p.with_name(new_name), write=True)
        if target.exists() and target != p:
            raise FileExistsError(f"There's already something called {new_name} there.")
        p.rename(target)
        self._log("rename", [[str(p), str(target)]])
        return f"Renamed to {target.name}.", target.exists()

    def recycle(self, source, pattern=None):
        items = expand_sources(self.policy, source, pattern, write=True)
        if not items:
            return "Nothing matched, so nothing was removed.", True
        gone = []
        for s in items:
            _recycle(s)
            if s.exists():
                return f"{s.name} couldn't be moved to the Recycle Bin; stopped after {len(gone)} item(s).", False
            gone.append(s.name)
        self._log("recycle", [[str(s), None] for s in items])
        return (f"Moved {len(gone)} item{'s' if len(gone) != 1 else ''} to the Recycle Bin"
                f"{': ' + ', '.join(gone[:5]) if len(gone) <= 5 else ''}. You can restore from there."), True

    def zip(self, source, destination=None, pattern=None):
        items = expand_sources(self.policy, source, pattern, write=False)
        if not items:
            return "Nothing matched, so no zip was made.", True
        first = items[0]
        dest = Path(destination) if destination else first.parent / f"{(first.name if not pattern else first.parent.name)}.zip"
        if dest.suffix.lower() != ".zip":
            dest = dest.with_suffix(".zip")
        dest = _unique(self.policy.check(dest, write=True))
        n = 0
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            for s in items:
                if s.is_dir():
                    for f in s.rglob("*"):
                        if f.is_file():
                            z.write(f, f.relative_to(s.parent)); n += 1
                else:
                    z.write(s, s.name); n += 1
        with zipfile.ZipFile(dest) as z:
            bad = z.testzip()
        if bad:
            return f"The zip was made but {bad} failed its check.", False
        self._log("create", [[None, str(dest)]])
        return f"Zipped {n} file{'s' if n != 1 else ''} into {dest} ({_sz(dest.stat().st_size)}).", True

    def duplicates(self, folder, limit=5000):
        root = self.policy.check(folder, must_exist=True)
        by_size = {}
        n = 0
        for f in root.rglob("*"):
            if f.is_file() and not ({x.lower() for x in f.parts} & BLOCKED_NAMES):
                n += 1
                if n > limit:
                    break
                try:
                    by_size.setdefault(f.stat().st_size, []).append(f)
                except OSError:
                    pass
        groups = []
        for size, fs in by_size.items():
            if len(fs) < 2 or size == 0:
                continue
            by_hash = {}
            for f in fs:
                h = hashlib.sha256()
                with open(f, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
                by_hash.setdefault(h.hexdigest(), []).append(f)
            groups += [(size, g) for g in by_hash.values() if len(g) > 1]
        groups.sort(key=lambda x: -x[0] * (len(x[1]) - 1))
        return groups[:30], min(n, limit)

    def undo_last(self):
        r = self.store._x("SELECT id, op, pairs FROM file_ops WHERE undone=0 ORDER BY id DESC LIMIT 1")
        if not r:
            return "There's no file change of mine to undo.", True
        oid, op, pairs = r[0][0], r[0][1], json.loads(r[0][2])
        if op == "recycle":
            self.store._x("UPDATE file_ops SET undone=1 WHERE id=?", (oid,))
            return ("My last change sent files to the Recycle Bin. I can't restore from there automatically; "
                    "open the Recycle Bin and choose Restore."), True
        done = 0
        for src, dst in reversed(pairs):
            d = Path(dst)
            if src is None and op in ("move", "copy", "copy_over") and d.is_dir():
                if not any(d.iterdir()):
                    d.rmdir()                                 # the folder I created for this change, now empty again
                continue
            if op in ("move", "rename"):
                if d.exists() and not Path(src).exists():
                    shutil.move(str(d), src); done += 1
            elif op in ("copy", "copy_over", "create"):
                if d.exists():
                    _recycle(d); done += 1
        self.store._x("UPDATE file_ops SET undone=1 WHERE id=?", (oid,))
        verb = {"move": "moved back", "rename": "renamed back", "copy": "removed (copies, to Recycle Bin)",
                "copy_over": "removed (to Recycle Bin)", "create": "removed (to Recycle Bin)"}[op]
        extra = " The versions they had replaced are in the Recycle Bin; restore them from there if you need them." if op == "copy_over" else ""
        return f"Undone: {done} item{'s' if done != 1 else ''} {verb}.{extra}", True


def _recycle(p: Path):
    from send2trash import send2trash
    send2trash(str(p))


# --------------------------------------------------------------- documents ---
def _out_path(policy, folder, filename, title, ext, default_dir):
    base = Path(folder) if folder else Path(default_dir)
    raw = (filename or title).replace("—", "-").replace("–", "-")
    name = (re.sub(r"\s+", " ", re.sub(r"[^\w\-. ()&,]+", " ", raw)).strip(" .") or "Jarvis document")[:80]
    if not name.lower().endswith(ext):
        name += ext
    p = policy.check(base / name, write=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    return _unique(p)


def make_document(policy, kind, title, content, folder=None, filename=None, default_dir=None):
    """Create a new DOCX / PDF / PPTX / XLSX from structured content, then reopen it to verify."""
    kind = kind.lower().strip(".")
    ext = {"word": ".docx", "docx": ".docx", "pdf": ".pdf", "powerpoint": ".pptx", "pptx": ".pptx",
           "excel": ".xlsx", "xlsx": ".xlsx"}.get(kind)
    if not ext:
        raise ValueError("Document type must be docx, pdf, pptx or xlsx.")
    path = _out_path(policy, folder, filename, title, ext, default_dir)
    sections = content.get("sections") or []
    engine = ""
    if ext == ".docx":
        Document = _office_lib("docx")
        if Document:
            from docx.shared import Pt
            engine = "python-docx"
            d = Document()
            st = d.styles["Normal"]; st.font.name = "Plus Jakarta Sans"; st.font.size = Pt(11)
            d.add_heading(title, 0)
            for s in sections:
                if s.get("heading"):
                    d.add_heading(str(s["heading"]), 1)
                for para in s.get("paragraphs") or []:
                    d.add_paragraph(str(para))
                for b in s.get("bullets") or []:
                    d.add_paragraph(str(b), style="List Bullet")
                tb = s.get("table")
                if tb and tb.get("rows"):
                    cols = tb.get("columns") or [""] * len(tb["rows"][0])
                    t = d.add_table(rows=1, cols=len(cols)); t.style = "Light Grid Accent 1"
                    for i, c in enumerate(cols):
                        t.rows[0].cells[i].text = str(c)
                    for r in tb["rows"]:
                        cells = t.add_row().cells
                        for i, v in enumerate(r[:len(cols)]):
                            cells[i].text = str(v)
            d.save(path)
        else:
            engine = "built-in"
            OF.write_docx(path, title, sections)
        ok, summary = _verify_docx(path, title, sections)
        if not ok:
            return f"The Word file at {path} didn't verify: {summary}", False, str(path)
    elif ext == ".pdf":
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, Table, TableStyle
        from xml.sax.saxutils import escape
        ss = getSampleStyleSheet()
        flow = [Paragraph(escape(title), ss["Title"]), Spacer(1, 8)]
        for s in sections:
            if s.get("heading"):
                flow.append(Paragraph(escape(str(s["heading"])), ss["Heading2"]))
            for para in s.get("paragraphs") or []:
                flow.append(Paragraph(escape(str(para)), ss["BodyText"]))
            if s.get("bullets"):
                flow.append(ListFlowable([ListItem(Paragraph(escape(str(b)), ss["BodyText"])) for b in s["bullets"]], bulletType="bullet"))
            tb = s.get("table")
            if tb and tb.get("rows"):
                data = ([tb["columns"]] if tb.get("columns") else []) + tb["rows"]
                t = Table([[Paragraph(escape(str(v)), ss["BodyText"]) for v in r] for r in data], repeatRows=1 if tb.get("columns") else 0)
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                       ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE") if tb.get("columns") else colors.white)]))
                flow.append(t)
            flow.append(Spacer(1, 6))
        SimpleDocTemplate(str(path), pagesize=A4, title=title).build(flow)
        with open(path, "rb") as fh:
            head = fh.read(5)
        if head != b"%PDF-":
            return f"The PDF at {path} doesn't look valid.", False, str(path)
        summary = f"{_sz(path.stat().st_size)}"
    elif ext == ".pptx":
        Presentation = _office_lib("pptx")
        if Presentation:
            from pptx.util import Inches
            from pptx.enum.text import PP_ALIGN
            engine = "python-pptx"
            prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

            def place(shape, l_, t_, w_, h_):
                shape.left, shape.top, shape.width, shape.height = Inches(l_), Inches(t_), Inches(w_), Inches(h_)

            s0 = prs.slides.add_slide(prs.slide_layouts[0]); s0.shapes.title.text = title
            place(s0.shapes.title, 0.9, 2.4, 11.5, 1.5)
            if len(s0.placeholders) > 1:
                place(s0.placeholders[1], 0.9, 4.0, 11.5, 1.0)
                s0.placeholders[1].text = str(content.get("subtitle") or "")
            for sl in content.get("slides") or []:
                s = prs.slides.add_slide(prs.slide_layouts[1])
                s.shapes.title.text = str(sl.get("title", ""))
                place(s.shapes.title, 0.7, 0.45, 11.9, 1.1)
                s.shapes.title.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
                place(s.placeholders[1], 0.7, 1.7, 11.9, 5.2)
                body = s.placeholders[1].text_frame
                bullets = [str(b) for b in sl.get("bullets") or []]
                body.text = bullets[0] if bullets else ""
                for b in bullets[1:]:
                    body.add_paragraph().text = b
                if sl.get("notes"):
                    s.notes_slide.notes_text_frame.text = str(sl["notes"])
            prs.save(path)
        else:
            engine = "built-in"
            OF.write_pptx(path, title, str(content.get("subtitle") or ""), content.get("slides") or [])
        ok, summary = _verify_pptx(path, title, content.get("slides") or [])
        if not ok:
            return f"The PowerPoint file at {path} didn't verify: {summary}", False, str(path)
    else:
        import openpyxl
        from openpyxl.styles import Font
        wb = openpyxl.Workbook(); wb.remove(wb.active)
        for sh in content.get("sheets") or [{"name": "Sheet1", "columns": [], "rows": []}]:
            ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "", str(sh.get("name") or "Sheet"))[:31] or "Sheet")
            cols = sh.get("columns") or []
            if cols:
                ws.append([str(c) for c in cols])
                for c in ws[1]:
                    c.font = Font(bold=True)
                ws.freeze_panes = "A2"
            for r in sh.get("rows") or []:
                ws.append([_num(v) for v in r])
            for i, c in enumerate(cols or (sh.get("rows") or [[]])[0], start=1):
                width = max([len(str(c))] + [len(str(r[i - 1])) for r in (sh.get("rows") or []) if len(r) >= i])
                ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = min(60, width + 2)
        wb.save(path)
        rows = sum(s.max_row for s in openpyxl.load_workbook(path, read_only=True).worksheets)
        summary = f"{rows} rows"
    global LAST_ENGINE
    LAST_ENGINE = engine or {".pdf": "reportlab", ".xlsx": "openpyxl"}.get(ext, "")
    return f"Created {path.name} ({summary}) in {path.parent}.", True, str(path)


LAST_ENGINE = ""


def _office_lib(kind):
    """python-docx / python-pptx if they load on this PC; None when Windows blocks their lxml part (DEF-002)
    or the owner's setting forces the built-in writer."""
    if os.environ.get("JARVIS_BUILTIN_OFFICE") == "1":
        return None
    try:
        if kind == "docx":
            from docx import Document
            return Document
        from pptx import Presentation
        return Presentation
    except Exception:          # ImportError / OSError: "DLL load failed ... Application Control policy has blocked this file"
        return None


def _verify_docx(path, title, sections):
    """Reopen with the standard-library reader and check the content really is there."""
    try:
        paras = OF.read_docx(path)
    except Exception as e:
        return False, f"it can't be opened ({type(e).__name__})"
    texts = [t for k, _, t in paras if k == "p"]
    heads = [t for k, sid, t in paras if k == "p" and sid.lower().startswith("heading")]
    want_heads = [str(s["heading"]) for s in sections if s.get("heading")]
    if not texts or texts[0].strip() != str(title).strip():
        return False, "the title is missing"
    missing = [h for h in want_heads if h not in heads]
    if missing:
        return False, f"{len(missing)} heading(s) missing"
    rows = sum(1 for k, _, _ in paras if k == "row")
    return True, f"{len(texts)} paragraphs, {len(heads)} headings" + (f", {rows} table rows" if rows else "")


def _verify_pptx(path, title, slides):
    try:
        got = OF.read_pptx(path)
    except Exception as e:
        return False, f"it can't be opened ({type(e).__name__})"
    if len(got) != len(slides) + 1:
        return False, f"expected {len(slides) + 1} slides, found {len(got)}"
    if not got[0][1] or got[0][1][0].strip() != str(title).strip():
        return False, "the title slide is missing its title"
    for (i, texts, _), sl in zip(got[1:], slides):
        if sl.get("title") and (not texts or texts[0].strip() != str(sl["title"]).strip()):
            return False, f"slide {i} has the wrong title"
    return True, f"{len(got)} slides"


def _num(v):
    if isinstance(v, (int, float)):
        return v
    s = str(v).strip()
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


# ---------------------------------------------------------- windows control ---
def _win():
    return os.name == "nt"


def app_windows(name, never=()):
    """Visible top-level windows of a running app: [(hwnd, title, process)]. None if unsupported here."""
    if not _win():
        return None
    try:
        import ctypes
        from ctypes import wintypes
        import psutil
    except Exception:
        return None
    want = name.strip().lower().replace(".exe", "")
    if len(want) < 2:
        return []
    pids = {}
    for pr in psutil.process_iter(["pid", "name"]):
        n = (pr.info.get("name") or "").lower().replace(".exe", "")
        if n and n not in never and pr.info["pid"] != os.getpid() and (want in n or n in want.replace(" ", "")):
            pids[pr.info["pid"]] = n
    if not pids:
        return []
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0 and not user32.GetWindow(hwnd, 4):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                buf = ctypes.create_unicode_buffer(256)
                user32.GetWindowTextW(hwnd, buf, 256)
                found.append((hwnd, buf.value, pids[pid.value]))
        return True

    user32.EnumWindows(each, 0)
    return found


def foreground_process():
    if not _win():
        return None, None
    import ctypes
    from ctypes import wintypes
    import psutil
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        return hwnd, psutil.Process(pid.value).name().lower().replace(".exe", "")
    except Exception:
        return hwnd, None


def switch_to(wins, label):
    import ctypes
    user32 = ctypes.windll.user32
    hwnd = wins[0][0]
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)                       # SW_RESTORE
    user32.keybd_event(0x12, 0, 0, 0)                    # tap Alt so Windows lets us change focus
    user32.SetForegroundWindow(hwnd)
    user32.keybd_event(0x12, 0, 2, 0)
    time.sleep(0.25)
    if user32.GetForegroundWindow() == hwnd:             # verify the right window is really in front
        return f"Switched to {label}.", True
    return f"Windows didn't let me bring {label} to the front; it's flashing in the taskbar.", False


def window_action(wins, action, label):
    import ctypes
    code = {"minimize": 6, "maximize": 3, "restore": 9}[action]
    for hwnd, _, _ in wins:
        ctypes.windll.user32.ShowWindow(hwnd, code)
    verb = {"minimize": "Minimised", "maximize": "Maximised", "restore": "Restored"}[action]
    return f"{verb} {label} ({len(wins)} window{'s' if len(wins) != 1 else ''}).", True


def volume(level=None, change=None, mute=None):
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL, CoInitialize
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    CoInitialize()
    dev = AudioUtilities.GetSpeakers()
    vol = cast(dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))
    cur = round(vol.GetMasterVolumeLevelScalar() * 100)
    if mute is not None:
        vol.SetMute(1 if mute else 0, None)
    target = cur
    if level is not None:
        target = level
    elif change is not None:
        target = cur + change
    target = max(0, min(100, int(round(target))))
    if level is not None or change is not None:
        vol.SetMasterVolumeLevelScalar(target / 100, None)
        if target > 0 and mute is None:
            vol.SetMute(0, None)
    now = round(vol.GetMasterVolumeLevelScalar() * 100)
    muted = bool(vol.GetMute())
    return (f"Volume is {'muted' if muted else str(now) + '%'}.", True)


def brightness(level=None, change=None):
    ps = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    get = subprocess.run(ps + ["(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction Stop).CurrentBrightness"],
                         capture_output=True, text=True, timeout=15, creationflags=flags)
    if get.returncode != 0 or not get.stdout.strip():
        return "This screen doesn't let Windows change brightness (common on external monitors). Use the monitor's buttons.", False
    cur = int(get.stdout.split()[0])
    target = level if level is not None else cur + (change or 0)
    target = max(0, min(100, int(target)))
    subprocess.run(ps + [f"(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods).WmiSetBrightness(1,{target})"],
                   capture_output=True, text=True, timeout=15, creationflags=flags)
    after = subprocess.run(ps + ["(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness"],
                           capture_output=True, text=True, timeout=15, creationflags=flags)
    now = int(after.stdout.split()[0]) if after.stdout.strip() else None
    if now is None or abs(now - target) > 10:
        return f"I asked for {target}% but the screen reports {now}%.", False
    return f"Brightness is {now}%.", True


def lock_pc():
    import ctypes
    ok = ctypes.windll.user32.LockWorkStation()
    return ("Locked.", True) if ok else ("Windows didn't lock.", False)


def power(action):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if action == "cancel":
        r = subprocess.run(["shutdown", "/a"], capture_output=True, text=True, creationflags=flags)
        return ("Cancelled the shutdown." if r.returncode == 0 else "There was no shutdown to cancel."), True
    if action in ("shutdown", "restart"):
        r = subprocess.run(["shutdown", "/s" if action == "shutdown" else "/r", "/t", "60",
                            "/c", f"Jarvis: {action} in 60 seconds. Say 'cancel shutdown' to stop it."],
                           capture_output=True, text=True, creationflags=flags)
        if r.returncode != 0:
            return f"Windows refused the {action}: {r.stderr.strip()[:120]}", False
        return f"The PC will {action} in 60 seconds. Save your work, or say 'cancel shutdown'.", True
    if action == "sleep":
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], creationflags=flags)
        return "Going to sleep.", True
    raise ValueError("Power action must be sleep, restart, shutdown or cancel.")


def screenshot(scope="screen", wins=None):
    """One-shot capture, kept in memory only. Returns (jpeg base64, width, height)."""
    import base64
    import io
    from PIL import ImageGrab
    if scope == "window" and wins:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(wins[0][0], ctypes.byref(r))
        img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
    else:
        img = ImageGrab.grab(all_screens=True)
    img = img.convert("RGB")
    img.thumbnail((1800, 1800))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode(), img.width, img.height, img
