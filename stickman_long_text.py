"""The text of a stickman long video (stickman_long.py): the two prompts (the outline, the scenes of one part), the
subtitles and the manifest. Kept apart so stickman_long.py stays under 800 lines. The LLM only fills checked JSON; it
never writes animation code."""

import re
from datetime import datetime

import stick_templates as st


def word_times(vo, dur, start):
    """[(word, seconds)] with sm-core.js's cue weights (stick_templates.cue_time, for every word)."""
    acc, ws = 0.0, []
    for raw in vo.split():
        clean = re.sub(r"[^\w']|_", "", raw).lower()
        ws.append((raw, acc))
        acc += max(2, len(clean)) + 1.5 + (3 if re.search(r"[,;: -]$", raw) else 0) + (6 if re.search(r"[.!?]$", raw) else 0)
    return [(w, start + dur * a / (acc or 1)) for w, a in ws]


def srt(clips, per=7):
    """Subtitles (out/film.srt) from the cue estimates, at most `per` words a cue."""
    def ts(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    cues, t0 = [], 0.0
    for c in clips:
        if c.get("vo"):
            ws, end = word_times(c["vo"], c["dur"], t0 + c["voStart"]), t0 + c["voStart"] + c["dur"]
            for k in range(0, len(ws), per):
                stop = ws[k + per][1] if k + per < len(ws) else end
                cues.append((ws[k][1], stop, " ".join(w for w, _ in ws[k:k + per])))
        t0 += c["duration"]
    return "".join(f"{n}\n{ts(a)} --> {ts(b)}\n{text}\n\n" for n, (a, b, text) in enumerate(cues, 1))


def manifest(sp, music, meta, total):
    """What went into the film (every key the Long video page reads). lf_finish.manifest can't be used: its voice_name
    looks a Kokoro voice up in the Edge table."""
    return {"title": sp["title"], "made": datetime.now().isoformat(timespec="seconds"), "seconds": round(total, 1),
            "look": "stick figures drawn in code (Stickman Kino)",
            "script": "written by the LLM set in MoneyPrinterTurbo as checked scene plans (it never writes animation code); a person approves it",
            "voices": {"Narrator": sp["narrator"]["voice"]},
            "picture": "drawn in code by Stickman Kino (MIT) and rendered with HyperFrames on this PC; no stock footage, no picture or video generator, no real people",
            "sound_effects": "synthesised by Stickman Kino on this PC; nothing downloaded",
            "music": [{"file": n, "source": s} for n, s in music],
            "claims": [{"scene": s["id"], "claim": f["claim"], "check": f["check"]} for s in sp["scenes"] for f in s["facts"]],
            "disclosure": "The characters are stick figures and the voice is AI (Kokoro). YouTube's altered-or-synthetic-content question is about "
                          "realistic depictions of real people, places or events, and none of this film is."}


def outline_prompt(topic, minutes, speed=1.0, history=(), lessons=""):
    import stickman_long as sl
    lo, hi = sl.word_window(6, 46, speed)
    pairs = [f"{h.get('engine')}+{h.get('open_type')}" for h in list(history)[:3]]
    metaphors = [h.get("metaphor") for h in list(history)[:10] if h.get("metaphor")]
    return f"""You plan a faceless 16:9 YouTube video of about {minutes} minutes for a channel on the psychology of persuasion and
marketing tricks. It is narrated by one voice over animated stick figures, props, numbers and charts. Original writing only.
Topic: {topic}
{lessons}
Rules:
- Shape: a cold open of 55-75 spoken words, then 5 to 7 chapters of 145-290 words each, then a close of 35-60 words.
  All "words" fields together add up to {lo}-{hi}.
- "promise": what the viewer gets, with a number (e.g. "3 pricing tricks"). Each of the 3 "titles" is under 60 characters and
  contains the promise word for word.
- "engine": one of {list(sl.ENGINES)}. "open_type": one of {list(sl.OPEN_TYPES)}. "metaphor": one everyday image that runs through the film.
- Exactly one chapter has "pivot": true: the turn of the argument, starting 45-55% of the way through the words.
- Chapter "title": 2 to 5 words, never chapter, part, section, hook, payoff or twist. "tease": up to 15 words that pull into the
  next chapter. "diagram": one of number|chart|flow|icons|versus that shows the chapter's idea. The last chapter answers
  "central_question".
- "claims": every factual claim, each with "source" (study, author, year) or "illustrative": true. Only claims you are sure of.
- "thumbs": 3 options, "text" up to 4 words.{f" Do not use these engine+opening pairs: {pairs}." if pairs else ""}{f" Do not reuse these metaphors: {metaphors}." if metaphors else ""}
JSON rules: valid JSON only; no line breaks inside strings.
Reply with ONLY this JSON:
{{"title":"","promise":"","central_question":"","metaphor":"","engine":"","open_type":"","titles":["","",""],
 "thumbs":[{{"text":"","figure":"","prop":""}}],"description":"2-3 sentences","tags":["up to 15"],"claims":[{{"claim":"","source":""}}],
 "cold_open":{{"words":65,"purpose":""}},
 "chapters":[{{"id":"ch1","title":"","question":"","answer":"","tease":"","mechanism":"","case":"","pivot":false,"words":200,"diagram":"chart"}}],
 "close":{{"words":45,"purpose":""}}}}"""


SLOTS = """  hook / props: {"props":[{"name","label" (up to 8 characters; digits only if said),"at"}] 1 to 3,"mark":{"kind":"x|glow|grey|shrink|grow","prop":index,"at"}}
    a prop must be named in that scene's words (its name or a plain synonym: cash for money, shop for store)
  versus: {"left":{"title","prop"},"right":{"title","prop"},"winner":"left|right","at"}  (both props said)
  number: {"value":<the number said>,"prefix":"","suffix":"%","label","say":"<the number exactly as spoken>","at"}  (a figure from the claims below)
  chart: {"kind":"bar|line","bars":[{"label" (up to 8 characters),"value"}] 2 to 4,"suffix","source":"study, author, year","at"}
    only real numbers with a real source; never a made-up chart
  flow: {"nodes":[{"label" (up to 14 characters),"at"}] 2 to 4}  (one step per spoken cue word)
  icons: {"prop","k":<k>,"say":"<k> in ten, as spoken","at"}  (k of 10 people or things; a figure from the claims below)
  myth: {"myth" (up to 6 words),"fact" (up to 6 words),"at_strike","at_swap"}
  story: {"set":"room|office|city|park|stage","move":{"do":"walk|run|sneak|jump|sit|fall","to":prop said,"at"},"hold":false}"""


def _what(o, part, n):
    if part["kind"] == "cold":
        return f"""This part: the COLD OPEN, about {part['words']} words in {n} scenes. {o['cold_open']['purpose']}
- Scene 1's first sentence: 10 words or fewer, a plain statement naming a concrete object or a number; never a greeting,
  a question, "today" or "in this video". Scene 1's template is "hook".
- Say the promise ("{o['promise']}") in the first two sentences, with its number."""
    if part["kind"] == "close":
        return f"""This part: the CLOSE, about {part['words']} words in {n} scenes. {o['close']['purpose']}
- Call back the cold open's first image, then point to the next video with the word "next". Nothing else: no summary list,
  no "subscribe", no "like". The last scene may use the "payoff" template ({{"gesture","at"}}): the opening props come back."""
    c = next(c for c in o["chapters"] if c["id"] == part["id"])
    return f"""This part: chapter "{c['title']}", about {part['words']} words in {n} scenes.
Question: {c['question']} Answer: {c['answer']} Mechanism: {c['mechanism']} Case: {c['case']}
End on this tease: {c['tease']}{" This chapter is the turn of the argument." if c['pivot'] else ""}
- At least one scene uses a diagram template (number, chart, flow, icons or versus); this chapter suits "{c['diagram']}"."""


def part_prompt(outline, part, props, prev=None):
    """One call: the scenes of the cold open, one chapter, or the close."""
    o, n = outline, max(2, round(part["words"] / 24))
    prev_line = f'\n- The scene before this part used "{prev}"; do not start with it.' if prev else ""
    sourced = [c["claim"] for c in st.sourced_claims(o.get("claims", []))] or "none"
    return f"""You write one part of a narrated stick-figure video (16:9) for a channel on the psychology of persuasion and marketing.
Film: "{o['title']}". Promise: {o['promise']}. Central question: {o['central_question']}. Running metaphor: {o['metaphor']}.
Chapters: {[c['title'] for c in o['chapters']]}.
{_what(o, part, n)}
Rules:
- Every scene has 18 to 30 spoken words, one or two sentences, no sentence over 18 words. Plain spoken English.
- Never name the structure: chapter, part one, section, hook, payoff, twist, subscribe, "in this video". Just tell it.
- "headline": 2 to 6 words on screen naming the concrete thing or number, exactly one word in [brackets], said in the scene.
  Never 'X is not Y'.
- "template" per scene; never the same template twice in a row.{prev_line} Its "slots":
{SLOTS}
- Every "at" is one word from that scene's "vo", when the thing appears.
- Statistics: say a number or share only if it is in one of these sourced claims, written the same way: {sourced}.
  The number and icons templates must show one of those figures; with none, use other templates.
- Props ONLY from this list: {", ".join(props)}
- "action": {{"do": one of {list(st.GESTURES)}, "at": a word from vo}}.
JSON rules: valid JSON only; inside strings use single quotes for quoted phrases and no line breaks.
Reply with ONLY this JSON:
{{"scenes":[{{"vo":"...","headline":"The cheap [popcorn]","accent":"a1|a2|a3","template":"props","slots":{{}},"action":{{"do":"shrug","at":"..."}}}}]}}"""
