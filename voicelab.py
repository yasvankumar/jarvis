"""Phase A: voice measurements, local voice samples and problem reports.

Everything here stays on the PC (state\\voice_samples, state\\voice_stats.json, state\\problem_reports).
The owner approved keeping short voice samples for tuning on 25 Nov 2026; they can be deleted any time.
"""
import json
import time
import re
import shutil
import threading
import wave
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

COUNTERS = {
    "wake": "woke on \"Hey Jarvis\"",
    "wake_second_chance": "woke after a second listen",
    "near_miss": "near misses (not woken)",
    "turns": "things you asked",
    "followup_turns": "follow-ups without the wake word",
    "not_addressed": "background talk ignored",
    "echo_ignored": "his own voice ignored",
    "barge_wake": "interrupted with \"Hey Jarvis\"",
    "barge_voice": "interrupted by talking over him",
    "barge_clap": "stopped by a double clap",
    "wake_clap": "woken by a double clap",
    "barge_false": "interruptions with nothing said after",
    "problem_reports": "problem reports",
    "wake_name": "woke on the name (spoken check)",
    "wake_name_request": "...with the request in the same breath",
    "name_checked": "short phrases checked for the name",
    "wake_no_request": "woke but nothing was asked (possible false wake)",
    "name_empty": "name check: nothing recognised",
    "name_absent": "name check: other talk (no name)",
    "name_not_first": "name check: 'Jarvis' said, but not first",
    "name_lookalike_first": "name check: a sound-alike first (e.g. 'Travis')",
    "name_lookalike_later": "name check: a sound-alike later in the phrase",
    "mic_off_voice": "microphone switched off by voice",
}
TIMINGS = ("asr", "model", "tools", "voice_first", "first_audible", "total", "wake_name_check", "wake_infer_ms", "cpu_idle_pct")


