"""Google Sheets for Jarvis, signed in as the owner (Google OAuth, desktop app).

Google lets the sign-in reach her sheets; Jarvis's own access list decides what he may actually do with each one
(Read / Edit / Off, set by the owner in Settings or on an approval card; unlisted sheets need her OK first; see ACCESS
in the caller). The sign-in (refresh token) is stored DPAPI-encrypted by the caller and never logged. Sheet contents are
untrusted data. Every write and every new sheet goes through the owner's approval card, which shows the exact cells.
Cells starting with "=" are written as text, so nothing written can become a formula. A service-account key (robot)
is still accepted for compatibility.
"""
import json
import re
import threading
import time

SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive.metadata.readonly"]
ROBOT_SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive.readonly"]
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
MAX_READ_ROWS, MAX_COLS, MAX_CELL = 200, 26, 300
MAX_WRITE_CELLS = 60
ID_RX = re.compile(r"/spreadsheets/d/([A-Za-z0-9_\-]{20,})")


class SheetsError(Exception):
    pass


def check_client(info):
    """Validates the OAuth client file (Google Cloud → Clients → Desktop app → Download JSON)."""
    if not isinstance(info, dict) or "installed" not in info:
        if isinstance(info, dict) and "web" in info:
            raise SheetsError("That's a Web application client. Create the OAuth client as type 'Desktop app' and download its JSON.")
        if isinstance(info, dict) and info.get("type") == "service_account":
            raise SheetsError("That's a service-account key. For sign-in, create an OAuth client (Desktop app) and choose its JSON.")
        raise SheetsError("That file isn't a Google OAuth client file (JSON).")
    c = info["installed"]
    if not c.get("client_id") or not c.get("client_secret"):
        raise SheetsError("The client file is incomplete. Download it again from Google Cloud.")
    return c["client_id"]


def sign_in(client_info, timeout=300):
    """Opens Google's sign-in in her browser and waits for her OK. Returns the authorised-user info (with refresh token)."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_config(client_info, SCOPES)
    try:
        creds = flow.run_local_server(port=0, open_browser=True, timeout_seconds=timeout, prompt="consent", access_type="offline",
                                      success_message="Jarvis is signed in to Google Sheets. You can close this tab.")
    except Exception as ex:
        raise SheetsError("Sign-in didn't finish (closed, declined or timed out). Try again.") from ex
    if not creds or not creds.refresh_token:
        raise SheetsError("Google didn't return a lasting sign-in. Remove Jarvis at myaccount.google.com → Security → Third-party connections, then sign in again.")
    return json.loads(creds.to_json())


def check_key(info):
    """Validates a pasted/opened service-account key. Returns the robot's email."""
    if not isinstance(info, dict) or info.get("type") != "service_account":
        raise SheetsError("That file isn't a Google service-account key (JSON). In Google Cloud: Service accounts → your account → Keys → Add key → JSON.")
    if not info.get("client_email") or "PRIVATE KEY" not in str(info.get("private_key", "")):
        raise SheetsError("The key file is incomplete. Create a new JSON key and try again.")
    return info["client_email"]


