# Jarvis changelog

Ask Jarvis "what version are you?" to check which one is running.

## 0.29.1 — 11 Dec 2026 · UI/UX refinement (adaptive layout, readable workspaces)
- **The layout adapts to the window.** On a short or narrow window the orb moves to the corner, so panels aren't cut off under the action bar. Cramped columns no longer shrink to empty headers: the whole view scrolls instead.
- **Nothing is hidden on small windows.** In Creative Intelligence, file details and notes now sit beside the artwork instead of disappearing.
- **Answers don't fade out at the bottom.** They scroll instead.
- **Design reviews are tidier.**
  - Each note has one round number.
  - Fixes and the recommendation are open; brand, rules, unverified items and "what works" fold open when you want them.
  - No duplicated panels.
  - Zoom and marker controls sit right above the artwork.
  - A PDF shows its details on one line.
- **Creative suggestions are visual cards.** Each card shows colour swatches and a rough layout sketch taken from the direction's own words. Details are one click away, and "Brief me on this one" asks for the full brief. No images are generated or invented.
- **Image requests get a proper preview area.** It shows the real state (awaiting approval, generating, failed, expired…) in a frame at the true output size, with the full prompt and settings beside it.
- **Workflow is a compact connected timeline.**
  - Stages show as nodes with their real state, and the row scrolls sideways when there are many.
  - The individual tool actions are listed under each stage.
  - Earlier task runs can be reopened.
  - Cancel hints appear only while a run is still going.
- **Knowledge & Learning Centre.**
  - Every pending item is listed, with search and a category filter.
  - Each item has Edit, Keep and Reject.
  - Proposed changes show "Now" and "Proposed" side by side.
  - Memories with history show their earlier wording.
  - Reviewing memories opens this view instead of an extra floating panel.
- **Panels.** Panels from the previous task close when a new task starts (pinned ones, approvals and reminders stay). In side columns, badges and notes wrap instead of being cut off.
- **Reduced motion.** It is now respected by the older panels too.

## 0.29.0 — 11 Dec 2026 · UAT Phase 1 corrections & stabilisation
- **What he says now matches what actually happened.** Each request has its own ID, and anything with several steps becomes a *task run* (WF-…) with a readable title. Each stage shows the real outcome of the tools that ran. A failed step shows as failed, and the run is "partially completed", never "complete". If an answer claims something that didn't happen (e.g. "I've opened Calculator" after the launch failed), he corrects himself in the same answer.
- **Approvals have a full record.** Requested → approved / rejected / expired → submitted → completed / failed. When an approval expires, the card closes, and the activity log and the task both say "expired". Nothing is left saying "waiting". Approving one thing never approves another.
- **Background work no longer cuts into what you're doing.** When a background task finishes after you've moved on, you get a one-line notice with its ID ("say open task WF-…"). It doesn't take over the screen, and its answer isn't mixed into your current conversation. "Cancel task WF-…" stops only that one, and stopping his voice never cancels it.
- **New tasks start clean.** A "read-only" or "just draft it" instruction from an earlier task doesn't carry over. Earlier attachments aren't treated as part of a new request.
- **Calculator and other built-in apps open.** Lookup order: built-in apps, Start menu, installed programs, registered (Store) apps, then PATH. After launching, he checks that the window appeared. "Not found", "Windows refused" and "started but couldn't confirm" are reported separately, and none counts as success.
- **Image generation requests are tracked.** Each request keeps its exact prompt, things to avoid, provider/model, size, quality, cost estimate and cap. The Creative view shows its real state (awaiting approval, generating, completed, failed, rejected, expired) and a copy-ready prompt. You can retry an expired one with the same prompt: it's linked to the original, and you approve the cost again. No artwork is shown until an image exists.
- **Multi-page PDFs.** Every page is rendered on its own, with thumbnails and page-by-page navigation. Notes are pinned to their page. Image-only PDFs are flagged so text read from pixels is checked by eye. This fixes the LEARNTEC review that kept showing the cover.
- **Review notes.** Each note has one number (no "1. 1."), a classification (confirmed / estimated / subjective / brand rule / unverified) and a confidence level. You can zoom to 100% and hide the markers. Approved brand rules are always applied to design reviews, and the review lists which ones it used.
- **Memories keep one identity across versions (L-…).** A correction is saved as a new version of the same memory, and he says so rather than "updated in place". "Forget" wipes every version, including history. Proposals can be marked as a refinement, correction, contradiction or one-project exception, and none of them takes effect until you approve it. The review list shows all pending items, with a filter and real counts.
- **Attach several files at once** with the paperclip or by dropping them anywhere. Each file is shown as a chip with its full name, type and size, and can be removed. A file with the same name never overwrites a different one.
- **Easier to read.** Answers show proper bold, lists and links (no literal \*\*). Scrollbars are dark everywhere. A bottom panel no longer covers the answer or the orb; if there isn't room, it folds to a tab. Views that refresh with unchanged data no longer flicker.
- **Diagnostics and email.** A battery reading of "0% while charging" now shows as "charge not reported". Readings show their source, the time they were read and their limitations. Gmail rows keep their subject, sender and time. Account problems now say what's wrong (sign-in needed, access blocked, temporarily unavailable, sync failed) and when the account last synced, instead of "no answer".
- **Your data is safe.** jarvis.db and knowledge.db are backed up automatically before the one-time update (backups\db_…). The changes only add to the existing data, and nothing is reset or deleted.

