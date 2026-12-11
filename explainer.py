"""Narrated explainer videos: one calm narrator over flat vector illustrations that Claude draws scene by scene and the
HyperFrames kit brings to life (parts bob, swim, sway; things appear as the narration names them; the camera pushes in).
No characters, no paid video or picture service. A "master prompt" suggests niches and topics first.

    run_daily.bat --explainer-niches [hint]       -> work/explainer_niches.json, read by the Explainer page
    run_daily.bat --explainer job.json            job = {"topic", "niche", "format": "short" | "long", "seconds", "gates"}
A Short (vertical, 30-70 s) lands in Review like every Short; a long video (16:9, 1-10 min) is a film on the Long video
page, approved and uploaded from there. Either way nothing is posted until you approve it.

The stages are the long-film ones (longform.py): the write stage makes the script AND the drawings (art/<scene>.svg, kept
as they arrive so a stopped run resumes), so every later stage can be redone without the LLM."""

import json
import math
import re
import sys
import zlib
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import lf_finish
import lf_plan
import lf_screenplay as sc
import longform as lf

WORLD = {"long": (1920, 1080), "short": (1080, 1920)}       # the drawing's canvas: the frame itself, so nothing is cropped
LENGTHS = {"short": (20, 70), "long": (60, 600)}            # seconds the app accepts
# Edge, pauses included. Shorts measured 3.06-3.43 words/s at 62 s (2026-12-07): at 3.1 a fast take of 184 words ran
# 53.6 s, too short for 60-65 s even slowed to 0.9x, so the target is 3.2 (about 198 words for 62 s)
WORDS_PER_SECOND = {"short": 3.2, "long": 2.85}
# a Short at 2.85 ran 35.3 s for 40 s even slowed to 0.925x: the script was too short; 3.1 with voice_rate 1.1 (2026-11-30)
SHOWS = ("art", "draw", "type", "chart", "line")                  # how a scene is pictured (longform/kit/art.js)
RATE_FIX = (0.9, 1.15)                                       # how far the voice may be slowed or sped to land the length
ART_BATCH, ART_MAX = 3, 24000                                # scenes drawn per call; characters a cleaned drawing may have
MOVES = ("bob", "drift", "swim", "sway", "spin", "pulse", "blink")
# Dropped from a drawing: anything that runs code, loads something, carries text, or animates on its own clock (the render
# seeks a paused timeline, so only the kit's tweens are frame-exact).
STRIP = re.compile(r"<!--.*?-->|<(script|style|foreignObject|text|animate\w*|set|image|title|desc|metadata)\b[^>]*?(?:/>|>.*?</\1\s*>)", re.S | re.I)
NO_ATTR = (re.compile(r"""\s+on\w+\s*=\s*("[^"]*"|'[^']*')""", re.I),                         # event handlers
           re.compile(r"""\s+(?:xlink:)?href\s*=\s*("(?!#)[^"]*"|'(?!#)[^']*')""", re.I),       # links out of the drawing
           re.compile(r"""\s+[\w:-]+\s*=\s*"[^"]*(?:url\(\s*['"]?(?!#)|animation|transition|@import|javascript:)[^"]*\"""", re.I))


def niches_file():
    import daily_shorts as e
    return e.WORK / "explainer_niches.json"


# ---- Prompts ----------------------------------------------------------------------------------------

def niches_prompt(n=6, used=(), hint=""):
    """The "master prompt": niches and sub-niches that suit a faceless animated explainer channel, each with topics."""
    return f"""You are a YouTube strategist who builds faceless animated explainer channels: flat 2D vector animation, one calm narrator, simple fact cards, 30-second Shorts and 3-10 minute videos.
{('The channel owner is interested in: ' + hint) if hint else 'Range widely within persuasion and marketing: how stores, ads, pricing and apps steer what people buy and do.'}
Suggest {n} niches that suit this format and can grow a channel:
- each a broad niche with one specific sub-niche (e.g. 'Persuasion' -> 'Pricing tricks in stores');
- "why": who watches, why they watch to the end, whether it is evergreen, how crowded it is (one or two sentences);
- 5 specific video topics in it, each a curiosity title under 10 words built on well-documented facts (e.g. 'Why the middle price is the one you pick'), safe for all ages, easy to show with simple drawings (generic drawn people and invented products, shops, screens, diagrams; no real people, brands or logos);
- none of these topics, already made: {list(used)[-40:]}.
JSON rules: valid JSON only, no line breaks inside strings.
Reply with ONLY this JSON: [{{"niche":"...","sub_niche":"...","why":"...","topics":["..."]}}]"""


def topics_prompt(niche, used=(), style_line=""):
    return (f"Give 8 topics for faceless animated explainer videos (flat vector drawings, a narrator) in this niche: {niche or 'the psychology of persuasion and marketing: stores, ads, pricing and apps'}. "
            "Each a curiosity title under 10 words built on well-documented facts, safe for all ages, easy to show with simple drawings "
            "(generic drawn people and invented products, no real people, brands or logos), "
            f"not these: {list(used)[-40:]}. {style_line + '. ' if style_line else ''}Reply with only a JSON array of strings.")


STOP = set("a an the of to in on for and or but is are was were be how why what when who which that this these those it its "
           "your you we they their our my his her with by from at as into about than then so do does did not no".split())
SAME = {"sold": "sell", "sells": "sell", "selling": "sell", "bought": "buy", "buys": "buy", "buying": "buy", "exhausted": "tired",
        "sleepy": "tired", "weary": "tired", "moms": "parent", "dads": "parent", "mothers": "parent", "fathers": "parent",
        "shoppers": "shopper", "customers": "shopper", "buyers": "shopper", "consumers": "shopper"}


