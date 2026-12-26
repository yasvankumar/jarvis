"""Speech flow: long replies are split so the voice never stalls mid-reply; background tasks get a short, varied line."""
import os, sys, time
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import jarvis_desktop as J

REPLY = ("Good evening, ma'am. Your diary is clear. The one open task is to confirm the date of the company-wide monthly review by this weekend. "
         "On shows, Intersec Dubai on 12 to 14 January is the nearest at 34 days. WHX Dubai follows on 25 to 28 January, and Las Vegas has SHOT Show "
         "and World of Concrete in the same fortnight. For content, I'd lead with the Intersec countdown this week. Then a booth build timelapse on "
         "Thursday, and a client story on Saturday. Shall I put those on the calendar? I can also draft the captions tonight. "
         "The approval goes to Wanshan first, then Edwin. Say the word and I'll start.")
parts = J.speech_parts(REPLY)
assert parts[0] == "Good evening, ma'am. Your diary is clear." and "".join(parts).replace(" ", "") == REPLY.replace(" ", "")
assert max(len(p) for p in parts) <= 520 and len(parts) >= 3 and len(parts[1]) <= 170, [len(p) for p in parts]

def gaps(parts, workers, synth=lambda n: 0.7 + n * 0.006, play=lambda n: n / 15.0):
    """Audible silence mid-reply: parts are synthesised in parallel (workers) and played in order."""
    free, ready = [0.0] * workers, []
    for p in parts:
        i = free.index(min(free)); start = free[i]; free[i] = start + synth(len(p)); ready.append(free[i])
    t, silent = ready[0], 0.0
    for k, p in enumerate(parts):
        if k:
            silent += max(0.0, ready[k] - t); t = max(t, ready[k])
        t += play(len(p))
    return silent

old = [parts[0], " ".join(parts[1:])]                                   # the old split: first sentence + one huge block
slow = lambda n: 0.8 + n * 0.012                                        # a slower connection
assert gaps(old, 2, synth=slow) > 3.0                                   # reproduces the long pause after the first sentence
assert gaps(parts, 4, synth=slow) < 0.3, gaps(parts, 4, synth=slow)     # new split: no audible stall
assert gaps(parts, 4) == 0.0

# the film voice: no per-sample loop without scipy (fast on a minute of audio)
import builtins
real = builtins.__import__
def no_scipy(name, *a, **k):
    if name.startswith("scipy"): raise ImportError
    return real(name, *a, **k)
builtins.__import__ = no_scipy
try:
    t = time.time(); out = J.Engine.polish((np.random.randn(24000 * 60) * 3000).astype(np.int16)); took = time.time() - t
finally:
    builtins.__import__ = real
assert len(out) == 24000 * 60 and took < 2.0, took

# background: short, varied acknowledgements, never the old long speech
said = [J.background_ack() for _ in range(12)]
assert all(len(x) < 45 for x in said) and all(a != b for a, b in zip(said, said[1:]))
assert not hasattr(J, "BACKGROUND_MSG") and J.CFG.get("background_after", 25) >= 20
print("SPEECH FLOW TESTS PASSED")