class VoiceLab:
    def __init__(self, folder, keep=lambda: True, max_files=400, max_bytes=150_000_000, rate=16000):
        self.dir = Path(folder)
        self.samples = self.dir / "voice_samples"
        self.reports = self.dir / "problem_reports"
        self.stats_file = self.dir / "voice_stats.json"
        self.keep, self.max_files, self.max_bytes, self.rate = keep, max_files, max_bytes, rate
        self.lock = threading.Lock()
        try:
            self.stats = json.loads(self.stats_file.read_text(encoding="utf-8"))
        except Exception:
            self.stats = {}

    # ---- counters ----
    @staticmethod
    def _day(d=None):
        return (d or datetime.now()).strftime("%Y-%m-%d")

    def _save(self):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            cutoff = self._day(datetime.now() - timedelta(days=60))
            self.stats = {k: v for k, v in self.stats.items() if k >= cutoff}
            self.stats_file.write_text(json.dumps(self.stats, indent=1), encoding="utf-8")
        except Exception:
            pass

    def count(self, key, n=1):
        with self.lock:
            d = self.stats.setdefault(self._day(), {})
            d[key] = d.get(key, 0) + n
            self._save()

    def latency(self, seconds):
        if not 0 < seconds < 120:
            return
        with self.lock:
            lst = self.stats.setdefault(self._day(), {}).setdefault("latency", [])
            lst.append(round(float(seconds), 2))
            del lst[:-300]
            self._save()

    def timing(self, key, value, keep=300):
        """Numbers only (seconds, ms or %), per day, for the performance and wake reports (DEF-001 / DEF-006)."""
        try:
            v = round(float(value), 3)
        except (TypeError, ValueError):
            return
        with self.lock:
            lst = self.stats.setdefault(self._day(), {}).setdefault("t_" + key, [])
            lst.append(v)
            del lst[:-keep]
            self._save()

    def timings(self, days=7):
        start = self._day(datetime.now() - timedelta(days=days - 1))
        out = {}
        with self.lock:
            for day, d in self.stats.items():
                if day < start:
                    continue
                for k, v in d.items():
                    if k.startswith("t_") and isinstance(v, list):
                        out.setdefault(k[2:], []).extend(v)
        res = {}
        for k, v in out.items():
            a = np.array(v, dtype=float)
            res[k] = {"n": int(a.size), "median": round(float(np.median(a)), 2), "p90": round(float(np.percentile(a, 90)), 2),
                      "max": round(float(a.max()), 2)}
        return res

    def wake_score(self, score):
        with self.lock:
            lst = self.stats.setdefault(self._day(), {}).setdefault("wake_scores", [])
            lst.append(round(float(score), 2))
            del lst[:-300]
            self._save()

    def summary(self, days=1):
        start = self._day(datetime.now() - timedelta(days=days - 1))
        tot, lat, scores = {k: 0 for k in COUNTERS}, [], []
        with self.lock:
            for day, d in self.stats.items():
                if day < start:
                    continue
                for k in COUNTERS:
                    tot[k] += d.get(k, 0)
                lat += d.get("latency", [])
                scores += d.get("wake_scores", [])
        out = dict(tot, days=days)
        if lat:
            a = np.array(lat)
            out.update(latency_median=round(float(np.median(a)), 1), latency_p80=round(float(np.percentile(a, 80)), 1),
                       within_3s=round(100 * float((a <= 3).mean())), replies_timed=len(lat))
        if scores:
            out["wake_median"] = round(float(np.median(scores)), 2)
        return out

    @staticmethod
    def spoken(s):
        if not s.get("turns") and not s.get("wake"):
            return "Nothing to report yet today. Talk to me for a while and ask again."
        parts = [f"Today I woke {s['wake'] + s['wake_second_chance']} times"]
        if s["near_miss"]:
            parts.append(f"nearly woke another {s['near_miss']}")
        txt = ", ".join(parts) + f", and you asked me {s['turns']} things"
        if s["followup_turns"]:
            txt += f", {s['followup_turns']} of them as follow-ups"
        txt += "."
        if "latency_median" in s:
            txt += f" I usually started answering about {s['latency_median']} seconds after you finished; {s['within_3s']} percent within three seconds."
        b = s["barge_wake"] + s["barge_voice"]
        if b:
            txt += f" You interrupted me {b} times"
            txt += f", and {s['barge_false']} of those looked like false alarms." if s["barge_false"] else "."
        if s["not_addressed"] or s["echo_ignored"]:
            txt += f" I ignored {s['not_addressed'] + s['echo_ignored']} things that weren't meant for me."
        return txt

    # ---- voice samples ----
    def save_sample(self, kind, audio, note=""):
        if audio is None or not len(audio):
            return None
        try:
            if not self.keep():
                return None
        except Exception:
            return None
        try:
            folder = self.samples / kind
            folder.mkdir(parents=True, exist_ok=True)
            name = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            p, i = folder / f"{name}.wav", 1
            while p.exists():
                p, i = folder / f"{name}_{i}.wav", i + 1
            with wave.open(str(p), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.rate)
                w.writeframes(np.asarray(audio, dtype=np.int16).tobytes())
            if note and kind != "utter" and re.fullmatch(r"[\w .:%-]{0,40}", str(note)):
                p.with_suffix(".txt").write_text(str(note), encoding="utf-8")   # numbers like "score 0.21" only (DEF-017)
            self.prune()
            return p
        except Exception:
            return None

    def _sample_files(self):
        return sorted(self.samples.rglob("*.wav"), key=lambda p: (p.stat().st_mtime, p.name)) if self.samples.exists() else []

    def prune(self):
        files = self._sample_files()
        total = sum(f.stat().st_size for f in files)
        while files and (len(files) > self.max_files or total > self.max_bytes):
            f = files.pop(0)
            total -= f.stat().st_size
            f.unlink(missing_ok=True)
            f.with_suffix(".txt").unlink(missing_ok=True)

    def sample_info(self):
        files = self._sample_files()
        return len(files), sum(f.stat().st_size for f in files)

    def delete_samples(self, recycle=None):
        """Remove every kept recording (and its score label). To the Recycle Bin when `recycle` is given."""
        files = self._sample_files()
        n = len(files)
        if recycle is None:
            shutil.rmtree(self.samples, ignore_errors=True)
            return n
        for f in self.samples.rglob("*") if self.samples.exists() else []:
            if f.is_file():
                try:
                    recycle(f)
                except Exception:
                    pass
        return n

    def expire(self, days, recycle):
        """Recordings older than the retention period go to the Recycle Bin."""
        cut = time.time() - float(days) * 86400
        n = 0
        for f in self._sample_files():
            if f.stat().st_mtime < cut:
                for x in (f, f.with_suffix(".txt")):
                    if x.exists():
                        try:
                            recycle(x)
                        except Exception:
                            pass
                n += 1
        return n

    # ---- "that was wrong" ----
    def report(self, exchange, log_file=None, extra=None, include_text=False):
        """Problem report (owner asked for it). DEF-016: by default no conversation text, only who spoke and how much;
        the text is included only while the owner has debug transcripts switched on."""
        self.count("problem_reports")
        folder = self.reports / datetime.now().strftime("%Y-%m-%d_%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        lines = [f"Problem report  {datetime.now():%d %b %Y %H:%M:%S}", "",
                 "Recent conversation" + (" (debug transcripts on):" if include_text else " (word counts only):")]
        lines += [f"  {who}: {text if include_text else '[' + str(len(str(text).split())) + ' words]'}" for who, text in exchange] or ["  (none)"]
        if extra:
            lines += ["", "Settings:"] + [f"  {k}: {v}" for k, v in extra.items()]
        lines += ["", "Today's voice numbers:", "  " + json.dumps(self.summary(1))]
        (folder / "report.txt").write_text("\n".join(lines), encoding="utf-8")
        if log_file and Path(log_file).exists():
            try:
                import privacy
                tail = Path(log_file).read_text(encoding="utf-8", errors="replace").splitlines()[-400:]
                (folder / "log_tail.txt").write_text("\n".join(privacy.scrub_line(t + "\n").rstrip("\n") for t in tail), encoding="utf-8")
            except Exception:
                pass
        recent = [f for f in self._sample_files() if f.parent.name in ("utter", "wake", "near")][-4:]
        for f in recent:                                   # the recordings themselves (owner-approved samples), no text labels
            shutil.copy2(f, folder / f"{f.parent.name}_{f.name}")
            score = f.with_suffix(".txt")
            if score.exists() and f.parent.name != "utter":
                shutil.copy2(score, folder / f"{f.parent.name}_{score.name}")
        return folder

    def text_labels(self):
        """Old transcript labels next to recordings (written before v0.28.1)."""
        return sorted((self.samples / "utter").glob("*.txt")) if (self.samples / "utter").exists() else []


