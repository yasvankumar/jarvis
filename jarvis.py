"""
JARVIS - personal voice assistant for 10x10 Booths design & social media.
Jobs: daily briefing, competitor/event intel, monthly reporting, brainstorming,
design review, email drafting, quick SVG designs, social resizing/captions,
and a manager-feedback log.

Run:
    python jarvis.py          # voice mode: say "Jarvis, ..." to wake it
    python jarvis.py --text   # type instead of talk (good for testing)
    python jarvis.py --brief  # give the daily briefing right away, then listen

Say "Jarvis, goodbye" (or type "exit") to stop.
"""

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
import anthropic

from prompts import SYSTEM_PROMPT

# ---------------------------------------------------------------- config ----
BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

MODEL = os.getenv("JARVIS_MODEL", "claude-sonnet-5-5")
WAKE_WORD = os.getenv("JARVIS_WAKE_WORD", "jarvis").lower()
VOICE_RATE = int(os.getenv("JARVIS_VOICE_RATE", "185"))
DATA_DIR = BASE / "data"          # drop Metricool / LinkedIn / IG exports here
REPORTS_DIR = BASE / "reports"    # Jarvis saves long write-ups here
NOTES_FILE = BASE / "notes.md"    # your running to-do list / notes
REVIEW_DIR = BASE / "review"      # drop a design export here for review / resizing
DESIGNS_DIR = BASE / "designs"    # Jarvis's SVG banners & backgrounds + social crops
STYLE_DIR = BASE / "my_style"     # paste a few of your sent emails here (.txt)
FEEDBACK_FILE = BASE / "feedback.md"  # running log of your manager's design notes
MAX_HISTORY = 20                  # messages kept in short-term memory
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp")

for _d in (DATA_DIR, REPORTS_DIR, REVIEW_DIR, DESIGNS_DIR, STYLE_DIR):
    _d.mkdir(exist_ok=True)

SOCIAL_SIZES = {
    "instagram_square": (1080, 1080),
    "instagram_portrait": (1080, 1350),
    "story_reel": (1080, 1920),
    "linkedin_landscape": (1200, 627),
    "linkedin_portrait": (1080, 1350),
    "og_image": (1200, 630),
}

# ----------------------------------------------------------------- tools ----
TOOLS = [
    # Server-side web search, run by Anthropic - no extra key needed.
    {"type": "web_search_20250305", "name": "web_search", "max_uses": 8},
    {
        "name": "list_data_files",
        "description": "List the analytics export files (csv, xlsx, txt, json) in the data folder.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_data_file",
        "description": "Read one analytics export from the data folder. Returns up to 400 rows as text.",
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"],
        },
    },
    {
        "name": "read_notes",
        "description": "Read the user's notes / to-do list.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_note",
        "description": "Add a line to the user's notes / to-do list.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "save_report",
        "description": "Save a long write-up (markdown) to the reports folder and open it.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "markdown": {"type": "string"},
            },
            "required": ["title", "markdown"],
        },
    },
    {
        "name": "open_url",
        "description": "Open a web page in the user's default browser.",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    },
    {
        "name": "review_latest_design",
        "description": "Look at the newest image (png/jpg/webp) in the review folder so you can critique it.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "resize_for_socials",
        "description": "Make centre-cropped copies of the newest review image at every social size "
                       "(IG square/portrait, story, LinkedIn, OG). Saves to the designs folder.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "save_svg",
        "description": "Save an editable SVG design (banner, OG image, background) to the designs "
                       "folder and open it. Provide complete SVG markup with width/height set.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "short file name, e.g. og-gulfood-2027"},
                "svg": {"type": "string"},
            },
            "required": ["name", "svg"],
        },
    },
    {
        "name": "copy_to_clipboard",
        "description": "Copy text (an email draft, caption, hashtags) to the user's clipboard.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "read_style",
        "description": "Read the user's sample emails so drafts match their writing voice.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_feedback",
        "description": "Read the log of the manager's past design feedback.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_feedback",
        "description": "Log a piece of the manager's design feedback.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
]


def _newest_image() -> Path:
    imgs = [f for f in REVIEW_DIR.iterdir() if f.suffix.lower() in IMAGE_TYPES]
    if not imgs:
        raise FileNotFoundError("The review folder has no images. Export a PNG or JPG into it first.")
    return max(imgs, key=lambda f: f.stat().st_mtime)


def _open(path: Path):
    try:
        os.startfile(path)  # Windows: open in default app
    except AttributeError:
        pass


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "untitled"


def _safe_data_path(name: str) -> Path:
    p = (DATA_DIR / Path(name).name).resolve()
    if p.parent != DATA_DIR.resolve() or not p.exists():
        raise FileNotFoundError(f"No file called '{name}' in the data folder.")
    return p


