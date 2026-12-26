# J.A.R.V.I.S. Desktop: stage 1

Jarvis lives on your PC. Say **"Hey Jarvis"** at any time, even when the window is closed, and just talk.

## One-time setup (about 10 minutes)

1. **Add your API key.** In this folder, rename `.env.example` to `.env`, open it in Notepad, and paste your key after `ANTHROPIC_API_KEY=`.
2. **Run the setup.** Double-click **`setup_desktop.bat`**. It installs Python 3.12 just for Jarvis (the voice libraries need that version; your other Python stays untouched), then the voice libraries and the "Hey Jarvis" model.
3. **Start Jarvis.** Double-click **`start_jarvis_desktop.bat`**.
   - The first start downloads the speech-recognition model (about 150 MB), which takes a minute.
   - Windows may ask for microphone access. Allow it.

**Optional:** to have Jarvis start when Windows starts, press Win+R, type `shell:startup`, and put a shortcut to `start_jarvis_desktop.bat` in that folder.

## How it works

| You say / do | Jarvis |
|---|---|
| "Hey Jarvis" (or "Jarvis", "Okay Jarvis") | Wakes up, and the core lights up |
| "Hey Jarvis, open Photoshop" | Does it straight away, with no second step |
| Just "Hey Jarvis" | "I'm here." Then it listens |
| Follow-ups ("make the second one bolder") | No wake word needed for about 8 seconds after each answer |
| Start talking while Jarvis is speaking | It stops and listens. This works best with headphones |
| "That's all, Jarvis" / "Stand by" / "Thank you, Jarvis" | Says goodbye and goes back to waiting for "Hey Jarvis" |
| "Stop listening" | Turns the mic off completely. Turn it back on with the MIC button or the tray icon |
| Esc or the STOP button | Cancels whatever it's doing |
| Close the window | Jarvis keeps running as a small floating orb. Quit from the tray icon |

**Things to try:**
- "Good morning" (your briefing)
- "Give me concepts for a Dubai pre-event post"
- "Review my design" (export a PNG into the `review` folder first)
- "Find my Thanksgiving files"
- "Remind me in 20 minutes to export the carousel"
- "Add a note: send the deck to my manager"
- "What's new with Freeman?"
- "Switch to command centre"

## Information on screen: Jarvis decides
The screen stays clean. Simple questions are answered by voice only. When a request needs something to look at, Jarvis opens a panel by himself:
- **"Brief me"**: today's reminders on the left, open tasks on the right.
- **"What's my schedule tomorrow?"**, **"What do I need to finish today?"**, **"How is my system?"**, **"Find the presentation I was working on"**, **"Show my upcoming exhibitions"**: one light panel each.
- **"Review this creative"** or a design dropped onto the workspace: a big workspace with the image beside the feedback. Jarvis moves into the left column and keeps listening.
- Research, comparisons and long write-ups open in the workspace, with sources.

Say things like: *"close that"*, *"close the other one"*, *"hide the calendar"*, *"keep this open"*, *"expand this"*, *"show me more"*, *"move that to the left"*, *"show me the previous result"*, *"go back"*, *"clear the screen"*. Each panel also has pin, expand, minimise and close buttons.
Unpinned panels close by themselves after a conversation ends (Settings: 20 s, 45 s, 2 min or never). They never close while your mouse is on them.

**Honest data only.** Calendar, email and Teams aren't connected yet, so Jarvis says so instead of guessing. For exhibitions, save a list as `data/events.csv` (columns like Event, Dates, Location, Deadline). System readings are live; anything the PC can't report (for example, GPU on some drivers) is marked as unavailable.

**Private information is locked** (tasks, files, schedule, your design files) until you press **Unlock** on screen, because voice ID isn't set up yet and Jarvis can't tell who's speaking. An unlock lasts 30 minutes while in use. You can turn this off in Settings.

## Talking with Jarvis
After he replies, just keep talking: no "Hey Jarvis" needed for 15 seconds (Settings → Keep listening after a reply). If you trail off with "and…" or "um…", he waits a moment for the rest. He ignores coughs, clicks and his own voice from the speakers.

## To-do list
"Add … to my to-do list", "tick off the Gulfood banner", "change task 2 to …", "remove the backload one", "what's on my list?". Ticked and removed tasks stay in `notes.md` (marked done or removed), so nothing is lost.

## Memory, profile, knowledge and workflows
- **"Remember that Edwin prefers PDFs"** saves it. Jarvis sometimes *suggests* remembering something; it's only kept if you press Approve.
- **"What do you remember about me?" / "Forget that…" / "Actually, Edwin prefers PowerPoint now"** to check, delete or correct.
- **"Show me my profile":** approve, edit or reject each proposed profile item. Nothing unapproved is used.
- **Private session** (Settings): nothing new is saved while it's on. **"Export my memory"** saves a JSON copy.
- **"Add D:\Brand\guidelines.pdf to the knowledge base under brand:10x10"**: Jarvis answers brand questions with the source and flags conflicting versions.
- **"Show my workflows" / "Run our usual OG banner workflow" / "Learn this workflow"**: saved step-by-step procedures. New or edited ones need your approval before they can run.
- Passwords, codes and card numbers are never stored. Everything stays in `state\knowledge.db` on this PC.