## 0.28.2 — 10 Dec 2026 · voice commands, recordings, cleanup preview
- **Voice commands only act when they're the whole request.** "Stop listening" mutes him, but "why did you stop listening earlier?" just gets an answer. The same goes for emergency stop, resume, cancelling background tasks, deleting recordings and switching speech models.
- **"Stop speaking" / "be quiet" now only stops his voice.** He keeps listening, and nothing is cancelled or muted.
- **No more everyday voice recordings.** Settings → Voice recording session (1h/24h) records only when you start it. Clips are kept 7 days. Settings → Saved recordings lets you Open them or Remove them (to the Recycle Bin).
- **Settings → Old logs → Clean up… shows exactly what it would change before anything happens.** That's old conversation text, old voice clips and text labels, and old task-record text. Your memories, workflows and settings are never touched, and everything removed goes to the Recycle Bin.

## 0.28.1 — 10 Dec 2026 · privacy follow-ups and measurements
- Problem reports ("that was wrong, report it") no longer save your words, only how many words each turn had. They keep your words only while you've switched Debug transcripts on.
- Recordings kept for voice training no longer get a text file of what you said.
- Settings → Old logs → Clean up… now also cleans old problem reports and old recording labels, but only if you press it. The originals go to the Recycle Bin.
- The log now notes which control switched the microphone off (voice, mic button or tray menu), without any of your words.
- More numbers-only measurements: why a spoken "Jarvis" didn't wake him, how long each AI step and tool takes, and which live data sources are slow.
- The self-check has two new checks: the built-in Word/PowerPoint writer, and that problem reports and recordings keep no text.

## 0.28.0 — 10 Dec 2026 · Phase 1 fixes
- **Word and PowerPoint work on your PC again.** Windows was blocking a part they need, so Jarvis now reads and writes them in a way Windows doesn't block. He also opens each new file afterwards to check it's right.
- **Copying into a new folder works properly.** Say "into a new folder called …" and he creates it. If it's unclear whether you mean a folder or a new file name, he asks first and changes nothing. "Undo" also removes a folder he created.
- **Your words stay out of his logs.** Logs now keep only counts, times and success/failure, never what you said or his replies.
  - Settings → Debug transcripts (1h/24h) is there if you ever need it for troubleshooting.
  - Settings → Old logs → Remove text… cleans the older logs, but only if you choose to.
- **PDF and Illustrator previews.** He can now look at any page of a PDF ("page 3"), and at .ai files saved with PDF compatibility.
- **Google Sheets changes are double-checked.** After you approve a change, he reads the sheet back and tells you exactly what's there. He won't add the same rows twice by accident.
- **Report numbers are calculated, not guessed.** Totals, engagement rates, % changes and rankings now come from code.
- **Measurements for wake and speed.** He now records, as numbers only, how often he wakes or nearly wakes, and where the seconds go in each reply. Nothing is tuned yet.
- Settings → Google Sheets now shows when the sign-in will end (every 7 days until the Google app is published).
- New: `selfcheck_jarvis.bat` checks these fixes on your PC with test files only.

