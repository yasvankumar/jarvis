# JARVIS: your design & social media co-pilot at 10x10 Booths

Say **"Jarvis, ..."** and it listens, thinks (using Claude), searches the web when needed, and answers out loud. It already knows the 10x10 brand kit (reds, greys, Plus Jakarta Sans / Bai Jamjuree, the no-faces rule, who your posts are for).

Your real design work stays in Adobe. Jarvis handles everything around it.

## What to say

| Job | Say something like... | What you get |
|---|---|---|
| **Daily briefing** | "Good morning" / "brief me" | Notes, trade shows coming up in the UAE & US, competitor news, today's top move |
| **Intel** | "What's Freeman posting lately?" / "shows in Dubai next month" | Sourced, confidence-labelled answer + opportunity for 10x10 |
| **Monthly report** | "Monthly report" | Leadership version + plain-language all-company version, from exports in `data/` |
| **Brainstorm** | "Give me concepts for the Arab Health pre-event post" | 5 on-brand concepts with varied layouts (safe, bold, unexpected), saved to `reports/` |
| **Design review** | "Review my design" | Critique of the newest image in `review/`: top 3 fixes ranked, and it checks against your manager's past notes |
| **Emails** | "Draft a reply to the printer about the delay" | A draft in your voice, copied to your clipboard (Jarvis never sends anything) |
| **Quick designs** | "Make an OG image for the Gulfood blog" / "a dark geometric background, 1920 by 1080" | An editable **SVG** in `designs/` that opens straight in Illustrator |
| **Social handoff** | "Resize for socials" / "caption this" | 6 platform crops of your `review/` image + LinkedIn & IG captions with hashtags on your clipboard |
| **Feedback log** | "Note this feedback: headline too small on mobile" | Saved to `feedback.md`; future reviews flag repeats |
| **Notes** | "Add a note: chase the Gulfood render" | Added to `notes.md` |
| **Stop** | "Goodbye" | Shuts down |

For 30 seconds after Jarvis answers, you can ask a follow-up without saying "Jarvis".

## Your folders

- `review/`: export a PNG/JPG here when you want a review or social crops. Jarvis always uses the **newest** file.
- `designs/`: Jarvis's SVG banners, OG images, backgrounds and social crops.
- `my_style/`: paste 3–5 emails you've written, one per `.txt` file, so drafts sound like you.
- `data/`: monthly Metricool / LinkedIn / Instagram exports (CSV or XLSX).
- `reports/`: brainstorms, reviews, intel and monthly reports (Markdown).
- `feedback.md` / `notes.md`: running logs.

**About social crops:** they're centre crops, so glance at each one, and nudge any where the subject sits near an edge.

---

## One-time setup (Windows, about 10 minutes)

1. **Install Python 3.11+** from python.org. During install, tick **"Add Python to PATH"**.
2. **Unzip this `jarvis` folder** somewhere easy, for example `Documents\jarvis`.
3. **Install the parts.** Open the folder, type `cmd` in the address bar, press Enter, then run:
   ```
   pip install -r requirements.txt
   ```
   (If PyAudio fails, run `pip install pipwin` then `pipwin install pyaudio`.)
4. **Add your API key.** Get one at console.anthropic.com → Settings → API Keys. This is billed separately from your Claude subscription; normal daily use costs cents, while design reviews and SVG designs cost a bit more each. Rename `.env.example` to `.env`, open it in Notepad, and paste the key after `ANTHROPIC_API_KEY=`. Keep this file private.
5. **Make sure your brand fonts are installed on Windows** (Plus Jakarta Sans, Bai Jamjuree), so SVGs render correctly in Illustrator and the browser.
6. **Test by typing first:** run `python jarvis.py --text`, then type `brief me`.
7. **Go voice:** double-click **`start_jarvis.bat`**.

**Optional:** to start Jarvis when Windows boots, press Win+R, type `shell:startup`, and put a shortcut to `start_jarvis.bat` in that folder.

## Customising
- **Brand kit, jobs, tracked competitors, social sizes:** edit `prompts.py` (plain English).
- **Voice speed, wake word, model:** edit `.env`.

## Troubleshooting
- *It never responds:* check the mic is the Windows default input. Speech recognition uses Google's free service, so it needs internet.
- *"Missing ANTHROPIC_API_KEY":* Windows may have saved the file as `.env.txt`. Rename it.
- *SVG text looks wrong:* the brand font isn't installed, so it fell back to Arial.
- *Wrong voice:* Windows Settings → Time & language → Speech → add a voice.