def pick_threshold(peaks, allowed=(0.25, 0.35, 0.5)):
    """Wake sensitivity from calibration: comfortably under your weaker attempts, never above 0.5."""
    if len(peaks) < 3:
        return None
    p = sorted(peaks)
    target = 0.6 * p[1]                          # ignore the single weakest attempt
    ok = [a for a in allowed if a <= target]
    return max(ok) if ok else min(allowed)


def pick_barge_floor(voice_rms, noise_rms):
    """Quietest voice that can interrupt: half your normal 'Hey Jarvis' (300-1500).
    Room noise is handled live during playback (you must be louder than the room), not baked in here."""
    if not voice_rms:
        return None
    v = 0.5 * float(np.median(voice_rms))
    return int(min(1500, max(300, v)))


class ClapDetector:
    """Double clap = two sharp bangs 0.12-0.7 s apart.

    A clap is a sudden jump in loudness (10 ms slices) far above the room, that dies away within ~60 ms.
    Speech rises and falls slowly, so it rarely looks like this; asking for two in a row keeps false alarms rare.
    """
    SLICE = 160                    # 10 ms at 16 kHz

    def __init__(self, rate=16000, ratio=4.0, floor=1500, rise=4.0, decay=0.35, gap=(0.12, 0.7)):
        self.rate, self.ratio, self.floor, self.rise, self.decay, self.gap = rate, ratio, floor, rise, decay, gap
        self.bg = None             # running room level (slow)
        self.prev = 0.0
        self.t = 0.0               # seconds of audio seen
        self.cand = None           # (time, peak) of a possible clap, waiting to see it die away
        self.claps = []            # times of confirmed claps
        self.last = None           # last confirmed clap info, for the log

    def reset(self):
        self.cand, self.claps = None, []

    def feed(self, frame):
        """Returns True when a double clap ends in this frame."""
        x = np.asarray(frame, dtype=np.float32)
        hit = False
        for i in range(0, len(x) - self.SLICE + 1, self.SLICE):
            r = float(np.sqrt(np.mean(x[i:i + self.SLICE] ** 2)))
            self.t += self.SLICE / self.rate
            if self.bg is None:
                self.bg = r
            if self.cand is not None:
                t0, peak = self.cand
                if r > peak:
                    self.cand = (t0, r)                          # still rising
                elif self.t - t0 >= 0.06:
                    if r < peak * self.decay:                    # died away fast: a clap
                        self.claps = [c for c in self.claps if self.t - c <= self.gap[1] + 0.1] + [t0]
                        self.last = (round(peak), round(self.bg))
                        if len(self.claps) >= 2 and self.gap[0] <= self.claps[-1] - self.claps[-2] <= self.gap[1]:
                            self.claps, hit = [], True
                    self.cand = None                             # either way, done with this one
            elif r > max(self.floor, self.bg * self.ratio) and r > self.prev * self.rise:
                self.cand = (self.t, r)
            if self.cand is None:                                # room level follows quiet-ish slices only
                self.bg = 0.995 * self.bg + 0.005 * min(r, self.bg * 3 + 1)
            self.prev = r
        return hit
