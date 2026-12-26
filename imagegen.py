"""Image generation through the OpenAI Images API (owner-approved, paid, capped).

What leaves the PC: only the image prompt (and nothing else from Jarvis). The API key is stored DPAPI-encrypted by the
caller (state/secrets.dat) and is never logged. Every generation is approved by the owner on a card that shows the full
prompt, the estimated cost and this month's spend. A monthly cap is enforced here before anything is sent.

Pricing (OpenAI, Dec 2026): image output $30 / 1M tokens, text input $5 / 1M, image input $8 / 1M. Per-image output
token budgets at 1024x1024 are taken from OpenAI's published calculator for GPT-Image 2.5; other sizes scale by area.
Estimates are labelled as estimates; the ledger records the actual cost from the API's usage report when it is given.
"""
import base64
import json
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

API = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-image-2.6-flare"          # OpenAI's suggested model for new integrations (fast, everyday)
QUALITIES = ("low", "medium", "high", "xhigh", "max")
OUT_TOKENS_1K = {"low": 196, "medium": 439, "high": 1756, "xhigh": 3136, "max": 7024}
PRICE_OUT, PRICE_TEXT_IN, PRICE_IMG_IN = 30.0, 5.0, 8.0     # USD per 1M tokens
SIZES = {                                       # all multiples of 16 and within OpenAI's limits
    "square": (1024, 1024),                     # Instagram / LinkedIn post
    "portrait": (1024, 1280),                   # 4:5 feed post
    "story": (1008, 1792),                      # 9:16 story / reel cover
    "landscape": (1536, 1024),                  # 3:2
    "banner": (1792, 1008),                     # 16:9 blog / event banner
    "og": (1536, 800),                          # ~1.91:1 link preview (OG image)
}
CAP_CHOICES = (2, 5, 10, 20)
DEFAULT_CAP = 5.0


class ImageGenError(Exception):
    pass


def slug(text, n=60):
    s = re.sub(r"[^\w\- ]+", "", str(text or "")).strip()
    s = re.sub(r"\s+", " ", s)[:n].strip()
    return s or "Untitled"


def estimate(quality, size, prompt=""):
    """USD estimate for one image. Output tokens scale with pixel area; plus the prompt's text tokens."""
    if quality not in QUALITIES:
        raise ImageGenError(f"Unknown quality '{quality}'.")
    w, h = SIZES[size] if size in SIZES else size
    out = OUT_TOKENS_1K[quality] * (w * h) / (1024 * 1024)
    txt = max(1, len(str(prompt)) // 4)
    return round(out * PRICE_OUT / 1e6 + txt * PRICE_TEXT_IN / 1e6, 4)


def actual_cost(usage):
    """USD from the API's usage report, or None if it wasn't given."""
    if not isinstance(usage, dict) or "output_tokens" not in usage:
        return None
    det = usage.get("input_tokens_details") or {}
    txt = det.get("text_tokens", usage.get("input_tokens", 0) if not det else 0) or 0
    img = det.get("image_tokens", 0) or 0
    return round(usage["output_tokens"] * PRICE_OUT / 1e6 + txt * PRICE_TEXT_IN / 1e6 + img * PRICE_IMG_IN / 1e6, 4)


class Ledger:
    """This month's spend and count (state/imagegen_ledger.json). Holds money figures only: no prompts, no images."""
    def __init__(self, path, clock=None):
        self.path, self.clock, self.lock = Path(path), clock or datetime.now, threading.Lock()

    def _month(self):
        return self.clock().strftime("%Y-%m")

    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            d = {}
        if d.get("month") != self._month():
            d = {"month": self._month(), "spent": 0.0, "count": 0}
        return d

    def month(self):
        with self.lock:
            return self._load()

    def add(self, usd):
        with self.lock:
            d = self._load()
            d["spent"] = round(d["spent"] + float(usd), 4); d["count"] += 1
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(d), encoding="utf-8")
            return d


def check_cap(ledger, cap, est):
    """(ok, message). Refuses when this image would take the month past the owner's cap."""
    m = ledger.month()
    if m["spent"] + est > float(cap) + 1e-9:
        return False, (f"This would pass your monthly image limit (${cap:.2f}): ${m['spent']:.2f} spent this month, "
                       f"this image is about ${est:.3f}. Raise the limit in Settings or wait until next month.")
    return True, ""


def _request(method, url, key, body=None, timeout=180, opener=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        try:
            msg = json.loads(ex.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        raise ImageGenError(friendly(ex.code, msg)) from None
    except urllib.error.URLError:
        raise ImageGenError("Couldn't reach OpenAI. Check the internet connection.") from None


def friendly(code, msg=""):
    m = (msg or "").lower()
    if code == 401:
        return "OpenAI didn't accept the API key. Make a new key and reconnect it in Settings."
    if code == 429 and ("quota" in m or "billing" in m or "credit" in m):
        return "Your OpenAI account is out of credit. Add credit at platform.openai.com → Billing."
    if code == 429:
        return "OpenAI is rate-limiting requests right now. Try again in a minute."
    if code == 403 and "verif" in m:
        return "OpenAI asks you to verify your organisation before using image models (platform.openai.com → Settings → Organization)."
    if code == 400 and ("safety" in m or "policy" in m or "moderation" in m):
        return "OpenAI declined that prompt under its content rules. Rephrase it."
    if code == 404:
        return "That image model isn't available on your OpenAI account."
    return f"OpenAI returned an error ({code}){': ' + msg[:160] if msg else ''}."


def test_key(key, opener=None):
    """Free check (lists models; generates nothing). Raises ImageGenError if the key is rejected."""
    if not re.match(r"^sk-[A-Za-z0-9_\-]{20,}$", str(key or "")):
        raise ImageGenError("That doesn't look like an OpenAI API key (it starts with sk-).")
    _request("GET", f"{API}/models", key, timeout=20, opener=opener)
    return True


def generate(key, prompt, quality, size, model=DEFAULT_MODEL, opener=None):
    """Returns (png_bytes, usage dict or None)."""
    w, h = SIZES[size]
    body = {"model": model, "prompt": str(prompt), "quality": quality, "size": f"{w}x{h}", "n": 1, "output_format": "png"}
    r = _request("POST", f"{API}/images/generations", key, body, opener=opener)
    try:
        png = base64.b64decode(r["data"][0]["b64_json"])
    except Exception:
        raise ImageGenError("OpenAI replied without an image.") from None
    return png, r.get("usage")


def save(root, event, png, meta):
    """Saves vN.png and vN.json (prompt, settings, cost, date) in root/<event>/. Returns the image path."""
    folder = Path(root) / slug(event)
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for p in folder.glob("v*.png") if (m := re.match(r"v(\d+)\.png$", p.name))]
    n = max(nums, default=0) + 1
    path = folder / f"v{n}.png"
    path.write_bytes(png)
    (folder / f"v{n}.json").write_text(json.dumps({**meta, "version": n, "created": time.strftime("%Y-%m-%d %H:%M")}, indent=2), encoding="utf-8")
    return path


def history(root, event, limit=6):
    folder = Path(root) / slug(event)
    out = []
    for p in sorted(folder.glob("v*.json"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0), reverse=True)[:limit]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            d["path"] = str(p.with_suffix(".png"))
            out.append(d)
        except Exception:
            pass
    return out
