"""Google Sheets: key check, finding sheets, reading (numbered rows, trimmed), safe writes, approval-card text, errors."""
import json, os, sys, types
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sheets as SH

KEY = {"type": "service_account", "client_email": "jarvis-bot@jarvis-123.iam.gserviceaccount.com", "private_key": "-----BEGIN PRIVATE KEY-----\nx\n-----END PRIVATE KEY-----\n"}
assert SH.check_key(KEY) == KEY["client_email"]
for bad in [{}, {"type": "authorized_user"}, {"type": "service_account", "client_email": "a@b"}]:
    try:
        SH.check_key(bad); assert False
    except SH.SheetsError:
        pass

CAL = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcd"
BRF = "1ZyXwVuTsRqPoNmLkJiHgFeDcBa9876543210zyxw"
DATA = {CAL: {"title": "Content Calendar 2027", "tabs": {"Jan": [["Date", "Platform", "Topic", "Status"], ["5 Jan", "LinkedIn", "Arab Health countdown", "Draft"]], "Feb": []}},
        BRF: {"title": "Event briefs", "tabs": {"Briefs": [["Event", "City", "Dates"], ["Arab Health 2027", "Dubai", "26–29 Jan"]]}}}
calls = []
RAW = {}

def http(method, url, token, params, body):
    calls.append((method, url, params, body))
    if "drive/v3/files" in url:
        return 200, {"files": [{"id": k, "name": v["title"], "modifiedTime": "2026-12-09T10:00:00Z"} for k, v in DATA.items()]}
    sid = url.split("/spreadsheets/")[1].split("/")[0]
    if sid not in DATA:
        return 404, {"error": {"message": "Requested entity was not found."}}
    d = DATA[sid]
    if "/values/" not in url:
        if params.get("fields") == "properties.title":
            return 200, {"properties": {"title": d["title"]}}
        return 200, {"properties": {"title": d["title"]}, "sheets": [{"properties": {"title": t, "gridProperties": {"rowCount": 1000}}} for t in d["tabs"]]}
    rng = url.split("/values/")[1]
    tab = rng.split("!")[0].strip("'").replace("''", "'")
    rows = d["tabs"][tab]
    if method == "GET":
        if "!1:1" in rng:
            return 200, {"values": rows[:1]}
        if "!D2" in rng:
            return 200, {"values": [[rows[1][3]]]}
        m = __import__("re").search(r"!([A-Z]+)(\d+):([A-Z]+)(\d+)$", rng)
        if m:                                              # a written range read back: slice it
            c0, r0, c1, r1 = SH.col_number(m.group(1)), int(m.group(2)), SH.col_number(m.group(3)), int(m.group(4))
            vals = [r[c0 - 1:c1] for r in rows[r0 - 1:r1]]
            if params.get("valueRenderOption") == "UNFORMATTED_VALUE":
                vals = [[RAW.get(v, v) for v in r] for r in vals]
            return 200, {"values": vals}
        return 200, {"values": rows}
    if method == "POST":
        rows.extend(body["values"]); return 200, {"updates": {"updatedRange": f"{tab}!A{len(rows)}:D{len(rows)}"}}
    if method == "PUT":
        return 200, {"updatedRange": rng}

sh = SH.Sheets(KEY, http=http)
assert [i["name"] for i in sh.list()] == ["Content Calendar 2027", "Event briefs"]
assert sh.resolve("content calendar")["id"] == CAL and sh.resolve("event briefs")["id"] == BRF
assert sh.resolve(f"https://docs.google.com/spreadsheets/d/{CAL}/edit#gid=0") == {"id": CAL, "name": "Content Calendar 2027"}
try:
    sh.resolve("budget"); assert False
except SH.SheetsError as ex:
    assert "Content Calendar 2027" in str(ex)
try:
    sh.resolve("https://docs.google.com/spreadsheets/d/1NotSharedNotSharedNotShared00000000/edit"); assert False
except SH.SheetsError as ex:
    assert KEY["client_email"] in str(ex)

txt = SH.table_text(DATA[CAL]["tabs"]["Jan"])
assert txt.splitlines()[0] == "Row 1 | Date | Platform | Topic | Status" and "Row 2 | 5 Jan" in txt
big = SH.table_text([["x"]] * 250)
assert big.count("\n") == 200 and "50 more rows" in big

# writes: formulas become text, numbers stay numbers
assert SH.safe_cell("=IMPORTXML(\"http://x\")") == "'=IMPORTXML(\"http://x\")" and SH.safe_cell(5) == 5 and SH.safe_cell("- bullet") == "- bullet"
assert SH.range_ok("D7") and SH.range_ok("B4:C5") and not SH.range_ok("Jan!D7") and not SH.range_ok("D7;drop")

# through the app: approval-card text names the headers; nothing is written before approval
import jarvis_desktop as J
class Sec(dict):
    def set(s, k, v): s[k] = v
