"""
Teach Jarvis how to say your name.

1. You say your name 3 times.
2. Jarvis speaks a set of candidate spellings in its own voice (same voice + settings as normal).
3. It compares each candidate to your recordings and plays the closest ones.
4. You pick the best (or type your own spelling to try), and it's saved to config.json.

Run with teach_name.bat
"""
import asyncio
import json
import sys
import wave
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
CONFIG = BASE / "config.json"
SR = 16000

# Spellings an English neural voice reads closest to /sʋeːt̪aː/: no "th" (that becomes the English
# sound in "think"), long "ay" for eː, "t" for the soft dental t, "aa/ah" for the long final vowel.
CANDIDATES = ["Swehtaa", "Sweh-taa", "Swehtah", "Swehtaah", "Sweh taa", "Svehtaa", "Swetaa",
              "Swaytaa", "Sway-taa", "Sweytaa", "Swéta", "Swehtuh"]


def load_cfg():
    return json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}


def save_cfg(cfg):
    CONFIG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


# ---------- audio helpers ----------
def record(seconds=2.5):
    import sounddevice as sd
    beep = (np.sin(2 * np.pi * 880 * np.arange(int(0.12 * 24000)) / 24000) * 6000).astype(np.int16)
    sd.play(beep, 24000); sd.wait()
    rec = sd.rec(int(seconds * SR), samplerate=SR, channels=1, dtype="int16"); sd.wait()
    return rec[:, 0]


def play(audio, sr=24000):
    import sounddevice as sd
    sd.play(audio, sr); sd.wait()


def synth(text, cfg):
    import edge_tts, miniaudio
    sys.path.insert(0, str(BASE))

    async def go():
        buf = bytearray()
        async for ch in edge_tts.Communicate(text, cfg.get("voice", "en-GB-RyanNeural"), rate=cfg.get("rate", "+0%"),
                                             pitch=cfg.get("pitch", "+0Hz")).stream():
            if ch["type"] == "audio":
                buf.extend(ch["data"])
        return bytes(buf)

    dec = miniaudio.decode(asyncio.run(go()), output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=24000)
    return np.array(dec.samples, dtype=np.int16)


def to16k(a24):
    n = int(len(a24) * SR / 24000)
    return np.interp(np.linspace(0, len(a24) - 1, n), np.arange(len(a24)), a24).astype(np.int16)


def trim(a, sr=SR):
    x = a.astype(np.float32)
    hop = int(0.01 * sr)
    e = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2)) for i in range(0, max(len(x) - hop, 1), hop)])
    if not len(e) or e.max() == 0:
        return x
    on = np.where(e > e.max() * 0.08)[0]
    return x[on[0] * hop:(on[-1] + 1) * hop] if len(on) else x


def logmel(x, sr=SR, n_mels=32):
    win, hop = int(0.025 * sr), int(0.010 * sr)
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win)
    spec = np.abs(np.fft.rfft(frames, n=512)) ** 2
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    imel = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = imel(np.linspace(mel(80), mel(sr / 2), n_mels + 2))
    bins = np.floor((512 + 1) * pts / sr).astype(int)
    fb = np.zeros((n_mels, spec.shape[1]))
    for m in range(1, n_mels + 1):
        l, c, r = bins[m - 1], bins[m], bins[m + 1]
        fb[m - 1, l:c] = (np.arange(l, c) - l) / max(c - l, 1)
        fb[m - 1, c:r] = (r - np.arange(c, r)) / max(r - c, 1)
    feat = np.log(spec @ fb.T + 1e-8)
    return (feat - feat.mean(0)) / (feat.std(0) + 1e-6)          # normalise away voice/mic differences


