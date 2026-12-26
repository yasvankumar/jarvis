"""Teaching Jarvis your accent (Phase A).

- Corrections: words he keeps mishearing -> what you meant ("Cyrus" -> "Jarvis"). Applied to everything he hears.
- Reading sessions: you read known sentences; each clip is saved with the right text (state\\voice_training).
- Comparison: speech models scored on YOUR clips (word accuracy + speed) before anything is switched.
Everything stays on this PC.
"""
import json
import re
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

DEFAULT_CORRECTIONS = {
    "cyrus": "Jarvis", "zabas": "Jarvis", "jarbis": "Jarvis", "garvis": "Jarvis", "jervis": "Jarvis",
    "trade show boots": "trade show booths", "ten by ten booths": "10x10 Booths", "10 by 10 booths": "10x10 Booths",
    "10 x 10 booths": "10x10 Booths", "tenx ten booths": "10x10 Booths", "10x10 boots": "10x10 Booths",
    "edrive": "E drive", "e-drive": "E drive", "botsho": "Boat Show", "boat sho": "Boat Show",
}

SENTENCES = [
    "Hey Jarvis, what's on my schedule today?",
    "Remind me to follow up with Edwin on Monday at ten.",
    "Open Photoshop and switch to the booth design.",
    "Show me the monthly performance review for November.",
    "Add a task to finish the Instagram carousel for 10x10 Booths.",
    "What's the weather like in Dubai this weekend?",
    "Find the latest render files on the E drive.",
    "Draft an email to the client about the exhibit stand layout.",
    "Set a reminder for the first of December at eleven thirty.",
    "Review this LinkedIn post and tell me what to fix.",
    "How many trade shows are coming up in Las Vegas next month?",
    "Make an event banner for the Dubai Boat Show.",
    "Turn the volume down and lock my laptop.",
    "Move the backload task to tomorrow afternoon.",
    "Thank you Jarvis, go to standby.",
]

TEACH = re.compile(r"^(?:hey[\s,]+)?(?:jarvis[\s,]+)?(?:when|if|whenever) i say[\s,]+[\"']?(.{2,40}?)[\"']?[\s,]+"
                   r"(?:i mean|i'm saying|it means|that means|i meant|i am saying)[\s,]+[\"']?(.{2,40}?)[\"']?[.!]?$", re.I)

_NUM = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                         "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
_NUM.update({"thirty": "30", "forty": "40", "fifty": "50", "first": "1", "1st": "1", "second": "2", "2nd": "2",
             "third": "3", "3rd": "3", "fourth": "4", "4th": "4", "fifth": "5", "5th": "5"})


def words(text):
    """Text -> comparable words: lower case, no punctuation, numbers as digits, 10x10 as one word."""
    t = (text or "").lower().replace("’", "'")
    t = re.sub(r"\b(?:10|ten)\s*(?:x|by|ex)\s*(?:10|ten)\b", "10x10", t)
    t = re.sub(r"(\d+):(\d+)", r"\1 \2", t)
    t = re.sub(r"[^a-z0-9x' ]+", " ", t)
    return [_NUM.get(w, w) for w in t.split() if w not in ("'",)]


def wer(ref, hyp):
    """Word error rate (0 = perfect)."""
    r, h = words(ref), words(hyp)
    if not r:
        return 0.0 if not h else 1.0
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / len(r)


class Corrections:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        try:
            self.map = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            self.map = dict(DEFAULT_CORRECTIONS)
            self._save()
        self._compile()

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.map, indent=1, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _compile(self):
        keys = sorted(self.map, key=len, reverse=True)
        self.rx = re.compile(r"\b(" + "|".join(re.escape(k) for k in keys) + r")\b", re.I) if keys else None

    def apply(self, text):
        if not text or not self.rx:
            return text
        return self.rx.sub(lambda m: self.map.get(m.group(1).lower(), m.group(1)), text)

    def add(self, heard, meant):
        heard, meant = heard.strip(" .,'\"").lower(), meant.strip(" .,'\"")
        if not heard or not meant or heard == meant.lower():
            return False
        with self.lock:
            self.map[heard] = meant
            self._save(); self._compile()
        return True

    def remove(self, heard):
        with self.lock:
            ok = self.map.pop(heard.strip(" .,'\"").lower(), None) is not None
            self._save(); self._compile()
        return ok


def save_clip(folder, idx, audio, ref, heard, rate=16000):
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{idx:02d}.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(np.asarray(audio, dtype=np.int16).tobytes())
    (folder / f"{idx:02d}.json").write_text(json.dumps({"ref": ref, "heard": heard}, ensure_ascii=False), encoding="utf-8")
    return p


def load_clips(root):
    clips = []
    for meta in sorted(Path(root).glob("*/*.json")):
        try:
            info = json.loads(meta.read_text(encoding="utf-8"))
            with wave.open(str(meta.with_suffix(".wav")), "rb") as w:
                a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
            clips.append((info["ref"], a))
        except Exception:
            continue
    return clips


def compare(clips, engines, corrections=None):
    """engines: {name: fn(int16 audio) -> text}. Returns per-engine accuracy, speed and worst examples."""
    out = {}
    for name, fn in engines.items():
        errs, secs, worst = [], [], []
        for ref, a in clips:
            t = time.time()
            try:
                hyp = fn(a) or ""
            except Exception as ex:
                hyp = f"(failed: {str(ex)[:40]})"
            secs.append(time.time() - t)
            e = wer(ref, hyp)
            errs.append(e)
            worst.append((e, ref, hyp))
        row = {"accuracy": round(100 * max(0.0, 1 - float(np.mean(errs))), 1) if errs else None,
               "seconds": round(float(np.mean(secs)), 2) if secs else None,
               "perfect": sum(1 for e in errs if e == 0), "clips": len(errs),
               "worst": [{"said": r, "heard": h} for e, r, h in sorted(worst, key=lambda x: -x[0])[:3] if e > 0]}
        if corrections is not None:
            fixed = [wer(r, corrections.apply(h)) for e, r, h in worst]
            row["accuracy_with_corrections"] = round(100 * max(0.0, 1 - float(np.mean(fixed))), 1) if fixed else None
        out[name] = row
    return {"when": datetime.now().strftime("%d %b %Y %H:%M"), "results": out}
