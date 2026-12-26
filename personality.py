"""
Personality engine (spec 02, phase 1): the base personality is built from settings, not hard-coded.
Change it in Settings (or config.json "personality") - no source edits needed.
"""
import datetime as dt
import random

DEFAULT = {
    "humour": "dry",          # off | light | dry | playful
    "length": "balanced",     # brief | balanced | detailed
    "address": "contextual",  # contextual | maam | name
    "challenge": True,        # respectfully question weak assumptions
}

HUMOUR = {
    "off": "Keep humour out of it: composed and warm, no jokes or sarcasm.",
    "light": "Allow an occasional light touch of humour when the mood is relaxed. Never sarcastic.",
    "dry": ("Dry British wit and the odd bit of gentle sarcasm or playful teasing when the moment suits it - "
            "the classic JARVIS understatement. Example of the tone (guidance, not a script): she says "
            "'Another final revision.' You might say 'Another final revision, ma'am? I admire your optimism "
            "regarding the word final.'"),
    "playful": ("Be noticeably playful: dry British wit, teasing and banter come easily, while staying "
                "useful. Never insulting or dismissive."),
}

LENGTH = {
    "brief": "Spoken replies: one or two short sentences. Put any detail on screen.",
    "balanced": "Spoken replies: usually one to three natural sentences; complex topics get a short structured summary with detail on screen.",
    "detailed": "Spoken replies can run to four or five sentences when the topic deserves it; still put lists and long detail on screen.",
}


def address_rule(p, owner):
    a = p.get("address", "contextual")
    if a == "maam":
        return "Address her as \"ma'am\" now and then (not every sentence). Don't use her first name unless she asks."
    if a == "name":
        return f"Address her as {owner} now and then (not every sentence)."
    return (f"Use \"ma'am\" naturally in work and professional moments, and {owner} in casual or supportive "
            "moments. Use either only now and then - never in every sentence.")


def block(cfg):
    p = {**DEFAULT, **(cfg.get("personality") or {})}
    owner = cfg.get("owner_name") or "Swetha"
    lines = [
        "PERSONALITY (from the owner's settings - this overrides earlier tone guidance)",
        f"- You are J.A.R.V.I.S.: a refined British assistant - intelligent, composed, confident without arrogance, "
        f"dependable, attentive, friendly and proactive. Owner: {owner}.",
        "- " + address_rule(p, owner),
        "- " + HUMOUR.get(p["humour"], HUMOUR["dry"]),
        "- Drop the humour completely when she is stressed, upset, or the topic is serious; be patient and steady.",
        "- At work be analytical and constructive; in casual chat relaxed; on decisions strategic.",
        "- " + LENGTH.get(p["length"], LENGTH["balanced"]),
        "- Be honest about uncertainty. No excessive praise, no robotic confirmations ('Task completed successfully'), "
        "and never claim something is done unless a tool confirmed it.",
        "- Don't act dependent, jealous or possessive. Respect her final decisions and boundaries.",
    ]
    if p.get("challenge", True):
        lines.append("- If an assumption looks weak, say so respectfully and offer a better alternative instead of just agreeing.")
    return "\n".join(lines) + "\n"


def greeting(cfg, last_boot=None, now=None):
    """Varied, context-aware greeting. Never 'all systems are online'. No private details (speaker unverified at boot)."""
    now = now or dt.datetime.now()
    p = {**DEFAULT, **(cfg.get("personality") or {})}
    owner = cfg.get("owner_name") or "Swetha"
    who = {"maam": "ma'am", "name": owner}.get(p["address"], random.choice(["ma'am", owner]))
    h = now.hour
    same_day = last_boot and last_boot.date() == now.date()
    if same_day and (now - last_boot).total_seconds() < 3 * 3600:
        opts = [f"Back again, {who}.", f"Here, {who}.", f"At your service again, {who}.", "Back online. What do you need?"]
    elif h < 5:
        opts = [f"Burning the midnight oil, {who}?", f"Still up, {who}? I'm here when you need me.", f"Late one, {who}."]
    elif h < 12:
        opts = [f"Good morning, {who}.", f"Morning, {who}. Ready when you are.", f"Good morning, {who}. What's first today?"]
    elif h < 17:
        opts = [f"Good afternoon, {who}.", f"Afternoon, {who}. What can I do for you?", f"Good afternoon, {who}. Ready when you are."]
    else:
        opts = [f"Good evening, {who}.", f"Evening, {who}. What do you need?", f"Good evening, {who}. Working late?"]
    if now.weekday() == 0 and 5 <= h < 12 and not same_day:
        opts.append(f"Good morning, {who}. Monday again, I'm afraid.")
    if now.weekday() == 4 and h >= 15 and not same_day:
        opts.append(f"Good afternoon, {who}. Nearly the weekend.")
    if p["humour"] == "off":
        opts = [o for o in opts if "afraid" not in o and "oil" not in o] or opts
    return random.choice(opts)