def run_tool(name: str, args: dict):  # returns text, or a list of content blocks (images)
    try:
        if name == "list_data_files":
            files = [f.name for f in sorted(DATA_DIR.iterdir()) if f.is_file()]
            return json.dumps(files) if files else "The data folder is empty."

        if name == "read_data_file":
            p = _safe_data_path(args["filename"])
            if p.suffix.lower() in (".xlsx", ".xls"):
                import openpyxl
                wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
                out = []
                for ws in wb.worksheets:
                    out.append(f"## Sheet: {ws.title}")
                    for i, row in enumerate(ws.iter_rows(values_only=True)):
                        if i >= 400:
                            out.append("...(truncated)")
                            break
                        out.append(" | ".join("" if c is None else str(c) for c in row))
                return "\n".join(out)
            if p.suffix.lower() == ".csv":
                with open(p, newline="", encoding="utf-8-sig", errors="replace") as fh:
                    rows = list(csv.reader(fh))
                body = [" | ".join(r) for r in rows[:400]]
                if len(rows) > 400:
                    body.append(f"...(truncated, {len(rows)} rows total)")
                return "\n".join(body)
            return p.read_text(encoding="utf-8", errors="replace")[:60000]

        if name == "read_notes":
            return NOTES_FILE.read_text(encoding="utf-8") if NOTES_FILE.exists() else "No notes yet."

        if name == "add_note":
            with open(NOTES_FILE, "a", encoding="utf-8") as fh:
                fh.write(f"- [ ] {args['text']}  ({dt.date.today():%d %b})\n")
            return "Note added."

        if name == "save_report":
            path = REPORTS_DIR / f"{dt.date.today():%Y-%m-%d}_{_slug(args['title'])}.md"
            path.write_text(f"# {args['title']}\n\n{args['markdown']}", encoding="utf-8")
            _open(path)
            return f"Saved to {path.name}"

        if name == "review_latest_design":
            import base64, io
            from PIL import Image
            p = _newest_image()
            img = Image.open(p)
            w, h = img.size
            img = img.convert("RGB")
            img.thumbnail((1568, 1568))  # keep within the API's preferred size
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=90)
            return [
                {"type": "text", "text": f"File: {p.name}, original size {w}x{h}px"},
                {"type": "image", "source": {
                    "type": "base64", "media_type": "image/jpeg",
                    "data": base64.b64encode(buf.getvalue()).decode()}},
            ]

        if name == "resize_for_socials":
            from PIL import Image, ImageOps
            p = _newest_image()
            img = Image.open(p).convert("RGB")
            made = []
            for label, size in SOCIAL_SIZES.items():
                out = ImageOps.fit(img, size, Image.LANCZOS, centering=(0.5, 0.5))
                path = DESIGNS_DIR / f"{p.stem}_{label}_{size[0]}x{size[1]}.jpg"
                out.save(path, "JPEG", quality=95)
                made.append(path.name)
            _open(DESIGNS_DIR)
            return ("Made: " + ", ".join(made) +
                    ". These are centre crops - tell the user to check that nothing important was cut.")

        if name == "save_svg":
            import xml.etree.ElementTree as ET
            svg = args["svg"].strip()
            svg = svg[svg.find("<svg"):] if "<svg" in svg else svg
            root = ET.fromstring(svg)  # raises if the markup is broken
            if not root.tag.endswith("svg"):
                return "Error: markup must start with an <svg> element."
            path = DESIGNS_DIR / f"{_slug(args['name'])}.svg"
            path.write_text(svg, encoding="utf-8")
            _open(path)
            return f"Saved {path.name} ({root.get('width')}x{root.get('height')})."

        if name == "copy_to_clipboard":
            import subprocess
            if sys.platform == "win32":
                subprocess.run("clip", input=args["text"].encode("utf-16-le"), check=True)
                return "Copied to clipboard."
            return "Clipboard is only wired up for Windows; the text is in the reply instead."

        if name == "read_style":
            samples = [f.read_text(encoding="utf-8", errors="replace")[:4000]
                       for f in sorted(STYLE_DIR.glob("*.txt"))[:8]]
            return ("\n\n---\n\n".join(samples) if samples
                    else "No sample emails yet - write in a warm, clear, professional voice "
                         "and suggest the user adds samples to the my_style folder.")

        if name == "read_feedback":
            return FEEDBACK_FILE.read_text(encoding="utf-8") if FEEDBACK_FILE.exists() else "No feedback logged yet."

        if name == "add_feedback":
            with open(FEEDBACK_FILE, "a", encoding="utf-8") as fh:
                fh.write(f"- {args['text']}  ({dt.date.today():%d %b %Y})\n")
            return "Feedback logged."

        if name == "open_url":
            url = args["url"]
            if not url.startswith(("http://", "https://")):
                return "Only http(s) links can be opened."
            webbrowser.open(url)
            return "Opened."

        return f"Unknown tool {name}"
    except Exception as e:  # report errors back to Claude instead of crashing
        return f"Error: {e}"