def dtw(a, b):
    n, m = len(a), len(b)
    cost = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
    D = np.full((n + 1, m + 1), np.inf); D[0, 0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = cost[i - 1, j - 1] + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    return D[n, m] / (n + m)


# ---------- main ----------
def main():
    cfg = load_cfg()
    name = cfg.get("owner_name") or input("What is your name (as written)? ").strip() or "Swetha"
    cfg["owner_name"] = name
    print(f"\n=== Teach Jarvis how to say '{name}' ===\n")
    print("You'll say your name 3 times. Speak naturally, the way you want Jarvis to say it.")
    samples = []
    for i in range(3):
        input(f"\n[{i + 1}/3] Press Enter, wait for the beep, then say '{name}'...")
        a = record()
        if np.abs(a).max() < 800:
            print("  I barely heard that - check your mic and try again.")
            a = record()
        samples.append(logmel(trim(a)))
        print("  Got it.")
    (BASE / "voice").mkdir(exist_ok=True)
    with wave.open(str(BASE / "voice" / "owner_name_sample.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())

    print("\nTrying candidate pronunciations in Jarvis's voice (needs internet)...")
    scored, audio = [], {}
    for c in CANDIDATES:
        try:
            a24 = synth(c, cfg)
        except Exception as e:
            print(f"  voice service error: {e}"); continue
        audio[c] = a24
        f = logmel(trim(to16k(a24)))
        scored.append((np.mean([dtw(f, s) for s in samples]), c))
    if not scored:
        print("Couldn't reach the voice service. Check the internet and run this again."); input(); return
    scored.sort()
    top = [c for _, c in scored[:4]]

    while True:
        print("\nClosest matches to how you said it:")
        for i, c in enumerate(top, 1):
            print(f"  {i}. {c}")
        print("Enter a number to hear it, 's<number>' to save it (e.g. s1), or type any spelling to try it.")
        ch = input("> ").strip()
        if not ch:
            continue
        if ch.lower().startswith("s") and ch[1:].isdigit() and 1 <= int(ch[1:]) <= len(top):
            pick = top[int(ch[1:]) - 1]
            cfg.setdefault("pronounce", {})[name] = pick
            cfg["address"] = cfg.get("address") or name
            save_cfg(cfg)
            print(f"\nSaved. Jarvis will say '{name}' as '{pick}' everywhere.")
            play(synth(f"Good evening, {pick}. I'll say your name this way from now on.", cfg))
            print("Restart Jarvis (tray icon > Quit, then start it again) to use it.")
            input("Press Enter to close.")
            return
        if ch.isdigit() and 1 <= int(ch) <= len(top):
            c = top[int(ch) - 1]
            print(f"  Playing '{c}' ...")
            play(audio.get(c) if c in audio else synth(c, cfg))
            play(synth(f"Good morning, {c}.", cfg))
            continue
        try:                                   # user typed their own spelling
            print(f"  Trying '{ch}' ...")
            a24 = synth(ch, cfg); audio[ch] = a24; play(a24)
            if ch not in top:
                top.append(ch)
        except Exception as e:
            print(f"  Couldn't generate that: {e}")


# ---------- hands-free version: Jarvis guides you by voice ----------
NUM = {"one": 1, "1": 1, "first": 1, "won": 1, "two": 2, "2": 2, "second": 2, "to": 2, "too": 2,
       "three": 3, "3": 3, "third": 3, "tree": 3}


def say(text, cfg):
    print("JARVIS:", text)
    try:
        play(synth(text, cfg))
    except Exception as e:
        print("  (voice unavailable:", e, ")")


def hear(model, seconds=3.0):
    a = record(seconds)
    segs, _ = model.transcribe(a.astype(np.float32) / 32768.0, language="en", beam_size=1,
                               condition_on_previous_text=False)
    text = " ".join(s.text for s in segs).lower()
    print("  heard:", text.strip())
    return text


def voice_main():
    from faster_whisper import WhisperModel
    cfg = load_cfg()
    name = cfg.get("owner_name") or "Swetha"
    cfg["owner_name"] = name
    model = WhisperModel(cfg.get("whisper_model", "base"), device="cpu", compute_type="int8")
    say("Let's get your name right. After each beep, please say your name, naturally.", cfg)
    samples = []
    for i in range(3):
        a = record()
        if np.abs(a).max() < 800:
            say("I didn't quite catch that. Once more, after the beep.", cfg)
            a = record()
        samples.append(logmel(trim(a)))
    (BASE / "voice").mkdir(exist_ok=True)
    with wave.open(str(BASE / "voice" / "owner_name_sample.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())
    say("Thank you. Give me a moment to compare.", cfg)
    scored, audio = [], {}
    for c in CANDIDATES:
        try:
            a24 = synth(c, cfg)
        except Exception:
            continue
        audio[c] = a24
        scored.append((np.mean([dtw(logmel(trim(to16k(a24))), s) for s in samples]), c))
    scored.sort()
    ranked = [c for _, c in scored]
    for start in range(0, len(ranked), 3):
        top = ranked[start:start + 3]
        say("I'll say it three ways. Tell me one, two or three, or say none.", cfg)
        for i, c in enumerate(top, 1):
            say(f"{['One', 'Two', 'Three'][i - 1]}.", cfg)
            play(audio[c])
            print(f"   {i} = {c}")
        for _ in range(3):
            words = hear(model).replace(".", " ").replace(",", " ").split()
            pick = next((NUM[w] for w in words if w in NUM), None)
            if pick and pick <= len(top):
                choice = top[pick - 1]
                cfg.setdefault("pronounce", {})[name] = choice
                save_cfg(cfg)
                say(f"Perfect. {choice}. I'll say your name this way from now on.", cfg)
                print(f"\nSaved: '{name}' is spoken as '{choice}'. Restart Jarvis to use it.")
                return
            if any(w in ("none", "neither", "nope", "next", "no") for w in words):
                break
            if any(w in ("again", "repeat") for w in words):
                for i, c in enumerate(top, 1):
                    say(f"{['One', 'Two', 'Three'][i - 1]}.", cfg); play(audio[c])
                continue
            say("Sorry, was that one, two or three?", cfg)
    say("None of those were right. Run this again with the keyboard version and type your own spelling.", cfg)


if __name__ == "__main__":
    voice_main() if "--keyboard" not in sys.argv else main()
