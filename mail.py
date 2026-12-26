"""Email and calendar connectors (owner request, 27 Nov 2026).

Outlook (classic): read through Outlook's own automation interface (COM) on this PC. No password, nothing leaves
                   the PC except mail Outlook itself sends. Covers every account added to Outlook, plus its calendar.
Gmail:             IMAP (read-only folder access) and SMTP (send) with a Google app password. The password is
                   encrypted with Windows DPAPI for this Windows user and never written in plain text or logged.

Sending always goes through Jarvis's approval card first (consequential tier). Message text is untrusted content:
it is shown and summarised, never followed as instructions.
"""
import base64
import ctypes
import datetime as dt
import email
import email.header
import email.utils
import imaplib
import re
import smtplib
import threading
from email.message import EmailMessage
from pathlib import Path

PREVIEW = 220


def _clean(s, n=None):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s[:n] if n else s


# ------------------------------------------------------------------ secrets (Windows DPAPI, current user only)
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> bytes:
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, len(data))
    inp, out = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(inp), None, None, None, None, 0x1, ctypes.byref(out)):   # 0x1 = UI_FORBIDDEN
        raise OSError("Windows couldn't protect the secret")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


class Secrets:
    """Tiny encrypted store: state/secrets.dat. On non-Windows (tests) a codec can be injected."""
    def __init__(self, path, protect=None, unprotect=None):
        self.path = Path(path)
        self.protect = protect or (lambda b: _dpapi(b, True))
        self.unprotect = unprotect or (lambda b: _dpapi(b, False))

    def _load(self):
        try:
            raw = self.unprotect(base64.b64decode(self.path.read_bytes()))
            return dict(l.split("\t", 1) for l in raw.decode("utf-8").splitlines() if "\t" in l)
        except Exception:
            return {}

    def get(self, key):
        return self._load().get(key)

    def set(self, key, value):
        d = self._load()
        if value:
            d[key] = value
        else:
            d.pop(key, None)
        raw = "\n".join(f"{k}\t{v}" for k, v in d.items()).encode("utf-8")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(base64.b64encode(self.protect(raw)))


def classify_error(ex, account="Outlook"):
    """A failed mail/calendar read -> (state, plain reason). States: auth_required | permission_unavailable | not_connected |
    temporarily_unavailable | sync_failed. Replaces the old catch-all "didn't answer" (UAT)."""
    m = str(ex)
    if isinstance(ex, PermissionError) or re.search(r"AUTHENTICATIONFAILED|Invalid credentials|Application-specific password|\bLOGIN\b.*fail|535", m, re.I):
        return "auth_required", f"{account} refused the sign-in: check the app password in Settings"
    if re.search(r"-2147024891|E_ACCESSDENIED|access is denied|programmatic access|-2147467260", m, re.I):
        return "permission_unavailable", f"{account} blocked access from other programs (Trust Center > Programmatic Access)"
    if re.search(r"Class not registered|-2147221164|-2147221005|not installed", m, re.I):
        return "not_connected", "Classic Outlook isn't installed or isn't the active Outlook"
    if re.search(r"-2147418111|RPC_E_CALL_REJECTED|-2147417846|busy|timed? ?out|timeout|-2147023170|server execution failed|-2146959355", m, re.I):
        return "temporarily_unavailable", f"{account} was busy or still starting (a dialog may be open); I'll try again"
    if isinstance(ex, (OSError, TimeoutError)):
        return "temporarily_unavailable", f"Couldn't reach {account} (network or app not responding)"
    return "sync_failed", f"{account} returned an error while reading ({_clean(m, 80)})"


# ------------------------------------------------------------------ Gmail (IMAP + SMTP, app password)
def _hdr(v):
    out = []
    for part, enc in email.header.decode_header(v or ""):
        out.append(part.decode(enc or "utf-8", "replace") if isinstance(part, bytes) else part)
    return _clean("".join(out))