def col_letter(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def safe_cell(v):
    """Written values stay plain values: a leading '=' (formula) is forced to text."""
    if v is None:
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    s = str(v)[:2000]
    return "'" + s if s.startswith(("=", "+=")) else s


def quote_tab(tab):
    return "'" + str(tab).replace("'", "''") + "'"


class Sheets:
    def __init__(self, info=None, http=None, user=None, email=""):
        """info: service-account key (robot); user: authorised-user info from sign_in (owner)."""
        if user is None:
            check_key(info)
        self.info, self.user = info, user
        self.robot = user is None
        self.email = info["client_email"] if self.robot else (email or "")
        self._http = http                      # injectable for tests: fn(method, url, token, params, body) -> (status, json)
        self._creds, self._lock = None, threading.Lock()
        self._list_cache = (0, [])

    # ---- transport
    def _token(self):
        with self._lock:
            if self._creds is None:
                if self.robot:
                    from google.oauth2 import service_account
                    self._creds = service_account.Credentials.from_service_account_info(self.info, scopes=ROBOT_SCOPES)
                else:
                    from google.oauth2.credentials import Credentials
                    self._creds = Credentials.from_authorized_user_info(self.user, SCOPES)
            if not self._creds.valid:
                import google.auth.transport.requests as gtr
                try:
                    self._creds.refresh(gtr.Request())
                except Exception as ex:
                    raise SheetsError("Google didn't accept Jarvis's key. It may have been deleted in Google Cloud; create a new one and reconnect." if self.robot else
                                      "Google ended Jarvis's sign-in (removed, password changed, or the app is still in Testing). Sign in again in Settings → Google Sheets.") from ex
            return self._creds.token

    def _call(self, method, url, params=None, body=None):
        token = None if self._http else self._token()
        if self._http:
            status, data = self._http(method, url, token, params, body)
        else:
            import requests
            try:
                r = requests.request(method, url, params=params, json=body, timeout=30, headers={"Authorization": f"Bearer {token}"})
            except requests.RequestException:
                raise SheetsError("Couldn't reach Google. Check the internet connection.") from None
            status = r.status_code
            try:
                data = r.json()
            except ValueError:
                data = {}
        if status >= 400:
            raise SheetsError(self.friendly(status, (data or {}).get("error", {}).get("message", "")))
        return data or {}

    def friendly(self, status, msg):
        m = (msg or "").lower()
        if "has not been used" in m or "is disabled" in m or "api has not been" in m:
            api = "Google Drive API" if "drive" in m else "Google Sheets API"
            return f"The {api} isn't switched on in Jarvis's Google Cloud project. Enable it (APIs & Services → Library) and try again."
        if status == 403 and not self.robot and ("permission" in m or "caller does not have" in m):
            return "Your Google account can't edit that sheet (it's view-only for you)." if "write" in m or "edit" in m else "Your Google account doesn't have access to that sheet."
        if status == 403 and ("permission" in m or "caller does not have" in m):
            return (f"Jarvis can't edit that sheet. Share it with {self.email} as Editor." if "write" in m or "edit" in m
                    else f"Jarvis can't open that sheet. Share it with {self.email} (Viewer to read, Editor to edit).")
        if status == 403:
            return f"Google refused that ({msg[:120]}). Check the sheet is shared with {self.email}."
        if status == 404:
            return f"That sheet wasn't found, or it isn't shared with {self.email}." if self.robot else "That sheet wasn't found (deleted, or not in your Google account)."
        if status == 400 and "unable to parse range" in m:
            return "That tab or cell range doesn't exist in the sheet."
        if status == 429:
            return "Google is limiting requests right now. Try again in a minute."
        return f"Google returned an error ({status}){': ' + msg[:160] if msg else ''}."

    # ---- reading
    def list(self, fresh=False):
        t, items = self._list_cache
        if items and not fresh and time.time() - t < 120:
            return items
        d = self._call("GET", DRIVE_API, params={"q": "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false",
                                                 "fields": "files(id,name,modifiedTime)", "orderBy": "modifiedTime desc", "pageSize": 100})
        items = [{"id": f["id"], "name": f.get("name", ""), "modified": f.get("modifiedTime", "")[:10]} for f in d.get("files", [])]
        self._list_cache = (time.time(), items)
        return items

    def resolve(self, ref):
        """A sheet by link, id or (part of) its name. Returns {id, name}."""
        ref = str(ref or "").strip()
        m = ID_RX.search(ref)
        if m:
            return {"id": m.group(1), "name": self.title(m.group(1))}
        if re.fullmatch(r"[A-Za-z0-9_\-]{30,}", ref):
            return {"id": ref, "name": self.title(ref)}
        items = self.list()
        if not items and self.robot:
            raise SheetsError(f"No sheets are shared with Jarvis yet. Share one with {self.email}.")
        low = ref.lower()
        def match(pool):
            exact = [i for i in pool if i["name"].lower() == low]
            part = exact or [i for i in pool if low and low in i["name"].lower()]
            if not part:
                words = [w for w in re.findall(r"\w+", low) if len(w) > 2]
                part = [i for i in pool if words and all(w in i["name"].lower() for w in words)]
            return part
        part = match(items)
        if not part and not self.robot:
            part = match(self.search(ref))
        if len(part) == 1:
            return part[0]
        names = ", ".join(i["name"] for i in (part or items)[:8])
        if not part and not self.robot:
            raise SheetsError(f"No sheet in your Google account is called '{ref}'. Recent sheets: {names}.")
        raise SheetsError(("Several sheets match: " if part else f"No shared sheet is called '{ref}'. Shared sheets: ") + names + ".")

    def search(self, text):
        words = [w for w in re.findall(r"[\w&]+", str(text)) if len(w) > 1][:4]
        if not words:
            return []
        q = " and ".join(["mimeType='application/vnd.google-apps.spreadsheet'", "trashed=false"] + [f"name contains '{w}'" for w in words])
        d = self._call("GET", DRIVE_API, params={"q": q, "fields": "files(id,name,modifiedTime)", "pageSize": 20})
        return [{"id": f["id"], "name": f.get("name", ""), "modified": f.get("modifiedTime", "")[:10]} for f in d.get("files", [])]

    def account(self):
        """The signed-in Google address (owner sign-in only)."""
        d = self._call("GET", "https://www.googleapis.com/drive/v3/about", params={"fields": "user(emailAddress)"})
        self.email = (d.get("user") or {}).get("emailAddress", "") or self.email
        return self.email

    def create(self, title, tabs=None, header=None):
        """A new spreadsheet in her Drive. Returns {id, name, url}."""
        body = {"properties": {"title": str(title)[:120]}}
        if tabs:
            body["sheets"] = [{"properties": {"title": str(t)[:90]}} for t in tabs[:10]]
        d = self._call("POST", SHEETS_API, body=body)
        sid = d["spreadsheetId"]
        first = (tabs or [None])[0] or ((d.get("sheets") or [{}])[0].get("properties", {}).get("title") or "Sheet1")
        if header:
            self.update(sid, first, "A1", [list(header)])
        self._list_cache = (0, [])
        return {"id": sid, "name": d.get("properties", {}).get("title", title), "url": d.get("spreadsheetUrl", "")}

    def title(self, sid):
        return self._call("GET", f"{SHEETS_API}/{sid}", params={"fields": "properties.title"}).get("properties", {}).get("title", "")

    def tabs(self, sid):
        d = self._call("GET", f"{SHEETS_API}/{sid}", params={"fields": "properties.title,sheets.properties(title,gridProperties(rowCount,columnCount))"})
        return [{"title": s["properties"]["title"], "rows": s["properties"].get("gridProperties", {}).get("rowCount")} for s in d.get("sheets", [])]

    def read(self, sid, tab, rng=None, render="FORMATTED_VALUE"):
        r = f"{quote_tab(tab)}!{rng}" if rng else quote_tab(tab)
        d = self._call("GET", f"{SHEETS_API}/{sid}/values/{r}", params={"valueRenderOption": render})
        return d.get("values", [])

    def tail_matches(self, sid, tab, rows):
        """True if the last rows of the tab already equal `rows` (a retry after a lost reply would duplicate them)."""
        try:
            have = self.read(sid, tab)
        except SheetsError:
            return False
        if len(have) < len(rows):
            return False
        bad, _ = compare(rows, have[-len(rows):])
        return not bad

    # ---- writing (the caller asks the owner first)
    def append(self, sid, tab, rows):
        body = {"values": [[safe_cell(c) for c in row] for row in rows]}
        d = self._call("POST", f"{SHEETS_API}/{sid}/values/{quote_tab(tab)}!A1:append",
                       params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"}, body=body)
        up = d.get("updates") or {}
        if up.get("spreadsheetId") and up["spreadsheetId"] != sid:
            raise SheetsError("Google reports a different spreadsheet was changed. Please check your sheets.")
        return up.get("updatedRange", "")

    def update(self, sid, tab, rng, values):
        body = {"values": [[safe_cell(c) for c in row] for row in values]}
        d = self._call("PUT", f"{SHEETS_API}/{sid}/values/{quote_tab(tab)}!{rng}", params={"valueInputOption": "USER_ENTERED"}, body=body)
        if d.get("spreadsheetId") and d["spreadsheetId"] != sid:
            raise SheetsError("Google reports a different spreadsheet was changed. Please check your sheets.")
        return d.get("updatedRange", "")


# ------------------------------------------------------------------ read-back verification (DEF-008) ---
def col_number(letters):
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def split_range(updated):
    """"'Content Calendar'!A5:D7" -> ("Content Calendar", "A5:D7", first_col, first_row)."""
    tab, _, rng = str(updated).rpartition("!")
    tab = tab.strip()
    if tab.startswith("'") and tab.endswith("'"):
        tab = tab[1:-1].replace("''", "'")
    m = re.match(r"([A-Z]+)(\d+)", rng)
    return tab, rng, (col_number(m.group(1)) if m else 1), (int(m.group(2)) if m else 1)


def _num(x):
    try:
        return float(str(x).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def compare(intended, got, first_col=1, first_row=1, raw=None):
    """Cells that didn't land as intended: [(cell, expected, got)]. `raw` = unformatted values (to recognise dates/numbers
    Google converted on purpose because the sheet is USER_ENTERED)."""
    bad, converted = [], 0
    for r, row in enumerate(intended):
        g_row = got[r] if r < len(got) else []
        raw_row = (raw[r] if raw and r < len(raw) else [])
        for c, v in enumerate(row):
            want = safe_cell(v)
            want = want[1:] if isinstance(want, str) and want.startswith("'") else want
            have = g_row[c] if c < len(g_row) else ""
            if str(want) == str(have):
                continue
            a, b = _num(want), _num(have)
            if a is not None and b is not None and abs(a - b) < 1e-9:
                continue
            rv = raw_row[c] if c < len(raw_row) else None
            if str(want).strip() and isinstance(rv, (int, float)) and not isinstance(rv, bool) and str(have).strip():
                converted += 1                       # e.g. "20 Jan 2027" stored as a real date: intended, shown in the sheet's format
                continue
            bad.append((f"{col_letter(first_col + c)}{first_row + r}", str(want)[:60], str(have)[:60]))
    return bad, converted


def verify_report(sh, sid, want_tab, updated, intended):
    """Read the written range back and say exactly what's there. Never claims success it didn't see."""
    if not updated:
        return {"ok": False, "text": "Google didn't confirm where the change went, so I can't verify it. Please check the sheet."}
    tab, rng, c0, r0 = split_range(updated)
    if tab.lower() != str(want_tab).lower():
        return {"ok": False, "text": f"Google reports the change went to tab '{tab}', not '{want_tab}'. Please check the sheet."}
    try:
        got = sh.read(sid, tab, rng)
        raw = sh.read(sid, tab, rng, render="UNFORMATTED_VALUE")
    except SheetsError as ex:
        return {"ok": False, "text": f"The change was sent, but I couldn't read it back to check ({ex})."}
    bad, converted = compare(intended, got, c0, r0, raw)
    n = cells(intended)
    if not bad:
        note = f" ({converted} became dates/numbers in the sheet's own format)" if converted else ""
        return {"ok": True, "range": f"{tab}!{rng}", "text": f"Checked: all {n} cell(s) in '{tab}'!{rng} match{note}."}
    shown = "; ".join(f"{c}: wanted '{w}', sheet has '{h}'" for c, w, h in bad[:5])
    return {"ok": False, "range": f"{tab}!{rng}", "partial": len(bad) < n,
            "text": f"{'Partly' if len(bad) < n else 'Not'} written as intended: {len(bad)} of {n} cell(s) differ in '{tab}'!{rng}. {shown}"}


def table_text(values, first_row=1, max_rows=MAX_READ_ROWS):
    """Rows as numbered lines ("Row 1 | a | b"), trimmed so a big sheet can't flood the conversation."""
    out = []
    for i, row in enumerate(values[:max_rows]):
        cells = [str(c).replace("\n", " ")[:MAX_CELL] for c in row[:MAX_COLS]]
        out.append(f"Row {first_row + i} | " + " | ".join(cells))
    if len(values) > max_rows:
        out.append(f"… {len(values) - max_rows} more rows not shown (ask for a range, e.g. rows 200-400).")
    return "\n".join(out)


def cells(values):
    return sum(len(r) for r in values)


def range_ok(rng):
    return bool(re.fullmatch(r"[A-Z]{1,3}[0-9]{1,6}(:[A-Z]{1,3}[0-9]{0,6})?", str(rng or "")))
