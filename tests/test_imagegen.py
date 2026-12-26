"""Image generation: estimates, monthly cap, ledger, request shape, error wording, saving versions, approval-card precheck."""
import base64, io, json, os, sys, tempfile, urllib.error
from datetime import datetime
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import imagegen as IG

# ---- estimates follow OpenAI's published per-image figures at 1024x1024 (output tokens x $30/1M)
assert abs(IG.estimate("low", "square") - 0.0059) < 0.0005
assert abs(IG.estimate("high", "square") - 0.0527) < 0.001
assert abs(IG.estimate("max", "square") - 0.2107) < 0.002
assert IG.estimate("high", "landscape") > IG.estimate("high", "square")      # cost scales with area
for name, (w, h) in IG.SIZES.items():                                      # every preset meets OpenAI's size rules
    assert w % 16 == 0 and h % 16 == 0 and 655360 <= w * h <= 8294400 and max(w, h) <= 3840 and 1 / 3 <= w / h <= 3, name
try:
    IG.estimate("ultra", "square"); assert False
except IG.ImageGenError:
    pass

# ---- actual cost from the usage report
assert IG.actual_cost({"output_tokens": 1756, "input_tokens": 40, "input_tokens_details": {"text_tokens": 40, "image_tokens": 0}}) == round(1756 * 30 / 1e6 + 40 * 5 / 1e6, 4)
assert IG.actual_cost(None) is None and IG.actual_cost({}) is None

# ---- ledger resets each month; cap refuses past the limit
tmp = Path(tempfile.mkdtemp())
now = [datetime(2026, 12, 7)]
led = IG.Ledger(tmp / "l.json", clock=lambda: now[0])
assert led.month() == {"month": "2026-12", "spent": 0.0, "count": 0}
led.add(4.95)
ok, why = IG.check_cap(led, 5, 0.053); assert not ok and "$5.00" in why and "4.95" in why
ok, _ = IG.check_cap(led, 5, 0.006); assert ok
now[0] = datetime(2027, 1, 1)
assert led.month()["spent"] == 0.0                                          # new month, fresh budget
assert "prompt" not in (tmp / "l.json").read_text()                         # money figures only

# ---- request shape and response handling (no network)
PNG = b"\x89PNG\r\n\x1a\nfake"
sent = {}
class R:
    def __init__(self, body): self.b = body
    def read(self): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False
def ok_opener(req, timeout):
    sent["url"], sent["auth"], sent["body"] = req.full_url, req.get_header("Authorization"), json.loads(req.data) if req.data else None
    return R(json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}], "usage": {"output_tokens": 196, "input_tokens": 30}}).encode())
png, usage = IG.generate("sk-test", "A booth at night", "low", "story", opener=ok_opener)
assert png == PNG and usage["output_tokens"] == 196
assert sent["url"].endswith("/images/generations") and sent["auth"] == "Bearer sk-test"
assert sent["body"] == {"model": IG.DEFAULT_MODEL, "prompt": "A booth at night", "quality": "low", "size": "1008x1792", "n": 1, "output_format": "png"}

def err(code, msg):
    def o(req, timeout):
        raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(json.dumps({"error": {"message": msg}}).encode()))
    return o
for code, msg, want in [(401, "Incorrect API key", "didn't accept the API key"), (429, "You exceeded your current quota, check billing", "out of credit"),
                        (403, "Your organization must be verified", "verify your organisation"), (400, "rejected by the safety system", "content rules")]:
    try:
        IG.generate("sk-test", "x" * 20, "low", "square", opener=err(code, msg)); assert False
    except IG.ImageGenError as ex:
        assert want in str(ex), (code, str(ex))
        assert "sk-test" not in str(ex)

# ---- key check is free (GET /models) and rejects non-keys without a request
calls = []
IG.test_key("sk-" + "a" * 30, opener=lambda req, timeout: (calls.append(req.get_method()), R(b'{"data":[]}'))[1])
assert calls == ["GET"]
try:
    IG.test_key("hello"); assert False
except IG.ImageGenError:
    pass

# ---- versions saved per event, with prompt + settings beside each image
root = tmp / "generated"
p1 = IG.save(root, "Arab Health 2027!", PNG, {"prompt": "a", "quality": "low", "cost_usd": 0.006})
p2 = IG.save(root, "Arab Health 2027!", PNG, {"prompt": "b", "quality": "high", "cost_usd": 0.05})
assert p1.name == "v1.png" and p2.name == "v2.png" and p1.parent.name == "Arab Health 2027"
h = IG.history(root, "Arab Health 2027")
assert [x["version"] for x in h] == [2, 1] and h[0]["prompt"] == "b" and h[0]["path"].endswith("v2.png")

# ---- approval card text (precheck) and cap refusal through the app
import jarvis_desktop as J
class Eng:
    img_ledger = IG.Ledger(tmp / "app.json", clock=lambda: datetime(2026, 12, 7))
J._ENGINE[:] = [Eng()]
J.CFG["image_gen"] = {"monthly_cap": 5.0, "model": IG.DEFAULT_MODEL}
ok, card = J._imggen_precheck({"prompt": "Dubai skyline at dusk behind an exhibition booth, red accents", "event": "Arab Health 2027", "format": "square", "quality": "high"})
assert ok and "$0.05" in card and "this month: $0.00 of $5.00" in card and "Dubai skyline" in card and "1024×1024" in card, card
Eng.img_ledger.add(4.99)
ok, why = J._imggen_precheck({"prompt": "Dubai skyline at dusk behind a booth", "event": "x", "format": "square", "quality": "high"})
assert not ok and "monthly image limit" in why
ok, why = J._imggen_precheck({"prompt": "short", "event": "x", "format": "square"}); assert not ok
assert "generate_image" in J.SKILL_META and J.SKILL_META["generate_image"]["tier"] == J.F.CONSEQUENTIAL
assert not any(x[0] == "image_gen" for x in J.NOT_AVAILABLE)
print("imagegen OK")