def _content(topic):
    words = re.sub(r"[^a-z0-9 ]", " ", str(topic).lower()).split()
    out = set()
    for w in words:
        if w in STOP:
            continue
        w = SAME.get(w, w)
        out.add(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def topic_overlap(a, b):
    """How much two topics share: content words (stop words out, light stemming, a few synonyms) over the shorter topic's
    count. Plain Jaccard missed 'baby monitors sell peace to tired parents' against a longer used title about a mattress
    company selling peace of mind to exhausted parents (0.4); this scores it 0.57."""
    x, y = _content(a), _content(b)
    return len(x & y) / (min(len(x), len(y)) or 1)


def scene_count(seconds, fmt):
    return max(3, round(seconds / 10)) if fmt == "short" else max(4, round(seconds / 14))


def word_range(seconds, fmt):
    want = seconds * WORDS_PER_SECOND[fmt]
    if fmt == "short":                                   # tight: a Short has 10 seconds of slack, not minutes
        # the floor is tight: a 40 s Short of 96 words ran 34.9 s even slowed to 0.9x (2026-11-29)
        return max(50, int(want * 0.95)), min(240, int(want * 1.15))   # a 190 cap left a 62 s Short a 188-190 word window
    return int(want * 0.75), int(want * 1.25)


HOOKS = ("a concrete-object paradox (the topic's everyday object doing the opposite of what it seems, to the viewer)",
         "a number shock (the one real number the trick itself earns or costs, never a side fact)",
         "a before/after (the same thing, two states, one change)", "a wrong common belief stated plainly, then contradicted by the next line",
         "a hidden-object reveal (the thing in plain sight that is doing the work on the viewer)")


def script_prompt(topic, seconds, fmt, lessons="", avoid=()):
    lo, hi = word_range(seconds, fmt)
    cues = sc.SHORT_CUES if fmt == "short" else sc.CUES
    kind = (f"This one is a vertical YouTube Short of about {seconds} seconds." if fmt == "short"
            else f"This one is a 16:9 YouTube video of about {round(seconds / 60, 1)} minutes.")
    extra = (', {"kind":"compare","left":{"title":"Myth","items":["..."]},"right":{"title":"Reality","items":["..."]}}, '
             '{"kind":"chart","title":"...","values":[3,5,9],"labels":["a","b","c"]}') if fmt == "long" else ""
    hashtags = '"hashtags":["..."],' if fmt == "short" else ""
    # the script formula of 20 of 20 reference Shorts (claude-animated-shorts STYLE_BIBLE.md); "line" joins rule 9 when that show exists
    arch = HOOKS[(zlib.crc32(str(topic).encode("utf-8")) + len(avoid)) % len(HOOKS)]     # varies by topic and by recent Shorts
    tall = f"""
- A Short is won or lost in its first 3 seconds, and it has no thumbnail: the hook IS the thumbnail; the first scene's picture already shows the strange thing, moving.
1. {sc.HOOK_RULE} Build it as {arch}.
2. Then 1-2 lines of concrete setting in present tense, in second person ('you'): a time, a price or a number.
3. Escalate in 3-4 short beats where the stakes climb.
4. Then explain the one real mechanism through an everyday comparison the viewer has lived; no stock phrases for the turn.
5. End on an ironic payoff that echoes the hook's key word; the video ends on the last word. No intro, no outro, no call to action.
6. Plain spoken English, contractions, sentences around 12-14 words and never over 18 (each sentence is one caption); use a term only if the next clause explains it.
7. Every number must be real and checkable; if you are unsure, call it illustrative or leave it out.
8. Every sentence is shown literally on screen; never narrate what the picture already shows.
9. Never use the same non-art show twice in a row; use `type` for at most a third of scenes; use at least one `type`, `chart` or `line` scene in every Short.
10. People are generic drawn figures and products are invented: no real people, brands or logos.
11. Hashtags: "hashtags" lists 1-3 single topic words from the script, no # and no spaces.
- A pattern interrupt every beat: a new "cam" on every beat, and a new scene every 8 to 10 seconds.""" if fmt == "short" else ""
    if fmt == "short" and avoid:
        tall += f"\n- Recent Shorts opened with: {list(avoid)}. Open with different first five words."
    shape = ("" if fmt == "short" else "\n- Shape: the first beat is the hook (under 12 words, the most surprising true thing); then explain step by step, one idea per scene, "
             "with concrete numbers, sizes and comparisons people can picture ('as heavy as a great white shark'); one twist ('here is the strange part'); "
             "an ending that pays off the hook then one closing line that invites a comment.")
    return f"""You write faceless animated explainer videos for YouTube: one calm, curious narrator over flat 2D vector illustrations that move gently, with a fact card now and then. {kind} Original writing only.
Topic: {topic}
{lessons}
Rules:{tall}
- About {int(seconds * WORDS_PER_SECOND[fmt])} spoken words in total (never under {lo} or over {hi}), in about {scene_count(seconds, fmt)} scenes. A scene is one illustration held for 2 to 4 beats; a beat is one or two spoken sentences, under 30 words.{shape}
- Facts: only what you are confident is true; where experts disagree, say so ('scientists think', 'about'). List every real-world claim the script makes in "claims" and set "check": true on any you are not certain of, so a person verifies it before upload.
- The text is read aloud: spell numbers the way they are spoken ('three hundred sixty million years'), no emoji, no stage directions, no abbreviations.
- "art": what the scene's illustration shows, for the illustrator: the main subject, the setting, what moves (one or two sentences). Never text; generic drawn people and invented products, no real people, brands or logos. Keep subjects and setting consistent from scene to scene.
- "show" per scene, how it is pictured: "art" (the illustration; the default), "draw" (the same illustration drawn on like a whiteboard: for a mechanism or a process), "type" (no illustration, the narration's own words large on screen: for the hook or the twist, at most a third of the scenes), "chart" (a bar chart instead of an illustration, only when the scene compares three or more real numbers: add "data":{{"title":"Bite force, newtons","values":[900,1800,7400],"labels":["Human","Lion","Fish"]}}), "line" (a line graph that draws itself while its big number counts up, only for one real number that grows or falls over time: add "data":{{"title":"Phones sold, millions","values":[1,4,12,40],"prefix":"","suffix":"M","decimals":0}}; the count lands on the last value, or on "final" if given). Never the same "show" other than "art" twice in a row; vary them so the video does not look like one picture after another.
- "style": ONE drawing style and palette for every illustration (e.g. 'flat vector, deep teal ocean palette with warm orange accents, soft gradients, rounded shapes').
- Each scene "title" is its on-screen headline: 2 to 5 words saying what that scene shows (e.g. 'Twenty-four jams, no sale'), never a section name like Hook, Setup, Escalation, Pivot, Mechanism or Payoff.
- "cam" per beat: "wide" (the whole picture), "mid" or "close" (in on the main subject). Change it every 2 or 3 beats; close for the most surprising fact.
- "cue" puts a fact card on screen while the beat plays, at most one per 20 seconds, kinds {list(cues)}: {{"kind":"stat","value":"3.5 m","label":"short label"}}, {{"kind":"list","title":"...","items":["...","..."]}}, {{"kind":"year","text":"360M years ago"}}, {{"kind":"stamp","text":"NO TEETH"}}, {{"kind":"quote","text":"...","who":"..."}}{extra}. Card text is shown, so digits are fine there.
- Narrator voice "deep" or "warm".
JSON rules: valid JSON only; inside strings use single quotes for quoted phrases (never unescaped double quotes) and no line breaks.
Reply with ONLY this JSON:
{{"title":"accurate title under 70 characters, no exaggeration","description":"YouTube description, 1-2 sentences","tags":["..."],{hashtags}"style":"...","narrator":{{"voice":"warm"}},
 "claims":[{{"claim":"a real-world claim the script makes","check":false}}],
 "scenes":[{{"title":"...","art":"...","show":"art","beats":[{{"text":"...","cam":"wide","cue":{{...}}}}]}}]}}"""


BATCH_FROM = 240                                             # seconds: a longer video is outlined first, then written a few scenes per call


def outline_prompt(topic, seconds, lessons=""):
    """A long explainer's plan without the narration: the scenes, how each is pictured, and its word budget."""
    words, n = int(seconds * WORDS_PER_SECOND["long"]), scene_count(seconds, "long")
    return f"""You plan faceless animated explainer videos for YouTube: one calm, curious narrator over flat 2D vector illustrations, animated charts and big kinetic type. This one is a 16:9 video of about {round(seconds / 60, 1)} minutes, about {words} spoken words. Original writing only.
Topic: {topic}
{lessons}
Plan it; the narration is written later, scene by scene, from this plan. Rules:
- About {n} scenes of 10 to 25 seconds. Shape: a cold open that hooks in the first 15 seconds; three or four chapters, each explaining ONE real mechanism with concrete numbers and comparisons people can picture; a midpoint twist; an ending that pays off the opening and invites a comment. "chapter": true on the first scene of each chapter (at most 5). A chapter scene also has \"rehook\": the question that chapter answers, under 8 words, phrased so the viewer wants the answer.
- "words" per scene: its share of the narration; the budgets add up to about {words}.
- "purpose": what that scene's narration says, specifically (the fact, the number, the turn), one sentence.
- "art": what the scene's illustration shows: the main subject, the setting, what moves. Never text, logos or real people's faces. Keep subjects consistent.
- "show": "art" (the illustration, the default), "draw" (the illustration drawn on like a whiteboard: for a mechanism or a process), "type" (the narration's words large on screen: the hook, the twist, at most one scene in five), "chart" (a bar chart, only for three or more real numbers, with "data":{{"title":"...","values":[3,5,9],"labels":["a","b","c"]}}), "line" (a line graph whose number counts up as it draws, only for one real number over time, with "data":{{"title":"...","values":[1,4,12,40],"suffix":"%"}}). Never the same non-art show twice in a row.
- "style": ONE drawing style and palette for every illustration.
- Facts: only what you are confident is true. List every real-world claim in "claims" with "check": true on any you are not certain of.
JSON rules: valid JSON only; inside strings use single quotes for quoted phrases and no line breaks.
Reply with ONLY this JSON:
{{"title":"accurate title under 70 characters","logline":"the one question the video answers","description":"YouTube description, 2-3 sentences","tags":["..."],"style":"...","narrator":{{"voice":"deep"}},
 "claims":[{{"claim":"...","check":false}}],
 "scenes":[{{"title":"...","chapter":false,"rehook":"","purpose":"...","words":40,"art":"...","show":"art"}}]}}"""


def check_outline(raw, seconds):
    """The outline as the beat writer (lf_screenplay.write_beats) takes it: narrator only, every scene with a word budget."""
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list) or not sc.clip(raw.get("style"), 300):
        raise ValueError('the reply needs a "style" and a list of scenes')
    scenes = [s for s in raw["scenes"] if isinstance(s, dict) and sc.clip(s.get("purpose"), 300)]
    want = scene_count(seconds, "long")
    if not want * 0.6 <= len(scenes) <= want * 1.5:
        raise ValueError(f"the outline has {len(scenes)} usable scenes; it should have about {want}")
    total = int(seconds * WORDS_PER_SECOND["long"])
    budget = [max(15, int(s.get("words") or 0)) for s in scenes]
    k = total / sum(budget)                                  # the budgets are rescaled to add up to the length asked for
    for i, s in enumerate(scenes, 1):
        s.update(id=f"s{i:02d}", words=max(15, round(budget[i - 1] * k)), room="void", cast=[], beats=[])
    return {**raw, "logline": sc.clip(raw.get("logline"), 200) + " (a narrated explainer: the narrator speaks every line, there are no characters)",
            "cast": [], "scenes": scenes}