eng = types.SimpleNamespace(secrets=Sec(google_service_account=json.dumps(KEY)))
eng.sheets = lambda: sh
J._ENGINE[:] = [eng]
J.CONFIG_FILE = Path(__import__("tempfile").mkdtemp()) / "config.json"
# her access list decides: nothing allowed until she says so
J.CFG["sheets_access"] = {}
ok, why = J._sheet_add_precheck({"sheet": "content calendar", "tab": "Jan", "rows": [["x"]]}); assert not ok and "isn't on Jarvis's access list" in why
E0 = J.Engine.__new__(J.Engine); E0.secrets = eng.secrets; E0._sheets, E0._sheets_raw = sh, eng.secrets["google_service_account"]
out, ok = J.Engine.sheet_tool(E0, "sheet_read", {"sheet": "event briefs"}); assert not ok and "sheet_access" in out and "Arab Health" not in out
ok, card = J._sheet_access_precheck(a := {"sheet": "event briefs", "level": "read"}); assert ok and card.startswith("Let Jarvis READ “Event briefs”")
out, ok = J.Engine.sheet_tool(E0, "sheet_access", a); assert ok and J.sheet_level(BRF) == "read"
assert json.loads(J.CONFIG_FILE.read_text())["sheets_access"][BRF]["level"] == "read"          # remembered
out, ok = J.Engine.sheet_tool(E0, "sheet_read", {"sheet": "event briefs"}); assert ok and "Arab Health 2027" in out
ok, why = J._sheet_add_precheck({"sheet": "event briefs", "tab": "Briefs", "rows": [["x"]]}); assert not ok and "read-only" in why
J.set_sheet_level(BRF, "Event briefs", "off")
out, ok = J.Engine.sheet_tool(E0, "sheet_read", {"sheet": "event briefs"}); assert not ok and "Off" in out
J.set_sheet_level(CAL, "Content Calendar 2027", "edit")
out, ok = J.Engine.sheet_tool(E0, "sheets_list", {}); assert "Jarvis may edit:\n- Content Calendar 2027" in out and "Off (don't use):\n- Event briefs" in out
ok, why = J._sheet_access_precheck({"sheet": "content calendar", "level": "edit"}); assert not ok and "already" in why
ok, why = J._sheet_create_precheck({"title": "Feb calendar"}); assert not ok and "robot" in why          # robots can't create
n0 = len(DATA[CAL]["tabs"]["Jan"])
args = {"sheet": "content calendar", "tab": "jan", "rows": [["12 Jan", "Instagram", "Booth build timelapse", "Idea"]]}
ok, card = J._sheet_add_precheck(args)
assert ok and "Date: 12 Jan; Platform: Instagram; Topic: Booth build timelapse; Status: Idea" in card and "“Jan” in “Content Calendar 2027”" in card, card
assert len(DATA[CAL]["tabs"]["Jan"]) == n0 and args["tab"] == "Jan" and args["_sid"] == CAL
ok, why = J._sheet_add_precheck({"sheet": "content calendar", "tab": "March", "rows": [["a"]]}); assert not ok and "Tabs: Jan, Feb" in why
ok, why = J._sheet_add_precheck({"sheet": "content calendar", "rows": [["a"] * 61]}); assert not ok and "60" in why
ok, card = J._sheet_update_precheck({"sheet": "content calendar", "tab": "Jan", "range": "d2", "values": [["Approved"]]})
assert ok and "Status (row 2): “Draft” → “Approved”" in card, card
ok, why = J._sheet_update_precheck({"sheet": "content calendar", "tab": "Jan", "range": "D2", "values": [["Draft"]]}); assert not ok and "already" in why

E = J.Engine.__new__(J.Engine); E.secrets = eng.secrets; E._sheets, E._sheets_raw = sh, eng.secrets["google_service_account"]
out, ok = J.Engine.sheet_tool(E, "sheet_read", {"sheet": "content calendar"})
assert ok and "tab “Jan” (other tabs: Feb)" in out and "Row 2 | 5 Jan | LinkedIn" in out
out, ok = J.Engine.sheet_tool(E, "sheet_add_rows", args)
posts = [c for c in calls if c[0] == "POST"]
assert ok and len(DATA[CAL]["tabs"]["Jan"]) == n0 + 1 and posts[-1][3] == {"values": [["12 Jan", "Instagram", "Booth build timelapse", "Idea"]]}, out
assert "Checked: all 4 cell(s)" in out and calls[-1][0] == "GET", out            # DEF-008: read back after writing
# the same rows again (e.g. a retry): refused, nothing written
nb = len(DATA[CAL]["tabs"]["Jan"])
out, ok = J.Engine.sheet_tool(E, "sheet_add_rows", args)
assert not ok and "already the last rows" in out and len(DATA[CAL]["tabs"]["Jan"]) == nb, out
print("  ok: rows read back and compared; an identical retry is refused")
out, ok = J.Engine.sheet_tool(E, "sheets_list", {}); assert ok and "Event briefs" in out
assert J.SKILL_META["sheet_add_rows"]["tier"] == J.F.CONSEQUENTIAL and J.SKILL_META["sheet_update"]["tier"] == J.F.CONSEQUENTIAL
assert J.SKILL_META["sheet_read"]["untrusted_output"] and J.SKILL_META["sheet_read"]["scope"] == "private"
# friendly errors
assert "Share it with" in sh.friendly(403, "The caller does not have permission") and "isn't switched on" in sh.friendly(403, "Google Sheets API has not been used in project 1 before or it is disabled")
# signed in as her: create a new sheet (approved on a card), and it becomes editable
made = []
def http2(method, url, token, params, body):
    if method == "POST" and url.endswith("/spreadsheets"):
        made.append(body); return 200, {"spreadsheetId": "1NewNewNewNewNewNewNewNewNewNew0000000000", "properties": {"title": body["properties"]["title"]},
                                       "spreadsheetUrl": "https://docs.google.com/spreadsheets/d/1New/edit", "sheets": [{"properties": {"title": "Feb"}}]}
    if method == "PUT":
        made.append(body); return 200, {"updatedRange": "Feb!A1:D1"}
    if "drive/v3/about" in url:
        return 200, {"user": {"emailAddress": "swetha@example.com"}}
    if "drive/v3/files" in url:
        return 200, {"files": []}
    return 404, {}
