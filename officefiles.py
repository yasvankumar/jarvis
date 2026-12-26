"""Word (.docx) and PowerPoint (.pptx) reading and writing using only Python's standard library (DEF-002).

Why: on the owner's PC, Windows Application Control / Smart App Control blocks lxml's compiled module
("DLL load failed while importing etree"), which python-docx and python-pptx need. This module uses zipfile +
xml.etree (both part of the signed Python install) and two small templates made by python-docx / python-pptx
(templates/office_template.docx/.pptx), so the files have Word's and PowerPoint's own styles and layouts.
Nothing here weakens or works around the Windows policy: it simply doesn't need the blocked file.
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

TEMPLATES = Path(__file__).resolve().parent / "templates"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
_BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _x(s):
    return escape(_BAD_XML.sub("", str(s)))


def _safe_zip(path):
    z = zipfile.ZipFile(path)
    total = sum(i.file_size for i in z.infolist())
    if total > 300_000_000:
        z.close()
        raise ValueError("That file is unusually large inside; I won't open it.")
    return z


# ------------------------------------------------------------------ reading ---
def read_docx(path):
    """[(heading_or_None, style, text)] for paragraphs, plus tables as tab-separated rows, in document order."""
    with _safe_zip(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    body = root.find(f"{{{W}}}body")
    out = []
    for el in list(body) if body is not None else []:
        tag = el.tag.split("}")[1]
        if tag == "p":
            style = el.find(f"{{{W}}}pPr/{{{W}}}pStyle")
            sid = style.get(f"{{{W}}}val") if style is not None else ""
            text = "".join(t.text or "" for t in el.iter(f"{{{W}}}t"))
            out.append(("p", sid or "", text))
        elif tag == "tbl":
            for tr in el.iter(f"{{{W}}}tr"):
                cells = ["".join(t.text or "" for t in tc.iter(f"{{{W}}}t")) for tc in tr.findall(f"{{{W}}}tc")]
                out.append(("row", "", "\t".join(cells)))
    return out


def docx_sections(path):
    """[(label, text)] grouped under headings, like the knowledge base expects."""
    out, label, buf = [], "Start", []
    for kind, sid, text in read_docx(path):
        t = text.strip()
        if not t:
            continue
        if kind == "p" and (sid.lower().startswith("heading") or sid in ("Title",)):
            if buf:
                out.append((label, "\n\n".join(buf)))
            label, buf = t, []
        else:
            buf.append(t)
    if buf:
        out.append((label, "\n\n".join(buf)))
    return out


def read_pptx(path):
    """[(slide_number, [texts], notes_text)] in slide order."""
    with _safe_zip(path) as z:
        names = set(z.namelist())
        pres = ET.fromstring(z.read("ppt/presentation.xml"))
        rels = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels}
        order = [target[s.get(f"{{{R_NS}}}id")] for s in pres.iter(f"{{{P}}}sldId")]
        out = []
        for i, t in enumerate(order, 1):
            part = "ppt/" + t.lstrip("/").replace("ppt/", "", 1) if not t.startswith("/") else t.lstrip("/")
            root = ET.fromstring(z.read(part))
            texts = []
            for sp in root.iter(f"{{{P}}}sp"):
                paras = ["".join(r.text or "" for r in p_.iter(f"{{{A}}}t")) for p_ in sp.iter(f"{{{A}}}p")]
                txt = "\n".join(x for x in paras if x.strip())
                if txt.strip():
                    texts.append(txt)
            notes = ""
            rel_part = part.replace("slides/", "slides/_rels/") + ".rels"
            if rel_part in names:
                for r in ET.fromstring(z.read(rel_part)):
                    if r.get("Type", "").endswith("/notesSlide"):
                        npart = "ppt/" + r.get("Target").replace("../", "")
                        if npart in names:
                            nroot = ET.fromstring(z.read(npart))
                            notes = "\n".join("".join(x.text or "" for x in p_.iter(f"{{{A}}}t")) for p_ in nroot.iter(f"{{{A}}}p")).strip()
            out.append((i, texts, notes))
    return out


def pptx_sections(path):
    return [(f"Slide {i}", "\n\n".join(texts)) for i, texts, _ in read_pptx(path)]


# ------------------------------------------------------------------ writing ---
def _run(text, bold=False):
    rpr = "<w:rPr><w:b/></w:rPr>" if bold else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{_x(text)}</w:t></w:r>'


def _para(text, style=None):
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{ppr}{_run(text)}</w:p>"


def _table(columns, rows):
    n = len(columns) if columns else max((len(r) for r in rows), default=1)
    width = int(9000 / max(1, n))
    grid = "".join(f'<w:gridCol w:w="{width}"/>' for _ in range(n))

    def tr(vals, head=False):
        cells = "".join(f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr><w:p>{_run(v, head)}</w:p></w:tc>'
                        for v in (list(vals) + [""] * n)[:n])
        return f"<w:tr>{cells}</w:tr>"
    head = tr(columns, True) if columns else ""
    return (f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/>'
            f'<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{head}{''.join(tr(r) for r in rows)}</w:tbl><w:p/>")


def write_docx(path, title, sections, template=None):
    template = Path(template or TEMPLATES / "office_template.docx")
    with zipfile.ZipFile(template) as z:
        doc = z.read("word/document.xml").decode("utf-8")
        parts = [(i, z.read(i.filename)) for i in z.infolist() if i.filename != "word/document.xml"]
    body = [_para(title, "Title")]
    for s in sections or []:
        if s.get("heading"):
            body.append(_para(s["heading"], "Heading1"))
        for para in s.get("paragraphs") or []:
            body.append(_para(para))
        for b in s.get("bullets") or []:
            body.append(_para(b, "ListBullet"))
        tb = s.get("table")
        if tb and tb.get("rows"):
            body.append(_table([str(c) for c in tb.get("columns") or []], [[str(v) for v in r] for r in tb["rows"]]))
    m = re.search(r"<w:body>(.*?)(<w:sectPr.*</w:sectPr>)?\s*</w:body>", doc, re.S)
    if not m:
        raise ValueError("The Word template is damaged.")
    sect = m.group(2) or ""
    doc = doc[:m.start()] + "<w:body>" + "".join(body) + sect + "</w:body>" + doc[m.end():]
    tmp = Path(str(path) + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
        for info, data in parts:
            out.writestr(info, data)
        out.writestr("word/document.xml", doc)
    shutil.move(str(tmp), str(path))


def _sp(sid, name, ph, x, y, cx, cy, paras, size=None):
    rpr = f' sz="{size}"' if size else ""
    ps = "".join(f'<a:p><a:r><a:rPr lang="en-US"{rpr} dirty="0"/><a:t>{_x(t)}</a:t></a:r></a:p>' for t in paras) or "<a:p><a:endParaRPr lang=\"en-US\"/></a:p>"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            f"<p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x=\"{x}\" y=\"{y}\"/><a:ext cx=\"{cx}\" cy=\"{cy}\"/></a:xfrm></p:spPr>"
            f"<p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:lstStyle/>{ps}</p:txBody></p:sp>")


def _slide(shapes):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<p:sld xmlns:a="{A}" xmlns:r="{R_NS}" xmlns:p="{P}"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
            '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
            f'<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>{"".join(shapes)}</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def write_pptx(path, title, subtitle, slides, template=None):
    """Title slide + one 'Title and Content' slide per entry. Speaker notes are added as a final
    'Notes' text block only when given (the stdlib path doesn't create PowerPoint notes pages)."""
    template = Path(template or TEMPLATES / "office_template.pptx")
    EMU = 914400
    with zipfile.ZipFile(template) as z:
        files = {i.filename: z.read(i.filename) for i in z.infolist()}
    ct = files["[Content_Types].xml"].decode()
    pres = files["ppt/presentation.xml"].decode()
    prels = files["ppt/_rels/presentation.xml.rels"].decode()
    used = [int(x) for x in re.findall(r'Id="rId(\d+)"', prels)]
    nxt = max(used) + 1
    deck = [("title", title, [subtitle] if subtitle else [])] + [("body", s.get("title", ""), [str(b) for b in s.get("bullets") or []]
                                                                    + ([f"Notes: {s['notes']}"] if s.get("notes") else [])) for s in slides or []]
    ids, rels_add, ct_add = [], [], []
    for n, (kind, ttl, paras) in enumerate(deck, 1):
        if kind == "title":
            shapes = [_sp(2, "Title 1", '<p:ph type="ctrTitle"/>', int(0.9 * EMU), int(2.4 * EMU), int(11.5 * EMU), int(1.5 * EMU), [ttl]),
                      _sp(3, "Subtitle 2", '<p:ph type="subTitle" idx="1"/>', int(0.9 * EMU), int(4.0 * EMU), int(11.5 * EMU), int(1.0 * EMU), paras)]
            layout = "slideLayout1.xml"
        else:
            shapes = [_sp(2, "Title 1", '<p:ph type="title"/>', int(0.7 * EMU), int(0.45 * EMU), int(11.9 * EMU), int(1.1 * EMU), [ttl]),
                      _sp(3, "Content Placeholder 2", '<p:ph idx="1"/>', int(0.7 * EMU), int(1.7 * EMU), int(11.9 * EMU), int(5.2 * EMU), paras)]
            layout = "slideLayout2.xml"
        files[f"ppt/slides/slide{n}.xml"] = _slide(shapes).encode("utf-8")
        files[f"ppt/slides/_rels/slide{n}.xml.rels"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" '
            f'Target="../slideLayouts/{layout}"/></Relationships>').encode("utf-8")
        rid = f"rId{nxt}"; nxt += 1
        rels_add.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{n}.xml"/>')
        ids.append(f'<p:sldId id="{255 + n}" r:id="{rid}"/>')
        ct_add.append(f'<Override PartName="/ppt/slides/slide{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>')
    pres = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", "", pres, flags=re.S)
    pres = pres.replace("</p:sldMasterIdLst>", "</p:sldMasterIdLst><p:sldIdLst>" + "".join(ids) + "</p:sldIdLst>", 1)
    files["ppt/presentation.xml"] = pres.encode("utf-8")
    files["ppt/_rels/presentation.xml.rels"] = prels.replace("</Relationships>", "".join(rels_add) + "</Relationships>").encode("utf-8")
    files["[Content_Types].xml"] = ct.replace("</Types>", "".join(ct_add) + "</Types>").encode("utf-8")
    tmp = Path(str(path) + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("[Content_Types].xml", files.pop("[Content_Types].xml"))
        for name, data in files.items():
            out.writestr(name, data)
    shutil.move(str(tmp), str(path))


def lxml_available():
    """True if python-docx/python-pptx can load on this PC (False when Windows blocks lxml)."""
    try:
        from lxml import etree  # noqa: F401
        return True
    except Exception:
        return False