def beats_prompt(sp, ids, done_tail):
    """The narration of a long explainer's scenes: short sentences, a promise, open loops, a pattern interrupt every 20-30 s,
    and scenes that pull into the next. Narrator only (no cast)."""
    rows = "\n".join(f'{s["id"]} [{s.get("show", "art")}{", CHAPTER asks: " + s["rehook"] if s.get("chapter") and s.get("rehook") else ""}] '
                     f'({s["words"]} words): {s["purpose"]}' for s in sp["scenes"] if s["id"] in ids)
    mine = ", ".join(ids)
    return f"""Write the script for scenes {mine} of the faceless animated explainer "{sp['title']}" ({sp.get('logline', '')}).
The narrator speaks every line: "who" is always "narrator". Full outline (the scenes you write are {mine}):
{rows}
{('The last beats already written: ' + done_tail) if done_tail else 'This is the start of the video: the first sentence is the hook.'}
Rules:
- A beat is one or two sentences. Most sentences 12 words or fewer, none over 18. After two longer sentences, a punch sentence of 5 words or fewer.
- Hit each scene's word budget (+-15%). Spell numbers the way they are spoken. No emoji, no stage directions, no abbreviations.
- The first sentence of the video is the hook: 10 words or fewer, the most surprising true fact. Never open with Did you know, Imagine, In this video, Today or Welcome.
- Within the first four beats say the promise: {sp.get('promise') or 'what the viewer will understand by the end'}.
- A scene that opens a question ends by asking it without answering it. A scene that pays it off names the question again, then answers it.
- A CHAPTER scene's first sentence asks its question.
- Every 20 to 30 seconds one pattern interrupt: a 3-word sentence, a reversal (\"But that is wrong.\"), or a direct question. No scene starts with So, Now or Next.
- Every scene's last sentence pulls into the next.
- The video's last sentence asks viewers one specific question that splits them into two sides. Never \"tell us in the comments\" or \"let me know\".
- Only facts you are confident are true.
- A [chart] or [line] scene says its key number aloud, in words, as its graph shows it.
JSON rules: valid JSON only; inside strings use single quotes for quoted phrases and no line breaks.
Reply with ONLY this JSON: {{"scenes":[{{"id":"{ids[0]}","beats":[{{"who":"narrator","text":"..."}}]}}]}}"""