## Audit — 10 Dec 2026 (no app changes, still 0.27.1)
- Capability audit done. You'll find the workbook in `docs\JARVIS_UAT_Audit_Workbook.xlsx` and the test files in `uat_fixtures` (copy them to `D:\JARVIS_UAT`). Jarvis itself is unchanged.

## 0.27.1 — 9 Dec 2026
- **His name is Jarvis again.** "J" / "Hey J" no longer wake him. "Hey Jarvis" and "Jarvis, what's the update?" do, and the local name check stays on as a backup for when the wake-word model misses your "Hey Jarvis".

## 0.27.0 — 9 Dec 2026 · research depth, work stays on screen
- **Research as deep as the task needs, first time.** Jarvis now judges the depth from your request: quick questions stay quick; "research X" gets a standard pass; a term paper, report, strategy, deck, analysis or "in-depth" request gets the full job: a plan of 5–8 sub-questions, up to 30 searches, reading the 6–12 key sources in full (not just snippets), stronger sources first (peer-reviewed, official, primary), two sources for key claims, counter-evidence and limitations, author/year/publisher kept for citations, at least 10 good sources, then the Research view marked complete. Follow-ups in a research thread keep the standard depth. Deep research costs more (it reads whole pages): roughly a few to tens of rupees per research.
- **Your work stays on screen until you say "standby".** After a conversation ends, the answer, panels, the open view and the task stay where they are; he just stops listening until "Hey J". Saying "standby" (or "go to standby mode") clears the screen and ends the task as before.
- **Research view fixes:** right-hand panels no longer squeeze to a bare title when there are many; "Key insights" text no longer runs off the edge.

## 0.26.0 — 9 Dec 2026 · "Hey J", one panel per answer
- **Call him "J".** "Hey J", "J", "J, what's the update?", "Okay J, open the dashboard" all wake him, and a request said with the name is answered straight away. "Hey Jarvis" still works, and also wakes him now when the wake model was unsure. How: when he's idle, each short phrase you say (under 7 seconds, between pauses) is turned into text on this PC and checked for his name at the start. Nothing is sent anywhere; phrases without his name are ignored and not logged or kept. "Jay is coming tomorrow" doesn't wake him; "Jay, can you…" would.
- **One answer, one panel.** "What can you do?" showed two panels (a short summary and a long technical table). Now only the summary; the detailed live-status table appears only if you ask for the full list.
- **Old panels make way.** A new question's panels replace the previous question's (pinned panels stay).

## 0.25.0 — 9 Dec 2026 · smoother conversation
- **No more "this one will take a while" speech.** He now answers directly if a task finishes within 25 seconds (was 10). If it runs longer he says one short line ("On it, ma'am.", "Leave it with me, ma'am."… varied, never the same twice in a row) and tells you the result when it's ready, without the "the task you gave me is done" preamble unless it took more than two minutes.
- **No long pause after the first sentence.** Long replies were split into the first sentence and one huge block; the voice for that block took seconds to make, so you heard "Good evening, ma'am…" then silence. Replies are now split into evenly growing parts made in parallel (up to four at once), and a very short opener rides with the next sentence.
- **Faster voice processing** on PCs without scipy (the film-voice filter no longer loops sample by sample).
- His log now records how long each reply took to start speaking and any silence mid-reply, so we can see it's fixed.

## 0.24.1 — 9 Dec 2026
- **Fixed:** Settings → Google Sheets → Sign in did nothing (an internal error before the file picker opened). The file picker and Google's sign-in page now also come to the front instead of opening behind Jarvis.

