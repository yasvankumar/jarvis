"""Second-chance wake: accept how speech-to-text spells her "Hey Jarvis", refuse ordinary speech."""
import os, sys
from pathlib import Path
os.environ.setdefault("ANTHROPIC_API_KEY", "x")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_desktop as jd
for t in ["Hey, Tardis.", "Hey Dr. Miss.", "Hey Jabis", "Hey, Jarvis.", "Hey Javis", "Okay Jarvis", "Hey Travis"]:
    assert jd.wake_like(t), t
for t in ["Hey, that is...", "He's our best.", "16,000.", "Hey, can you check the weather?", "Hey, what is this", "Hey there", "hey mister", "Hey, it is", "Hey guys"]:
    assert not jd.wake_like(t), t
print("WAKE LOOSE TESTS PASSED")