def write_long(topic, seconds, ask_llm, lessons, say, folder):
    """An 8-10 minute script in pieces: the outline (one call), then the narration four scenes per call through the long
    films' beat writer. Every finished batch is saved (folder/outline.json), so a stop resumes where it was. A scene far
    off its word budget is written once more; then check_script judges the whole like a one-reply script."""
    path = Path(folder) / "outline.json"
    draft = json.loads(path.read_text(encoding="utf-8")) if path.exists() else \
        retrying(ask_llm, outline_prompt(topic, seconds, lessons), lambda raw: check_outline(raw, seconds), "outline", say, folder)
    save = lambda d: path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")   # noqa: E731
    save(draft)
    lo, hi = word_range(seconds, "long")
    for attempt in range(2):
        sc.write_beats(draft, ask_llm, progress=say, save=save, debug_dir=folder, prompt_fn=beats_prompt)
        try:
            return check_script(draft, seconds, "long")
        except ValueError as err:
            n = sc.spoken_words(draft)
            if attempt or lo <= n <= hi:
                raise
            say(f"{err}: rewriting the scenes furthest off their budget")
            off = sorted(draft["scenes"], key=lambda s: -abs(sum(sc.words(b["text"]) for b in s["beats"]) - s["words"]))
            for s in off[:max(1, len(off) // 4)]:
                s["beats"] = []
            save(draft)


def art_prompt(sp, scenes, world):
    w, h = world
    shape = ("a vertical canvas: stack the picture top to bottom, the main subject in the middle third, nothing important in "
             "the bottom quarter (captions go there)" if h > w else "a wide canvas: the main subject large, a little off centre")
    rows = "\n".join(f'{s["id"]} "{s["title"]}": {s["art"]}\n   narration: ' + " | ".join(f"{i}) {b['text']}" for i, b in enumerate(s["beats"], 1))
                     for s in scenes)
    return f"""You are the illustrator of an animated explainer film, "{sp['title']}". Draw one illustration per scene as an inline SVG, all in this one style: {sp['style']}.
Canvas: viewBox "0 0 {w} {h}", {shape}.
Rules:
- Flat 2D vector art like a modern animated documentary: bold simple shapes, soft gradients (in <defs>), a full-bleed background covering the whole canvas, the main subject large and recognisable, two to four supporting elements. Animals and objects anatomically right, friendly, not childish.
- No text, letters or numbers; generic drawn people and invented products, no real people, brands or logos. Do not use <text>, <image>, <script>, <style>, <foreignObject> or SMIL animation (<animate>, <set>). Colours as attributes (fill, stroke, opacity).
- Motion comes from classes on <g> groups: bob (floats up and down), drift (slides side to side), swim (glides and tilts), sway (rocks from its base: plants, tails), spin (turns slowly), pulse (breathes), blink (eyes). Give each scene 2 to 5 moving groups; the background stays still. Put a moving group's own transform on an inner group, not on the group with the class.
- data-beat="N" on a group makes it appear when the scene's beat N is spoken (N starts at 1): use it for what the narration introduces later.
- The root is <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" data-focus="x,y">, where x,y is the centre of the main subject (the camera pushes in there).
- Each SVG under 9000 characters.
Scenes:
{rows}
Reply with only the drawings, each one as a line '=== <scene id> ===' followed by its <svg>...</svg>."""


# ---- Checking what the LLM wrote ------------------------------------------------------------------------

def check_niches(raw, n=8):
    if not isinstance(raw, list):
        raise ValueError("the reply is not a JSON list")
    out = []
    for x in raw:
        if not isinstance(x, dict):
            continue
        topics = [sc.clip(t, 90) for t in (x.get("topics") or []) if isinstance(t, str) and t.strip()][:6]
        if sc.clip(x.get("niche"), 60) and topics:
            out.append({"niche": sc.clip(x.get("niche"), 60), "sub_niche": sc.clip(x.get("sub_niche"), 80), "why": sc.clip(x.get("why"), 300), "topics": topics})
    if not out:
        raise ValueError("no niche with topics in the reply")
    return out[:n]


FORMULA_WORDS = {"hook", "setup", "set up", "escalation", "stakes", "stakes climb", "pivot", "twist", "mechanism", "payoff", "pay off",
                 "climax", "progression", "intro", "introduction", "outro", "ending", "conclusion", "cold open", "reveal"}


def check_script(raw, seconds, fmt, avoid=()):
    """The script as the LLM wrote it -> a screenplay the long-film stages take (narrator only, no cast; claims as the first
    scene's facts). Raises ValueError with what to fix: the next try's prompt says it."""
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list) or not raw["scenes"]:
        raise ValueError("the reply needs a list of scenes")
    title, style = sc.clip(raw.get("title"), 100), sc.clip(raw.get("style"), 300)
    if not title or not style:
        raise ValueError('"title" and "style" must both be filled in')
    kinds = sc.SHORT_CUES if fmt == "short" else sc.CUES
    scenes = []
    for i, s in enumerate((s for s in raw["scenes"] if isinstance(s, dict)), 1):
        beats = []
        for b in (b for b in (s.get("beats") or []) if isinstance(b, dict)):
            beat = sc.clean_beat({**b, "who": "narrator"}, set())
            if not beat:
                continue
            beat.pop("emo", None), beat.pop("act", None)                    # nobody on screen to act it out
            if beat.get("cam") == "two":
                beat["cam"] = "mid"
            if beat.get("cue", {}).get("kind") not in kinds:
                beat.pop("cue", None)
            beats.append(beat)
        art = sc.clip(s.get("art"), 400)
        show = s.get("show") if s.get("show") in SHOWS else "art"
        data = (line_data if show == "line" else chart_data)(s.get("data"))
        if show in ("chart", "line") and not data:                                 # a chart with nothing to plot: the drawing, or the words
            show = "art" if art else "type"
        if beats and not art and show in ("art", "draw"):
            raise ValueError(f"scene {i} has no 'art' description for the illustrator")
        if beats:
            title = sc.clip(s.get("title"), 60)          # a section name ("Setup", "Payoff") is no headline: shown as a label, it says nothing
            title = "" if re.sub(r"[^a-z ]", "", title.lower()).strip() in FORMULA_WORDS else title
            scenes.append({"id": f"s{len(scenes) + 1:02d}", "title": title, "art": art,
                           "show": show, **({"data": data} if show in ("chart", "line") else {}),
                           "chapter": fmt == "long" and bool(s.get("chapter")) and show in ("art", "draw"), "rehook": sc.clip(s.get("rehook"), 48),
                           "room": "void", "tone": "day", "cast": [], "pos": {}, "start": {}, "beats": beats})
    vary_shows(scenes, fmt)
    marked =[s for s in scenes if s["chapter"]][:5]                 # at most five chapters, each numbered for the card
    for s in scenes:
        s["chapter"] = any(s is m for m in marked)
        s.pop("part", None)
    for k, m in enumerate(marked, 1):
        m["part"] = f"PART {k} OF {len(marked)}" if len(marked) >= 2 else ""
    if not scenes:
        raise ValueError("no scene has any beats")
    want = scene_count(seconds, fmt)
    if not want * 0.5 <= len(scenes) <= want * 1.6 + 1:
        raise ValueError(f"the script has {len(scenes)} scenes; it should have about {want}")
    voice = (raw.get("narrator") or {}).get("voice")
    sp = {"title": title, "description": sc.clip(raw.get("description"), 1000), "style": style, "cast": [],
          "tags": [sc.clip(t, 40) for t in (raw.get("tags") or []) if isinstance(t, str) and t.strip()][:15],
          "narrator": {"voice": voice if voice in ("deep", "warm") else "warm"}, "scenes": scenes}
    lo, hi = word_range(seconds, fmt)
    n = sc.spoken_words(sp)
    if not lo <= n <= hi:
        raise ValueError(f"the script has {n} spoken words; it must have {lo} to {hi}")
    if fmt == "short":                              # the playbook: hook, sentence length, no call to action, a fresh opening
        problem = sc.narration_problem(" ".join(b["text"] for S in scenes for b in S["beats"]), avoid)
        if problem:
            raise ValueError(problem)
        tags = [re.sub(r"[^A-Za-z0-9]", "", h) for h in raw.get("hashtags") or [] if isinstance(h, str)]
        sp["description"] = (sp["description"] + "\n\n" + " ".join("#" + h for h in tags[:3] if h)).strip()
    scenes[0]["facts"] = [{"claim": sc.clip(c.get("claim"), 160), "check": bool(c.get("check"))} for c in (raw.get("claims") or [])
                          if isinstance(c, dict) and str(c.get("claim", "")).strip()][:10]
    return sp


def vary_shows(scenes, fmt):
    """The show rules the prompt states but a script can break (an art/draw/art/draw Short): never the same non-art show
    twice in a row (the second becomes the drawing); in a Short, "type" on at most a third of the scenes, and at least one
    "type" or "chart" scene once there are 4 (the hook's scene shows its words). Raises ValueError when a scene that must
    become the drawing has no 'art' description."""
    def to_art(S, why):
        if not S["art"]:
            raise ValueError(f"scene {S['id']} {why}; give it an 'art' description or another show")
        S["show"] = "art"
        S.pop("data", None)
    for a, b in zip(scenes, scenes[1:]):
        if b["show"] != "art" and b["show"] == a["show"]:
            to_art(b, f"repeats the '{b['show']}' show of the scene before it")
    if fmt != "short":
        return
    for S in [S for S in scenes if S["show"] == "type"][math.ceil(len(scenes) / 3):]:
        to_art(S, "is one 'type' scene too many (at most a third of the scenes)")
    if len(scenes) >= 4 and not any(S["show"] in ("type", "chart", "line") for S in scenes):
        scenes[0]["show"] = "type"                         # no type or chart anywhere, so this makes no type twice in a row


def chart_data(raw):
    """{title, values, labels} a chart scene can plot (2 to 8 numbers of zero or more, a label each), or None."""
    if not isinstance(raw, dict) or not isinstance(raw.get("values"), list):
        return None
    values = [v for v in raw["values"] if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e15][:8]
    labels = [sc.clip(x, 24) for x in (raw.get("labels") or []) if isinstance(x, (str, int, float))]
    if len(values) < 2 or len(values) != len(raw["values"][:8]) or len(labels) < len(values) or not any(values):
        return None
    return {"title": sc.clip(raw.get("title"), 40), "values": values, "labels": labels[:len(values)]}


def line_data(raw):
    """{title, values, final, prefix, suffix, decimals} a line scene can draw (2 to 12 numbers of zero or more, one above
    zero, as claude-animation-skills graph/build.py checks), or None. The count lands on "final", the last value unless given."""
    if not isinstance(raw, dict) or not isinstance(raw.get("values"), list):
        return None
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e15   # noqa: E731
    values = [v for v in raw["values"][:12] if num(v)]
    if len(values) < 2 or len(values) != len(raw["values"][:12]) or not any(values):
        return None
    dec = raw.get("decimals")
    return {"title": sc.clip(raw.get("title"), 40), "values": values, "final": raw["final"] if num(raw.get("final")) else values[-1],
            "prefix": sc.clip(raw.get("prefix"), 3), "suffix": sc.clip(raw.get("suffix"), 8),
            "decimals": dec if isinstance(dec, int) and not isinstance(dec, bool) and 0 <= dec <= 2 else 0}


def rate_fix(total, lo, hi):
    """What to multiply the voice rate by so a `total`-second video lands inside [lo, hi]: 1.0 when it already does, None
    when no rate inside RATE_FIX would (the script itself is too long or too short)."""
    if lo <= total <= hi:
        return 1.0
    # aim at the nearest length inside the window (1 s in from its edge), not its middle: the smallest change that lands it
    fix = round(total / min(hi - 1, max(lo + 1, total)), 3)
    return fix if RATE_FIX[0] <= fix <= RATE_FIX[1] else None


RATE_TRIES = 3


def next_rate(meta, total, lo, hi):
    """The overall voice rate for the next re-voice, or None when it is time to give up. A voice's length is not exactly
    proportional to its rate, so a re-voice can land just outside: each try corrects the last (meta's rate_fix), at most
    RATE_TRIES times, the overall change kept inside RATE_FIX."""
    step = rate_fix(total, lo, hi)
    if not step or int(meta.get("rate_tries", 0)) >= RATE_TRIES:
        return None
    fix = round(float(meta.get("rate_fix", 1)) * step, 3)
    return fix if RATE_FIX[0] <= fix <= RATE_FIX[1] else None


def parse_art(reply):
    """{scene id: raw svg} from the '=== s01 ===' blocks of an art reply (SVG is full of quotes, so it never goes in JSON)."""
    return {m.group(1): m.group(2) for m in re.finditer(r"===\s*(s\d+)\s*===\s*(<svg\b.*?</svg>)", reply, re.S | re.I)}


def clean_svg(svg, sid, world):
    """A drawing the page can hold safely and render frame-exactly: no code, no outside links, no text, no self-running
    animation; every id prefixed with the scene id (the scenes share one page); sized to the canvas. Raises ValueError."""
    start, end = svg.find("<svg"), svg.rfind("</svg>")
    if start < 0 or end < start:
        raise ValueError("no <svg> element")
    svg = STRIP.sub("", svg[start:end + 6])
    svg = re.sub(r"</?a\b[^>]*>", "", svg)
    for rx in NO_ATTR:
        svg = rx.sub("", svg)
    svg = re.sub(r'(\sid\s*=\s*")([^"]+)"', lambda m: f'{m.group(1)}{sid}-{m.group(2)}"', svg)
    svg = re.sub(r"url\(\s*#([^)\s]+)\s*\)", lambda m: f"url(#{sid}-{m.group(1)})", svg)
    svg = re.sub(r'(href\s*=\s*")#([^"]+)"', lambda m: f'{m.group(1)}#{sid}-{m.group(2)}"', svg)
    root = re.match(r"<svg\b[^>]*>", svg).group(0)
    box = re.search(r'viewBox\s*=\s*"([-\d.\s,]+)"', root)
    focus = re.search(r'data-focus\s*=\s*"([^"]*)"', root)
    w, h = world
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{box.group(1) if box else f"0 0 {w} {h}"}" '
           f'width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"' + (f' data-focus="{focus.group(1)}"' if focus else "") + ">" + svg[len(root):])
    if len(svg) > ART_MAX:
        raise ValueError(f"the drawing is {len(svg)} characters after cleaning; keep it under {ART_MAX}")
    try:
        parsed = ET.fromstring(svg)
    except ET.ParseError as err:
        raise ValueError(f"the drawing is not valid SVG ({err})") from None
    if sum(1 for _ in parsed.iter()) < 4:
        raise ValueError("the drawing is nearly empty")
    return svg


def focus_of(svg, world):
    """(x, y) the camera pushes in on: the drawing's data-focus, kept inside the canvas; the middle when it has none."""
    w, h = world
    m = re.search(r'data-focus="\s*(-?[\d.]+)\s*[, ]\s*(-?[\d.]+)', svg)
    return [round(min(w * 0.85, max(w * 0.15, float(m.group(1))))), round(min(h * 0.85, max(h * 0.15, float(m.group(2)))))] if m else [w // 2, h // 2]


def plain_art(world):
    """What a scene shows when its drawing could not be made: a quiet gradient (the narration and cards carry it)."""
    w, h = world
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><defs><radialGradient id="plain-g" cx="50%" cy="45%" r="75%">'
            f'<stop offset="0" stop-color="#24406b"/><stop offset="1" stop-color="#0d1630"/></radialGradient></defs><rect width="{w}" height="{h}" fill="url(#plain-g)"/></svg>')


