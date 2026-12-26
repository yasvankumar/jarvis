"""Run every regression suite. Legacy suites import the app from a scratch copy (/tmp/jd) so they can't touch real state."""
import shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRATCH = Path("/tmp/jd")
SCRATCH.mkdir(exist_ok=True)
for f in ROOT.glob("*.py"):
    shutil.copy2(f, SCRATCH / f.name)
shutil.copytree(ROOT / "ui", SCRATCH / "ui", dirs_exist_ok=True)
shutil.copytree(ROOT / "templates", SCRATCH / "templates", dirs_exist_ok=True)
suites = sorted((ROOT / "tests" / "legacy").glob("test_*.py")) + sorted((ROOT / "tests").glob("test_*.py")) + [ROOT / "tests" / "standby_regression.py", ROOT / "tests" / "render_feedstates.py", ROOT / "tests" / "render_workspaces.py", ROOT / "tests" / "render_layout.py"]
fails = 0
for s in suites:
    t = time.time()
    r = subprocess.run([sys.executable, str(s)], capture_output=True, text=True, timeout=600)
    last = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and "agent-proxy" not in l and not l.startswith(("- ", "Allowed", "Use the"))]
    ok = r.returncode == 0
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {s.name:28s} {time.time() - t:5.1f}s  {last[-1][:90] if last else ''}")
print(f"\n{len(suites) - fails}/{len(suites)} suites passed")
sys.exit(1 if fails else 0)