me = SH.Sheets(user={"refresh_token": "r", "client_id": "c", "client_secret": "s"}, http=http2)
assert not me.robot and me.account() == "swetha@example.com"
eng.sheets = lambda: me
ok, card = J._sheet_create_precheck({"title": "Content Calendar Feb 2027", "tabs": ["Feb"], "header": ["Date", "Platform", "Topic", "Status"]})
assert ok and "Create a new Google Sheet “Content Calendar Feb 2027”" in card and "Date, Platform, Topic, Status" in card
E2 = J.Engine.__new__(J.Engine); E2.secrets = eng.secrets; E2._sheets = me; E2._sheets_raw = eng.secrets["google_service_account"]
out, ok = J.Engine.sheet_tool(E2, "sheet_create", {"title": "Content Calendar Feb 2027", "tabs": ["Feb"], "header": ["Date", "Platform", "Topic", "Status"]})
assert ok and made[0]["sheets"] == [{"properties": {"title": "Feb"}}] and made[1] == {"values": [["Date", "Platform", "Topic", "Status"]]}
assert J.sheet_level("1NewNewNewNewNewNewNewNewNewNew0000000000") == "edit"
try:
    me.resolve("budget"); assert False
except SH.SheetsError as ex:
    assert "your Google account" in str(ex)
assert "view-only for you" in me.friendly(403, "The caller does not have permission to write")
# client file check
assert SH.check_client({"installed": {"client_id": "x.apps.googleusercontent.com", "client_secret": "y"}})
for bad, want in [({"web": {}}, "Desktop app"), (KEY, "service-account"), ({}, "isn't")]:
    try:
        SH.check_client(bad); assert False
    except SH.SheetsError as ex:
        assert want in str(ex), str(ex)
for t in ("sheet_access", "sheet_create"):
    assert J.SKILL_META[t]["tier"] == J.F.CONSEQUENTIAL
# Settings → Sign in, end to end through the Api (file picker steps the always-on-top window back, then restores it)
import tempfile
tmpd = Path(tempfile.mkdtemp()); cf = tmpd / "client_secret_test.json"
cf.write_text(json.dumps({"installed": {"client_id": "x.apps.googleusercontent.com", "client_secret": "y"}}))
seen_top = []
class Win:
    on_top = True
    def create_file_dialog(self, kind, allow_multiple=False, file_types=()):
        seen_top.append(self.on_top); assert file_types == ("Google client file (*.json)",); return (str(cf),)
eng3 = types.SimpleNamespace(secrets=Sec(), _sheets=None)
api = J.Api(eng3, types.SimpleNamespace(main=Win()))
J.SH.sign_in = lambda client, timeout=300: (seen_top.append(api._ui.main.on_top), {"refresh_token": "r", "client_id": "c", "client_secret": "s"})[1]
J.SH.Sheets.account = lambda self: "swethak9591@gmail.com"
r = api.sign_in_sheets()
assert r["ok"] and r["email"] == "swethak9591@gmail.com", r
assert seen_top == [False, False] and api._ui.main.on_top is True             # stepped back for picker and browser, then restored
assert json.loads(eng3.secrets["google_oauth"])["refresh_token"] == "r" and "installed" in json.loads(eng3.secrets["google_oauth_client"])
class Cancel(Win):
    def create_file_dialog(self, *a, **k): return None
eng4 = types.SimpleNamespace(secrets=Sec(), _sheets=None)
r = J.Api(eng4, types.SimpleNamespace(main=Cancel())).sign_in_sheets(); assert not r["ok"] and "No file chosen" in r["msg"]
print("SHEETS TESTS PASSED")