# ---- Calls ----------------------------------------------------------------------------------------

def retrying(ask_llm, prompt, check, what, progress=print, debug_dir=None):
    """check(parsed reply) up to 3 tries, each retry saying what was wrong (as story Shorts do)."""
    problem = ""
    for attempt in range(3):
        progress(f"writing the {what}" + (f", try {attempt + 1}" if attempt else ""))
        reply = ask_llm(prompt + (f"\n\nYour previous reply could not be used ({problem}). Reply again with ONLY the valid JSON." if problem else ""))
        try:
            return check(sc.parse_json(reply))
        except (ValueError, AttributeError, TypeError, KeyError) as err:
            problem = str(err)[:200]
            if debug_dir:
                (Path(debug_dir) / f"reply_{what.replace(' ', '_')}_try{attempt + 1}.txt").write_text(reply, encoding="utf-8")
    raise ValueError(f"the LLM's {what} was unusable after 3 tries: {problem}")


def find_niches(ask_llm, used=(), hint="", progress=print):
    return retrying(ask_llm, niches_prompt(6, used, hint), check_niches, "niche ideas", progress)


def pick_topic(ask_llm, niche, used=(), style_line="", progress=print):
    """A new topic: never one sharing half its content words with a used one (topic_overlap >= 0.5)."""
    used = [u for u in used if u]

    def check(ideas):
        fresh = [str(i).strip() for i in (ideas if isinstance(ideas, list) else []) if str(i).strip()]
        fresh = [t for t in fresh if all(topic_overlap(t, u) < 0.5 for u in used)]
        if not fresh:
            raise ValueError("every suggestion repeats a topic already made; suggest different subjects")
        return fresh[0]
    return retrying(ask_llm, topics_prompt(niche, used, style_line), check, "topic ideas", progress)


def draw_art(sp, ask_llm, folder, world, progress=print):
    """Every scene's drawing into folder/<id>.svg, a few scenes per call; scenes already drawn are skipped (resume). A batch
    that fails twice leaves those scenes plain (never stops the film). Returns the ids left plain."""
    folder.mkdir(parents=True, exist_ok=True)
    todo = [s for s in sp["scenes"] if s.get("show", "art") in ("art", "draw") and not (folder / f"{s['id']}.svg").exists()]
    plain = []
    for k in range(0, len(todo), ART_BATCH):
        batch, problem = todo[k:k + ART_BATCH], ""
        for attempt in range(2):
            progress(f"drawing scenes {batch[0]['id']}-{batch[-1]['id']} of {len(sp['scenes'])}" + (", again" if attempt else ""))
            got = parse_art(ask_llm(art_prompt(sp, batch, world) + (f"\n\nYour previous drawings could not be used: {problem}. Draw them again." if problem else "")))
            bad = []
            for s in batch:
                try:
                    (folder / f"{s['id']}.svg").write_text(clean_svg(got[s["id"]], s["id"], world), encoding="utf-8")
                except KeyError:
                    bad.append(f"{s['id']} is missing")
                except ValueError as err:
                    bad.append(f"{s['id']}: {err}")
            batch, problem = [s for s in batch if not (folder / f"{s['id']}.svg").exists()], "; ".join(bad)[:300]
            if not batch:
                break
        plain += [s["id"] for s in batch]
    return plain


# ---- The film ---------------------------------------------------------------------------------------

def limits(fmt, seconds):
    if fmt == "short":                                   # 62 s -> 60-65 s (the scheduled Short); a tight window, the re-voice lands it
        return {"min": seconds - 2.0, "max": seconds + 3.0}
    if seconds >= 480:                                   # an 8 to 10 minute video stays an 8 to 10 minute video
        return {"min": 480, "max": 600}
    return {"min": round(seconds * 0.75), "max": round(seconds * 1.3)}


LOOKS = ("collage", "flat", "cosmic")    # collage: a paper-cut documentary (the default); flat: colour vector art; cosmic: glowing gold line art in space
# What the illustrator is told on a cosmic film: a glowing line-art diagram floating in deep space, drawn on as it is spoken.
COSMIC_STYLE = ("a glowing line-art icon diagram floating in deep space: NO background (no rect or fill behind it; the frame "
                "behind is a starfield), thin rounded strokes (stroke-width 3 to 7, fill none) in warm white #f7f3e8 and gold "
                "#f2c14e, small solid dots at line ends and nodes, symbols like clocks, loops, arrows, orbits, branching trees, "
                "nodes and gauges; one clear centred icon, BIG: the main subject spans at least two thirds of the frame width, in the upper half of the frame (above 55% of its height, leave the "
                "lower half empty for the title), at most ONE tiny accent in red #e0475b; elegant, minimal, like a premium "
                "science-documentary motion graphic")
# What the illustrator is told on a collage film, whatever style the script writer chose: every drawing is a photograph.
COLLAGE_STYLE = ("an old black-and-white press photograph redrawn as flat vector art: monochrome only, built from four flat greys "
                 "(#141414, #4a4a4a, #8c8c8c, #cfcfcf) on a pale warm-grey backdrop (#d8d2c2), strong light and shadow shapes like a "
                 "high-contrast halftone print, thin dark outlines, no colour at all except ONE small detail in signal red (#c8102e) "
                 "on the thing the scene is about; no gradients except soft grey ones; documentary, serious, not cartoonish")


def new_film(topic, fmt="long", seconds=180, niche="", gates=False, look="collage"):
    """A film folder for one explainer: a long one under longform/films (the Long video page lists it), a Short under
    longform/shorts like the story Shorts."""
    import story_short
    fmt = fmt if fmt in WORLD else "long"
    lo, hi = LENGTHS[fmt]
    seconds = max(lo, min(hi, int(seconds)))
    folder = (lf.FILMS if fmt == "long" else story_short.SHORTS) / f"{datetime.now():%Y%m%d-%H%M%S}-{lf.slug(topic or niche or 'explainer')}"
    folder.mkdir(parents=True)
    film = lf.Film.__new__(lf.Film)
    film.dir, film.meta = folder, {}
    film.update(kind="explainer", format=fmt, topic=topic, niche=niche, target_seconds=seconds, minutes=round(seconds / 60, 1), cast_size=0,
                gates=bool(gates) and fmt == "long", approved=[], style="explainer", look=look if look in LOOKS else "collage", limits=limits(fmt, seconds), stage="new",
                title=topic or "explainer", message="", progress=0.0, error="", created=datetime.now().isoformat(timespec="seconds"))
    return film


def write(film, ask_llm):
    """The write stage: the script (kept once made), then the drawings."""
    import daily_shorts as e
    m = film.meta
    if not film.screenplay.exists():
        topic = m.get("topic") or pick_topic(ask_llm, m.get("niche", ""), used_topics())
        film.update(topic=topic, title=topic)
        if m["format"] == "long" and m["target_seconds"] >= BATCH_FROM:
            sp = write_long(topic, m["target_seconds"], ask_llm, e.drawn_lessons(), film.say, film.dir)
        else:
            avoid = e.recent_openings()
            sp = retrying(ask_llm, script_prompt(topic, m["target_seconds"], m["format"], e.drawn_lessons(), avoid=avoid),
                          lambda raw: check_script(raw, m["target_seconds"], m["format"], avoid=avoid), "script", film.say, film.dir)
        sp.update(topic=topic, minutes=m["minutes"], format=m["format"], kind="explainer", look=m.get("look", "flat"))
        if sp["look"] in ("collage", "cosmic"):
            sp["style"] = COSMIC_STYLE if sp["look"] == "cosmic" else COLLAGE_STYLE
        sc.save(sp, film.screenplay)
    sp = sc.load(film.screenplay)
    plain = draw_art(sp, ask_llm, film.dir / "art", WORLD[m["format"]], film.say)
    lf_plan.lines_of(sp)
    sc.save(sp, film.screenplay)
    film.update(stage="screenplay", title=sp["title"], words=sc.spoken_words(sp), progress=1.0, error="", art_plain=plain,
                message=f"script and drawings ready: {len(sp['scenes'])} scenes, {sc.spoken_words(sp)} words"
                        + (f" ({len(plain)} scene(s) without a drawing)" if plain else ""))