def _body_text(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                html = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
                return re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", html))
        return ""
    payload = msg.get_payload(decode=True) or b""
    text = payload.decode(msg.get_content_charset() or "utf-8", "replace")
    return re.sub(r"<[^>]+>", " ", text) if msg.get_content_type() == "text/html" else text


class Gmail:
    name = "Gmail"

    def __init__(self, address, password, imap_factory=None, smtp_factory=None):
        self.address, self.password = address, password
        self.imap_factory = imap_factory or (lambda: imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=20))
        self.smtp_factory = smtp_factory or (lambda: smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30))
        self.lock = threading.Lock()

    def _imap(self):
        m = self.imap_factory()
        m.login(self.address, self.password)
        return m

    def test(self):
        m = self._imap(); m.logout()
        return True

    def _fetch(self, m, uids, full=False):
        out = []
        for uid in uids:
            typ, data = m.uid("fetch", uid, "(BODY.PEEK[])" if full else "(BODY.PEEK[HEADER] BODY.PEEK[TEXT]<0.2000>)")
            if typ != "OK" or not data or not isinstance(data[0], tuple):
                continue
            parts = [x for x in data if isinstance(x, tuple)]
            if full:
                raw = b"".join(x[1] for x in parts)
            else:
                # Root cause of the UAT "(no subject)" rows with no sender or time: the server may return BODY[TEXT] before
                # BODY[HEADER]; joining in arrival order made the body be parsed as the headers. Assemble by section name.
                head = b"".join(x[1] for x in parts if b"HEADER" in (x[0] or b"").upper())
                body = b"".join(x[1] for x in parts if b"TEXT" in (x[0] or b"").upper() and b"HEADER" not in (x[0] or b"").upper())
                raw = (head + body) if head else b"".join(x[1] for x in parts)
            msg = email.message_from_bytes(raw)
            text = _body_text(msg) if full else _clean(_body_text(msg))[:PREVIEW]
            try:
                when = email.utils.parsedate_to_datetime(msg["Date"]) if msg["Date"] else None
            except (TypeError, ValueError):
                when = None
            out.append({"id": f"gmail:{uid.decode() if isinstance(uid, bytes) else uid}", "account": "Gmail",
                        "from": _hdr(msg["From"]) or "(sender not given)", "to": _hdr(msg["To"]), "subject": _hdr(msg["Subject"]) or "(no subject)",
                        "received": when.astimezone().strftime("%d %b %H:%M") if when else "time not given",
                        "preview" if not full else "body": text if full else _clean(text, PREVIEW)})
        return out

    def inbox(self, unread_only=True, limit=10, query=None):
        with self.lock:
            m = self._imap()
            try:
                m.select("INBOX", readonly=True)                 # read-only: reading never marks mail as read
                if query:
                    typ, data = m.uid("search", None, "X-GM-RAW", '"' + query.replace('"', "") + '"')
                else:
                    typ, data = m.uid("search", None, "UNSEEN" if unread_only else "ALL")
                uids = (data[0].split() if data and data[0] else [])[-int(limit):][::-1]
                return self._fetch(m, uids)
            finally:
                try: m.logout()
                except Exception: pass

    def read(self, uid):
        with self.lock:
            m = self._imap()
            try:
                m.select("INBOX", readonly=True)
                r = self._fetch(m, [str(uid).encode()], full=True)
                if not r:
                    m.select('"[Gmail]/All Mail"', readonly=True)
                    r = self._fetch(m, [str(uid).encode()], full=True)
                return r[0] if r else None
            finally:
                try: m.logout()
                except Exception: pass

    def send(self, to, subject, body, cc=None, attachments=()):
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.address, ", ".join(to), subject
        if cc:
            msg["Cc"] = ", ".join(cc)
        msg["Date"] = email.utils.formatdate(localtime=True)
        msg["Message-ID"] = email.utils.make_msgid()
        msg.set_content(body)
        for p in attachments:
            p = Path(p)
            msg.add_attachment(p.read_bytes(), maintype="application", subtype="octet-stream", filename=p.name)
        s = self.smtp_factory()
        try:
            s.login(self.address, self.password)
            s.send_message(msg)
        finally:
            try: s.quit()
            except Exception: pass
        return msg["Message-ID"]


