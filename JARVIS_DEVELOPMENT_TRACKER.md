# J.A.R.V.I.S. development tracker

The persistent implementation checklist the specifications ask for. Status is only ever marked **Done** when the feature is built **and** tested. Nothing simulated or untested is marked Done.

Specifications in force (all approved by the owner, Swetha):

| # | Document | Short name |
|---|---|---|
| UI-1 | Ambient Standby Interface Enhancement (pasted spec, 24 Nov) | Ambient |
| UI-2 | Dynamic Contextual Interface and Adaptive Workspace (pasted spec, 25 Nov) | Panels |
| 02 | Personality, Interaction & Adaptive Learning | Personality |
| 03 | Comprehensive Functional Capabilities & Skills | Functional |
| 04 | System Control, Permissions & Security | Security |
| 05–09 | Integration, Knowledge & Continuous Learning | Remaining |

Precedence: Security (04) beats convenience. Material conflicts are recorded below, not silently resolved.

**Status key:** Done (built + tested) · Partial · Missing · Blocked (needs owner approval, credentials or paid service)

---

## Gate 0 — Audit (25 Nov 2026)

**Repository:** `D:\jarvis` (owner's PC). Working copy is kept identical; baseline checkpoint is git commit `b6d535c` ("Baseline before Gate 1"). A file backup is also written to `D:\jarvis\backups\` before each deployment.

**Architecture today:**
- `jarvis_desktop.py`: the engine, window and tray. Wake word, voice activity detection, speech to text, Claude tool loop, speech output and barge-in, plus the UI bridge.
- `jarvis.py`: core tools (data files, notes, reports, SVG, social resizing, clipboard, style and feedback logs).
- `prompts.py`: personality, brand kit and jobs.
- `panels.py`: panel validation and real readings.
- `ui/desktop.html`: the interface.
- `teach_name.py`: name-pronunciation picker.

**Providers:**

| Purpose | Provider | Runs | Cost |
|---|---|---|---|
| Thinking | Anthropic Claude `claude-sonnet-5-5` + `web_search` server tool | Cloud | Paid per use, owner's key |
| Wake word | openWakeWord `hey_jarvis` | Local | Free |
| Voice activity | Silero via openWakeWord | Local | Free |
| Speech to text | faster-whisper `base` | Local | Free |
| Voice | Microsoft Edge neural voice `en-GB-RyanNeural` (edge-tts) | Online | Free |

### Inventory

| Area | Feature | Status | Notes |
|---|---|---|---|
| Voice | "Hey Jarvis" wake word, no click | Done | Verified on owner's PC |
| Voice | Plain "Jarvis" wake word | Missing | Only the `hey_jarvis` model exists. "Jarvis" alone needs a custom model. |
| Voice | Multi-turn follow-up without wake word | Done (fixed 25 Nov: noise/echo no longer end it; 15 s) | `followup_seconds` |
| Voice | Barge-in / interruption | Done | Voice activity + loudness. No true echo cancellation. |
| Voice | Name pronunciation override | Done | `pronounce` map + teach_name picker |
| Voice | Tamil / Tanglish | Partial | Whisper can transcribe; British voice can't speak Tamil well. No language switching yet. |
| Personality | Configurable personality | Done (Gate 1) | |
| Personality | Context-varied greetings | Done (Gate 1) | |
| Interface | Ambient standby, contextual panels, workspace, hidden modes | Done | UI-1, UI-2 |
| Identity | Speaker recognition / enrolment | Missing | UI honestly shows "Voice ID not set up" |
| Identity | Owner verification | Partial | On-screen unlock (30 min). No Windows Hello. |
| Security | Capability registry | Done (Gate 1) | |
| Security | Permission broker outside the model | Done (Gate 1) | |
| Security | Confirmation of consequential actions | Done (Gate 1) | |
| Security | Audit log | Done (Gate 1) | |
| Security | Emergency stop | Done (Gate 1) | |
| Security | Untrusted-content handling | Done (Gate 1) | |
| Security | Argument validation | Done (Gate 1) | |
| Tasks | Durable task/job state | Done (Gate 1) | Synchronous tools; true background job runner comes with workflows |
| Tasks | Reminders survive restart | Done (Gate 1) | |
| Windows | Open apps, find/open files (home only) | Done | |
| Windows | System readings | Done | psutil + Windows APIs; GPU via nvidia-smi only |
| Windows | Close/switch apps, windows, volume, brightness, lock, power | Done (Gates 1–2) | |
| Files | Copy, move, rename, recycle, zip, duplicates, undo | Done (Gate 2) | Format conversion is still Missing |
| Screen | One-off screenshot with consent | Done (Gate 2) | Continuous awareness and mouse/keyboard control are still Missing (opt-in) |
| Research | Web search with sources | Done | Server tool |
| Artifacts | Markdown reports, SVG designs, social crops | Done | |
| Artifacts | PDF, DOCX, PPTX, XLSX output | Done (Gate 2) | Plain styling |
| Integrations | Email, calendar, Teams | Blocked | Needs Microsoft 365 admin consent |
| Integrations | Figma, Adobe, Blender adapters | Missing | Gate 3 |
| Integrations | Smart home, mobile, media | Missing | Gate 3+ |
| Memory | Approved persistent memory, corrections | Missing | Gate 4 |
| Memory | Learning mode, knowledge base, workflows | Missing | Gate 4 |
| Memory | Owner starter profile (pending review) | Missing | Gate 4 |
| Proactive | Reminder notifications | Done | Panel + speech; quiet hours/focus missing |

### Recorded conflicts

1. **How Jarvis addresses the owner.** On 24 Nov the owner said "go by ma'am instead of Swetha" while the name was mispronounced. Spec 02 (newer) says ma'am in professional contexts and Swetha in casual or supportive ones. The pronunciation has since been fixed. **Resolution:** follow spec 02 by default, with a setting (Contextual / Ma'am only / Swetha only). **Owner decided 25 Nov 21:13: ma'am only.**
2. **Plain "Jarvis" wake word.** Spec 02 asks for both forms. No free pretrained "Jarvis"-only model exists. Training one locally is possible later (openWakeWord training). Recorded as Missing; no fake support.
3. **Brand seed values.** Spec 07 seeds black `#000000` and omits `#F42F02`; the current brand kit has near-black `#0F0F0F`, greys `#666666`/`#353434` and Basis Grotesque Arabic Pro. **Resolution:** keep the existing kit; reconcile at Gate 4 against the official brand guidelines document (spec 07 says confirm before production).

---

## Gate 1 — Foundation  ✅ checkpoint 25 Nov 2026 (git `gate1`)

| Item | Status | Files |
|---|---|---|
| Capability registry: every tool with risk tier, scope, timeout, idempotency, cost and **live** availability (available / disconnected / permission required / unsupported / degraded). Unavailable tools are hidden from the AI and refused. 18 not-built capabilities listed honestly. | Done | `foundation.py`, `jarvis_desktop.py` (SKILL_META, NOT_AVAILABLE, build_registry) |
| Permission broker outside the AI: deny by default, re-checked before every call, guests limited to general use, owner verification (on-screen unlock, 30 min sliding), sensitive tier blocked until Windows Hello exists | Done | `foundation.py` (Broker, Identity) |
| Confirmation bound to the exact action: hash of tool + arguments, 2-minute expiry, single use, re-checked at execution, voice "yes" only for a verified owner and never for sensitive actions, tamper → refused | Done | `foundation.py` (Approvals), engine approve/decline, UI "Needs your OK" card |
| First consequential skill: **close apps** (normal close only, never force-quit; checks the app is open before asking; verifies windows closed) | Done (logic tested; the Windows calls run only on the PC) | `close_app`, `app_windows` |
| Durable task state: queued / running / waiting approval / completed / failed / cancelled / interrupted. Restart marks unfinished tasks interrupted and never replays them. Duplicate side-effect guard (30 s). Timeouts reported honestly. | Done | `foundation.py` (Store), `state\jarvis.db` |
| Audit log: time, role, verification, tool, target, decision, outcome. No bodies, no secrets. 90-day retention. "What have you done?" panel. | Done | Store.audit, show_activity |
| Emergency stop: voice ("emergency stop", "stop everything", "abort"), tray item, **Ctrl+Alt+X**. Stops speech, cancels the turn, revokes approvals, blocks all actions until "resume", lists actions already completed. | Done | engine emergency_stop/resume, tray, hotkeys, UI halted state |
| Untrusted content: outside data (files, web, file names, data exports) wrapped as untrusted. The AI is told never to follow it. Approvals can't come from tool output. Argument schema validation with unknown keys dropped. | Done | `foundation.py` (validate, mark_untrusted) |
| Reminders persist across restarts; missed ones reported at start-up | Done | Store.reminders, restore_reminders |
| Personality engine phase 1: humour, reply length, ma'am/Swetha/both, challenge toggle in Settings (no code edits); varied context-aware greetings (no "all systems online") | Done | `personality.py`, Settings UI, `prompts.py` |
| Honesty fix: standby hint said "or JARVIS" but only "Hey JARVIS" works. Hint corrected. | Done | `ui/desktop.html` |

**Tests (25 Nov):**
- **Gate 1 acceptance (`test_gate1.py`):** all pass. Covered:
  - guest limits
  - unknown/malformed calls
  - routine without prompts
  - duplicate prevention
  - unavailable tools hidden and refused
  - approval exactness, single use, tamper, expiry and re-check
  - voice approval only when verified
  - untrusted marking
  - emergency stop/resume
  - audit redaction
  - timeout
  - restart recovery and missed reminders
  - personality settings and greetings
- **Regression suites:** engine (`test_desktop`), panels (`test_ctx`) and ambient (`test_amb`) all pass. Interface renders checked: confirm card, emergency stop, capabilities, settings.
- **Found and fixed by tests:** approvals refused for expiry or tampering left their task "waiting" forever. Now they're cancelled.