def attach_art(scenes, folder, world, sp=None):
    """Each planned scene gets how it is shown (sp's "show"), its drawing, where the camera pushes in, and the canvas size.
    A scene whose drawing could not be made shows its words instead ("type"): never an empty gradient."""
    src, look = {s["id"]: s for s in (sp or {}).get("scenes", [])}, (sp or {}).get("look", "flat")
    for i, S in enumerate(scenes):
        s, path = src.get(S["id"], {}), Path(folder) / f"{S['id']}.svg"
        show = s.get("show", "art")
        if show in ("art", "draw") and not path.exists():
            show = "type"
        if look == "cosmic":
            # every line-art icon draws itself on, as it is spoken; the hook's is whole from frame 0 (the first frame is the
            # thumbnail: drawn on, the hook opened on 2 s of empty sky, 2026-12-11)
            show = "draw" if show == "art" and i else show
            S.update(n=i, finale=i == len(scenes) - 1)          # the last scene ends on the gold particle swirl
            S["events"] = [e for e in S["events"] if e["do"] != "shot"]   # one steady frame that drifts: push-ins crop the title label
            S["cover_in"] = S["cover_in"] if i == 0 else "fade"  # dips through black, never a hard cut or a slide
            S["cover_out"] = S["cover_out"] if i == len(scenes) - 1 else "fade"
        svg = path.read_text(encoding="utf-8") if show in ("art", "draw") else plain_art(world)
        if show in ("type", "chart", "line"):                 # the words or the bars fill the frame: no card over them, no push-in cropping them
            S["events"] = [e for e in S["events"] if e["do"] not in ("card", "shot")]
        S.update(art=svg, focus=focus_of(svg, world), world=list(world), show=show, **({"data": s["data"]} if show in ("chart", "line") else {}),
                 # collage's typewriter tag is one line (26); cosmic titles wrap to two lines, and 26 cut them ("TO FEELI...")
                 look=look, label=sc.clip(s.get("title"), 44 if look == "cosmic" else 26).upper())
    return scenes


def build(film):
    import lf_build
    m = film.meta
    tall, lim, want = m["format"] == "short", m["limits"], m["target_seconds"]
    sp = sc.load(film.screenplay)
    timings = {x["id"]: x for x in json.loads((film.dir / "voice" / "lines.json").read_text(encoding="utf-8"))}
    lo, hi = (lim["min"], lim["max"]) if tall else (want * 0.9, min(lim["max"], want * 1.1))
    gap, total = lf_plan.fit_gap(sp, timings, lo, hi, tall=tall, most=0.3 if tall else 0.4)     # tight pauses first
    if total < lo:                                                   # not enough: the longer pauses too
        gap, total = lf_plan.fit_gap(sp, timings, lo, hi, tall=tall)
    if not lim["min"] <= total <= lim["max"]:                 # the pauses alone cannot land it: speak it again faster or slower, once
        fix = next_rate(m, total, lim["min"], lim["max"])
        if not fix:
            raise RuntimeError(f"the voiced video runs {total:.1f} s, outside the {lim['min']:.0f}-{lim['max']:.0f} s allowed: "
                               f"{'shorten' if total > lim['max'] else 'lengthen'} the script")
        film.update(stage="screenplay", rate_fix=fix, rate_tries=int(m.get("rate_tries", 0)) + 1, error="",
                    message=f"{total:.1f} s: speaking it again at {fix:.3f}x to land the length")
        return
    scenes = attach_art(lf_plan.plan(sp, timings, gap, tall=tall), film.dir / "art", WORLD[m["format"]], sp)
    total = lf_build.write_project(film.dir / "project", scenes)
    film.plan.write_text(json.dumps(scenes), encoding="utf-8")
    lf.lint_project(film)
    film.say("making the storyboard sheet", 0.6)
    sheet = lf.storyboard(film, scenes)
    film.update(stage="built", seconds=round(total, 1), gap=round(gap, 2), storyboard=bool(sheet), progress=1.0, error="",
                plan_checks=lf_finish.check_plan(scenes, sp, lim), message=f"project built: {len(scenes)} scenes, {int(total // 60)}:{int(total % 60):02d}")


def used_topics():
    import daily_shorts as e
    used = e.HISTORY.read_text(encoding="utf-8").splitlines() if e.HISTORY.exists() else []
    import story_short
    shorts = []                                   # Shorts not yet uploaded (being made, or waiting in Review) count as used too
    for p in story_short.SHORTS.glob("*/film.json"):
        try:
            shorts.append(json.loads(p.read_text(encoding="utf-8")).get("topic", ""))
        except (OSError, ValueError):
            continue
    return used + [f.meta.get("topic", "") for f in lf.list_films()] + [t for t in shorts if t]


def run_short(film, settings, ask_llm, quality="looks"):
    """A vertical explainer from where it stopped, into Review (story_short.finish writes the Review pair)."""
    import story_short
    steps = {"new": lambda: write(film, ask_llm), "screenplay": lambda: lf.voice_film(film, float(settings.get("voice_rate", 1.1)) * film.meta.get("rate_fix", 1),
                                                                                       "kokoro" if (film.meta.get("voice_engine") == "kokoro" or settings.get("voice_engine") == "kokoro") else "edge"),
             "voiced": lambda: build(film), "built": lambda: lf.render_film(film, quality), "rendered": lambda: story_short.finish(film, settings)}
    try:
        while film.meta["stage"] in steps:
            steps[film.meta["stage"]]()
    except Exception as err:
        film.update(error=f"{type(err).__name__}: {err}", message="stopped: " + str(err)[:200])
        raise


def is_long(args):
    """True when the job is a long film: it takes the film lock (in run_all), not the Shorts run lock."""
    if "--resume" in args:
        return (lf.FILMS / args[args.index("--resume") + 1]).exists()
    return bool(args) and args[0].lower().endswith(".json") and json.loads(Path(args[0]).read_text(encoding="utf-8")).get("format") == "long"


def main(args):
    """--explainer job.json [--draft] | --explainer --resume <folder> | --explainer --niches [hint words]"""
    import daily_shorts as e
    import story_short
    s, M = e.load_settings(), e.load_mpt()
    ask_llm = lambda prompt: e.ask(M.llm, prompt)                         # noqa: E731
    if args and args[0] == "--niches":
        try:
            found = find_niches(ask_llm, used_topics(), " ".join(args[1:]).strip()[:200])
        except Exception as err:
            print(f"NICHES FAILED: {type(err).__name__}: {err}")
            return 1
        niches_file().parent.mkdir(exist_ok=True)
        niches_file().write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "niches": found}, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"NICHES READY: {len(found)} niches")
        return 0
    words = [a for a in args if a != "--draft"]
    if "--resume" in words:
        name = words[words.index("--resume") + 1]
        film = lf.Film(next(p for p in (lf.FILMS / name, story_short.SHORTS / name) if p.exists()))
    else:
        job = json.loads(Path(words[0]).read_text(encoding="utf-8")) if words and words[0].lower().endswith(".json") else {"topic": " ".join(words)}
        fmt = job.get("format") if job.get("format") in WORLD else "short"
        film = new_film(str(job.get("topic") or "").strip()[:200], fmt, int(job.get("seconds") or (40 if fmt == "short" else 180)),
                        str(job.get("niche") or "").strip()[:120], bool(job.get("gates")), job.get("look") or "collage")
        if job.get("voice_engine") == "kokoro":                              # this one job speaks offline, whatever Settings say
            s = {**s, "voice_engine": "kokoro"}
            film.update(voice_engine="kokoro")
    print(f"Explainer ({film.meta['format']}): {film.meta['topic'] or film.meta['niche'] or 'a new topic'} ({film.dir.name})")
    quality = "draft" if "--draft" in args else "looks"
    try:
        if film.meta["format"] == "long":
            lf.run_all(film, s, ask_llm, quality)
        else:
            run_short(film, s, ask_llm, quality)
    except Exception as err:
        print(f"EXPLAINER FAILED: {type(err).__name__}: {err}")
        return 1
    print(f"EXPLAINER {film.meta['stage'].upper()}: {film.meta.get('title')} ({film.dir})")
    return 0


# ---- Self-test (no LLM, no files outside a temp folder) ------------------------------------------------------