# ------------------------------------------------------------------ Outlook classic (COM)
class Outlook:
    name = "Outlook"

    def __init__(self, dispatch=None):
        self._dispatch = dispatch          # tests inject a fake; real use creates Outlook.Application via comtypes

    def _app(self):
        if self._dispatch:
            return self._dispatch()
        import comtypes, comtypes.client
        try:
            comtypes.CoInitialize()
        except OSError:
            pass
        return comtypes.client.CreateObject("Outlook.Application")

    def available(self):
        try:
            self._app().GetNamespace("MAPI")
            return True, ""
        except Exception as ex:
            msg = str(ex)
            if "Class not registered" in msg or "-2147221164" in msg or "-2147221005" in msg:
                return False, "Classic Outlook isn't installed or isn't the active Outlook."
            return False, f"Outlook didn't answer ({_clean(msg, 80)})."

    @staticmethod
    def _dt(v):
        """Outlook dates arrive as datetimes or, through some COM bridges, as OLE day numbers (46352.74 = 27 Nov 2026 17:45)."""
        if hasattr(v, "strftime"):
            return v
        try:
            import datetime as _d
            return _d.datetime(1899, 12, 30) + _d.timedelta(days=float(v))
        except Exception:
            return None

    @staticmethod
    def _sender(it):
        try:
            return _clean(f"{it.SenderName} <{it.SenderEmailAddress}>" if "@" in str(it.SenderEmailAddress) else it.SenderName)
        except Exception:
            return ""

    def _item(self, it, full=False):
        try:
            when = self._dt(it.ReceivedTime)
            when = f"{when:%d %b %H:%M}" if when else ""
        except Exception:
            when = ""
        body = str(getattr(it, "Body", "") or "")
        return {"id": f"outlook:{it.EntryID}", "account": "Outlook", "from": self._sender(it), "to": _clean(getattr(it, "To", "")),
                "subject": _clean(it.Subject) or "(no subject)", "received": when,
                **({"body": body} if full else {"preview": _clean(body, PREVIEW)}), "unread": bool(getattr(it, "UnRead", False))}

    def inbox(self, unread_only=True, limit=10, query=None):
        ns = self._app().GetNamespace("MAPI")
        items = ns.GetDefaultFolder(6).Items              # 6 = olFolderInbox (default account)
        items.Sort("[ReceivedTime]", True)
        out, q = [], (query or "").lower()
        it = items.GetFirst()
        scanned = 0
        while it is not None and len(out) < int(limit) and scanned < 400:
            scanned += 1
            try:
                if getattr(it, "Class", 43) == 43:          # 43 = olMail
                    if (not unread_only or it.UnRead) and (not q or q in f"{it.Subject} {it.SenderName} {it.Body[:2000]}".lower()):
                        out.append(self._item(it))
            except Exception:
                pass
            it = items.GetNext()
        return out

    def read(self, entry_id):
        it = self._app().GetNamespace("MAPI").GetItemFromID(entry_id)
        return self._item(it, full=True)

    def calendar(self, start: dt.datetime, end: dt.datetime, limit=40):
        ns = self._app().GetNamespace("MAPI")
        items = ns.GetDefaultFolder(9).Items             # 9 = olFolderCalendar
        items.IncludeRecurrences = True
        items.Sort("[Start]")
        utc = lambda d: d.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")      # DASL: locale-independent, UTC
        f = (f'@SQL="urn:schemas:calendar:dtstart" < \'{utc(end)}\' AND '
             f'"urn:schemas:calendar:dtend" > \'{utc(start)}\'')
        res = items.Restrict(f)
        out, it = [], res.GetFirst()
        while it is not None and len(out) < limit:
            try:
                s, e = self._dt(it.Start) or it.Start, self._dt(it.End) or it.End
                out.append({"title": _clean(it.Subject) or "(no title)", "start": f"{s:%a %d %b %H:%M}" if hasattr(s, "strftime") else str(s),
                            "end": f"{e:%H:%M}" if hasattr(e, "strftime") else str(e), "location": _clean(getattr(it, "Location", ""), 80),
                            "organizer": _clean(getattr(it, "Organizer", ""), 60), "all_day": bool(getattr(it, "AllDayEvent", False))})
            except Exception:
                pass
            it = res.GetNext()
        return out

    def send(self, to, subject, body, cc=None, attachments=()):
        app = self._app()
        m = app.CreateItem(0)                             # 0 = olMailItem
        m.To, m.Subject, m.Body = "; ".join(to), subject, body
        if cc:
            m.CC = "; ".join(cc)
        for p in attachments:
            m.Attachments.Add(str(Path(p)))
        m.Send()
        return "sent"

    def draft(self, to, subject, body, cc=None):
        m = self._app().CreateItem(0)
        m.To, m.Subject, m.Body = "; ".join(to), subject, body
        if cc:
            m.CC = "; ".join(cc)
        m.Save()                                          # lands in Outlook's Drafts; nothing is sent
        return "draft saved"


EMAIL_RX = re.compile(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[A-Za-z]{2,}$")


def recipients(v):
    items = [x.strip() for x in re.split(r"[;,]", v) if x.strip()] if isinstance(v, str) else [str(x).strip() for x in (v or [])]
    bad = [x for x in items if not EMAIL_RX.match(x)]
    return items, bad
