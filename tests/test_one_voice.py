"""Only one voice at a time: an approval result spoken while he is still talking waits its turn."""
import os, sys, tempfile, threading, time
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_desktop as jd
jd.F_STATE = Path(tempfile.mkdtemp()); jd.CFG["ui"] = {"privacy_lock": False}
class UI(jd.UI):
    def _js(s, fn, *a, orb=True): pass
e = jd.Engine(UI())
live, peak = [0], [0]
def fake(text):
    live[0] += 1; peak[0] = max(peak[0], live[0]); time.sleep(0.2); live[0] -= 1; return False
e._say = fake
ts = [threading.Thread(target=e.say, args=(f"line {i}",)) for i in range(3)]
[t.start() for t in ts]; [t.join() for t in ts]
assert peak[0] == 1, peak
print("ONE VOICE TESTS PASSED")