# ------------------------------------------------------------------ brain ---
class Brain:
    def __init__(self):
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("Missing ANTHROPIC_API_KEY - add it to the .env file (see README).")
        self.client = anthropic.Anthropic()
        self.history: list[dict] = []

    def ask(self, user_text: str) -> str:
        now = dt.datetime.now().strftime("%A %d %B %Y, %H:%M")
        self.history.append({"role": "user", "content": f"[{now}] {user_text}"})

        for _ in range(10):  # tool-use loop
            resp = self.client.messages.create(
                model=MODEL,
                max_tokens=16000,  # room for full SVG designs and reports
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=self.history,
            )
            self.history.append({"role": "assistant", "content": resp.content})

            if resp.stop_reason == "tool_use":
                results = []
                for block in resp.content:
                    if block.type == "tool_use":
                        print(f"   ⚙  {block.name}")
                        results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": run_tool(block.name, block.input),
                        })
                self.history.append({"role": "user", "content": results})
                continue
            if resp.stop_reason == "pause_turn":  # long web search, let it continue
                continue
            break

        self._trim()
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    def _trim(self):
        # keep memory short, but never start on a tool_result message
        while len(self.history) > MAX_HISTORY:
            self.history.pop(0)
            while self.history and not (
                self.history[0]["role"] == "user" and isinstance(self.history[0]["content"], str)
            ):
                self.history.pop(0)


# ---------------------------------------------------------- voice in/out ---
class Voice:
    def __init__(self):
        import pyttsx3
        import speech_recognition as sr
        self.sr = sr
        self.rec = sr.Recognizer()
        self.rec.pause_threshold = 1.0
        self.mic = sr.Microphone()
        self.tts = pyttsx3.init()
        self.tts.setProperty("rate", VOICE_RATE)
        # prefer a male English voice if one exists (Windows: "David")
        for v in self.tts.getProperty("voices"):
            if "david" in v.name.lower() or "george" in v.name.lower():
                self.tts.setProperty("voice", v.id)
                break
        with self.mic as src:
            print("Calibrating mic for background noise...")
            self.rec.adjust_for_ambient_noise(src, duration=1.5)

    def listen(self) -> str:
        with self.mic as src:
            try:
                audio = self.rec.listen(src, timeout=None, phrase_time_limit=20)
            except self.sr.WaitTimeoutError:
                return ""
        try:
            return self.rec.recognize_google(audio, language="en-IN")
        except (self.sr.UnknownValueError, self.sr.RequestError):
            return ""

    def say(self, text: str):
        clean = re.sub(r"[*#_`>|]+", "", text)
        clean = re.sub(r"https?://\S+", "link", clean)
        self.tts.say(clean)
        self.tts.runAndWait()


# ------------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="store_true", help="type instead of talk")
    ap.add_argument("--brief", action="store_true", help="start with the daily briefing")
    opts = ap.parse_args()

    brain = Brain()
    voice = None if opts.text else Voice()

    def respond(text):
        print(f"\nYou:    {text}")
        answer = brain.ask(text)
        print(f"JARVIS: {answer}\n")
        if voice:
            voice.say(answer)

    greeting = "JARVIS online. Ready when you are, Swetha."
    print(greeting)
    if voice:
        voice.say(greeting)
    if opts.brief:
        respond("Good morning, brief me.")

    awake_until = dt.datetime.min  # follow-ups within 30s don't need the wake word
    while True:
        if opts.text:
            heard = input("> ").strip()
            if heard.lower() in ("exit", "quit", "goodbye"):
                break
            if heard:
                respond(heard)
            continue

        heard = voice.listen()
        if not heard:
            continue
        low = heard.lower()
        if WAKE_WORD in low:
            command = low.split(WAKE_WORD, 1)[1].strip(" ,.")
        elif dt.datetime.now() < awake_until:
            command = heard
        else:
            continue  # not talking to Jarvis

        if any(w in command for w in ("goodbye", "shut down", "go to sleep")):
            voice.say("Signing off.")
            break
        if not command:
            voice.say("Yes?")
            awake_until = dt.datetime.now() + dt.timedelta(seconds=30)
            continue
        respond(command)
        awake_until = dt.datetime.now() + dt.timedelta(seconds=30)


if __name__ == "__main__":
    main()