def self_test():
    import tempfile
    beat = {"text": "This armored fish ruled the seas three hundred sixty million years ago.", "cam": "wide"}       # 12 words
    hook = "This armored fish had no teeth at all, yet it ate sharks. It ruled the seas."                          # an 11-word hook, 15 words
    raw = {"title": "The fish with no teeth", "style": "flat vector, teal ocean", "narrator": {"voice": "deep"}, "tags": ["fish", 2],
           "claims": [{"claim": "Dunkleosteus lived about 360 million years ago", "check": True}, {"claim": ""}],
           "scenes": [{"title": f"S{i}", "art": "A huge armored fish gliding over a reef",
                       "beats": [dict(beat, text=hook, act="point", emo="happy", cue={"kind": "stat", "value": "3.5 m", "label": "long"}), dict(beat, cam="two"),
                                 dict(beat, cue={"kind": "chart", "values": [1, 2]})]} for i in range(4)]}
    sp = check_script(json.loads(json.dumps(raw)), 50, "short")                                        # 160 words
    b0, b1, b2 = sp["scenes"][0]["beats"]
    assert sp["cast"] == [] and sp["narrator"]["voice"] == "deep" and sp["tags"] == ["fish"] and [s["id"] for s in sp["scenes"]] == ["s01", "s02", "s03", "s04"]
    assert b0["who"] == "narrator" and "act" not in b0 and "emo" not in b0 and b0["cue"]["kind"] == "stat" and b1["cam"] == "mid" and "cue" not in b2
    assert sp["scenes"][0]["facts"] == [{"claim": "Dunkleosteus lived about 360 million years ago", "check": True}] and sc.claims(sp)[0][3] is True
    long_beat = dict(beat, text="So here is the thing: " + beat["text"])                               # 17 words: too long for a hook
    cta = dict(raw, scenes=raw["scenes"][:3] + [dict(raw["scenes"][3], beats=[beat, beat, dict(beat, text="Subscribe for more, and let us know below.")])])
    for bad, why in ((cta, "call to action"), (dict(raw, scenes=raw["scenes"][:1]), "1 scenes"), (dict(raw, style=""), '"style"'), ({"scenes": []}, "list of scenes"),
                     (dict(raw, scenes=[dict(s, art="") for s in raw["scenes"]]), "'art'"),
                     (dict(raw, scenes=[dict(raw["scenes"][0], beats=[long_beat, beat, beat])] + raw["scenes"][1:]), "hook"),
                     (raw, "should have about 21")):                     # 4 scenes are far too few for 5 minutes
        try:
            check_script(json.loads(json.dumps(bad)), 300 if bad is raw else 50, "long" if bad is raw else "short")
            raise AssertionError(f"accepted a bad script ({why})")
        except ValueError as err:
            assert why in str(err), err
    # the playbook: no sentence over 18 words, a fresh opening, 1-3 hashtags in the description
    wordy = "This armored fish ruled the warm shallow seas for three hundred sixty million years before the great sharks came."
    assert sc.words(wordy) == 19
    s0 = raw["scenes"][0]
    for bad, avoid, why in ((dict(raw, scenes=[dict(s0, beats=[s0["beats"][0], dict(beat, text=wordy), beat])] + raw["scenes"][1:]), (), "18 words"),
                            (raw, ["this armored fish had no"], "first five words")):
        try:
            check_script(json.loads(json.dumps(bad)), 50, "short", avoid=avoid)
            raise AssertionError(f"accepted a bad script ({why})")
        except ValueError as err:
            assert why in str(err), err
    tagged = check_script(json.loads(json.dumps(dict(raw, hashtags=["Deep sea", "fish!", "x", "y"]))), 50, "short")
    assert tagged["description"].endswith("#Deepsea #fish #x") and "#" not in sp["description"]
    assert "never over 18" in script_prompt("t", 40, "short") and "different first five words" in script_prompt("t", 40, "short", avoid=["a b c d e"])
    assert "first five" not in script_prompt("t", 180, "long") and "hashtags" not in script_prompt("t", 180, "long")
    # the drawings: blocks out of a reply, and everything unsafe or self-running taken out
    reply = ('Here:\n=== s01 ===\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920" data-focus="540,900" onload="x()">'
             '<defs><linearGradient id="g1"><stop offset="0" stop-color="#123"/></linearGradient></defs><style>*{animation:spin 1s}</style>'
             '<script>alert(1)</script><rect width="1080" height="1920" fill="url(#g1)"/><g class="swim" data-beat="2"><ellipse cx="540" cy="900" rx="300" ry="120" fill="#e85"/>'
             '<use xlink:href="#g1"/><image href="http://x/y.png"/></g><animate attributeName="x"/><text>HI</text><a href="https://x">'
             '<circle cx="1" cy="1" r="1" fill="url(https://evil/x)"/></a></svg>\n=== s02 ===\n<svg viewBox="0 0 1080 1920"><rect/></svg>')
    got = parse_art(reply)
    assert sorted(got) == ["s01", "s02"]
    svg = clean_svg(got["s01"], "s01", WORLD["short"])
    for gone in ("onload", "<style", "<script", "<image", "<animate", "<text", "https://", "<a "):
        assert gone not in svg, gone
    assert 'id="s01-g1"' in svg and 'fill="url(#s01-g1)"' in svg and 'xlink:href="#s01-g1"' in svg and 'class="swim" data-beat="2"' in svg
    assert 'width="1080" height="1920"' in svg and focus_of(svg, WORLD["short"]) == [540, 900] and focus_of(plain_art((1920, 1080)), (1920, 1080)) == [960, 540]
    for bad, why in (("<svg><rect></svg>", "not valid SVG"), ("no drawing here", "no <svg>"), ("<svg viewBox='0 0 9 9'><rect/></svg>", "nearly empty")):
        try:
            clean_svg(bad, "s09", WORLD["long"])
            raise AssertionError(f"accepted a bad drawing ({why})")
        except ValueError as err:
            assert why in str(err), err
    with tempfile.TemporaryDirectory() as tmp:          # s02 comes back too small, its retry is good; s03 never comes and stays plain
        replies = iter([reply, "=== s02 ===\n" + got["s01"], "nothing", "nothing"])
        sp3 = {"title": "t", "style": "s", "scenes": [dict(sp["scenes"][i], id=f"s0{i + 1}") for i in range(3)]}
        assert draw_art(sp3, lambda p: next(replies), Path(tmp), WORLD["short"], lambda m: None) == ["s03"]
        assert 'id="s02-g1"' in (Path(tmp) / "s02.svg").read_text(encoding="utf-8")
    # an empty cast plans, wide and tall, with the drawing attached and the camera told where to push in
    lf_plan.lines_of(sp)
    tm = {b["line"]: {"dur": 3.0, "mouth": [], "sentences": [{"text": b["text"], "start": 0.0, "end": 2.8}]} for s in sp["scenes"] for b in s["beats"]}
    for fmt in ("short", "long"):
        planned = lf_plan.plan(sp, tm, tall=fmt == "short")
        assert any(e["do"] == "shot" for S in planned for e in S["events"]) and any(e["do"] == "card" for S in planned for e in S["events"])
        scenes = attach_art(planned, Path("no-such-folder"), WORLD[fmt])      # no drawings made: every scene shows its words
        assert len(scenes) == 4 and all(S["art"].startswith("<svg") and S["world"] == list(WORLD[fmt]) and not S["cast"] and S["show"] == "type" for S in scenes)
    assert check_niches([{"niche": "Animals", "sub_niche": "Prehistoric fish", "topics": ["The armored fish", 3]}, {"niche": "x"}]) == \
        [{"niche": "Animals", "sub_niche": "Prehistoric fish", "why": "", "topics": ["The armored fish"]}]
    assert limits("long", 180) == {"min": 135, "max": 234} and word_range(45, "short") == (136, 165)
    lo40, hi40 = word_range(40, "short")                 # 3.2 words/s: a 40 s Short is about 128 words, 121 to 147
    assert (lo40, hi40) == (121, 147) and lo40 <= 128 <= hi40
    assert word_range(62, "short") == (188, 228)          # the scheduled 60-65 s Short: never a 2-word window
    # a 65 second Short: 60 to 70 seconds, more than the old 150 words; a voice that lands outside is re-spoken, within reason
    # the scheduled Short: 62 s lands at 60-65 s
    assert limits("short", 62) == {"min": 60.0, "max": 65.0} and word_range(62, "short")[1] > 150 and limits("long", 540) == {"min": 480, "max": 600}
    assert rate_fix(64, 60, 70) == 1.0 and rate_fix(72, 60, 70) == 1.043 and rate_fix(59, 60, 70) == 0.967 and \
        rate_fix(34, 35, 45) == 0.944 and rate_fix(47, 35, 45) == 1.068 and \
        next_rate({}, 34, 35, 45) == 0.944 and next_rate({"rate_fix": 0.944, "rate_tries": 1}, 34.9, 35, 45) == 0.915 and \
        next_rate({"rate_fix": 0.944, "rate_tries": 3}, 34.9, 35, 45) is None and next_rate({"rate_fix": 0.9}, 34, 35, 45) is None and rate_fix(50, 60, 70) is None and rate_fix(90, 60, 70) is None
    # how a scene is shown: an unknown "show" is the drawing; a chart without numbers falls back; a missing drawing shows its words
    shown = dict(raw, scenes=[dict(raw["scenes"][0], show="bogus"), dict(raw["scenes"][1], show="chart", data={"values": [1, "x"]}),
                              dict(raw["scenes"][2], show="chart", art="", data={"title": "T", "values": [1, 2, 3], "labels": ["a", "b", "c"]}),
                              dict(raw["scenes"][3], show="type", art="")])
    sp4 = check_script(json.loads(json.dumps(shown)), 50, "short")
    assert [s["show"] for s in sp4["scenes"]] == ["art", "art", "chart", "type"] and sp4["scenes"][2]["data"]["values"] == [1, 2, 3]
    # the show rules: [type, type] -> [type, art]; a Short of only drawings gets its hook scene as words; too many type -> art
    twice = dict(raw, scenes=[dict(raw["scenes"][0], show="type"), dict(raw["scenes"][1], show="type")] + raw["scenes"][2:])
    assert [s["show"] for s in check_script(json.loads(json.dumps(twice)), 50, "short")["scenes"]] == ["type", "art", "art", "art"]
    assert [s["show"] for s in sp["scenes"]] == ["type", "art", "art", "art"]
    many = dict(raw, scenes=[dict(raw["scenes"][0], show="type" if i % 2 == 0 else "art", beats=[dict(beat, text="It had no teeth at all, not one."), beat])
                             for i in range(6)])                                                   # 6 scenes of 20 words: 3 type, 2 allowed
    assert [s["show"] for s in check_script(json.loads(json.dumps(many)), 35, "short")["scenes"]] == ["type", "art", "type", "art", "art", "art"]
    for bad, why in ((dict(twice, scenes=[twice["scenes"][0], dict(twice["scenes"][1], art="")] + twice["scenes"][2:]), "repeats the 'type' show"),
                     (dict(raw, scenes=[dict(raw["scenes"][0], beats=[dict(beat, text="Why did this armored fish have no teeth?")] + raw["scenes"][0]["beats"][1:])] + raw["scenes"][1:]), "hook")):
        try:
            check_script(json.loads(json.dumps(bad)), 50, "short")
            raise AssertionError(f"accepted a bad script ({why})")
        except ValueError as err:
            assert why in str(err), err
    lf_plan.lines_of(sp4)
    got4 = attach_art(lf_plan.plan(sp4, tm, tall=True), Path("no-such-folder"), WORLD["short"], sp4)
    assert [S["show"] for S in got4] == ["type", "type", "chart", "type"] and got4[2]["data"]["labels"] == ["a", "b", "c"] and "data" not in got4[0]
    assert not any(e["do"] in ("card", "shot") for S in got4 for e in S["events"])
    with tempfile.TemporaryDirectory() as tmp:          # cosmic: drawings draw themselves on, scenes dip through black, the last one swirls
        for s in sp4["scenes"]:
            (Path(tmp) / f"{s['id']}.svg").write_text(plain_art(WORLD["short"]), encoding="utf-8")
        cos = attach_art(lf_plan.plan(sp4, tm, tall=True), Path(tmp), WORLD["short"], {**sp4, "look": "cosmic"})
        assert all(S["look"] == "cosmic" and S["n"] == i for i, S in enumerate(cos)) and [S["finale"] for S in cos] == [False, False, False, True]
        assert all(S["cover_out"] == "fade" for S in cos[:-1]) and all(S["cover_in"] == "fade" for S in cos[1:])
        assert cos[0]["show"] == "art" and cos[2]["show"] == "chart" and cos[3]["show"] == "type"
        assert not any(e["do"] == "shot" for S in cos for e in S["events"])
    assert "cosmic" in LOOKS and "NO background" in COSMIC_STYLE
    named = check_script(json.loads(json.dumps(dict(raw, scenes=[dict(raw["scenes"][0], title="Setup")] + raw["scenes"][1:]))), 50, "short")
    assert named["scenes"][0]["title"] == "" and named["scenes"][1]["title"] == "S1"           # a section name is dropped, a headline kept
    # the "line" show: a valid graph is kept with its count settings; one number is no line (the drawing instead)
    lined = dict(raw, scenes=[dict(raw["scenes"][0], show="line", data={"title": "Sales", "values": [1, 3, 9], "suffix": "%", "decimals": 5}),
                              dict(raw["scenes"][1], show="line", data={"values": [5]})] + raw["scenes"][2:])
    sp5 = check_script(json.loads(json.dumps(lined)), 50, "short")
    assert [s["show"] for s in sp5["scenes"]][:2] == ["line", "art"] and "data" not in sp5["scenes"][1]
    assert sp5["scenes"][0]["data"] == {"title": "Sales", "values": [1, 3, 9], "final": 9, "prefix": "", "suffix": "%", "decimals": 0}
    assert line_data({"values": [0, 0]}) is None and line_data({"values": [1, -2]}) is None and line_data({"values": [2, 4], "final": 30})["final"] == 30
    lf_plan.lines_of(sp5)
    got5 = attach_art(lf_plan.plan(sp5, tm, tall=True), Path("no-such-folder"), WORLD["short"], sp5)
    assert got5[0]["show"] == "line" and got5[0]["data"]["values"] == [1, 3, 9] and not any(e["do"] in ("card", "shot") for e in got5[0]["events"])
    # word-timed captions: at most 3 words / 18 characters, a break after punctuation, never ending on "the", no overlap
    said = [("This", 0.0, 0.2), ("is", 0.25, 0.35), ("the", 0.4, 0.5), ("decoy", 0.55, 0.9), ("effect.", 0.95, 1.3), ("Stores", 2.5, 2.8),
            ("love", 2.85, 3.0), ("it", 3.05, 3.1), ("because", 3.15, 3.5), ("extraordinarily", 3.55, 4.2), ("it", 4.25, 4.3), ("works.", 4.35, 4.7)]
    words = [{"w": w, "t": a, "e": b} for w, a, b in said]
    caps = lf_plan.chunk_words(words)

    def sound(caps):
        return all(a["t"] + a["d"] <= b["t"] + 1e-6 for a, b in zip(caps, caps[1:])) and \
            all(len(c["words"]) <= 3 and (len(c["text"]) <= 18 or len(c["words"]) == 1) for c in caps) and \
            not any(c["words"][-1]["w"][-1] not in lf_plan.BREAKS and c["words"][-1]["w"].lower() in lf_plan.SMALL for c in caps)
    assert sound(caps) and abs(caps[0]["t"] - words[0]["t"]) < 0.01 and " ".join(c["text"] for c in caps) == " ".join(w for w, _, _ in said)
    eff = next(c for c in caps if c["text"].endswith("effect."))
    assert abs(eff["t"] + eff["d"] - 1.55) < 1e-6 and caps[0]["d"] == round(caps[1]["t"] - caps[0]["t"], 3)     # a long pause: 0.25 s past; else until the next
    tmw = {b["line"]: {"dur": 0.25 * len(b["text"].split()), "mouth": [], "sentences": [{"text": b["text"], "start": 0.0, "end": 0.25 * len(b["text"].split())}],
                       "words": [{"w": w, "t": 0.25 * i, "e": 0.25 * i + 0.3} for i, w in enumerate(b["text"].split())]} for s in sp4["scenes"] for b in s["beats"]}
    for S in lf_plan.plan(sp4, tmw, lf_plan.TALL_GAP, tall=True):                 # across beats too: one strip at a time
        assert S["caps"] and sound(S["caps"]) and abs(S["caps"][0]["t"] - S["lines"][0]["t"]) < 0.01 and S["caps"][0]["words"][0]["t"] == S["caps"][0]["t"]
    with tempfile.TemporaryDirectory() as tmp:          # a 5-minute script in pieces: one outline call, then the beats in batches of 4
        line = "The armored fish ruled the ancient seas for millions of years without a single tooth in its jaws."   # 19 words
        outline = {"title": "T", "logline": "Why?", "style": "flat", "claims": [{"claim": "c", "check": True}],
                   "scenes": [{"title": f"S{i}", "purpose": "p", "words": 40, "art": "a fish", "show": "art"} for i in range(21)]}

        def fake(prompt):
            if "Plan it" in prompt:
                return json.dumps(outline)
            ids = re.search(r"script for scenes ([s\d, ]+) of", prompt).group(1).split(", ")
            return json.dumps({"scenes": [{"id": i, "beats": [{"who": "narrator", "text": line}] * 2} for i in ids]})
        long_sp = write_long("fish", 300, fake, "", lambda m: None, tmp)
        assert len(long_sp["scenes"]) == 21 and sc.spoken_words(long_sp) == 42 * sc.words(line) and long_sp["scenes"][0]["facts"][0]["check"]
        assert all(b["who"] == "narrator" for s in long_sp["scenes"] for b in s["beats"]) and (Path(tmp) / "outline.json").exists()
    with tempfile.TemporaryDirectory() as tmp:          # only the scenes that are drawings are sent to the illustrator
        asked = []
        draw_art(sp4, lambda p: asked.append(p) or "nothing", Path(tmp), WORLD["short"], lambda m: None)
        assert asked and all('s03 "' not in p and 's04 "' not in p for p in asked)
    print("explainer self-test passed")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
