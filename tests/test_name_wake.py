"""Wake by name: "Hey Jarvis", "Jarvis, what's the update" (transcribed locally); "J" no longer wakes him (owner, 9 Dec)."""
import os, sys
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import jarvis_desktop as J

W = J.name_wake
for heard, cmd in [("Hey Jarvis.", ""), ("Jarvis?", ""), ("Okay Jarvis, open the dashboard.", "open the dashboard."),
                   ("Jarvis, what's the update?", "what's the update?"), ("Hey Jarvis, remind me at five.", "remind me at five."),
                   ("Jarvis brief me", "brief me")]:
    ok, c = W(heard); assert ok and c == cmd, (heard, ok, c)
for heard in ["Hey J.", "J, what's the update?", "Jay, what's on the calendar today?", "Jay is coming tomorrow.", "Hey, that's nice.",
              "Jaipur trip", "Jason, call me", ""]:
    ok, _ = W(heard); assert not ok, heard
assert J.WAKE_STRIP.sub("", "Hey Jarvis, open the dashboard") == "open the dashboard" and J.WAKE_STRIP.sub("", "Jay, what's new") == "Jay, what's new"

sw = J.SpokenWake()
f = np.zeros(J.FRAME, np.int16)
out = [sw.feed(f, p) for p in [0.1] * 5 + [0.9] * 10 + [0.1] * 7]
bursts = [b for b in out if b is not None]
assert len(bursts) == 1 and 15 * J.FRAME <= len(bursts[0]) <= 22 * J.FRAME
sw.reset(); out = [sw.feed(f, p) for p in [0.9] * 100 + [0.1] * 10]
assert all(b is None for b in out)
sw.reset(); out = [sw.feed(f, p) for p in [0.9] * 2 + [0.1] * 8]
assert all(b is None for b in out)
print("NAME WAKE TESTS PASSED")