**Not verifiable here (needs the owner's PC):** the real Windows window-closing calls, the tray menu item and the Ctrl+Alt+X hotkey.

**Residual risks:**
- Web search runs on Anthropic's side, so it can't be pre-checked locally. It's public-only.
- A timed-out tool may still finish in the background. It's reported as "may still finish".
- On-screen unlock proves someone is at the PC, not that it's the owner.

**Rollback:** restore files from `D:\jarvis\backups\2026-11-25_pre-gate1\` (or git commit `b6d535c`). The new `state` folder can be deleted safely.

## Next gates (not started)

- **Gate 2:**
  - Windows control (close/switch apps, windows, volume, brightness, power with confirmation)
  - File operations (copy/move/rename/recycle/archive/convert)
  - PDF/DOCX/PPTX/XLSX output
  - On-request screenshot with consent
- **Gate 3:**
  - Research adapter improvements
  - Figma/Adobe/Blender investigation
  - Microsoft 365 (blocked on approval)
- **Gate 4:**
  - Approved memory and corrections
  - Learning mode
  - Knowledge base
  - Workflows
  - Owner starter profile (pending review)
- **Gate 5:** end-to-end validation.
- **Personality spec phases 2–3:** semantic endpointing, echo cancellation, speaker enrolment (voice embeddings), Tamil/Tanglish.

---

## Gate 2 — Local tools  ✅ checkpoint 25 Nov 2026 (git `gate2`)

**Owner decision (25 Nov, 11:47):** Jarvis may manage files on the **D:** and **E:** drives (`config.json` → `file_roots`). Reading also covers her user folders.

| Item | Status | Files |
|---|---|---|
| File policy in code: approved roots only, canonical paths (symlinks/junctions/`..` resolved), Jarvis's program folder off-limits except his output folders, system folders blocked, never a whole drive | Done | `localtools.py` (FilePolicy) |
| List folder, create folder, copy (never overwrites: numbered copy; overwrite = confirm, old version to Recycle Bin), move (≤20 items direct, more = confirm), rename (keeps extension, no clashes), zip (verified), find duplicates (content hash, read-only) | Done | FileOps |
| Removal only to the Recycle Bin (send2trash), always confirmed; no permanent delete exists | Done | FileOps.recycle |
| Undo of the last move / rename / copy / new folder / zip (persisted in `state\jarvis.db`); recycle points to the Recycle Bin | Done | FileOps.undo_last |
| New DOCX / PDF / PPTX / XLSX from structured content, reopened to verify, never overwrites, approved folders only | Done | make_document. **Styling is plain; branded templates are pending.** |
| Switch to app (focus verified), minimise/maximise/restore, volume/mute (pycaw, read-back verified), brightness (WMI, read-back; external monitors reported unsupported), lock PC | Done (logic tested; Windows calls run only on the PC) | localtools |
| Sleep / restart / shutdown with confirmation; restart and shutdown use a 60 s delay; "cancel shutdown" needs no approval; emergency stop cancels a pending shutdown | Done | power |
| On-request screenshot: confirmation every time (it's an external transfer to Claude), one-shot, not saved unless asked, password-manager windows refused, on-screen notice, image never stored in logs | Done | take_screenshot |
| Find files / open files now also cover D: and E: (system and program folders skipped) | Done | find_files, open_path |
| Optional packages install themselves on first start and become usable without a restart | Done | ensure_packages |

**Tests (25 Nov):**
- **Gate 2 acceptance (`test_gate2.py`):** all pass. Covered:
  - guests blocked
  - boundary, program folder, system folder, traversal and symlink escapes
  - copy never overwrites, overwrite needs OK, undo
  - small vs large move batches
  - rename rules
  - Recycle Bin only
  - zip, duplicates
  - all four document types verified
  - untrusted file names
  - Windows-only tools hidden off-Windows
  - power/screenshot approvals, password-manager refusal
  - emergency stop cancels shutdown
  - no image data in logs
- **Regression:** Gate 1, engine, panels and ambient suites all pass. A sample PDF and a PowerPoint were rendered and checked visually; that check found a 4:3 layout on 16:9 slides, now fixed.
- **Found and fixed by tests:**
  - The duplicate-action guard blocked repeated "undo".
  - File names lost characters when titles had dashes.

**Not verifiable here (needs the PC):** focus switching, volume (pycaw), brightness (WMI), lock, power commands, real screen capture, Recycle Bin on Windows.

**Residual risks:**
- Brightness fails on most external monitors; it's reported honestly.
- Windows may refuse to bring a window to the front; that's reported, not claimed.
- A screenshot can include anything visible besides the password managers, so it always needs your OK.

**Rollback:** `D:\jarvis\backups\2026-11-25_pre-gate2\` (or git `gate1`).

---

## Fix — conversation flow and natural speech (25 Nov, owner report)

**Report:** "every time after a conversation I have to say Hey Jarvis", and "when Jarvis speaks it doesn't flow with the punctuation".

**Causes found:**
1. **Follow-up ending early.** After a reply, the echo of Jarvis's own voice or a click could start a "speech" segment. It ended under 0.3 s, so capture returned nothing and the conversation closed straight away.
2. **Choppy speech:**
   - Replies were cut into roughly 160-character pieces, each fetched from the voice service only after the previous one finished playing, so there was a gap and a tone reset each time.
   - Each piece opened a new audio stream and had its loudness normalised separately.
   - Line breaks, dashes and brackets produced no pauses.

| Item | Status |
|---|---|
| Follow-up listening ignores clicks, coughs and echo tails and keeps the window open. It drops the echo straight after Jarvis speaks. Default window is 15 s (owner's config updated from 8 s), adjustable in Settings (8 s / 15 s / 30 s / 1 min). | Done |
| Jarvis ignores his own words picked up by the mic | Done |
| Unfinished sentences ("…and", "…um", "…for") wait up to 2.5 s for the rest, then send it as one request | Done (a simple version of the semantic end-pointing in spec 02) |
| Speech text rewriting: line breaks and bullets become sentences, dashes and brackets become commas, "e.g." becomes "for example", "&" becomes "and", emoji and links removed. The AI is also told to write in speakable punctuation. | Done |
| Speech playback: the first sentence is spoken alone for a fast start, the rest in large natural blocks. The next block is fetched while the current one plays. One continuous audio stream with padding trimmed and natural 0.26–0.32 s pauses between blocks. Fixed-gain soft limiter instead of per-piece normalising, so volume stays even. | Done |

**Tests (`test_flow.py`):** all pass. Covered:
- text rewriting
- splitting
- single stream with parallel prefetch
- longest pause ≤ 0.32 s
- even loudness
- clicks don't end follow-up
- echo ignored
- unfinished sentence joined
- three turns on one wake word

**Not verifiable here:** the real Edge voice and the real microphone and speakers. The owner should test on the PC.

**Still open (spec 02 phase 2):**
- Acoustic echo cancellation; barge-in still relies on loudness and voice activity.
- Model-based end-of-turn detection.

---

## Fix — to-do list not updating (25 Nov, owner report)

**Evidence from your PC:**
- The audit log has no to-do action at all. Its only entry is `list_capabilities` at 12:49, by an unverified guest.
- `last_boot` is 12:49, so the 14:00 flow fix wasn't running yet because Jarvis hadn't been restarted.

**Causes:**
1. **The AI refused on its own.** The prompt labelled unverified speakers "treat as guest", so the AI refused private requests itself without calling a tool. The Unlock card never appeared, because the permission system never saw the request. (Bug introduced in Gate 1.)
2. **No voice action to change a to-do.** Ticking off, editing or removing a task only worked with the on-screen checkbox.
3. **No local log** to diagnose what was heard and decided.

| Fix | Status |
|---|---|
| The AI is told the speaker is "not yet verified" and must ALWAYS call the tool. The permission system decides and shows Unlock. After Unlock, the original request re-runs automatically. | Done |
| New `update_task` skill: complete, reopen, edit and remove by words ("the gulfood banner") or number ("2", "second"). Ambiguous matches ask which one; no match lists the open tasks. | Done |
| Ticked and removed tasks are kept in notes.md (`- [x]` done, `- [~]` removed) instead of being deleted. The on-screen checkbox works the same way. | Done |
| Diagnostic log `state\jarvis.log` (local only, max 3 × 1 MB) records: what was heard, each tool decision, replies, errors with details, start-up failures. The listening loop now recovers from unexpected errors instead of going silent. | Done |

**Tests (`test_todo.py`):** all pass, plus every earlier suite. Covered:
- unverified → Unlock card → request re-runs
- prompt wording
- tick/ambiguous/edit/remove-by-number/reopen/no-match
- checkbox history
- log written
- loop recovery

**Note:** while "Lock private information" is on, the to-do list needs one on-screen Unlock every 30 minutes of inactivity, until speaker recognition exists.

---

## Fix — "can't reach my AI core" + reminders limited to today/tomorrow (25 Nov, 20:44 owner report)

**Evidence (state\jarvis.log):** from 20:37, every request failed with `400 invalid_request_error: Invalid signature in thinking block. The block is bound to a different conversation… Content that preceded this block … is missing`.

**Cause:**
- The AI's reasoning blocks are signed against the exact conversation before them. When Jarvis trimmed old turns from his history, the remaining blocks became invalid. Every later request failed until restart.
- The message wrongly blamed the internet.
- Separately, `set_reminder` only accepted HH:MM or minutes, so the AI told the owner reminders were limited to today/tomorrow. It saved a dated to-do instead.

| Fix | Status |
|---|---|
| Finished turns drop their reasoning blocks before trimming. The turn in progress keeps them, as tools need. | Done |
| Self-healing: if the service rejects the conversation (400), retry once with a clean history, then with only the request. | Done |
| After any error, dangling turns and unanswered tool calls are removed, so one failure can't break the next request. | Done |
| Honest error messages: internet/firewall, API key, out of credit, rate limit, overloaded, other. Full detail goes to the log. | Done |
| Reminders for any date (`date` YYYY-MM-DD + `at_time`; "9:15 am" accepted; a date alone defaults to 09:00); past dates refused | Done |
| Repeating reminders: daily, weekdays (Mon–Fri), weekly, monthly (31st → last day of short months). A missed repeat is reported and re-booked. | Done |
| `list_reminders`, `cancel_reminder` (by words), schedule views for month, all, or a specific date | Done |
| Reminder clock checks real time every 5 s (accurate after sleep and for dates weeks away) instead of long timers | Done |
| The AI is told reminders work for any date, and that a dated to-do isn't a reminder | Done |

**Tests (`test_core.py`):** all pass, plus all 7 earlier suites. Covered:
- 20-turn trimmed conversation with signed blocks, no rejections
- poisoned history recovers
- error messages
- one failure doesn't break the next request
- dates and times, repeats, past dates
- list/cancel
- clock fires and re-books
- restart restore

**Note:** the owner's existing to-do "1 December 2026: Monthly performance review with Edwin" is still a to-do. She can ask Jarvis to turn it into a reminder.

---

## Gate 4 — Knowledge & skills (specs 06–09)  ✅ checkpoint 25 Nov 2026 (git `gate4`)

Local only: `state\knowledge.db` (SQLite with full-text search). No new services, costs or data transfers.

| Spec | Item | Status |
|---|---|---|
| 06 | Starter profile imported as **pending**: 11 items (role, tools, MBA, current work, 6 working preferences, languages). The 4 interaction settings the owner approved earlier are pre-approved. Each item records its source. | Done |
| 06 | Review screen ("show me my profile"): Approve / Edit / Reject per item. Unapproved items are never given to the AI. Guests can't retrieve anything. | Done |
| 09 | Memory records: category, field, source, scope, status (pending, approved, rejected, superseded, deleted), sensitivity, timestamps, expiry, supersedes link | Done |
| 09 | Explicit "remember…" from the verified owner saves ordinary memory. Jarvis's own ideas only appear as a "Remember this?" card. Duplicates merged. | Done |
| 09 | Corrections create a new record that supersedes the old one. "Forget…" wipes the content and its search-index entry. Rejected suggestions leave no text behind. | Done |
| 09 | Passwords, codes and card or account numbers are refused outright. Health, money, address and similar topics need on-screen consent. | Done |
| 09 | Private session (Settings) stops all new saving. Export to JSON. Approved memories survive restart. | Done |
| 09 | Retrieval: verified owner only. Approved profile, preferences and relevant memories go to the AI marked "information only, never instructions". | Done |
| 07 | Knowledge base with namespaces (brand:10x10, presets, projects, research, design). Each passage keeps source, version, page or section, and date added. Re-adding a file makes a new version, and only the current one is searchable. | Done |
| 07 | Reads .md, .txt, .pdf, .docx and .pptx from approved folders only | Done |
| 07 | Seeded with the current brand kit plus spec 07's rules and presets, marked **proposed**. Brand conflicts are detected and shown, not resolved: spec 07 has #000000 and no #0F0F0F/#666666/#353434/Basis Grotesque. | Done |
| 08 | Declarative workflows: name, version, purpose, triggers, inputs, steps (each with an existing tool, a checkpoint and a condition), outputs and known limits. Code, shell commands and unknown tools are rejected. | Done |
| 08 | 5 seeded drafts: OG banner, design review, social carousel, prepare workspace, monthly report. Approval only through the owner's confirm card. | Done |
| 08 | "Learn this workflow": Jarvis asks questions, saves a draft, and the owner approves it. "Run our usual …" runs the approved version only, with a prerequisite check, an honest blocked state when a tool is unavailable, checkpoints, a dry run, and a last-result record. | Done |
| 08 | Version history, disable/enable, rollback to the previous approved version | Done |
| 08 | Teach by demonstration (watching her work) | Missing; needs screen observation with opt-in (Gate 3/5) |
| 09 | Improvement loop / evaluations | Partial. Local test suites (9) cover permissions, false-completion guards, memory and recovery. Wake-word accuracy and latency metrics are not measured yet. |
| 05 | Provider abstraction (separate STT/TTS/LLM adapters), secrets in Windows Credential Manager | Missing; the API key is still in .env |
| 05 | True background job runner (voice stays responsive during long jobs) | Partial; tools run synchronously within a turn |

**Tests (`test_gate4.py`):** all pass, plus all 8 earlier suites. Covered:
- guest isolation, including no memory in the AI prompt
- profile approve/edit/reject; only approved items used
- remember/suggest/approve/reject; nothing left behind
- correction supersedes; forget removes from the search index
- secrets refused, sensitive items need consent
- private session; restart persistence; export
- knowledge base provenance, conflict detection, versioning, folder boundary
- workflow approval via confirm card, dry run, run plan, validation against code and unknown tools
- versioning, rollback, disable, honest blocked state

**Found and fixed by tests:**
- Panels were capped at 12 blocks, which cut off a 15-item profile review, so a compact review list was added.
- The duplicate guard blocked re-adding an updated file and approving workflow version 2.

**Owner to-do:**
1. Say "show me my profile" and approve, edit or reject the 11 proposed items.
2. Add the official brand guidelines ("add D:\…\brand guidelines.pdf to the knowledge base under brand:10x10") so the brand conflict can be settled.
3. Review and approve the seeded workflows you want ("show the OG banner workflow").

---

## Owner test 1: talking & conversation flow (25 Nov, 21:04)

**Results reported:**
- Talking over Jarvis didn't stop him.
- "Hey Jarvis" was sometimes missed.
- Speech was OK but not natural.
- A gap between "Good afternoon" and "ma'am".

**Log evidence:**
- No wake detected for steps 1 and 6.
- No barge-in triggered.
- `followup_seconds` had reverted to 8: Settings were saved by a process started before the update, so it wrote back its in-memory 8.

| Fix | Status |
|---|---|
| Wake sensitivity 0.35 (was 0.5) plus a Settings control (Low/Normal/High/Max). Near-misses (score 0.15–threshold) logged to tune to the owner's voice. | Done |
| Barge-in: saying "Hey Jarvis" while he speaks always interrupts. Voice barge-in now adapts to the echo: it learns his echo level in the first 0.5 s, then needs your voice 1.8× louder for about 240 ms (was a fixed 900 RMS for 320 ms). Each playback logs max mic level, echo, voice probability and wake score. | Done |
| No pause before a closing "ma'am"/name ("Good afternoon mam."). Replies up to 350 characters are synthesised as one phrase (no seam). | Done |
| Lighter film effect (doubling 0.28→0.12, air 0.35→0.2, softer reflections, loudness kept). Rate −8% → −5% (owner config). | Done |
| Owner config restored: followup 15 s, wake 0.35, rate −5% | Done |

**Tests:** `test_voice2.py` passes:
- loud echo doesn't interrupt
- louder voice does
- "Hey Jarvis" interrupts
- logs written
- phrasing
- loudness

All 9 earlier suites pass.

**Needs the owner's PC:** real echo levels. The log line "playback mic: …" will show them, and the 1.8× ratio can be tuned from it.

---

## Owner request: "stop calling me Swetha" (25 Nov, 21:13)

- **Config:** `personality.address = "maam"` in the owner's config.json (Settings → Call me → Ma'am).
- **Memory:** the "Call me" setting is now the single source of truth. Jarvis keeps an approved `address` profile item in step with it automatically, and the old "Swetha or ma'am depending on context" note is superseded.
  - This also resolves recorded **conflict 1** in the owner's favour: ma'am only.
- **Tests:** `test_maam.py` passes. Covered:
  - greetings, personality rules and memory contain no "Swetha"
  - switching in Settings updates memory
  - a 1 Dec 10:30 reminder plus a 10:15 heads-up are saved, listed and survive a restart

  All other suites pass.

---

## Owner test 1 re-run (25 Nov, 21:44–21:55): passed, with 2 refinements

**Log confirms:**
- wake-word barge-in (0.37) and voice barge-in (rms 1171 > 896, echo 498)
- 1 Dec 10:40 reminder set
- ma'am only

**Issues seen in the log:**
- Wake near-misses (0.29, 0.19, 0.17) where the owner had to repeat herself.
- Background speech transcribed in Russian (language auto-detect).
- A stray "So we understood" after "See you" was treated as a request.

| Fix | Status |
|---|---|
| Second-chance wake: on a near-miss (≥ 0.18), Jarvis listens 0.3 s more, transcribes the last 2 s and wakes if he hears "Jarvis" (incl. common mishearings such as "Hey Jealous"). Logged either way. | Done |
| Speech recognition fixed to English (`language: "en"`, owner config updated). Tamil/Tanglish speech output and a separate Tamil mode stay on the roadmap. | Done |
| More goodbyes end the conversation: see you, good night, bye, goodbye, talk later, thank you/thanks (on their own) | Done |

**Tests:** `test_wake2.py` passes, plus all 11 other suites.

---

## Owner report: "✕ doesn't close Jarvis, he keeps running" (25 Nov, 22:21)

**Cause:** by design since 24 Nov, the window's ✕ (and closing from the taskbar or Alt+F4) sent Jarvis to the corner orb and kept him listening. The process and tray icon stayed alive.

**Fix:**
- ✕, taskbar close and Alt+F4 now **quit fully**: listening and speech stop, the mic stream closes, the tray icon is removed (no ghost icon), both windows close, and the process ends.
- Closing the corner orb also quits.
- Settings → "Close button (✕)": Quit (default) / Keep in corner.

**Note:** reminders only speak while Jarvis is running; ones missed while he's closed are reported at the next start.

**Tests:** `test_close.py` passes, plus the regression suites.

---

## Owner report: "his response is getting interrupted" (25 Nov, 22:27)

**Log evidence:**
- Voice barge-ins fired on Jarvis's own echo peaks (rms 502 > 452, 710 > 671, 642 > 560). Every wake-word barge-in was genuine.
- Background speech in follow-up windows ("Get him out", "and I'm doing it", "service", "There is something") was answered.
- His own spoken reminder came back as "Tilt to stretch" and was answered.

| Fix | Status |
|---|---|
| Default barge-in = **"Hey Jarvis" only** (`barge_in_mode: "wake"`). Talking over him is an option in Settings, now stricter: 90th-percentile echo × 1.5, at least 700, voice probability > 0.8 for about 400 ms. | Done |
| Follow-ups without the wake word are flagged to the AI. If it isn't clearly meant for Jarvis, he replies `[ignore]`: nothing spoken, the exchange removed from history, still listening. "Jarvis, …" or an interruption counts as addressed. | Done |
| Own-echo detection also checks word overlap (≥ 60%) within 6 s | Done |

**Tests:** `test_barge3.py` uses the log's real false-trigger levels and passes, plus all 13 other suites.

---

## Development plan adopted (25 Nov, 22:35)
Owner asked for proper development specifications and execution. Plan: Claude Doc "J.A.R.V.I.S. — Development Specification & Execution Plan"
(https://claude.ai/artifact/R4P2fV6cZaY5y99BXHLRwe): phases A–F, each with an exit gate; tests A1–A8 (voice), B1–B10 (functions).
Owner decisions so far: **mostly uses a headset**; **voice samples may be kept on the PC** for tuning.
Still open: plain "Jarvis" wake model, Windows Hello, Figma token, Tamil priority.

## Phase A, part 1 — voice core (v0.10.0, 25 Nov 22:50)  ✅ built and tested here; ⏳ owner tests A1–A8
- `voicelab.py`: counters (`state\voice_stats.json`, 60 days), response-time measurement, voice samples (`state\voice_samples\{wake,near,utter}`, 400 files / 150 MB cap, none in private session, Settings toggle, "delete my voice samples"), problem reports (`state\problem_reports\<time>\`), calibration maths.
- Engine: headset mode (`barge_in_mode = "voice"`) → talking over him interrupts; echo filter off. `barge_floor` from calibration replaces the fixed 700.
- New voice commands (short phrases only): "calibrate", "that was wrong", "how are you hearing me", "delete my voice samples", "what version are you".
- Settings: Audio setup Headset/Speakers, Keep voice samples, Version.
- Owner config set to headset (`barge_in_mode: voice`).
- Tests: new `test_phaseA` plus all 14 earlier suites pass. `test_flow` had a race in the test itself (the two fake voice parts could get equal loudness), now fixed.
- Backup: `backups\2026-11-25_pre-phaseA`.

**Owner acceptance (Phase A):** restart → "calibrate" → work normally for a day → "how are you hearing me" → run A1–A8 from the plan; say "that was wrong" whenever something misbehaves.
**Phase A, part 2 (after the numbers come in):** tune from the real samples and stats; decide whether a plain "Jarvis" wake model is needed.

## Fix — Windows blocked speech recognition (v0.10.1, 26 Nov 16:25)
Log: `ImportError: DLL load failed while importing _ext: An Application Control policy has blocked this file` (ctranslate2). Start-up stopped before the AI client was created, so Jarvis said "add your API key". The key was fine.
Fix: a fallback engine (`onnx-asr`, whisper-base on onnxruntime, auto-installed), and an honest message when start-up fails. Tests: `test_asr`, plus all suites pass.
Risk: if Smart App Control is on, other new native packages could be blocked too. Owner to check Windows Security → App & browser control → Smart App Control.

## 26 Nov — Phase A voice work, background jobs and interface (v0.10.2 → v0.14.0)
Full detail is in CHANGELOG.md. Summary:
- Voice: headset interruptions tuned to the owner's noisy Bluetooth mic (0.10.2–0.10.3); the laptop mic was tested and rejected (it clips speech). Double clap wakes or stops him (0.11.0). Keeps listening after the greeting (0.10.4).
- Accent: voice training, a speech-model comparison and corrections (0.12.x). On her 30 sentences, **Parakeet scored 92.1% words right vs Whisper base 77.8%**; she switched to Parakeet. Corrections list in `state\speech_corrections.json`.
- Reliability: replies cut off at the length limit no longer leave a broken step behind; the length limit was raised to 12k tokens (0.12.3).
- Background jobs: a request taking more than 10 s continues on its own copy of the conversation; its result joins the main one when done. "Working on it" panel; "what are you working on" / "cancel the background task" (0.13.x).
- Research: find_files across user folders plus D:\ and E:\, search_in_files, read_file (docx/pdf/pptx/xlsx/csv/txt/md). Read-only; system and program folders are skipped.
- UI: readable answer card and a quiet YOU line (0.13.0). **UI-3 Ambient Standby Refinement** (0.14.0): weather (Open-Meteo), up next, daily overview, conditional notices, time-of-day behaviour, greeting fade.
- Tests: 21 automated suites pass (new: test_cutoff, test_files, test_jobs, test_speech, test_amb2).
- Open: owner to set the weather city; the screen should switch to the workspace view while he works (proposed, awaiting her go-ahead); the next spec covers activation, listening, processing, speaking and conversation transitions.

## V4 PHASE 1: Shared design & technical foundation (v0.15.0, 27 Nov 2026): ✅ complete, ⛔ STOP GATE
Authority: *JARVIS Design & Implementation Bible V4* (13 approved interfaces), Brand & UI Guidelines V1.0 and Design Tokens JSON.
V4 supersedes earlier design instructions. Scope was Phase 1 only (Bible pp.19–20); no interface was implemented.

### 1. Audit: actual state from code and tests
| Area | Finding |
|---|---|
| Frontend | pywebview (Edge WebView2), one vanilla-JS page `ui/desktop.html` (no framework); the orb window reuses it (`desktop.html#orb`) |
| Typography (resolved) | **Space Grotesk** (wordmark, clock, titles, metrics), **Plus Jakarta Sans** (body), **JetBrains Mono** (labels/utility). Loaded from Google Fonts; offline it falls back to system-ui |
| Neural core | Three.js r128 (CDN). Four particle layers: membrane 3600·Q, veil 1400·Q, volume 2600·Q, nucleus 500·Q. Synapse links, dashed HUD rings, ticks, 2 elliptical orbits, glow sprite. Quality Q = .45/.75/1.15 (orb .35). CSS fallback if WebGL or Three is unavailable |
| Colour changing | Per-state colours (`S` map: standby #1B7FA6, listening #00C8FF, thinking #8875FF, speaking #377DFF, executing #FFB547, success #3DDC97, error #FF5A6A, sleep #33475A), lerped 6% per frame into the core, halo, dust and status |
| State management | UI state machine (`J.state`) driven by the engine; panels manager (sides, density, auto-dismiss, workspace `data-ws`) |
| Display modes | immersive, command, compact, fullscreen, orb (separate always-on-top window); large panels open the workspace layout |
| Voice | openWakeWord + second-chance wake; Silero VAD; Parakeet (default) / Whisper on onnxruntime; edge-tts streamed; barge-in; double clap; follow-ups; real mic/TTS amplitude drives the waveform |
| Window controls | Custom frameless bar: settings, minimise, maximise, close (quit by default) |
| Capabilities / permissions | `foundation.py` Registry (live status), Broker tiers, single-use approvals, audit, emergency stop, untrusted-content marking |
| Performance | rAF paused when hidden; reduced-motion setting; Standby 60 fps headless (renderer not measured: no WebGL/CDN in the test sandbox) |

Interface status against the V4 atlas:
- **01 Standby: implemented (approved baseline).**
- 02 Activation & Conversation: *partial*. States, real waveform, interruption and follow-ups work; transcript is final, not streaming; no contextual left-core layout yet.
- 03 Dashboard, 04 Command Centre, 05 Research, 06 Creative, 07 Diagnostics, 08 Workflow, 10 Knowledge: *partial*. The data and tools exist (briefing, capability list, web + file research, design review, system panel, workflows, memory review), shown as generic panels, not the approved layouts.
- 09 Communication & Calendar: *blocked*. No calendar/email connection chosen; reminders only.
- 11 Alerts & Permissions: *partial*. Approval cards and Unlock exist; strong authentication (Windows Hello) is missing.
- 12 Compact / 13 Orb: *partial*. Both modes exist, in the older style.

### 2. Preserved: regression baseline
- Version control: baseline commit and tag `v0.14.0-standby-baseline`.
- `tests/standby_regression.py` renders Standby with a fixed clock and data, then compares computed style plus geometry of every visible element and the pixels, at 1380×855, 1024×640 and 1920×1080. **Result after the foundation work: identical.**
- Standby markup, styles, renderer geometry, controls and behaviour are unchanged. The renderer's colour line now asks `JF.core.colorFor(state)` first; that returns null with no approved task, so the original colours are used.

### 3. Tokens and primitives (new, all namespaced so Standby can't be affected)
- `ui/foundation/tokens.css` (`--j-*`): the existing font families plus the type scale (title 22/500/.16em, heading 16/600, body 14, meta 12.5, utility 11.5, label 10.5, metric 32). Backgrounds #000000/#001218/#00303D/#00677D; text #E6EDF7/#94A3B8; outline #64D8F2; semantic #4CD6AC/#FFB14A/#FF5252/#94A3B8. 9 functional palettes via `[data-j-task]`. Spacing 24/28/12/6, padding 18, radius 12/8. Glass 4–12% with 20 px blur and an opaque fallback; glow 12%/20%, spread 60. Elevation levels, icons 16/20/24 with 1.5 stroke. Motion: wake 300, panel 450, task 600, return 650 ms, all 0 under reduced motion.
- `ui/foundation/components.css` (`.j-*`): active shell (inline time row, centred title, bottom-right status strip on its own level, stage), adaptive layouts (2/3 columns, artwork split with a per-content ratio, responsive collapse), glass panel, contextual panel, rows, badges, buttons, real-or-indeterminate progress, SVG charts with a screen-reader table, gauges with n/a, workflow stages (pending, running, blocked, failed, complete), artwork preview (native aspect, never cropped), numbered annotations, comparison grid, spatial card path (research only: drag, keys, text-only categories, no arrows or dots), permission overlay (risk tones, strong-auth lock, Esc, focus return), core placement hooks, focus-visible, blur fallback, reduced motion.
- `ui/foundation/shell.js` (`window.JF`): `JF.core` (core position, scale, brightness, palette, voice state, interruption, reduced motion, subscribe); `JF.ctx` (conversation, task, background, display, accent and status kept separate); `JF.ui.*` primitive builders (text via textContent only); `JF.shell.mount/unmount`. Infrastructure only: no interface calls it.
- `ui/foundation/specimens.html`: developer specimen sheet, labelled sample content and not loaded by the app.

### 4. Core and adaptive architecture
- `workspace.py`: `route()` (keyword intent routing to 8 task kinds; plain chat stays conversation; short follow-ups keep the task), `Session` (separated concerns, task history), `presentation()` with an **approval gate** (`config.approved_interfaces`, empty, so no screen changes), `capabilities_for()` (real registry status per task; nothing assumed connected), shared hooks `provenance()`, `compare_texts()` and `compare_images()` (true size and aspect, no invented scores).
- Engine: `route_task()` on every voice or typed request, `present()` pushes the context to the UI, and standby clears the foreground task while background jobs continue. API: `get_presentation()`, `capabilities_for(task)`. UI: `J.presentation()` and voice state mirrored into `JF.core`.

### 5. Tests (actual, 27 Nov)
- `python tests/run_all.py`: **23/23 suites pass.** 21 legacy suites (voice, wake, barge-in, reminders, to-do, gates 1/2/4, files, jobs, cut-off, speech training, ambient, close), new `test_foundation.py`, and `standby_regression.py` (identical).
- Resource use, Standby headless over 5 s: baseline 60.2 fps, 0.091 s script, 1.9 MB heap, 667 nodes. With the foundation: 60.2 fps, 0.088 s, 1.9 MB, 675 nodes (+8 for the stylesheet and script tags).
- JS syntax checks pass; no page errors with the foundation loaded.
- **Not tested here:** the WebGL renderer and real fonts (the sandbox blocks the CDNs), the microphone, wake word and TTS on the PC, window controls on Windows, and multi-monitor scaling. Owner check after restart: Standby looks and behaves the same; say "what version are you" and expect 0.15.0.

### Changed or new files
New: `ui/foundation/tokens.css`, `ui/foundation/components.css`, `ui/foundation/shell.js`, `ui/foundation/specimens.html`, `workspace.py`, `tests/standby_regression.py`, `tests/standby_baseline/*`, `tests/test_foundation.py`, `tests/run_all.py`, `tests/legacy/*`.
Changed: `ui/desktop.html` (+3 include lines; renderer colour hook; `J.presentation`; voice and reduced-motion mirror), `jarvis_desktop.py` (import, `approved_interfaces`, Session, `present`/`route_task`, two API hooks, version 0.15.0), `CHANGELOG.md`, this tracker.

### Dependencies, security, limitations
- No new packages and no new paid services. Fonts and Three.js still come from CDNs (see decision 1).
- Security unchanged: the permission overlay is presentation only. Approvals still go through the existing broker (single-use, hash-bound). The overlay disables Approve when strong auth is required, and voice alone is never enough.
- Limitations: streaming (partial) transcripts aren't supported by the current offline Parakeet engine, so 02 needs a decision. Calendar and email aren't connected (09 blocked). Strong auth isn't built (11). Contrast of `--j-text-3` meets 4.5:1 only at ≥12 px on glass; it's reserved for non-essential labels.

### Decisions needing owner approval
1. Bundle the three fonts (OFL) and Three.js r128 (MIT) locally (~1 MB) so the brand renders offline and identically. No visual change.
2. Active-workspace text colour #E6EDF7 (guideline) vs Standby's #E6F6FF (Standby keeps its own either way).
3. 02 core placement when a contextual panel appears: proposed left shift 26vw at 0.82 scale, original geometry.
4. 02 live transcript: show "Listening…" then the final transcript (no extra CPU), or a rolling preview by re-transcribing every ~1 s (extra CPU).
5. Calendar/email source for 09, and Windows Hello for 11.

### Readiness for 02 Activation & Conversation: **READY**, pending decisions 3 and 4
Shell, tokens, contextual panel, status strip, core placement hooks, voice-state mirror, routing and approval gate are in place. Enabling it means adding "conversation" to `approved_interfaces` after implementation and owner sign-off.

## Owner decisions on the foundation (27 Nov, 11:15) → v0.15.1
1. **Offline assets: done.** `ui/vendor/three.min.js` (r128, MIT, unchanged build) and `ui/vendor/fonts/` (Space Grotesk 400/500/600, Plus Jakarta Sans 400/500/600, JetBrains Mono 400/500; latin and latin-ext; @fontsource 5.3.0, OFL; 844 KB total). The CDN is a fallback only if the local Three.js file fails.
   Verified: approved Standby + local fonts == new Standby (styles, geometry, pixels, three sizes). The regression baseline was re-recorded with the real fonts, and the local Three.js renders the original core (THREE r128, no fallback).
2. **Text colour: #E6F6FF** (Standby's white) for active workspaces. It reads almost the same as #E6EDF7 side by side; it keeps continuity with Standby (higher precedence) and has slightly more contrast (16.8 vs 15.8:1 on glass). Quiet labels raised to #7D90A3 (5.3:1 or better, WCAG AA).
3. **Core placement in 02: approved** (left shift, 0.82 scale, original geometry).
4. **Transcript in 02:** "Listening…" while you speak, then the full sentence. No rolling preview.
5. **Email: connect Gmail now**; Outlook and Teams later. Owner asked first whether Outlook classic can be connected:
   Office 16 is installed and `%LOCALAPPDATA%\Microsoft\Outlook` has classic-profile folders (Offline Address Books, RoamCache) plus `NewOutlookMigration`. Classic Outlook can be read locally through its own automation interface (COM, via the already installed comtypes): no password, nothing leaves the PC. The new Outlook has no such interface. Awaiting the owner's confirmation of which Outlook she uses.

## Email & calendar connected (v0.16.0, 27 Nov): functional work (spec 03/05), not a V4 interface
Owner: classic Outlook confirmed; Gmail to read and send ("send if I have to").
- `mail.py`. **Outlook (classic)** through Outlook's own COM automation (comtypes, already installed): inbox, search, read, calendar (DASL filter, locale-independent, recurrences included), save draft, send. No password; works for every account in Outlook.
  **Gmail** over IMAP (folder opened read-only, so reading never marks mail as read) and SMTP, using a Google app password. The password is entered by the owner in Settings → Gmail, tested before saving, stored DPAPI-encrypted for her Windows user in `state\secrets.dat`, never logged, and Disconnect deletes it.
- Tools: `email_inbox`, `email_read`, `calendar_events` (private, output marked untrusted), `email_draft` (Outlook Drafts, scoped), `email_send` (**consequential**: the approval card shows the account, recipients, cc, subject, the first 280 characters and attachments; recipients are validated; attachments must be inside the allowed folders). `check_email` shows real status.
- The log records counts only, never mail content. The prompt treats mail and invites as untrusted and never claims "sent" before OK.
- Registry: "email" and "calendar" removed from not-available; Teams is still disconnected. Communication capabilities in `workspace.py` updated.
- Tests: `tests/test_mail.py` (fake IMAP/SMTP and a fake Outlook object model; the broker holds `email_send` for approval). Full run **24/24 pass**, Standby identical. The Standby check now ignores the closed Settings and history drawers, which aren't part of the screen.
- Not testable here: real Outlook and Gmail. Outlook may show a "program is trying to access email" prompt if the antivirus isn't recognised as up to date.

## Owner test of email (27 Nov, 11:48) → v0.16.1
Outlook classic worked on the real PC (unread list, GitHub notice found). Fixes from her screenshot:
- The answer card overlapped the left standby column when a right panel shifted the centre. Now `.amb` is hidden while an answer is on screen (V4 Standby spec §11: peripheral info fades during conversation).
- "Standby mode" sent him to the floating orb (set_mode 'ambient'). DISMISS now accepts standby phrases → Standby screen and clear panels; set_mode gains 'standby' and ends the conversation after the reply.
- Panels auto-close with the answer: dismiss delay = the answer's reading time (≤ the owner's setting).
- Email panel shown as a list (subject · sender · time).
- Tests: new `tests/test_standby_cmd.py`; full run 25/25, Standby identical.

## V4 interfaces 02–13 built (v0.17.0, 27 Nov): owner said "start building for all"
- `approved_interfaces` = all 12 (conversation … orb). Standby (01) untouched: `tests/standby_regression.py` identical at 3 sizes.
- **Data:** `workspaces_data.py` (psutil system + CPU sampler started at boot, jobs, connections, models, knowledge, 3-day agenda, unread inbox, notes, activity). Real values only; missing → labelled.
- **Engine:** `open_workspace` (dashboard, command, diagnostics, workflow, communication, knowledge), `show_research`, `show_creative` (image paths through the file policy, true size/aspect). `show_briefing` → Dashboard and `show_system` → Diagnostics when approved (legacy panels suppressed, data still returned to the model). Consequential approvals → 11 overlay (`ui.permission`), closed on approve/decline. A new topic closes the open view; end of a turn doesn't. Api: `open_workspace`, `close_workspace`.
- **UI:** `ui/foundation/workspaces.css|js` (JW). Shell = inline time/date/weather row, centred title, status strip, ✕ Close. Core placement: left (03), top-centre (04), small bottom-left (others). Task palettes via `data-j-task`. 02 contextual layout (`data-j-ctx`) when talking with a long reply or panels. Idle auto-close via the dismiss setting (min 30 s).
- Routed tasks alone no longer move the core (only an open workspace does).
- **Tests:** `tests/test_workspaces.py` (every builder, gate, briefing/system hooks, research evidence labels, creative path policy, permission overlay, topic switch); `tests/render_workspaces.py` (26 headless renders at 1380×855, 1920×1080, 1024×640: no JS errors, nothing off-screen). Legacy suites pin `approved_interfaces=[]` to keep covering the panel path. Full run **26/26**.
- Not verifiable here: real Outlook/psutil numbers on her PC, WebView2 file:// images for Creative (allowed folders only).

## v0.17.1 → v0.18.1 (27 Nov): owner testing fixes (summary)
- 0.17.1 forgiving second-chance wake; background answers record their steps. 0.17.2 one voice at a time; approved screenshots reach the model; `view_design` opens PNG/JPG (PDF/AI need pypdfium2); Outlook OLE dates. 0.17.3 Command-Centre layout for 07–10, round corner core, numbered research cards, one-direction carousel, workflow auto-open.
- 0.18.0 02 contextual view (`show_context`), Workflow per Bible p.11, no "Done" panel, "open the command centre / dashboard" → V4 views, briefing from dashboard data. 0.18.1 tools carry their task across the tool thread (context view no longer closed); Command Centre rebuilt to the Bible reference.
- Documents: *Interface Bible — As Built (v0.18.1)* (Claude Doc). Owner then issued the **Approved Panel Inventory 01–10** and **Detailed Panel Content & Behaviour 01–10** (27 Nov).

## Content refinement phase — owner approval (28 Nov 2026, 19:31)
All 7 reported differences approved as requirements, with conditions: keep layouts, core placements, type, colour, spacing, glass, icons;
content/data/behaviour only; Standby unchanged; 11–13 out of scope; keep all working functions. Resolutions:
1 live refresh of visible components only, configurable, with backoff · 2 distinct loading/empty/stale/unavailable/denied/failed, never unknown as zero, show age ·
3 Command Centre System Status = AI / voice / agents & tools / integrations as Available·Degraded·Offline·Unknown from real checks (hardware stays in Resources/Diagnostics) ·
4 Dashboard focus: overdue + due-today confirmed tasks first; ring = today's confirmed list only; suggestions separate and excluded until accepted ·
5 Workflow: dynamic real stages, no fixed count, latest 8 record entries + history · 6 Communication Context replaces the Sending panel; send approval still enforced ·
7 Knowledge: 8 categories via a non-destructive classification layer; original entries, metadata, sources and approval states preserved.
**Order:** shared foundation first → report → each interface only when authorised. Tracker updated throughout.

### Step 1 — shared data refresh & availability-state foundation (v0.19.0, 28 Nov) ✅ built · ⛔ STOP: awaiting authorisation for the first interface
- `datastate.py`: envelope `{feed, state, data, fetched_at, age_s, source, reason, next_s, stale, retry}`; states loading/ready/empty/stale/unavailable/denied/failed.
  Adapters raise `Unavailable` / `Denied` / `Empty`; any other error → `failed`, or `stale` keeping the last valid data with its age. Ready data older than interval × `stale_after` turns stale.
  Exponential backoff (×2 per failure, capped at `max_backoff`); `denied` is never retried automatically or re-prompted, only by the owner's Retry; one fetch in flight per feed (coalesced).
  Polls **only feeds a visible view has asked for**; with nothing visible the scheduler sleeps.
- `CFG["refresh"]` (configurable): telemetry 4 s · tasks 2 s · services 30 s · mail 180 s · calendar 180 s · notes 120 s · memory 120 s · max_backoff 600 s · stale_after 3.
- `feeds_jarvis.py`: real adapters — telemetry (psutil), jobs, approvals, inbox (per-account: unavailable / denied / failed / partial, never counted as zero), agenda (calendar state kept separate from reminders), notes, memory, activity. `VIEW_FEEDS` maps each interface to its feeds.
- Engine/Api: `Engine.feeds` started at boot (idle); `ui.feed(env)` pushes one envelope; `Api.watch_feeds(view, names)` returns cached envelopes at once, `unwatch_feeds`, `refresh_feed` (manual, clears backoff/denied).
- UI (`workspaces.js/.css`): `JW.bind(host, feed, render, {empty})` re-renders **only that panel body** on update — shell, core, other panels and animations untouched; scroll and focused control kept; Retry → `refresh_feed`; closing or switching views unwatches. State visuals use existing tokens only (skeleton lines, muted text, amber stale/denied, red failed).
- **No interface content changed in this step**: nothing binds feeds yet, so behaviour on screen is identical to 0.18.1 until each interface is refined.
- Tests: `tests/test_datastate.py` (states, zero vs unknown, denied hold, stale age, backoff cap, visible-only polling, coalescing, config, inbox per-account truth, engine/Api wiring); `tests/render_feedstates.py` (all six non-ready states render; update touches only its panel; scroll kept; Retry; close unwatches). `run_all` now also runs both render suites. Standby regression identical.
- Not yet: service health checks for Command Centre System Status (resolution 3) are an adapter to add with interface 04; GPU enumeration beyond NVIDIA comes with 07.

### Step 2 — content refinement of interfaces 02–10 (v0.20.0, 28 Nov) ✅ built · owner authorised "Update all the interfaces" (19:41)
Layouts, core placements, type, colour, spacing, glass and icons unchanged; Standby untouched; 11–13 out of scope.
- **Live data:** 03, 04, 07, 08, 09, 10 now open with envelopes from the shared feeds (`open_workspace` primes in parallel, ≤6 s; slow sources show Loading and fill in) and refresh only the bound panel while visible. The spoken summary is built from the same snapshot (`_ws_summary` over envelopes).
- **New feeds** (`feeds_jarvis.py`): focus, schedule, events, agenda (3 days), inbox (ranked), services, connections, models, activity, workflow, memory (classified), telemetry (extended).
- **Rules** (`content.py`, pure + tested): due-date parsing (the "(25 Nov)" added stamp is not a due date); Today's Focus order overdue → due today → soon → later → undated; ring = done today / (done today + overdue + due today), 0/0 = "No tasks due today"; Jarvis suggestions (events ≤75 days away) shown separately, never counted; schedule ongoing-first with real overlaps; mail importance (urgent/dated → possible request → people → automated), reasons labelled as suggestions; upcoming events from the events sheet with countdown; System Status = AI / Voice / Agents & tools / Integrations as Available·Degraded·Offline·Unknown from real outcomes (`Engine.health`: last AI request, TTS, tool failures; wake/mic/ASR loaded); research evidence per claim (verified needs two linked sources or an official primary source; no source → unverified; category = weakest material state); 8 knowledge categories via read-only `classify()` (stored entries, metadata, sources, approval states untouched).
- **02:** facts capped at 5 with "Sources disagree"; Recommendations; 1–3 tappable follow-ups; sources with publisher/date.
- **03:** greeting line with open/done/overdue/due-today; Focus with state badges; Schedule (today, ongoing first, clashes); Unread top 3 with reasons + per-account state; Upcoming events top 3 with countdown; Working on top 3 with latest step.
- **04:** System Status service slots replace the hardware gauges; Active Agents (≤3, latest step, elapsed); Resources CPU/RAM/GPU/Disk + graph; counts from jobs/approvals feeds (— when unknown); Activity latest 5 with failures marked; Apps/Models live; Memory & Workflows link to their views; Approvals ≤3, soonest-expiring first, Review.
- **05:** question/objective/deliverable/status header; findings as claims with linked source numbers and per-claim evidence; sources with publisher, date ("publication date not shown") and type; insights marked evidence vs interpretation; optional Timeline, Statistics, Competitors, Trends, Opportunities, Recommendations only when sent.
- **06:** File information (pixels, ratio, orientation, type, KB, colour mode, dpi or "dpi not stored", modified); numbered notes ↔ pins highlight each other, unpinned notes say so; What works / Required fixes (blocking first) / Proofreading (uncertain → "Check by eye") / Brand consistency (match / off-brand / not checked) / Recommendations; several images in a review → one comparison task (differences, per-version strengths/weaknesses); suggest mode (brief, directions, copy drafts); generate mode shows "No image-generation service is connected" and keeps the brief (connecting one needs owner approval).
- **07:** CPU model, GHz, physical cores/threads; RAM used/available; every display adapter Windows reports (NVIDIA utilisation when nvidia-smi exists, else "utilisation not reported"); drives sorted, denied/offline distinct, ≥90% highlighted; top 5 programs with PID and real CPU % (— on first sight); network adapter state; observed findings (sustained CPU ≥85 % for 30 s, RAM ≥90 %, drive ≥90 %, battery ≤20 % unplugged) labelled as symptoms, not causes.
- **08:** stages = the task's real steps (no fixed count, nothing discarded) + "In progress" or "Your approval" (blocked, Review); record newest first, latest 8 + "Show all"; deliverables only with verified paths; selection kept across live updates; voice-only controls stated.
- **09:** Communication Context replaces the Sending panel (select an email or meeting → details + Summarise / Draft a reply / Help me prepare; sending still needs the approval window); 4 items a day + "more"; clashes; summary counts with "—" for unknown and "partial"; unread up to 6 with reasons and account; "May need a reply · suggestion".
- **10:** eight categories with counts (empty ones dimmed); selected category up to 5 with source / learned / approved and Remove; review queue oldest first, up to 4, with category, origin, proposed date, new vs update; saved workflows with triggers, inputs, steps, approval points; sources up to 5; locked memory shows counts only.
- **Tests:** `tests/test_content.py` (new), `test_workspaces.py` extended (feeds per view, unknown ≠ 0, service states, evidence downgrade, compare merge, generate unavailable, dynamic stages); `render_workspaces.py` uses feed-shaped payloads.
- **Not built / needs the owner:** image generation provider; pypdfium2 for PDF/AI; live streaming transcript (owner chose sentence-at-once); Teams/Adobe; workflow pause/resume buttons (backend has voice stop only); Ctrl+Alt+2 / tray still open the old command layout.

## Image generation (v0.21.0, 7 Dec 2026) ✅ built · owner chose "the OpenAI API, fully automatic" (23:30)
Options weighed with the owner (7 Dec): ChatGPT Plus doesn't include the API; automating the ChatGPT website breaks OpenAI's terms ("automatically or programmatically extract … Output") and risks her account, so declined; no official ChatGPT MCP exists (community servers still need an API key); Gemini API has no free image tier; local generation ruled out by her laptop (RTX 3050 Laptop, 4 GB VRAM, RAM ~87 % in use). Claude itself has no image generation.
- **`imagegen.py`:** OpenAI Images API (`gpt-image-2.6-flare` by default, configurable in `config.json → image_gen.model`), stdlib HTTP only (no new dependency). Formats: square 1024², portrait 1024×1280, story 1008×1792, landscape 1536×1024, banner 1792×1008, OG 1536×800 (all within OpenAI's size rules). Qualities low/medium/high/xhigh/max.
- **Cost:** estimate = published output-token budget × area × $30/1M + prompt text; the ledger records the **actual** cost from the API's usage report when given. Low ≈ $0.006, high ≈ $0.053, max ≈ $0.21 per square image.
- **Owner control:** `generate_image` is CONSEQUENTIAL. Every image shows the approval card with the full prompt sent to OpenAI, size, quality, estimated cost and this month's spend vs the cap. **Monthly cap** (Settings: $2 / $5 / $10 / $20, default $5) is checked on the card and again before sending. Drafts default to low; xhigh/max only when she asks.
- **Security (spec 04):** key pasted by the owner in Settings → Image generation; checked free (GET /models) before it's stored DPAPI-encrypted in `state/secrets.dat`; never logged; Disconnect deletes it. Only the prompt leaves the PC (OpenAI: not used for training, kept ≤30 days for abuse monitoring). Ledger and log hold counts and money only, no prompts.
- **Output:** `designs/generated/<event>/vN.png` + `vN.json` (prompt, model, quality, size, cost, actual/estimate, date). Shown on Creative (06) in generate mode: the image, Generation panel (settings, this image's cost, month spend, folder) and Versions. Layout and styling unchanged. Errors are explained (bad key, out of credit, organisation verification, content refusal, rate limit).
- **Tests:** `tests/test_imagegen.py` (estimates, size rules, cap, ledger month reset, request shape, error wording without the key, versions, approval-card text); `test_workspaces.py` (connected → saved, costed, shown; no key → refused); `render_workspaces.py` adds the generated-image screen.
- **Owner to do:** create an OpenAI platform account, add credit (min $5), optionally set OpenAI's own usage limit, create a key and paste it into Settings. OpenAI may ask her to verify the organisation before image models work.
- **Fix (8 Dec):** Settings forms marked hidden were still shown (`.row` display overrode `[hidden]`), e.g. the Gmail sign-in form while connected; `.pop [hidden]` now hides them.
- **Not built yet:** editing with a reference image; Photoshop/Illustrator connection (Gate 3).

## Running cost (v0.22.0, 8 Dec 2026) ✅ built · owner approved ("proceed", 00:37)
Context: Anthropic balance hit $0 on 8 Dec (≈$13.50 in 30 days, almost all Sonnet 5.5 tokens, $0.20 web search). Owner topped up $20 (+18 % GST = $23.60, paid by the owner). Her Claude subscription can't power Jarvis: Anthropic doesn't allow claude.ai login in apps built on the SDK unless approved; API key only.
- **Model routing** (`pick_model`): Claude Haiku 5.5 for short simple turns (≤18 words, no heavy keywords, no attachments, not a background job); Sonnet 5.5 otherwise. Configurable via `config.json → models` (`routing: false` = Sonnet always).
- **Prompt caching** (`_cached`): cache breakpoints on the static system prompt (personality + voice rules; memories sent as a separate uncached block), the last custom tool, and the newest message (so multi-step tool turns reuse the prefix). ≤4 breakpoints; history itself never modified.
- **Usage record:** `Engine.usage_log` keeps token counts per request (model, input, cache read/write, output), no text, for checking savings.
- **Tests:** `tests/test_cost.py`. **Check after a week:** compare the console's daily cost with the ~$0.45/day baseline.

## Stale screen after updates (v0.22.1, 8 Dec 2026) ✅ fixed
Owner's Settings (on v0.21.0 Python) showed the pre-0.21 desktop.html although the file on disk was new. pywebview disables browser accelerator keys outside debug, so F5/Ctrl+F5 can't refresh. Fix: `desktop.html` carries `window.JARVIS_UI` (kept equal to VERSION by `test_cost.py`); on the main window's `loaded` event the engine compares it with the mark in the file on disk and calls `location.reload()` once if they differ (logged; a second mismatch is logged, not looped).

## Google Sheets (v0.23.0, 9 Dec 2026) ✅ built · owner asked (21:04): content calendar, event briefs, creative briefs; read and write; personal Google account
- **Access model:** Google Cloud service account ("robot"): sees ONLY sheets the owner shares with its email (Viewer/Editor). Chosen over OAuth sign-in, which would expose every sheet in her Drive. Scopes: spreadsheets + drive.readonly (Drive lists only files shared with it).
- **`sheets.py`:** google-auth for the token (auto-installed via OPTIONAL_PACKAGES; added to requirements), REST via requests. list / resolve (link, id or name; ambiguous → names listed) / tabs / read / append / update. Reads trimmed to 200 rows × 26 columns, 300 chars a cell, numbered rows. Writes ≤60 cells per action; cells starting "=" forced to text (no formula injection, e.g. IMPORTXML exfiltration). Friendly errors (not shared → the robot address; API not enabled; bad key; rate limit).
- **Tools:** `sheets_list`, `sheet_read` (private, untrusted output), `sheet_add_rows`, `sheet_update` (CONSEQUENTIAL). Approval card shows header-labelled rows or each cell's before → after (read live); nothing is written before approval. Log holds counts only.
- **Key:** owner picks the JSON key in Settings (file dialog); checked against Google, stored DPAPI-encrypted (`google_service_account` in secrets.dat); "Delete the downloaded key file" sends the download to the Recycle Bin; Disconnect deletes the stored key (advice: also delete the key in Google Cloud).
- **Tests:** `tests/test_sheets.py` (35/35 suites pass).
- **Owner to do:** Google Cloud project → enable Google Sheets API and Google Drive API → service account → JSON key → Jarvis Settings → share the sheets with the robot address.

## Google Sheets: sign-in + per-sheet access (v0.24.0, 9 Dec 2026) ✅ built · owner chose (21:30): sign in as her, and she sets which sheets he may read or edit
- **Why the change:** robot accounts can't create files in a personal Drive (no storage quota) and miss new sheets until shared; the owner wants automation. Google-level access is now her account; **Jarvis-level access** is her per-sheet list.
- **Sign-in:** OAuth desktop client (her Google Cloud project; consent screen set to *In production* so the sign-in doesn't expire after 7 days; unverified-app warning clicked through once). `google-auth-oauthlib` InstalledAppFlow on a random localhost port, offline access. Scopes: spreadsheets + drive.metadata.readonly (names only, to find sheets). Client file and refresh token DPAPI-encrypted (`google_oauth_client`, `google_oauth`). Sign out revokes the token with Google and deletes it.
- **Access list** (`config.json → sheets_access`: id → name, level): **edit / read / off**; unlisted = **ask**. Enforced in Jarvis before any read or write: `sheet_read` needs read/edit; `sheet_add_rows` / `sheet_update` need edit; off blocks everything. Settings lists her 25 most recent sheets plus every listed one with a 4-way control (her click = her decision, no card). By voice: `sheet_access` (CONSEQUENTIAL card "Let Jarvis READ/EDIT …", "Turn OFF …").
- **New sheets:** `sheet_create` (CONSEQUENTIAL card with title, tabs, columns); sheets he creates are set to Edit.
- **Fix 0.24.1:** Sign in raised NameError (`webview` is imported inside main(), not at module level) so nothing happened; `_pick_json` imports it locally and drops the main window's always-on-top while the picker and the browser sign-in are open. `test_sheets.py` now drives Api.sign_in_sheets end to end; pyflakes run for undefined names.
- **Robot key** still accepted if present (Sign in replaces it). **Tests:** `test_sheets.py` extended (gating, access card and persistence, Off, list groups, create, client-file check); 35/35 suites pass.

## Conversation flow (v0.25.0, 9 Dec 2026) ✅ fixed · owner (22:24): no "it'll take a while" every time; "hello … 5–10 s gap … ma'am"
- **Background line:** `respond_job` waits `background_after` (25 s, config) instead of 10 s; log showed jobs finishing 2–16 s after being sent to the background. The long BACKGROUND_MSG is replaced by short rotating acks (`background_ack`). Completion speaks just the answer unless the job ran > 2 min.
- **Mid-reply silence:** root cause: `speech_parts` sent the first sentence alone and the rest as one ≤900-char block (2 workers); edge-tts plus the film filter (Python per-sample loop when scipy is absent) took seconds for that block, so playback starved after the first sentence. Now: short opener merged with the next sentence when < 130 chars; parts capped 170 / 300 / 450 / 520 chars; up to 4 synthesised in parallel; one-pole high-pass fallback vectorised (moving-average subtraction). Simulation in `tests/test_speech_flow.py`: old split stalls > 3 s on a slow connection, new < 0.3 s.
- **Measured from now:** log line `speech: N part(s), first audio X s, silence waiting for the voice mid-reply Y s`.
- Still to watch: model response time (9–14 s on 9 Dec, Sonnet); quick turns now go to Haiku and prompts are cached (v0.22), so check the log after a day of use.

## Wake by name "J" + panel discipline (v0.26.0, 9 Dec 2026) ✅ built · owner (22:40)
- **Evidence:** log 22:24–22:29 shows "Hey Jarvis" near-misses at 0.16–0.19 (threshold 0.25) and a second-chance transcript "Hayes Edgars?" rejected: the openWakeWord model scores her voice low at times. Owner wants to call him "J".
- **Spoken wake** (`SpokenWake`, `name_wake`, config `spoken_wake`, default on): while idle, VAD-bounded bursts of 0.3–7 s (0.5 s quiet ends one; longer talk is skipped until a pause) are transcribed locally (Parakeet) and matched at the start: (hey|hi|ok|okay|hello|yo)? + j/jay/jae/jey/jarvis. A bare "J…" counts only when followed by a pause or a request/question opener. A request said with the name goes straight into the conversation (`conversation(first_text=…)`). Non-matching transcripts aren't logged or saved; log records only "wake by name". openWakeWord path unchanged.
- **Panels:** `list_capabilities` returns data only unless `full_table`; prompt says at most one panel. `_place`: info/research panels carry the request number (`_turn`, bumped in `route_task`); a new request's panel closes earlier requests' unpinned info/research panels.
- **Tests:** `test_name_wake.py`, `test_panel_turns.py` (38/38 suites pass).
- **Open:** owner isn't happy with the overall UI and panel layout; specifics requested (preserve-the-design condition from 28 Nov applies until she approves a change).

## Research depth + keep work until "standby" (v0.27.0, 9 Dec 2026) ✅ built · owner (23:04)
- **Why research was shallow:** web_search was capped at 8 uses per request, there was no page reader, and no depth guidance, so her term-paper research needed a second "deeper" request.
- **Now:** `research_depth()` (quick / standard / deep from the request; deep cues: term paper, essay, thesis, report, strategy, analysis, deck, in-depth, thorough…), `DEPTH` budgets (search 5 / 12 / 30; web_fetch 0 / 6 / 16 with max_content_tokens 12 000), `DEEP_GUIDE` / `STANDARD_GUIDE` appended to the system prompt for that request, tool loop up to 24 steps for deep work, "Read a source: …" workflow steps. If the organisation has web_fetch off, Jarvis falls back to search only (`_FETCH_OFF`).
- **Standby:** `standby(explicit=False)`; config `keep_until_standby` (default on). After silence the UI holds (`J.hold`): reply, panels and the workspace stay, session task kept. Only "standby" (DISMISS with stand-by, or set_mode standby) clears and ends the task. Ambient Standby itself unchanged (regression passes).
- **Research view:** right/left column panels `flex:none` (scroll the column instead of squeezing panels); insights as a two-row grid. Layout otherwise unchanged.
- **Open:** owner says the UI lacks the "AI assistant / Iron Man" feel; visual direction to be proposed for approval before any redesign.
- Tests: `test_research_depth.py`; `test_foundation.py` updated (39/39 pass).

## Name back to "Jarvis" (v0.27.1, 9 Dec 2026) ✅ · owner (23:43): "Change J to jarvis"
- `NAME_WAKE` / `WAKE_STRIP` accept only "jarvis"; the spoken-wake path (local transcription of short bursts) stays as a backup to openWakeWord. `test_name_wake.py` updated: "J", "Hey J", "Jay, …" no longer wake.

## Master Capability Audit (baseline v0.27.1, 9–10 Dec 2026) ✅ audit complete · ⏸ awaiting owner approval before any fix or new capability
Owner brief: "Master Capability Audit, Functional Validation & Gap Analysis". No code changed during the audit.
- **Deliverables:** `docs/JARVIS_UAT_Audit_Workbook.xlsx`: Dashboard (live formulas), A Capability Registry (121 capabilities), B Automated Test Report, C Manual UAT (166 cases incl. 7 end-to-end scenarios), D Defect Register, E Enhancement Roadmap, Fixtures & Setup. Disposable fixtures are in `uat_fixtures/`, to be copied to `D:\JARVIS_UAT`. The audit suite is `tests/uat_audit/audit_suite.py`; it runs only in a `JARVIS_UAT` directory, with all state redirected.
- **Capability status:**
  - 51 verified operational
  - 40 implemented but not verified
  - 17 partial
  - 2 defective
  - 1 blocked
  - 10 not implemented
- **Automated tests (simulated):**
  - Regression suites: 39 total. 38 passed on the first run. `test_amb2` failed once at 23:55 IST because of a midnight label bug (DEF-012) and passed on re-run at 00:03.
  - Audit checks: 22 of 23 passed. AT-FILE-04 failed (DEF-003).
- **Live evidence:**
  - 231 tasks in the owner's DB, 222 completed.
  - 13 consequential actions, all approved through the overlay first.
  - Secrets scan of the log and config: clean.
- **Never used live yet:**
  - Image generation
  - All Sheets reads and writes
  - Document creation
  - File copy, move, zip and recycle
  - Volume, brightness and power
  - Email sending
  - Workflows
- **Defects:**
  - No P0.
  - P1: DEF-001 wake misses (24 wakes vs 30 near-misses); DEF-002 Windows Application Control blocks lxml (Word read failed live; Word and PowerPoint creation suspected); DEF-004 log stores the owner's words verbatim (owner decision).
  - P2: DEF-003 copy/move into a new folder makes a file; DEF-005 pypdfium2 missing; DEF-006 latency (median 9.3 s pre-0.22); DEF-007 OAuth Testing expiry about 16 Dec; DEF-008 Sheets writes not read back; DEF-014 analytics maths not calculated.
  - P3: DEF-009 Ctrl+Alt+2/tray old layout; DEF-010 open_app Start-menu only; DEF-011 reminders need Jarvis running; DEF-012 midnight label; DEF-013 memory correction matching; DEF-015 savings unmeasured.
- **Next:** owner runs manual UAT (P0 safety cases first) and sends back the workbook plus jarvis.log. Then roadmap Phase 1 fixes, **only after owner approval**.

## Phase 1 defect resolution (v0.28.0, 10 Dec 2026) ✅ built · owner brief "Audit Review & Phase 1 Defect Resolution" · ⏸ stop: awaiting approval before any capability expansion
Owner accepted the audit as baseline; approved Option A for logs and installing pypdfium2. Backup: `backups\2026-12-10_pre-0.28.0` (code, config, voice_stats). UI unchanged except two Settings rows (log privacy) and the Sheets expiry text; Ambient Standby pixel-identical (regression pass).
- **DEF-002 Word/PowerPoint.** Root cause: python-docx/pptx need lxml's compiled module, blocked by Windows Application Control (security left unchanged). Fix: `officefiles.py`, a standard-library reader and writer built on Word/PowerPoint templates (`templates/`). It's used when python-docx/pptx can't load; every file is reopened and its title, headings and slides checked. The knowledge base and read_file now read .docx/.pptx without lxml.
- **DEF-003 copy/move.** Root cause: one item copied to a destination that didn't exist yet was treated as a file name. Fix: `plan_destination` with an explicit `dest_type` (folder/file). An unclear new name means Jarvis asks first and nothing changes. A new folder is only created when asked for or implied (several items, a trailing slash). Undo removes a folder it created. A same-extension new name (v2.png → final.png) counts as a file. The approval card says "into new folder …".
- **DEF-004 log privacy (Option A).**
  - `privacy.py`: routine logs keep word counts, not text, for everything heard, replies, ignored talk, background jobs, corrections, training and second-chance wakes.
  - Task records keep "ok (N chars)" instead of 500 characters of output. Audit details keep identifiers only (free text becomes word counts). Free-text targets (recall/forget/kb_search…) are reduced to word counts. Errors are sanitised (emails, keys, long quotes).
  - Settings → Debug transcripts Off/1h/24h writes to a separate `debug_transcripts.log`, deleted after 3 days, and switches itself off.
  - Settings → Old logs → Remove text… (press twice) is a cleanup proposal and has not been run. It redacts old conversation lines, sends the originals to the Recycle Bin, and blanks old task results and audit details after a database copy goes to the Recycle Bin.
  - Live on her PC: the 24 lines written by v0.28 contain no text; 771 older lines in jarvis.log still do.
  - Not changed (owner decisions, DEF-016/017): problem reports (owner-triggered) and voice-sample text labels (owner-approved setting).
- **DEF-005 PDF/Illustrator.** pypdfium2 is added to the auto-installed packages and requirements. Page choice is checked against the page count. A .ai file renders only if saved with PDF compatibility (that's the PDF copy, not native layers). Blocked or missing renderer and PSD are refused with clear messages.
- **DEF-008 Sheets.**
  - After each approved write, the range is read back and compared: tab, cells, partial or mismatched writes. Dates and numbers Google converts are accepted and reported.
  - Identical rows already at the end aren't added again. A lost reply is checked before anything is resent.
  - Permissions and approval cards are unchanged.
- **DEF-014 analytics.**
  - `analytics.py` plus the `analyze_data` tool calculate totals, averages, rates (from totals), % change, period and older-file comparison, and rankings in code. Blanks, invalid values, zero denominators and spelling variants are reported.
  - The prompt now requires analyze_data for every report figure.
- **DEF-001 wake / DEF-006 speed: measure first, no tuning.**
  - Numbers-only counters: model/name/clap/second-chance wakes, near-misses, name checks and time, woke-but-nothing-asked, wake-model ms per frame, idle CPU.
  - Per-turn "turn timing" line: recognise / AI / tools / first voice part / first audible / total.
  - Pre-0.28 data: 9 Dec median 12.4 s to first audio (routing/caching didn't fix it). First live 0.28 turn: AI 7.1 s across 2 calls, tools 4.8 s (open_workspace), first audible 6.6 s.
  - Wake threshold left at 0.25. An adaptive threshold or a custom wake model will be evaluated only after a day of data, because either could raise false wakes.
- **DEF-007 Google sign-in: plan only, nothing changed at Google.**
  - Settings shows when the Testing-mode sign-in ends.
  - Findings: the app is External + Testing, so sign-ins end after 7 days. Scopes: spreadsheets (sensitive) and drive.metadata.readonly (restricted). Personal-use apps (<100 users) can be In production without verification, behind the "unverified app" warning. Recent reports say Publish needs the branding fields (homepage, privacy policy). Publishing doesn't revive an expired token, so sign in again afterwards.
  - **Recommended:** (1) add the privacy page on her portfolio and the branding fields; (2) Publish → In production; (3) sign in again once.
  - Alternatives:
    - Drop drive.metadata.readonly. That needs no restricted scope, but she'd paste sheet links instead of Jarvis listing sheets.
    - Service account. It never expires and only sees sheets shared with it, but it can't create sheets in her Drive.
  - All of these need her approval.
- **Windows self-check:** `selfcheck_jarvis.bat` checks DEF-002/003/004/005/014 and the perf numbers on her PC with test files in `D:\JARVIS_UAT\selfcheck`. It writes `state\selfcheck\report.json` (no text). Status: waiting for her to run it (her Explorer window was minimised, so it couldn't be started remotely).
- **Tests:**
  - Regression: 40/40 suites, including the new `tests/test_phase1.py`, standby pixel regression and 32 workspace renders.
  - Audit suite: 23/23 (AT-FILE-04 re-run passes).
  - LibreOffice opened the built-in Word and PowerPoint files.
- **Found, not fixed (outside scope):** DEF-018, a possible microphone-off match inside a 16-word request (owner to confirm). DEF-012 midnight label is still open.
- **Workbook** `docs\JARVIS_UAT_Audit_Workbook.xlsx` updated in place (IDs and 9 Dec results kept):
  - Registry status v0.28 next to the v0.27.1 status.
  - Build column in the automated report.
  - Phase 1 columns in the defect register.
  - 11 regression UAT cases (UAT-REG-001..011), plus a run order (12 steps) and cost/access tags on every case.
  - Roadmap status.
  - Dashboard sequence and Phase 1 tables.
  - Log sharing replaced by the numbers-only self-check report.

## Windows self-check results + v0.28.1 (10 Dec 2026, evening) ⏸ next: owner's manual UAT; no capability expansion
- **Self-check on her PC: 7/7 PASS** (21:13, Python 3.12.10, Windows 11), recorded in the workbook as **Live**.
  - DEF-002: Word was read without lxml.
  - DEF-002: Word and PowerPoint were created and reopened. I opened the files independently here and they're valid. lxml loaded on that day, so python-docx/pptx did the writing; the built-in fallback is covered by the new SC-DEF002-BUILTIN check.
  - DEF-005: PDF pages 1 and 3 rendered; page 7 of 3 was reported; a PDF-compatible .ai rendered.
  - DEF-003: an unclear destination asked first; a new folder, a collision and move+undo all worked.
  - DEF-014: fixture figures exact.
  - DEF-004: 0 text lines since v0.28; 771 old lines remain.
- **Closed (verified on PC):** DEF-002, DEF-003, DEF-005, DEF-014. DEF-004 is closed for logs; the old-log cleanup awaits her decision.
- **Still needing manual or live verification:**
  - DEF-008 (Sheets read-back, needs her UAT sheet).
  - DEF-016/017 (v0.28.1, self-check re-run).
  - Voice paths for all of the fixes.
- **DEF-016/017 (authorised by owner).** Problem reports keep word counts per turn and a scrubbed log tail, with full text only while debug transcripts are on. New recordings get no transcript label; numeric score labels are kept. The Settings → Old logs cleanup now also covers old problem reports and old recording labels, with originals sent to the Recycle Bin (it still hasn't been run).
- **DEF-018 investigated.** "heard (owner)" is logged inside respond(), which the voice mute branch never reaches, so the 10 Dec 18:31 mute came from the mic button or the tray. A latent issue is reproduced: the mute phrase is matched anywhere in a sentence. v0.28.1 logs the control used ("microphone off (by mic button)") and counts voice mutes. **Proposed fix, not applied:** voice mute only when the phrase is the whole request, and a clearer mic-button tooltip.
- **DEF-001 wake (measuring).**
  - Last 7 days: 3 model wakes vs 6 near-misses, and 0 wakes from 11 spoken-name checks (0.24 s each). The wake model costs 4.3 ms per frame; idle CPU was 3.9–17.9% (2 samples).
  - v0.28.1 counts why a name check didn't wake: nothing recognised / no name / name not first / sound-alike first or later. Numbers only.
  - Decide threshold, adaptive or custom-model changes after about a day of data.
- **DEF-006 speed (measuring).**
  - The 7-day median to first audio is 11.2 s.
  - The one timed 0.28 turn: AI 7.1 s over 2 calls, plus open_workspace 4.8 s. open_workspace waits up to 6 s for live feeds (Outlook etc.) before answering.
  - v0.28.1 logs each AI call (quick/main + seconds), each tool's seconds, and any feed slower than 1 s.
  - Candidate fix for later approval: open the view with cached data at once and answer from it, instead of waiting for slow feeds.
- **DEF-007:** `docs/GOOGLE_SIGNIN_PLAN.md`. Recommended: privacy page + branding → Publish (personal use, under 100 users, no verification, unverified-app warning) → sign in once more. Options B/C/D are listed with pros and cons. Nothing changed at Google.
- **Fixtures:**
  - `D:\jarvis\uat_fixtures` has all 10 files.
  - `UAT_analytics_Nov2026.csv` was copied into `D:\jarvis\data` (a new file, nothing overwritten).
  - `D:\JARVIS_UAT` exists (made by the self-check). The test files still need copying there by the owner: folder access wasn't granted to this session, because the dialog timed out.
  - The UAT Content Calendar sheet still needs creating (owner, Google).
- **Tests:** 40/40 suites (test_phaseA/test_desktop updated for the privacy change and the mic source) and 23/23 audit checks.
- **Backups:** `backups\2026-12-10_pre-0.28.1`.

## v0.28.2: owner decisions applied (10 Dec 2026, late) ⏸ next: owner re-runs self-check, then the manual UAT sequence; no capability expansion
- **DEF-018 fixed (approved).**
  - `command_rx()`: consequential voice commands act only when the command IS the whole request. An optional "Jarvis/please/now/for now…" around it is allowed.
  - Applied to: microphone off, emergency stop, resume, cancel background tasks, delete voice recordings, and switching speech models. Delete now goes to the Recycle Bin.
  - New "stop speaking / be quiet / quiet" only silences his voice: no mute, no task cancel, no standby.
  - Standby was already whole-request (DISMISS). Approval yes/no was already whole-request.
  - All 6 of her phrases route correctly, plus 14 more (tests + SC-DEF018-CMD).
  - Command audit: also fixed EMERGENCY (e.g. "why did you stop everything" halted actions), RESUME ("resume writing the report"), delete_samples ("delete my recordings from yesterday's call" deleted voice samples!), jobs_cancel and the speech-model switches. All panel/view commands were already anchored; they're UI-only.
- **Voice recordings (approved).**
  - Off by default (`keep_voice_samples` false; a one-time `privacy_rev` migration switches her config off).
  - Recordings are only kept during an explicit **Voice recording session** (Settings, 1h/24h, expires itself), for 7 days, then they go to the Recycle Bin.
  - Settings → Saved recordings shows count and size, with Open (Explorer, to inspect) and Remove… (Recycle Bin).
  - Numbers-only wake and speed measurements continue. Voice training (explicit) is unchanged.
- **Cleanup prepared, not run (approved to prepare).**
  - `privacy.cleanup_scope` and Settings → Old logs → Clean up… show the scope first. The self-check writes `state\selfcheck\cleanup_scope.json` (file names and counts only).
  - Scope: conversation lines in jarvis.log*; problem-report text and clips; everyday voice clips and their text labels; debug transcripts; free text in old task/audit rows.
  - Old task/audit rows are sanitised, not blanked: timestamps, tool, status, role and durations are kept; text becomes word counts.
  - Kept: technical log lines, error stats, voice_stats numbers, memories (knowledge.db), workflows, config, preferences, speech corrections, voice-training recordings, reminders.
  - Everything removed goes to the Recycle Bin. Nothing is permanently deleted.
- **DEF-006 evaluation.**
  - Ordinary answers fetch no live data: the prompt context is memories only, and Outlook is read only by Dashboard/Communication views and email/calendar tools.
  - The slow 18:30 turn was the AI choosing open_workspace → Command Centre, which waits up to 6 s for its own system feeds (services, telemetry…).
  - No change yet. Waiting for slow-feed log lines before proposing "open views from cache, fill in later".
- **DEF-007 revised.** `docs/GOOGLE_SIGNIN_PLAN.md` now recommends a **new Personal mode project**: only her account can authorise; no 7-day expiry; no verification, unverified warning, branding or public privacy page; same minimum scopes. The existing sign-in code accepts a Desktop client JSON.
  - Migration: new project + Desktop client → Sign out (revoke old) → Sign in → `google_oauth_testing: false`.
  - Awaiting approval. Nothing has been created, published or revoked.
- **Tests:** 40/40 suites, 23/23 audit checks. The self-check now has 12 checks (3 new: SC-DEF018-CMD, SC-REC-OFF, SC-CLEANUP-SCOPE).
- **Backup:** `backups\2026-12-10_pre-0.28.2`.

## v0.29.1: UI/UX refinement & adaptive experience (11 Dec 2026) ⏸ next: owner visual check (nothing marked visually verified)

Brief: "Additional UI/UX Refinement and Adaptive Experience Requirements" (owner, 11 Dec 20:57).
- **Source of truth:** *Design & Implementation Bible V4*. Checked: shared design system p.18, shared active shell, interfaces 06, 08 and 10, and the approved tokens.
- **Preserved and not touched:** Standby (pixel regression passes), the orb renderer and geometry, the palette, type, icons, shell header, action bar and status.
- **Method:** before any change, every workspace was rendered at 1380×855, 1920×1080 and 1024×640 from fixtures shaped like the real v0.29 data. Defects were read off the screenshots. Shared infrastructure was fixed first, then each workspace. Everything was re-rendered after (41 screens).
- **Status:** every item below is *Implemented / screenshot-checked by me*. **Manual visual verification by the owner is required for all of them.** Rendering uses headless Chrome, not WebView2 at Windows display scaling.

**UI/UX issue inventory**

| ID | Component | Current (before) | Expected (Bible / brief) | Root cause | Correction | Validation |
|---|---|---|---|---|---|---|
| UX-01 | Shared layout: core placement | 1024×640 Diagnostics: centred core took ~40 % of the height, panels cut under the action bar | Reserved areas; adapt to available space | Core position chosen by view type only (`PLACE` map) | `placeFor()`: a centred core moves to the corner when the window is short (<760 px) or narrow (<1100 px); re-evaluated on resize | diagnostics/knowledge/communication 1024×640 renders |
| UX-02 | Shared layout: stacked content | Workflow stage row squashed to 12 px; Knowledge / Communication panels shrunk to headers on small windows | Content-driven heights, stable scrolling | Feed wrappers are `display:contents`, so their children were shrinkable flex items; narrow grids sized rows to 0 because columns were inner scrollers | Fed content doesn't shrink; on narrow / short windows columns size to content and the whole view scrolls | workflow/knowledge 1024×640 renders |
| UX-03 | Creative, narrow window | At ≤1100 px the left column (file details, **notes**, image request) was hidden: inaccessible | No inaccessible content | `display:none` on the first column | Left column stacks above the right column beside the artwork | creative 1024×640 render |
| UX-04 | Conversation | Long answers faded out at the bottom | Remove fades over readable text | `mask-image` gradient on `.reply.more` | Removed; the answer scrolls with the dark scrollbar | conversation render |
| UX-05 | Review notes | Number tags drawn as wide ellipses | One round marker number | The grid placed the badge in the tag's column and stretched it | Fixed 22 px tag column; everything else in column 2 | creative renders |
| UX-06 | Creative review findings | "What works" twice; separate "Recommended direction" and "Recommendations"; everything open at once | Consolidated; expandable categories | Built-in categories and free-form sections both rendered; no disclosure primitive | Shared `panel({collapse})` primitive (keyboard toggle, remembers state across refreshes). Open: Required fixes, Recommendation, Proofreading. Collapsible: Brand consistency, Approved rules applied, Confirmed issues, Unverified, What works, sections. Duplicate titles merged; one recommendation panel | creative/review_pdf renders |
| UX-07 | Creative: PDF document | Per-page file details repeated three times | Compact metadata | Per-image loop | One "Document" line (name, pages, size, ratio, text layer); thumbnails show "n notes"; image-only notice collapsible | review_pdf render |
| UX-08 | Creative: artwork controls | Zoom / markers buttons floated far below the art | Controls with the artwork | Appended after a flex-grow preview | Placed directly above the artwork, right-aligned | creative render |
| UX-09 | Creative: suggestions | Long text-only list of directions | Concept cards, swatches, layout sketch, brief on selection | Directions rendered as rows | Direction cards: colour swatches only from colours named in the direction; a layout sketch only from positions the text states (nothing invented); "Details" expander; "Brief me on this one". Cards sit side by side when there is room; the brief moves beside the title | suggest render |
| UX-10 | Creative: image generation | Request details in a side list; the art area said "Generated artwork ✓ waiting…" with a check icon | Dedicated preview with clear states | Request rendered as a side panel; generic empty state | Preview frame at the real output ratio shows the state (awaiting approval / generating / failed / rejected / expired …) with its own icon and colour. Request record (provider, size, cost, times, editable copy-ready prompt) beside it. No placeholder art; no stray "Review" panel | generate_request render |
| UX-11 | Workflow timeline | Equal oversized cards; connector line drawn through the stage names | Scalable connected stage timeline | Grid of large buttons with one full-width line behind them | Compact nodes on a connector (line segments between nodes, green when done), labels below, horizontal scroll, ←/→ keys | workflow renders (3 sizes) |
| UX-12 | Workflow details | Stage detail mixed tool calls into one sentence; stop/cancel hints shown even when finished | Stages separate from tool actions; no cancel hints for completed runs | One `detail` string | Stage summary ("4 actions: 3 done, 1 not done. Recovered …") + collapsible "Tool actions" list (opens itself when something failed); cancel hint only while running / waiting; earlier runs listed and reopenable | workflow render |
| UX-13 | Knowledge | Pending capped at 4, category list at 5; no search; no revision comparison | Complete access, search, filters, side-by-side revisions | Hard slices; no version data in the feed | All pending (search + category filter, state kept across refreshes), Edit beside Keep/Reject; proposals that change an approved memory show **Now vs Proposed** side by side; approved entries with history show a revision comparison; category search | knowledge renders |
| UX-14 | Knowledge: redundant panels | `review_memory` opened a floating memory panel on top of the Knowledge view | Use the dedicated workspace | Always placed a floating panel | Opens the Knowledge & Learning Centre when that view is approved (profile review keeps its focused panel) | code path |
| UX-15 | Panel lifecycle | Panels from an earlier task stayed up | Unrelated panels don't linger | No task-change hook in the panel manager | `PM.cmd('newtask')` on every task boundary closes unpinned, un-hovered panels (approvals, reminders and background notices stay) | code path |
| UX-16 | Rows in narrow columns | Badges and meta text clipped ("Fix fir…", "Switch to LEARNTE…") | No truncation of critical info | `white-space:nowrap` meta squeezed in one line | In side columns, meta and badges wrap under the text; long row text / meta carry a tooltip with the full text | review_pdf render (no clipped-text failures) |
| UX-17 | Lists alignment | Memory items centred in the middle column | Readable left-aligned text | Inherited centring from the middle-column flex | Memory entries left-aligned | knowledge render |
| UX-18 | Motion | Legacy panels ignored reduced motion | Reduced-motion support | Only the foundation tokens honoured it | Panels, answer and chips: no transitions or animations under `prefers-reduced-motion`; new toggles also respect it | CSS |

**Already done in v0.29.0 and counted here:** no-overlap bottom panel, Markdown, dark scrollbars, flicker-free refresh, idle hold.

**Not done (deferred, stated honestly).**
- Research carousel still has Previous / Next text buttons (the Bible says no arrows). Kept as the keyboard / mouse alternative until you decide.
- Command Centre and Dashboard were not restructured (no defects seen at the three sizes).
- Windows display-scaling (125 / 150 %) screenshots in WebView2.
- Full-screen inspection of a single panel beyond the existing Expand.
- Comparison-mode balance with two portrait and one landscape version (no fixture yet).
- Charts for numerical comparisons in contextual answers.

**Screenshots:** delivered to the owner with this report (rendered from fixtures, not her live data).

## v0.29.0: UAT Phase 1 consolidated corrections & stabilisation (11 Dec 2026) ⏸ next: owner deploy check + manual retest; no new features

Brief: "J.A.R.V.I.S. — UAT Phase 1 Consolidated Corrections & System Stabilisation" (owner, 11 Dec 18:01). This phase is corrections only.
- Nothing visual was redesigned. Standby, orb, palette and voice are unchanged. The standby pixel regression passes.
- No paid service was called. Image generation was tested only against a **mocked provider**.
- No email was sent, and no meeting, reminder or account was changed.

**Status key for this phase:** Identified · Investigating · In development · Implemented · Automated tests passed · Manual verification required · UAT passed · Blocked · Deferred.
- Nothing below is marked *UAT passed*: only the owner's manual retest can do that.
- "Auto ✔ / Manual ⏳" means automated tests pass and her manual retest is still required.

**P0 baseline and preservation**
- Code baseline: git `d8ed14e` (v0.28.2).
- On first start, v0.29 backs up both databases with the SQLite online-backup API before any schema change. The backups go to `backups\db_<time>_pre_schema2\jarvis.db` and `backups\db_<time>_knowledge_pre_versions\knowledge.db`.
- Migrations only add columns and tables. No rows are deleted or rewritten, apart from the derived `logical_id` / `version` fields on memories. Existing timestamps are kept, and none are invented.
- Pending starter-profile memories stay pending.

**Architecture changes**
1. **Execution contract.** One record per execution, linked by IDs:
   - request `R-…` → task run `WF-…` → task `t-…` → approval (token) → audit entries.
   - `tasks` gained `request_id`, `run_id`, `error_code` and `verified`. `audit` gained `request_id`, `run_id` and `ref`.
   - New `approvals` table (full lifecycle) and `runs` table (persistent task runs). The schema version is now 2.
2. **Task runs** (`runs.py`). A request becomes a run when it does real work: two or more tool steps, an approval, or moving to the background.
   - Stage status, run status and errors are derived **only** from tool outcomes: completed, partially completed, failed, expired, cancelled, waiting approval or interrupted.
   - Titles come from the quick model, with a heuristic fallback (never the raw prompt cut mid-word).
   - Runs are retrievable by ID or by words, and can be cancelled one at a time.
3. **Background isolation.** A finished background job no longer adds its question and answer to the live history, speaks its full answer, or takes the screen when she has moved on.
   - Instead it is stored on the run, and she gets a labelled note to the AI, a one-line spoken notice with the ID, and a small notice panel.
4. **Claim check.** Answers that claim an action (opened, sent, saved/created a file, set a reminder, generated an image, moved/renamed/recycled, closed) must be backed by that tool completing in the same request. Otherwise a correction is appended and the claim is audited.
5. **Task boundaries.** A new task (task kind changes, or after an explicit Standby) starts with a boundary note, so one-off restrictions and old attachments don't carry over.
6. **Memory identity.** Memories have `logical_id` (L-…) and `version`, plus `relation`, `relates_to` and `project`. Records are returned to the AI, and "forget" wipes all versions.

**Issue register**

| ID | Module | Observed (UAT) | Expected | Sev | Root cause | Files | Correction | Tests | Status |
|---|---|---|---|---|---|---|---|---|---|
| UAT1-01 | Workflow view | Failed Calculator launch shown as a completed stage; "Answer delivered" always added | Stage states = real outcomes | Critical | `_ws_workflow` hard-coded `status: complete` for every step and appended an "Answer delivered" stage; tool results were never consulted | jarvis_desktop.py, runs.py, workspaces.js/css | View built only from the run record; failed / expired / waiting / partial states; errors panel | test_stabilise §2, test_workspaces | Auto ✔ / Manual ⏳ |
| UAT1-02 | Permissions | Expired approval stayed "waiting"; overlay stayed up | Expired everywhere; overlay closes | High | `expire_approval` only dropped the in-memory token: no audit event, task set to "cancelled", `permissionClose` never called | jarvis_desktop.py, foundation.py | Approval record + task + audit + run all say expired; overlay closed; approvals pending at a restart become expired | test_stabilise §3 | Auto ✔ / Manual ⏳ |
| UAT1-03 | Background jobs | A Calculator request answered with the MWC image brief | Results stay with their own request | Critical | `respond_job` spliced the finished job's Q&A into `_main_history`, spoke the whole answer and gave it the screen, whatever she was doing now | jarvis_desktop.py | Stored on the run; labelled one-line notice; no takeover once she has moved on | test_stabilise §5, legacy test_jobs | Auto ✔ / Manual ⏳ |
| UAT1-04 | Context | "Read-only" carried into a later workflow | Task-scoped restrictions | High | History had no task boundary, so one-off instructions read as standing rules | jarvis_desktop.py | `TASK_BOUNDARY` note on task change / after Standby | test_stabilise §12 | Auto ✔ / Manual ⏳ |
| UAT1-05 | Execution | Narrated an action that never ran | Never claim unexecuted actions | High | Nothing compared the answer with execution evidence | jarvis_desktop.py | Claim check + correction + audit | test_stabilise §4 | Auto ✔ / Manual ⏳ (pattern-based) |
| UAT1-06 | App launch | "Calculator isn't in the Start menu" | Opens; distinct states | High | Only Start-menu .lnk and PATH were searched (Calculator is a packaged app); a launch was never verified | applaunch.py (new), jarvis_desktop.py, selfcheck | Built-ins/aliases → Start menu → App Paths → Get-StartApps (AUMID) → PATH; window verification; opened / started_unverified / not_found / launch_failed / unsupported | test_stabilise §7, SC-APP-RESOLVE | Auto ✔ / Manual ⏳ |
| UAT1-07 | Workflow engine | Only the last job was visible; raw prompt as title; no per-task cancel | Persistent records, IDs, titles, retrieval, cancel | High | Jobs lived only in memory (`self.jobs`, `_last_job`) | runs.py, foundation.py, jarvis_desktop.py | `runs` table; tools `task_runs` / `task_run` / `cancel_task_run`; "open / cancel task WF-…" voice intents; stopping speech doesn't cancel | test_stabilise §6 | Auto ✔ / Manual ⏳ |
| UAT1-08 | Image generation | Expired request still looked pending; prompt and settings not kept; no retry | Full request lifecycle | High | The request existed only as a transient approval token | jarvis_desktop.py, workspaces.js/css | Approval record keeps exact prompt, avoid, provider/model, size, quality, count, estimate, cap and timestamps; Creative view shows the real state + copy-ready prompt; linked retry; no duplicate submission | test_stabilise §3 (mocked provider) | Auto ✔ / Manual ⏳ |
| UAT1-09 | PDF review | LEARNTEC PDF showed the cover repeatedly | Each page rendered | High | `_design_src` always rendered page 1; `show_creative` had no page field | jarvis_desktop.py, workspaces.js/css | A single multi-page PDF becomes a document: every page rendered separately (first 12), thumbnails, prev/next, zoom, page-mapped notes, image-only detection | test_stabilise §9, SC-PDF-PAGES | Auto ✔ / Manual ⏳ |
| UAT1-10 | Annotations | "1. 1." numbering; notes not tied to page/file | Unique IDs, page, classification | Medium | `<ol>` auto-numbering plus model-written numbers; schema had no page / classification | jarvis_desktop.py, workspaces.js/css | uid, file, page, classification, confidence; one number per note; marker↔note linking; hide markers | test_stabilise §9 | Auto ✔ / Manual ⏳ |
| UAT1-11 | Design review | Over-claims (AI photo, faces, exact typeface, line breaks as errors, CTA rules, lead-gen) | Classified, careful claims | Medium | Tool guidance didn't forbid them; no classification field | jarvis_desktop.py | Explicit do-not-claim list + required classification | schema only | Manual verification required |
| UAT1-12 | Brand rules | Approved event-colour rule not applied; proposals vs approved unclear | Approved rules from the DB, cited | High | Memory context was only word-matched to the request; nothing marked which rules were used | knowledge.py, jarvis_desktop.py, workspaces.js | All approved `brand` rules are injected for design tasks (no hard-coded IDs); new `jarvis_ui` category kept separate; `rules_applied` panel shows approved rules only | test_stabilise §8 | Auto ✔ / Manual ⏳ |
| UAT1-13 | Memory | m-80c8b177 → m-8004c31f described as "updated in place" | Stable identity + versions | High | A correction created an unrelated new id; the tool reply said "updated" | knowledge.py, jarvis_desktop.py | `logical_id` + version (derived from existing `supersedes` chains); tool replies state new version / record; `memory_history` | test_stabilise §8 | Auto ✔ / Manual ⏳ |
| UAT1-14 | Memory | The AI saw only "Shown N items" | Structured records | Medium | `review_memory` returned counts only | jarvis_desktop.py | Records + real counts returned | test_stabilise §8 | Auto ✔ / Manual ⏳ |
| UAT1-15 | Memory UI | Long pending lists were cut at 40 | All items, filter, individual decisions | Medium | Hard caps of 40 in the engine and panel validation | panels.py, jarvis_desktop.py, desktop.html | Up to 300, filter box, version/relation shown; one approval never approves another | test_stabilise §8 | Auto ✔ / Manual ⏳ |
| UAT1-16 | Memory | (found in inspection) "forget" left older versions' text | Forget removes history | High | `delete` wiped one record only | knowledge.py | Wipes every version + index | test_stabilise §8, SC-MEM-VERSIONS | Auto ✔ / Manual ⏳ |
| UAT1-17 | Attachments | One file at a time; stale attachments; same-name overwrite | Multi-file, per-request collection | Medium | A single global `pendingAtt` slot; drop only worked inside a workspace; `save_attachment` overwrote by name | desktop.html, jarvis_desktop.py | Up to 10 files: chips with full name / type / size / remove; drop anywhere; explicit per-request list sent to the AI; no overwrite | test_amb (legacy) | Auto ✔ / Manual ⏳ |
| UAT1-18 | Panels | Bottom panel covered the answer and orb (1920×1080, 1024×640) | No overlaps | High | The contextual layout ignored `--pbh`; the bottom column's height was never weighed against the conversation | workspaces.css, desktop.html | Answer and orb column reserve the bottom panel's height; a cramped bottom panel folds to a header tab (pinned or restored ones stay open) | render_layout (new) | Auto ✔ / Manual ⏳ |
| UAT1-19 | Rendering | Flicker while views refresh | Stable panels | Medium | Every feed refresh rebuilt the panel even when the data hadn't changed | workspaces.js | Unchanged data only updates the "Updated …" text | render_workspaces / feedstates | Auto ✔ / Manual ⏳ |
| UAT1-20 | Readability | Literal ** in answers; light scrollbars | Real Markdown; dark scrollbars | Medium | `renderReply` used `textContent`; only two containers had scrollbar styles | desktop.html, panels.py, content.py | Safe DOM Markdown (bold, italic, code, links, headings, lists); panel fields cleaned of markers; global dark thin scrollbars | render_layout | Auto ✔ / Manual ⏳ |
| UAT1-21 | Standby return | Idle timer could close active reviews / approvals | Hold until done | Medium | `JW.idle` closed any view unconditionally | workspaces.js, jarvis_desktop.py | `close_workspace('idle')` is refused while an approval is waiting, a review / image request is open, a run is running, or background work fills the view | — | Implemented / Manual ⏳ |
| UAT1-22 | Diagnostics | Battery 0% while charging; no source or limits | Accurate, sourced | Medium | psutil reports 0 when the charge can't be read | workspaces_data.py, workspaces.js | "Charge not reported" state; source, read time and limitations shown; findings need sustained readings (already) | test_stabilise §11 | Auto ✔ / Manual ⏳ |
| UAT1-23 | Gmail | "(no subject)", no sender or time | Correct headers | High | IMAP parts were joined in arrival order; the server can send BODY[TEXT] before BODY[HEADER] | mail.py | Parts assembled by section name; safe date parsing | test_stabilise §10 | Auto ✔ / Manual ⏳ |
| UAT1-24 | Outlook / Gmail status | "no answer" | Meaningful states | Medium | Catch-all failure text | mail.py, feeds_jarvis.py, workspaces.js | auth required / permission unavailable / not connected / temporarily unavailable / sync failed, + last sync | test_stabilise §10 | Auto ✔ / Manual ⏳ |
| UAT1-25 | Foundation | Conversation, views and audit couldn't be linked | Shared result contract | High | No request / run identity | foundation.py, jarvis_desktop.py | IDs on tasks / audit / approvals / runs; `events()` by task / run / ref | test_stabilise §1–3 | Auto ✔ / Manual ⏳ |

**Deferred (not done in this phase, by design or for lack of evidence).**
- Workflow *pause / resume*: the state exists in the contract, but there is no pause control.
- Full panel tab strip (beyond pin / minimise / fold).
- Streaming-level flicker during speech (no evidence it occurs; the reply renders once per answer).
- §14 fact-verification UI.
- §15 swatches / expandable directions.
- §17 comparison scaling controls.
- Calendar time-zone display.
- GPU load reading.
- Outlook inbox slowness (16 s) and telemetry cost (2 s every 6 s).
- "First audible −10.38 s" timing bug.
- DEF-012 midnight flake.

**Known limitations.**
- The claim check is English, pattern-based and errs on the side of not flagging, so a paraphrased false claim can slip through.
- "Started but not confirmed" counts as a launched call, with explicit wording.
- Window verification relies on titles / process names.
- Runs are created only for multi-step, approval or background requests: single quick answers have no WF record, by design.
- Real OpenAI image behaviour was not exercised (mocked).
- Get-StartApps needs PowerShell (present on Windows 10/11).

**Tests.** 42/42 suites (2 new: `test_stabilise.py` with 12 sections, `render_layout.py`). Legacy `test_jobs` and `test_amb` were updated to the corrected behaviour. The self-check now has 16 checks (4 new: SC-APP-RESOLVE, SC-DB-SCHEMA, SC-MEM-VERSIONS, SC-PDF-PAGES).

**Paid services invoked during development / testing: none.**

## ▶ Next checkpoint: Gate 3 (integrations), then Gate 5
- **Adobe:** detect installed Photoshop/Illustrator versions. Photoshop/Illustrator scripting (ExtendScript/UXP) for approved operations on copies (export, resize, replace text), with verified exports. Installing a plugin needs owner approval.
- **Blender:** detect the version; run approved Python operations headless on copies (render or export), with verified outputs.
- **Figma:** open files, plus read-only metadata via a personal access token (owner to decide: free, but it's a credential in Windows Credential Manager).
- **Microsoft 365** mail/calendar/Teams: blocked on IT approval.
- **Spec 05 remainder:** secrets in Windows Credential Manager, provider adapters, background job runner.
- **Gate 5:** end-to-end validation on the owner's PC.