## Troubleshooting
Jarvis keeps a local log at `state\jarvis.log` (what he heard, what he decided, any errors). It never leaves your PC. If something doesn't work, that file shows why.

## Safety: what Jarvis may do on his own
Every action passes a permission check that runs outside the AI, so the AI can't talk its way past it.
- **Just does it:** opening apps, finding files, reading your notes, research, saving new reports and designs into Jarvis's own folders.
- **Asks you first:** anything that changes or closes something of yours. A "Needs your OK" card shows exactly what will happen. Say "yes, go ahead" or press Confirm. It expires after 2 minutes and only does exactly what was shown. Today this covers closing apps. Jarvis asks the app to close normally, so it can still ask you to save; he never force-quits.
- **Blocked:** passwords, payments, security settings and anything needing Windows Hello. That isn't set up, so these are refused.
- **Someone else talking:** until voice ID exists, anyone could say "Hey Jarvis". So private things and actions need your on-screen **Unlock** first. Guests just get conversation.
- **Emergency stop:** say "emergency stop" or "stop everything", press **Ctrl+Alt+X**, or use the tray menu. Speech stops, waiting approvals are cancelled, and nothing else happens until you say "resume". Jarvis lists anything already done, because that can't be undone automatically.
- **Activity history:** ask "what have you done today?". The log is in `state\jarvis.db` on this PC only. It stores what was done and to what, never your text or passwords, and is kept for 90 days.
- **Reminders survive restarts.** If one fell due while Jarvis was off, he tells you it was missed.
- Ask **"what can you do?"** for the live list, including what isn't connected yet.

## Files, documents and your PC (Gate 2)
- **Files:** Jarvis can find, open, list, copy, move, rename, zip and spot duplicate files.
  - He changes files only on **D:** and **E:** (your choice), never in his own program folder or Windows system folders. He can still read your user folders.
  - He never overwrites without asking and never deletes permanently. Removing something means the Recycle Bin, after your OK.
  - Moving more than 20 files at once, or replacing files, also needs your OK.
  - Say **"undo that"** to reverse his last move, rename, copy, new folder or zip.
- **Documents:** "make that a Word doc / PDF / PowerPoint / Excel sheet". He saves a new file to his `reports` folder, or a folder you name on D:/E:, then reopens it to check it works. The styling is plain for now; branded templates come later.
- **Windows:**
  - Switch to an app, minimise or maximise it, set volume or mute.
  - Brightness works on laptop screens only; external monitors usually refuse.
  - Lock the PC.
  - Sleep, restart and shut down need your OK. Restart and shut down wait 60 seconds; say "cancel shutdown" to stop. An emergency stop cancels it too.
- **Screenshots:** only when you ask him to look at your screen, with your OK every time. The image goes to Claude for that one question and isn't saved unless you ask. Password managers are refused.
- The first start after this update quietly installs a few free components (about 1–2 minutes). Until they finish, Jarvis will tell you something is "still installing".

## Personality
Settings → Personality: humour (Off / Light / Dry / Playful), reply length, and whether Jarvis calls you ma'am, Swetha or both depending on the moment.

## Privacy
- The wake word, voice detection and speech-to-text run **on your PC**. Nothing leaves it until you say "Hey Jarvis".
- Your words are then sent to Claude for the answer, and the reply text is sent to Microsoft's voice service to be spoken.
- When the mic is off, Jarvis does not listen at all.

## Settings: `config.json` (created on first start)

| Setting | What it does |
|---|---|
| `address` | What Jarvis calls you: your name, "sir", "ma'am" or anything else |
| `voice` | `en-GB-RyanNeural` (default), `en-GB-SoniaNeural`, `en-GB-ThomasNeural`, `en-IN-PrabhatNeural`, `en-IN-NeerjaNeural` |
| `rate` | Speaking speed, e.g. `"+10%"` |
| `whisper_model` | `base` (default) or `small` (understands you better, a bit slower) |
| `language` | `null` = auto-detect, or `"en"`, `"hi"`, `"ta"` |
| `wake_threshold` | Raise it (e.g. 0.6) if Jarvis wakes up by mistake. Lower it if it misses you |
| `followup_seconds` | How long it waits for a follow-up without the wake word |
| `barge_in_loudness` | Raise it if Jarvis interrupts itself when using speakers |
| `start_window` | `"main"` or `"orb"` |

Restart Jarvis after editing.

## Troubleshooting
- **Something fails:** double-click `debug_jarvis_desktop.bat` and screenshot the window for Claude.
- **No voice, only text:** the voice service needs internet.
- **It never wakes:** check that Windows' default input device is your mic, and try `wake_threshold: 0.35`.

## Coming next
- **Stage 2:** recognises your voice (owner vs guest), personal memory you can view and edit.
- **Stage 3:** email, calendar and Teams (after approval), and reminders that survive restarts.