## 0.24.0 — 9 Dec 2026 · Google Sheets: sign in, and you choose per sheet
- **Sign in with Google** (Settings → Google Sheets) instead of sharing each sheet with a robot address. Jarvis can now find new sheets and **create new ones** (e.g. next month's content calendar), always after your approval card.
- **You decide per sheet:** every sheet in Settings has **Not set / Read / Edit / Off**. Read = he can look things up; Edit = he can add or change (each change still asks you); Off = he never uses it. Not set = he asks you first, and your "yes" appears as a card.
- **Sign out** cancels his Google sign-in with Google and deletes it from this PC; your per-sheet choices are kept.

## 0.23.0 — 9 Dec 2026 · Google Sheets
- **Jarvis can read your Google Sheets** (content calendar, event briefs, creative briefs): "what's on the calendar next week?", "what's the brief for Arab Health?".
- **He can add rows and change cells too, but every change shows you an approval card first**, listing the exact rows, or each cell's old → new value. Google's version history can undo anything.
- **Private by design:** he uses his own Google "robot" account, which sees only the sheets you share with its address. Unshare a sheet and he loses it. Its key is stored encrypted on this PC; after connecting, one click moves the downloaded key file to the Recycle Bin.
- **Settings → Google Sheets:** Connect (pick the key file), the address to share sheets with (with a Copy button), Disconnect.

## 0.22.1 — 8 Dec 2026 · screen updates show up
- **Fixed:** after an update the Jarvis window could keep showing an older copy of the screen (so Settings had no Image generation row, and the Gmail boxes showed while connected). He now checks the screen against the installed version when it opens and reloads it once if it's old. F5 / Ctrl+F5 don't work inside the app, so this replaces them.

## 0.22.0 — 8 Dec 2026 · cheaper to run
- **Quick things use a smaller model.** Short, simple requests (reminders, opening a screen, the time, small talk) go to Claude Haiku; research, reviews, writing, images, files and anything longer stay on Claude Sonnet. Background tasks and anything with a picture always use Sonnet.
- **Prompt caching.** His long instructions and tool list are reused at Anthropic's much cheaper cache rate instead of being paid in full on every request, and so is the conversation so far during a multi-step task.
- **Settings in config.json:** `"models": {"main": …, "quick": …, "routing": true}`; set `"routing": false` to use Sonnet for everything.
- **Fixed:** in Settings, the Gmail sign-in boxes showed even when Gmail was already connected.

## 0.21.0 — 7 Dec 2026 · Jarvis can make images (OpenAI, asks first, monthly limit)
- **"Jarvis, make an image for Arab Health 2027":** he writes the prompt from what he knows (brand colours, no faces, room for the headline), shows you an approval card with the full prompt and the cost, then generates it, saves it and opens it on the Creative screen.
- **Drafts first:** drafts are low quality (about half a US cent each); say "make the final" for high quality (about 5 cents). The very top qualities only when you ask.
- **Monthly limit:** choose $2, $5, $10 or $20 in Settings → Image generation. He stops at the limit and tells you.
- **Your key:** paste your OpenAI API key in Settings → Image generation. He checks it for free, stores it encrypted on this PC and never logs it; Disconnect deletes it. Only the prompt is sent to OpenAI.
- **Saved versions:** each image is saved as v1, v2… in `designs\generated\<event>` with its prompt, settings and cost beside it; the Creative screen lists the versions.

## 0.20.0 — 28 Nov 2026 · content refinement of interfaces 02–10 (layouts unchanged)
- **Live screens:** Dashboard, Command Centre, Diagnostics, Workflow, Communication and Knowledge now keep themselves up to date while open, panel by panel, and say Loading / Not available / Couldn't load / Updated … ago instead of showing zeros.
- **Dashboard:** overdue and due-today tasks first; the ring counts only today's tasks; Jarvis's suggestions are listed separately and never counted; today's schedule with clashes; the 3 most important unread emails with the reason; next 3 events with a countdown.
- **Command Centre:** System Status now shows whether AI, voice, tools and integrations are Available, Degraded, Offline or Unknown (from real checks); hardware stays in System Resources.
- **Research:** every finding shows which sources back it and whether it's verified, single-source, disputed or unverified.
- **Creative:** file details, numbered notes that light up their pin, required fixes, proofreading, brand check, recommendations; several versions become a comparison; image generation says it isn't connected rather than pretending.
- **Diagnostics:** CPU model and speed, available memory, every graphics adapter, per-program CPU and PID, network, and observed issues.
- **Workflow:** the task's real stages (no fixed number), the latest 8 record entries with Show all, and saved outputs.
- **Communication:** the Sending panel is replaced by Communication Context for the email or meeting you select; sending still always needs your approval.
- **Knowledge:** the eight approved categories, mapped without changing anything stored; review queue with where each memory came from.

## 0.19.0 — 28 Nov 2026 · shared live data foundation (no visible change yet)
- New groundwork for the approved content refinements: every screen can now receive live data panel by panel, with honest states: Loading, Empty, Stale (with how old it is), Not available, Access denied and Couldn't load (with Retry). Unknown is never shown as zero.
- Data refreshes only while a screen that shows it is open, at intervals you can change in config (CPU every 4 s, mail and calendar every 3 min, …), backs off after errors, and never asks again for access you refused.
- Nothing on screen changes in this version: each interface switches to live data when you approve it.

## 0.18.1 — 27 Nov 2026 · the details stay on screen; Command Centre per the Bible
- **Fixed: the rundown details vanished.** He put the facts on screen, but when the background task finished the view was closed by mistake (tools run on their own thread, so the finished task didn't know it had filled the view). The details now stay while he speaks.
- **Command Centre rebuilt to match the Bible reference (page 7):** System Status with four arc gauges (CPU, memory, storage, integrations), Active Agents, System Resources (graph + CPU / memory / GPU bars); centre core with Active Tasks / In Queue / Awaiting Approval; Activity Feed (Live), Connected Applications (with an "Active" count), AI Models; bottom row Memory & Knowledge, Active Workflows and Pending Approvals with a Review button. All values are real readings; the reference's sample percentages and app logos are not copied.

## 0.18.0 — 27 Nov 2026 · answers you can see, Workflow per the Bible
- **Answers with facts now show them (interface 02).** Ask for something like "a rundown of Arab Health and what we should post" and the core moves left while the right side shows the key facts: dates, venue, days to go, exhibitors, plus numbered sections (e.g. the post sequence) and sources. He speaks only the short version. While a long task runs, the same space shows "Gathering information…" and the steps so far.
- **No more "Done" panel.** The "Working on it" panel closes by itself when the task ends; the answer is spoken (and shown as above).
- **Workflow (08) matches the Bible:** title, horizontal connected stages (Complete / Running / Blocked / Pending), stage details on the left, execution record with times on the right, core bottom-left. With nothing running it shows your last task as complete; if it's waiting for your approval it shows "Blocked". It updates live as steps finish.
- **"Open the Command Centre" and "show my dashboard" now open the new screens.** Before, they switched to the old layout ("Here's the dashboard." with nothing new on screen, and the "Try saying" box over the core).
- **"Brief me"** now speaks from the same real data as the Dashboard, so he no longer says your email or calendar aren't connected when they are.

## 0.17.3 — 27 Nov 2026 · layouts agreed with you
- **Diagnostics, Workflow, Communication & Calendar, Knowledge** now follow the Command Centre: three columns of panels, with the core at the top of the centre column and a summary row beneath it. Each column scrolls on its own.
- **Research & Creative** keep the core bottom-left, now a true circle (it was squeezed into an oval).
- **Research cards** show their position (01 / 04) instead of the source count; sources and evidence sit at the foot of each card. Categories are one compact panel. Previous / Next buttons added.
- **Carousel direction:** "Next" always slides right to left and the next card always comes in from the right, including from the last card back to the first.
- **Creative:** file details and numbered notes on the left, the artwork large in the centre, the review on the right.
- **Workflow:** "what's the progress on that?" now opens the Workflow view straight away. If nothing is running because something is waiting for your approval, it says so ("Needs you").
- **Dashboard** unchanged.

## 0.17.2 — 27 Nov 2026 · approvals and design files
- **No more double voice after Approve.** He now speaks one thing at a time: if you approve while he's still talking, the result waits until he has finished.
- **Approved screenshots are actually used.** Before, approving "look at your screen" only said "Done" and the picture never reached him, so he kept asking again. Now he receives the screenshot and carries on with what you asked.
- **He can look at design files directly.** Say "check the flyer on my E drive": he finds it, opens the PNG/JPG (or the first page of a PDF or Illustrator file), shows it in the Creative view and reviews it. No screenshot or copying into a review folder needed.
- Pictures in the Creative view are now embedded in the page, so they always appear.
- Email times in the Communication view show as dates (e.g. "26 Nov 17:57") instead of long numbers.
- From your screenshots: his answer is no longer squeezed into a thin strip when panels are open on both sides; tables in stacked panels (Calendar, Pitch-post radar) no longer collapse to just their headings; the small core no longer hides behind panels in Research, Workflow, Calendar and Knowledge; Command Centre connections are compact dots, and the column scrolls so Models and Approvals are always reachable.

## 0.17.1 — 27 Nov 2026 · "Hey Jarvis" after Standby
- He now wakes even when he's not quite sure he heard "Hey Jarvis" and the speech-to-text writes it as "Hey Tardis", "Hey Dr. Miss" or "Hey Jabis". Ordinary phrases like "hey, that is…" still don't wake him.
- After a task he finished in the background, he now remembers what he actually did (searches, panels), so he no longer doubts it in the next question.

## 0.17.0 — 27 Nov 2026 · all the new screens (Design Bible V4, 02–13)
Standby itself is unchanged (checked pixel for pixel). Everything below shows only real data; anything not connected says so.
- **Conversation (02):** "Listening…" while you speak, then your full sentence. A long answer or a task panel moves the core to the left and gives the answer the right side. The core turns more calmly while he thinks.
- **Dashboard (03):** "brief me" / "what's my day" opens your day: priorities from your notes (with a done-today ring), today's calendar and reminders, unread email, upcoming events, what he's working on, and quick-action buttons.
- **Command Centre (04):** "open the command centre" / "what are you working on?" shows status, background tasks, CPU/RAM, activity, connections, models, memory, saved workflows and anything waiting for approval.
- **Research (05):** multi-part research is shown as spatial cards, one per category, with findings, real source links and an "unverified" label when there's no source.
- **Creative (06):** design reviews show the artwork at its true shape beside the notes, with numbered pins on the artwork. Two or more images are compared side by side.
- **Diagnostics (07):** "how's my PC?" shows CPU (with history), memory, graphics, each drive, top programs, battery, network and uptime.
- **Workflow (08), Communication & Calendar (09), Knowledge (10):** task stages, three days of calendar plus unread mail, and what he remembers (with Keep / Reject buttons for anything waiting for review).
- **Approvals (11):** anything that needs your OK now appears as a centred approval window (Reject / Approve) and closes itself when decided or after 2 minutes.
- **Compact (12) & Orb (13):** same look and colours as the new screens.
- Full screens close with the ✕ Close button, when you say "standby", when you move on to a different topic, or after the conversation has been idle for your "close panels" time (at least 30 seconds).

## 0.16.1 — 27 Nov 2026 · fixes from the email test
- His answer card no longer sits on top of the clock, weather and tasks: those step fully aside while an answer is on screen and return with Standby.
- Saying "standby", "standby mode" or "go to standby" now returns to the main Standby screen and closes the panels. The small floating orb only appears when you ask for it.
- Panels now close together with his answer once a conversation or task is finished (pinned panels stay). Settings → "Close panels after a conversation" still sets the longest wait, or Never.
- The email list is easier to read: subject · sender · time, one per line, instead of a squeezed table.

## 0.16.0 — 27 Nov 2026 · email & calendar
- **Classic Outlook** (your work mail and calendar) is connected directly on this PC, with no password needed. Try "any new emails?", "what's on my calendar this week?", "find the email from Deepali about the content plan", or "draft a reply to Edwin".
- **Gmail**: connect it in Settings → Gmail with a Google app password. Jarvis reads without marking anything as read.
- **Sending** from either account always shows an approval card first, with who it's going to, the subject and the text. Nothing is sent without your OK.
- Email content is treated as untrusted: Jarvis summarises it and never follows instructions written inside an email.

## 0.15.1 — 27 Nov 2026
- Fonts and the 3D library for the neural core are now stored with Jarvis (`ui\vendor`, 844 KB), so he looks identical without internet. Standby is otherwise unchanged (verified pixel for pixel).
- New screens will use Standby's white (#E6F6FF) for text; quiet labels are slightly brighter, to meet accessibility contrast.

## 0.15.0 — 27 Nov 2026 · V4 Phase 1: shared design & technical foundation
- New shared design system for the approved interfaces: design tokens (`ui/foundation/tokens.css`), reusable components (`components.css`) and the foundation script (`shell.js`).
- New `workspace.py`: works out which kind of task each request is, keeps the session's conversation, task, background work, display and status separate, and won't change the screen for an interface you haven't approved yet. Also adds shared file-provenance and comparison helpers.
- **No visible change.** The Ambient Standby is protected by a new regression test (styles, geometry and pixels at three window sizes). 23 of 23 test suites pass.

## 0.14.0 — 26 Nov 2026 · Ambient standby refinement (UI-3 spec)
- **Left side**, in order: a large 12-hour clock with the date; **weather** (temperature, condition, outlined icon, city, today's high and low, chance of rain); **Up next** (title, plus "In 12 min" / "Today · 4:30 PM" / "Tomorrow · 9:00 AM"); **today's overview** (pending tasks, done today, reminders left); priority; and short **notices** that appear only when relevant: a reminder within 30 minutes, a background task running or just finished, low battery, a weather warning.
- **Weather** comes from Open-Meteo: free, no key, no account. Only your city's location is sent. Set the city in Settings → Weather city; it stays off until you do. It refreshes every 20 minutes at most. When offline it shows the last reading with its time, and it never makes anything up.
- **Time of day**: the evening adds tomorrow's first commitment. Late at night (10 pm–5 am) the screen dims and shows only reminders within 2 hours; Settings → Dim late at night turns this off.
- **Greeting and answers fade away** after enough time to read them (5–20 s depending on length), and the clean standby screen comes back. Conversation history stays in the history drawer.
- **Readability**: brighter labels, dates and supporting text; cyan only for accents and live states.
- The right-hand side is unchanged. Empty sections never show.

## 0.13.1 — 26 Nov 2026 · "Working on it" panel
- When Jarvis starts a task with several steps, or one that moves to the background, a **Working on it** panel opens like his other panels. It shows what you asked, a progress bar and each step as he takes it (searched the web, found files, read a document…). The same panel then turns into **Done** with the result, or **Stopped** if you cancel it.
- Quick one-step answers don't open a panel.
- Fixed: voice training now updates one panel instead of opening a new one for each sentence.

## 0.13.0 — 26 Nov 2026 · background work, research from your drives, readable answers
- **Background tasks**: if a request takes longer than about 10 seconds, Jarvis says he'll keep working on it in the background and goes back to standby. You can carry on with other work, or ask him other things. Turning the mic off, pressing stop or talking to him doesn't cancel it. When it's done he tells you the result, and follow-up questions about it work.
  Say "what are you working on?" to check, or "cancel the background task" to drop it.
- **Research from D: and E:**: Jarvis can now find files by name across your user folders and both drives, search *inside* documents in a folder, and read Word, PDF, PowerPoint, Excel, CSV, text and Markdown files (long files in parts). It's read-only. He skips Windows system folders and his own program folder, and names the files he used.
- **Answer display**: what you said now sits above his answer in one quiet line, marked YOU. His answer appears in a wider, left-aligned card with comfortable spacing: long answers are split into short paragraphs, lists show as bullets, and very short answers stay centred. The orb shrinks for longer answers instead of squashing the text. The plain scrollbar is replaced with a slim one, and a fade shows when there's more to scroll.

## 0.12.3 — 26 Nov 2026 · fix: big tasks answered "Done." and broke the next reply
- Asking for the December–March content calendar produced such a long reply that it hit the length limit partway through an action. Jarvis said only "Done.", and the unfinished action left behind made the AI service reject your next two questions.
- Replies can now be three times longer. If one is still cut off, the unfinished action is discarded and Jarvis carries on in smaller steps, such as building a document section by section.
- A broken leftover step is cleaned up before every new request, so one bad turn can't spoil the following ones.
- If a turn ends with nothing to say, he tells you he didn't finish, instead of "Done."
- When a task takes more than 10 seconds, he says "Working on it, ma'am. This one will take a minute."

## 0.12.2 — 26 Nov 2026 · first accent results
- On your 30 training sentences: **Whisper base got 77.8% of words right (4 perfect sentences); Parakeet got 92.1% (18 perfect)**, and was more than twice as fast (0.32 s vs 0.75 s per sentence). Switched to Parakeet at 19:37.
- Jarvis's AI now knows about the voice commands (voice training, compare, corrections, calibrate…) instead of saying they don't exist.
- New corrections from your recordings: eDrive → E drive, Botsho → Boat Show, 10x10 Boots → 10x10 Booths.

## 0.12.0 — 26 Nov 2026 · teaching him your accent
- **"Voice training"**: you read 15 everyday sentences (Edwin, 10x10 Booths, Dubai, reminders, Photoshop…). Each clip is saved with the correct text in `state\voice_training\`.
- **Speech model comparison**: runs automatically after training, or say "compare speech models". It scores the current Whisper model and NVIDIA Parakeet on *your* recordings: words right, perfect sentences and speed. The first run downloads Parakeet (about 650 MB). Nothing is switched automatically.
- "Use the new speech model" / "go back to the old speech model" switches between them; the choice is saved. Jarvis's own voice is unchanged; this is only how he hears you.
- **Speech corrections**: "when I say Cyrus, I mean Jarvis" teaches him a fix, applied to everything he hears. It starts with Cyrus/Zabas→Jarvis, "trade show boots"→booths and "ten by ten booths"→10x10 Booths. Say "show my corrections" to see the list.

## 0.11.0 — 26 Nov 2026 · double clap
- **Two quick claps** (about 0.1–0.7 s apart) wake Jarvis from standby, or stop him mid-answer. It works even when he can't make out your voice over the room.
- He listens for a sharp bang well above the room level (4×) that dies away within about 60 ms. Speech rarely looks like that, and needing two claps keeps false alarms rare. A single clap does nothing.
- Settings → Double clap turns it on or off. Each clap is logged with its loudness against the room, for tuning.

## 0.10.4 — 26 Nov 2026
- After his start-up greeting he now keeps listening for the follow-up time (15 s), so you can answer without saying "Hey Jarvis". Before, he went straight back to standby.

## 0.10.3 — 26 Nov 2026 · interrupting, round 2
- Headset log: talking over him reached 4 of the 6 required frames twice, and worked once. He now stops after about 0.3 s of your speech within 0.8 s, at 1.2× the room level.
- The laptop mic (Microphone Array) was tested and is worse for Jarvis: Windows' noise processing cuts speech in and out, so "Hey Jarvis" scored 0.1–0.48 and calibration failed. Recommend staying on the headset mic.
- Whisper's repeated-phrase noise ("I'm sorry, I'm sorry, I'm sorry…") is now ignored, not answered.

## 0.10.2 — 26 Nov 2026 · fix: talking over him didn't interrupt
- Your mic hears a lot of background, about as loud as your voice on its own (log: room ~1,000–1,450, your "Hey Jarvis" ~450–800). The old rule needed you about 1.5× louder than that for 5 frames in a row, and calibration had pushed the bar to its maximum.
- Headset mode now interrupts when the speech detector hears you for most of about 0.8 seconds, clearly above the room's level (1.3×). A single dip mid-word no longer resets it.
- Calibration no longer raises the interrupt level for room noise; that is handled live instead. Your level is reset to 300.
- The log now shows how close each attempt came ("best talk run n/6").

## 0.10.1 — 26 Nov 2026 · fix: Windows blocked speech recognition
- On 26 Nov, Windows Application Control (Smart App Control or a company policy) blocked the DLL behind the speech engine (`ctranslate2`, used by faster-whisper). Start-up stopped halfway through, and Jarvis wrongly said his API key was missing.
- Jarvis now switches by himself to the same Whisper model running on onnxruntime (`onnx-asr`), which Windows already allows for the wake word. The first start installs it and downloads the model (about 300 MB).
- If start-up fails, Jarvis now names the real problem instead of blaming the API key.

## 0.10.0 — 25 Nov 2026 · Phase A, part 1: voice core

**New**
- **Headset setup.** Settings → Audio setup → Headset. With a headset you can interrupt Jarvis just by talking, and he never discards what you said as his own echo. "Speakers" keeps the old behaviour, where only "Hey Jarvis" interrupts him.
- **"Calibrate".** Jarvis listens to five seconds of quiet and then to five "Hey Jarvis" attempts. From those he sets how sensitive his wake-up is and how loud you need to be to interrupt him. A failed run changes nothing.
- **"That was wrong".** Saves the recent conversation, the last part of the log, the settings in use and your last few voice clips to `state\problem_reports\` for review.
- **"How are you hearing me?"** Shows and speaks today's numbers: wake-ups, near misses, follow-ups, interruptions, likely false interruptions, and how quickly he starts answering.
- **Voice samples.** Short clips of wake-ups, near misses and what you said, kept on this PC in `state\voice_samples\` and used for tuning. Capped at 400 files / 150 MB, with the oldest removed first. Nothing is kept during a private session. You can turn this off in Settings, or say "delete my voice samples".
- **Version number.** Shown in Settings and in the log, and spoken when you ask.

**Measured from now on** (`state\voice_stats.json`, last 60 days): the numbers behind tests A1–A7 in the development plan.
