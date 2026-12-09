"""Stickman long videos (8-10 minutes, 16:9): one narrator, stick figures, props and charts drawn in code by Stickman
Kino (MIT, HyperFrames + local Kokoro). No picture or video generator; the LLM never writes animation code.

The LLM writes an outline (one call), then the cold open, each chapter and the close as checked scene plans in the
stick_templates format (one call each, resumable). This module times the clips, compiles them with stick_templates
(LAYOUT["16:9"] is defined here), adds a title sting, a card per chapter and a 20 s end screen, splits the film into
chunks (one per chapter) that Kino checks and renders one at a time, then joins them, adds safe music and masters to
-14 LUFS. Stages are the Long video page's own: new -> screenplay -> voiced -> built -> rendered -> review.

    python stickman_long.py new "<topic>" [8|9|10] [--gates]     prints the film id; then: run_daily.bat --longform all <id>
    python stickman_long.py self-test"""

import json
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import lf_screenplay as sc
import stick_templates as st
import stickman as sm
from stickman_long_text import manifest, outline_prompt, part_prompt, srt

FPS = 30
LIMITS = {"min": 495, "max": 600}                 # what the finished film may run
TARGET = (510, 585)                               # what the voiced plan aims for
CARD_D, STING_D, END_D = 68 / FPS, 3.0, 20.0      # the card: 2.25 s rounded up to a whole frame (2.267)
CLIP_OVER, CARD_OVER = 0.35, CARD_D + 0.35        # seconds each clip / chapter adds beyond its voice
MIN_FREE = 40e9                                   # bytes free on the TMP drive before a chunk renders (a chapter: 16-22 GB of frames)
ENGINES = ("anchoring", "scarcity", "social-proof", "loss-aversion", "decoy", "reciprocity", "authority", "commitment", "framing", "status")
OPEN_TYPES = ("case", "number", "object", "reversal", "experiment")
INSIDE = ("slide-left", "cut", "flash", "cut")    # seams inside a chapter
# seams into and out of a card or the sting (the same kind on both sides). Not "bars": its full-screen white and colour
# stripes flashed against the dark theme in the first 9-minute film.
AROUND = ("ink", "iris")
# Narrated structure: a free model says "In chapter two..." or "here's the twist". "part"/"section" only with a number,
# so "part of the reason" stays allowed.
NUM_WORD = r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
STRUCTURE = re.compile(rf"(?i)\b(chapters?|(part|section) {NUM_WORD}|sections|the hook|hook|payoff|twist|subscribe|in this video|hidden mechanism)\b")
GREETING = re.compile(r"(?i)^\s*(hi|hello|hey|welcome|today|in this video|so,? today)\b")
NUMBERS = {w: str(k) for k, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def _layouts():
    """16:9 for stick_templates (every key it reads) and a mirror, "16:9R", for a figure on the right: a chart or a
    flow takes the side opposite the figure, so the sides can alternate whatever the templates are."""
    # sized for a phone and a TV: at 320 / 240-360 the figure and props filled a sliver of the 16:9 frame (2026-12-07)
    left = {"W": 1920, "H": 1080, "ground": 940, "headline": {"y": 130, "size": 84, "width": 1200}, "captions": None, "band": 0.5,
            "figure": {"size": 420, "x": {"L": 0.2, "R": 0.8}},
            "props": {1: {"L": [(0.6, 480)], "R": [(0.4, 480)]}, 2: [(0.38, 400), (0.62, 400)], 3: [(0.36, 300), (0.56, 300), (0.76, 300)]},
            "label": {"size": 60, "dy": 40}, "counter": {"y": 0.4, "size": 220},
            "chart": {"x": 0.58, "y": 0.45, "w": 1000, "h": 440, "fig_x": 0.15, "fig_size": 380, "counter": 110},
            "flow": {"x": 1056, "ys": [300, 500, 700], "ys4": [260, 420, 580, 740], "nodeW": 460, "fig_x": 0.15, "fig_size": 380},
            "icons": {"cols": 5, "size": 110, "gap": 150, "y": 0.45}, "versus": {"xs": [700, 1300], "size": 280, "title_y": 220},
            "story": {"size": 240}, "margin": (0.05, 0.95)}
    right = json.loads(json.dumps(left))
    right["props"] = {**left["props"], 3: [(0.24, 300), (0.44, 300), (0.64, 300)]}      # the row clear of a figure on the right
    right["chart"].update(x=0.42, fig_x=0.85)
    right["flow"].update(x=864, fig_x=0.85)
    return left, right


st.LAYOUT["16:9"], st.LAYOUT["16:9R"] = _layouts()
st.MAX_GAP["16:9R"] = st.MAX_GAP["16:9"]


def q(x):
    """Seconds rounded up to a whole frame."""
    return math.ceil(round(x * FPS, 6)) / FPS


def _write(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(data if isinstance(data, str) else json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


# ---- The outline -------------------------------------------------------------------------------------------------

def word_window(n_chapters=6, n_clips=46, speed=1.0):
    """(lo, hi) spoken words for a 510-585 s film: voice = total - overhead (clip gaps, cards, sting, end screen)."""
    over = n_clips * CLIP_OVER + n_chapters * CARD_OVER + STING_D + END_D
    return int((TARGET[0] - over) * sm.WPS * speed), int((TARGET[1] - over) * sm.WPS * speed)


def recent_signatures(n=10, skip=None):
    """[{engine, open_type, metaphor}] of the newest stickman long films (their screenplay.json), newest first."""
    import longform as lf
    out = []
    for p in sorted(lf.FILMS.glob("*/screenplay.json"), reverse=True):
        if skip and p.parent == Path(skip):
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("kind") == "stickman":
            out.append({k: d.get(k) for k in ("engine", "open_type", "metaphor")})
    return out[:n]


def _int(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def promise_number(promise):
    """The number a promise states, as digits ("3 tricks", "three tricks" -> "3"), or None."""
    for t in st.tokens(promise):
        if t.isdigit():
            return t
        if t in NUMBERS:
            return NUMBERS[t]
    return None


def check_outline(raw, speed=1.0, history=()):
    """The outline against the playbook: word budget, shape, one pivot near the middle, short teases and titles, every
    claim sourced or marked illustrative, and a different engine/opening/metaphor from recent films."""
    if not isinstance(raw, dict):
        raise ValueError("the outline must be a JSON object")
    o = raw
    chapters = [c for c in (o.get("chapters") or []) if isinstance(c, dict)]
    if not 5 <= len(chapters) <= 7:
        raise ValueError(f"the outline has {len(chapters)} chapters; it needs 5 to 7")
    cold, close = _int((o.get("cold_open") or {}).get("words")), _int((o.get("close") or {}).get("words"))
    if not 55 <= cold <= 75:
        raise ValueError(f"the cold open has {cold} words; it needs 55 to 75")
    if not 35 <= close <= 60:
        raise ValueError(f"the close has {close} words; it needs 35 to 60")
    ws = [_int(c.get("words")) for c in chapters]
    bad = next((k for k, w in enumerate(ws) if not 145 <= w <= 290), None)
    if bad is not None:
        raise ValueError(f"chapter {bad + 1} has {ws[bad]} words; each needs 145 to 290")
    total = cold + sum(ws) + close
    lo, hi = word_window(len(chapters), round(total / 24), speed)
    if not lo <= total <= hi:
        raise ValueError(f"the words add up to {total}; they must add up to {lo}-{hi} for an 8:30-9:45 film")
    pivots = [k for k, c in enumerate(chapters) if c.get("pivot") is True]
    if len(pivots) != 1:
        raise ValueError(f"{len(pivots)} chapters have pivot true; exactly one must")
    at = (cold + sum(ws[:pivots[0]])) / total
    if not 0.45 <= at <= 0.55:
        raise ValueError(f"the pivot chapter starts {at:.0%} of the way through the words; move it to 45-55%")
    promise = sc.clip(o.get("promise"), 60)
    if not promise:
        raise ValueError('"promise" is missing')
    titles = [sc.clip(t, 200) for t in (o.get("titles") or []) if isinstance(t, str)][:3]
    if len(titles) != 3 or any(len(t) > 60 or promise.lower() not in t.lower() for t in titles):
        raise ValueError(f'give 3 titles, each under 60 characters and containing the promise "{promise}" word for word')
    for k, c in enumerate(chapters):
        title = sc.clip(c.get("title"), 60)
        if not 2 <= len(title.split()) <= 5 or STRUCTURE.search(title):
            raise ValueError(f"chapter {k + 1}'s title '{title}' needs 2 to 5 words and no structure word (chapter, part, hook, twist...)")
        if len(str(c.get("tease") or "").split()) > 15:
            raise ValueError(f"chapter {k + 1}'s tease has over 15 words")
    thumbs = [t for t in (o.get("thumbs") or []) if isinstance(t, dict)][:3]
    if any(len(str(t.get("text") or "").split()) > 4 for t in thumbs):
        raise ValueError("a thumbnail text has over 4 words")
    claims = [c for c in (o.get("claims") or []) if isinstance(c, dict) and c.get("claim")]
    if any(not (sc.clip(c.get("source"), 200) or c.get("illustrative") is True) for c in claims):
        raise ValueError('every claim needs a "source" or "illustrative": true')
    engine, open_type, metaphor = o.get("engine"), o.get("open_type"), sc.clip(o.get("metaphor"), 80)
    if engine not in ENGINES or open_type not in OPEN_TYPES or not metaphor:
        raise ValueError(f'"engine" must be one of {list(ENGINES)}, "open_type" one of {list(OPEN_TYPES)}, and "metaphor" set')
    if any((h.get("engine"), h.get("open_type")) == (engine, open_type) for h in list(history)[:3]):
        raise ValueError(f"the engine '{engine}' with a '{open_type}' opening repeats one of the last 3 films; change one of them")
    if any(str(h.get("metaphor") or "").lower() == metaphor.lower() for h in list(history)[:10]):
        raise ValueError(f"the metaphor '{metaphor}' was used in a recent film; pick another")
    return {"title": sc.clip(o.get("title"), 100) or titles[0], "promise": promise, "central_question": sc.clip(o.get("central_question"), 200),
            "metaphor": metaphor, "engine": engine, "open_type": open_type, "titles": titles,
            "thumbs": [{"text": sc.clip(t.get("text"), 40), "figure": sc.clip(t.get("figure"), 40), "prop": sc.clip(t.get("prop"), 30)} for t in thumbs],
            "description": sc.clip(o.get("description"), 1500), "tags": [sc.clip(t, 40) for t in (o.get("tags") or []) if isinstance(t, str)][:15],
            "claims": [{"claim": sc.clip(c["claim"], 240), "source": sc.clip(c.get("source"), 200), "illustrative": c.get("illustrative") is True} for c in claims],
            "cold_open": {"words": cold, "purpose": sc.clip((o.get("cold_open") or {}).get("purpose"), 300)},
            "chapters": [{"id": f"ch{k + 1}", "n": k + 1, **{f: sc.clip(c.get(f), 300) for f in ("title", "question", "answer", "tease", "mechanism", "case", "diagram")},
                          "pivot": k == pivots[0], "words": ws[k]} for k, c in enumerate(chapters)],
            "close": {"words": close, "purpose": sc.clip((o.get("close") or {}).get("purpose"), 300)}}


# ---- The scenes, one part at a time ------------------------------------------------------------------------------

def check_part(raw, part, outline, known, prev=None, hook_props=(), cold_first=""):
    """The scenes of one part, each through stick_templates.check_scene, plus the long-film rules: 18-30 words a scene,
    no structure words, a diagram per chapter, only sourced charts, no template twice in a row; the cold open states the
    promise; the close calls back and points to the next video. Props may appear in 2 scenes per part (not per film)."""
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list):
        raise ValueError('the reply needs a list of "scenes"')
    rows = [s for s in raw["scenes"] if isinstance(s, dict) and sc.clip(s.get("vo"), 400)][:14]
    if not 2 <= len(rows) <= 14:
        raise ValueError(f"the part has {len(rows)} usable scenes; it needs 2 to 14")
    kind, uses, out = part["kind"], {}, []
    for k, r in enumerate(rows):
        i = 0 if kind == "cold" and k == 0 else k + 1
        n = len(rows) + 1 if kind == "close" else 999          # only the close's last scene may be a payoff
        sl = r.get("slots") if isinstance(r.get("slots"), dict) else {}
        if r.get("template") == "chart" and not sc.clip(sl.get("source"), 80):
            raise ValueError(f"scene {k + 1}'s chart has no \"source\"; made-up charts are not allowed here")
        try:
            s = st.check_scene(r, i, n, known, uses, "16:9", hook_props=hook_props)
        except ValueError as err:                              # check_scene counts from its i, not this part's scene k
            msg = re.sub(r"^scene \d+", f"scene {k + 1}", str(err))
            raise ValueError(msg if msg.startswith("scene") else f"scene {k + 1}: {msg}") from None
        fig = st.unsourced_figure(s, outline.get("claims", []))
        if fig:
            raise ValueError(f"scene {k + 1} shows {fig}, which no sourced claim of this film states; use a sourced figure or another template")
        if r.get("template") == "chart" and s["template"] != "chart":
            raise ValueError(f"scene {k + 1}'s chart needs 2 to 4 real numbers and a \"source\"; made-up charts are not allowed here")
        w = sc.words(s["vo"])
        if not 18 <= w <= 30:
            raise ValueError(f"scene {k + 1} has {w} words; each scene needs 18 to 30")
        long = next((x for x in sc.sentences(s["vo"]) if sc.words(x) > sc.MAX_SENTENCE), None)
        if long:
            raise ValueError(f"a sentence in scene {k + 1} has {sc.words(long)} words; keep each to {sc.MAX_SENTENCE}")
        named = STRUCTURE.search(s["vo"])
        if named:
            raise ValueError(f"scene {k + 1} names the structure ('{named.group(0)}'); just tell it")
        for name in st.scene_props(s):
            uses[name] = uses.get(name, 0) + 1
        out.append(s)
    twice = st.repeated_template(out, prev)
    if twice:
        raise ValueError(f"two scenes in a row use the '{twice}' template; never the same template twice in a row")
    # a chapter whose diagram scene had to be rescued keeps going: the rule pushes the model, it must not sink the film
    if kind == "chapter" and not any(s["template"] in st.DIAGRAMS or s.get("rescued") for s in out):
        raise ValueError("the chapter needs at least one diagram scene (number, chart, flow, icons or versus)")
    text = " ".join(s["vo"] for s in out)
    if not 0.7 * part["words"] <= sc.words(text) <= 1.35 * part["words"]:
        raise ValueError(f"the part has {sc.words(text)} words; it should have about {part['words']}")
    if kind == "cold":
        ss = sc.sentences(text)
        if GREETING.match(ss[0]) or ss[0].rstrip().endswith("?"):
            raise ValueError("the first sentence must be a plain statement: no greeting, question, 'today' or 'in this video'")
        first2 = " ".join(ss[:2])
        words = [t for t in st.tokens(outline["promise"]) if not t.isdigit() and t not in NUMBERS]
        if not all(t in st.tokens(first2) for t in words):
            raise ValueError(f"say the promise ('{outline['promise']}') in the first two sentences")
        num = promise_number(outline["promise"])
        if num and not any(t == num or NUMBERS.get(t) == num for t in st.tokens(text)):
            raise ValueError(f"the cold open must state the promised number ({num})")
    if kind == "close":
        if sc.CTA.search(text) or not re.search(r"(?i)\bnext\b", text):
            raise ValueError("the close calls back the opening and points to the next video (say 'next'); no subscribe or comment asks")
        callback = {t for t in st.tokens(cold_first) if len(t) >= 5} | {p["name"] for p in hook_props}
        shown = {p for s in out for p in st.scene_props(s)} & {p["name"] for p in hook_props}
        if callback and not callback & set(st.tokens(text)) and not shown:
            if not hook_props:
                raise ValueError(f"the close must call back the opening ({sorted(callback)[:6]})")
            # the words missed it: the last scene calls back in pictures (the opening's props return) instead of the film failing
            last = out[-1]
            out[-1] = {**last, "template": "props", "rescued": True,
                       "slots": {"props": [{"name": p["name"], "label": "", "at": None} for p in hook_props[:3]]}}
    return out


# ---- The screenplay (what the Long video page reads) -------------------------------------------------------------

def new_screenplay(outline, topic, minutes):
    """screenplay.json: the outline, the parts to fill, and the page's fields (narrator, cast [], brief, scenes with beats)."""
    o = outline
    parts = ([{"id": "o", "kind": "cold", "title": "Opening", "words": o["cold_open"]["words"], "stick": []}]
             + [{"id": c["id"], "kind": "chapter", "n": c["n"], "title": c["title"], "question": c["question"], "words": c["words"], "stick": []}
                for c in o["chapters"]]
             + [{"id": "z", "kind": "close", "title": "Close", "words": o["close"]["words"], "stick": []}])
    sp = {"kind": "stickman", "topic": topic, "minutes": minutes, "title": o["title"], "description": o["description"], "tags": o["tags"],
          "engine": o["engine"], "open_type": o["open_type"], "metaphor": o["metaphor"],
          "narrator": {"voice": f"{sm.VOICE} (Kokoro, local)"}, "cast": [],
          "brief": {"question": o["central_question"], "angle": f"{o['engine']} through {o['metaphor']}", "takeaway": o["promise"],
                    "first_frame": o["cold_open"]["purpose"], "titles": o["titles"]},
          "outline": o, "parts": parts}
    return page_view(sp)


def page_view(sp):
    """sp["scenes"]: one row per part with its beats and facts (sc.spoken_words, sc.claims, the page's Brief and Cast)."""
    claims = [{"claim": c["claim"], "check": c["source"] or "illustrative: say so or cut it"} for c in sp["outline"]["claims"]]
    rows = []
    for p in sp["parts"]:
        facts = list(claims) if p["kind"] == "cold" else []
        facts += [{"claim": "chart: " + ", ".join(f"{b['label']} {b['value']:g}{s['slots']['suffix']}" for b in s["slots"]["bars"]),
                   "check": s["slots"]["source"]} for s in p["stick"] if s["template"] == "chart"]
        rows.append({"id": p["id"], "title": p["title"], "facts": facts, "beats": [{"who": "narrator", "text": s["vo"]} for s in p["stick"]]})
    return {**sp, "scenes": rows}


# ---- Clips, timing and the compiled scenes -----------------------------------------------------------------------

def clip_list(sp):
    """Every clip in order: the cold open, the title sting, a card then the scenes per chapter, the close, the end screen.
    "chunk" is the render chunk: 0 for the cold open and sting, one per chapter; the close and end ride with the last."""
    clips, chunk = [], 0
    for p in sp["parts"]:
        if p["kind"] == "chapter":
            chunk += 1
            clips.append({"id": f"card{p['n']}", "kind": "card", "chunk": chunk, "n": p["n"], "title": p["title"],
                          "sub": sc.clip(p.get("question"), 70), "duration": CARD_D})
        for k, s in enumerate(p["stick"]):
            clips.append({**s, "id": f"{p['id']}s{k + 1}", "kind": "scene", "chunk": chunk, "part": p["id"]})
        if p["kind"] == "cold":
            clips.append({"id": "sting", "kind": "sting", "chunk": 0, "n": 0, "title": sp["title"], "duration": STING_D})
    clips.append({"id": "end", "kind": "end", "chunk": chunk, "duration": END_D})
    return clips


def timed(clips, durations):
    """Scene clips get voStart (0.0 on the first, else 0.1), the voice length, a tail (0.25; 0.6 before a card, the
    sting or the end, which leaves at least a second without voice) and a whole-frame duration."""
    out = []
    for k, c in enumerate(clips):
        if c["kind"] != "scene":
            out.append(c)
            continue
        nxt = clips[k + 1]["kind"] if k + 1 < len(clips) else None
        v0, d, tail = (0.0 if k == 0 else 0.1), float(durations[c["id"]]), (0.25 if nxt == "scene" else 0.6)
        out.append({**c, "voStart": v0, "dur": d, "tail": tail, "duration": q(v0 + d + tail)})
    return out


def total_of(clips):
    return round(sum(c["duration"] for c in clips), 3)


def length_problem(total):
    """Raises when the voiced film cannot land in 495-600 s."""
    if total < LIMITS["min"]:
        raise RuntimeError(f"the voiced film runs {total:.0f} s, under {LIMITS['min']} s: lengthen the script")
    if total > LIMITS["max"]:
        raise RuntimeError(f"the voiced film runs {total:.0f} s, over {LIMITS['max']} s: shorten the script")


def seams_of(clips):
    """The seam after each clip: ink/iris/bars into and out of a card or the sting, fade into the end screen, a slide,
    a cut or a flash inside a chapter."""
    out, k = [], 0
    for a, b in zip(clips, clips[1:]):
        special = b if b["kind"] in ("card", "sting") else a if a["kind"] in ("card", "sting") else None
        if b["kind"] == "end":
            out.append("fade")
        elif special:
            out.append(AROUND[special["n"] % len(AROUND)])
        else:
            out.append(INSIDE[k % len(INSIDE)])
            k += 1
    return out


def _seam_lines(kind, d, at_end):
    if not kind or kind == "cut":
        return [], []
    xy = ", x: 960, y: 540" if kind == "iris" else st.INK_COLOR if kind == "ink" else ""
    t0 = round(d - st.SEAM_D, 2) if at_end else 0.0
    return [f'sc.{"exit" if at_end else "enter"}("{kind}", {{ d: {st.SEAM_D}{xy} }});'], [(t0, round(t0 + st.SEAM_D, 2), "action")]


def special_js(c, seam_in, seam_out):
    """(js, intervals) for the clips the compiler adds: the title sting, a chapter card, the end screen (no voice, no
    text; a figure in the middle column keeps YouTube's four end-screen tiles clear and glances every 2.5 s)."""
    d, j = c["duration"], json.dumps
    lines, iv = [], []
    for kind, end in ((seam_in, False), (seam_out, True)):
        ls, ivs = _seam_lines(kind, d, end)
        lines, iv = lines + ls, iv + ivs
    if c["kind"] == "sting":
        size = 100 if len(c["title"]) <= 28 else 84 if len(c["title"]) <= 56 else 68         # up to 100 characters, wrapped in 1600 px
        lines += [f"sc.title({j(c['title'])}, {{ y: 520, size: {size}, width: 1600 }}).in(0.15);", "sc.camera.push(0.4, 2.2, 1.04);"]
        iv += [(0.15, 0.75, "action"), (0.4, 2.6, "action")]
    elif c["kind"] == "card":
        lines += [f"sc.title({j(c['title'])}, {{ y: 500, size: 96, kicker: {j(str(c['n']))}, sub: {j(c['sub'])} }}).in(0.1);",
                  "sc.camera.push(0.5, 1.3, 1.03);"]
        iv += [(0.1, 0.7, "action"), (0.5, 1.8, "action")]
    else:
        lines += ['sc.ground({ y: 900, style: "none" });', 'const me = sc.figure({ x: 960, y: 900, size: 260, face: "dots", facing: 1 });',
                  f"me.blinks(0.3, {d:g});", f"sc.camera.push(0.5, {d - 1:g}, 1.03);"]
        t, k = 0.6, 0
        while t + 0.5 < d:
            lines.append(f"me.lookAt({760 if k % 2 else 1160}, 560, {t:g}, 0.3);")
            iv.append((t, round(t + 0.5, 2), "action"))
            t, k = round(t + 2.5, 2), k + 1
    body = "\n".join("  " + x for x in lines)
    return f'film.scene("{c["id"]}", sc => {{\n{body}\n}});', iv


def compile_clips(clips):
    """({chunk: scenes.js}, report{max_gap, gaps, fig_order_ok, bbox_ok, seams, sides}) for timed clips. Scene sides
    alternate L/R; a scene on the right uses the mirrored layout (its chart or flow on the left)."""
    seams, n_scenes = seams_of(clips), sum(c["kind"] == "scene" for c in clips)
    head = ["// Generated by shorts-autopilot stickman_long.py from a checked screenplay. Edit the screenplay, not this file.",
            "const film = SM.film({ autoSfx: false });"]
    out, gaps, sides, order, boxes, hook_xy, side, i = {}, {}, {}, True, True, None, "R", 0
    for k, c in enumerate(clips):
        sin, sout = (seams[k - 1] if k else None), (seams[k] if k < len(seams) else None)
        if c["kind"] == "scene":
            side = "L" if side == "R" else "R"
            b = st._build(c, "16:9" if side == "L" else "16:9R", i, n_scenes, {"side": side, "seam_in": sin, "seam_out": sout, "hook_xy": hook_xy})
            if i == 0:
                hook_xy = [(x, y, size) for _, x, y, size in b.things]
            js, iv = b.js(i), b.iv
            ts = st.fig_times(js)[0]
            order = order and all(a <= z for a, z in zip(ts, ts[1:]))
            boxes = boxes and st.bbox_ok(b)
            sides[c["id"]], i = side, i + 1
        else:
            js, iv = special_js(c, sin, sout)
        gaps[c["id"]] = st.max_uncovered(iv, c["duration"])
        out.setdefault(c["chunk"], list(head)).append(js)
    out = {n: "\n\n".join(v) + "\n" for n, v in out.items()}
    if any(re.search(r"Math\.random|\bDate\b|requestAnimationFrame|sc\.cue\(", js) for js in out.values()):
        raise ValueError("the compiled scenes.js is not a pure function of time")
    return out, {"max_gap": max(gaps.values()), "gaps": gaps, "fig_order_ok": order, "bbox_ok": boxes, "seams": seams, "sides": sides}


def clip_sfx(clips, seams):
    """{clip id: [sfx]}: a whoosh on every card and the sting; per part, stick_templates.pick_sfx (one sound on at most
    half the scenes: a reveal, a seam or the payoff)."""
    out = {c["id"]: [{"at": 0.0, "name": "whoosh", "volume": 0.3}] for c in clips if c["kind"] in ("card", "sting")}
    idx = {c["id"]: k for k, c in enumerate(clips)}
    parts = {}
    for c in clips:
        if c["kind"] == "scene":
            parts.setdefault(c["part"], []).append(c)
    for scenes in parts.values():
        inner = [seams[idx[s["id"]]] for s in scenes[:-1]]
        out.update(st.pick_sfx(scenes, inner))
    return out


def film_json(title, clips, speed, sfx=None):
    """Kino's film.json: 16:9, 30 fps, no captions (the film ships an .srt), no music (added at the finish). Untimed
    scene clips are "auto" (for voicing); timed ones carry voStart, tail and a whole-frame duration."""
    rows = []
    for c in clips:
        r = {"id": c["id"], "label": re.sub(r"[\[\]]", "", c.get("headline") or c.get("title") or c["id"])[:30], "duration": c["duration"] if "duration" in c else "auto"}
        if c["kind"] == "scene":
            r.update({"voStart": c["voStart"], "tail": c["tail"]} if "voStart" in c else {"duration": "auto"})
            r["vo"] = c["vo"]
        if sfx and c["id"] in sfx:
            r["sfx"] = sfx[c["id"]]
        rows.append(r)
    return {"title": title[:80], "format": "16:9", "theme": "dark", "fps": FPS, "captions": False,
            "voice": {"provider": "kokoro", "voice": sm.VOICE, "speed": speed}, "music": {"style": "none"}, "clips": rows}


# ---- Chapters and subtitles --------------------------------------------------------------------------------------

def stamp(t):
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def chapter_marks(clips):
    """([(start, title)] from 00:00, each chapter at least 10 s; [mid-roll slot starts] at cards 60+ s apart)."""
    marks, mids, t = [(0.0, "Intro")], [], 0.0
    for c in clips:
        if c["kind"] == "card":
            if t - marks[-1][0] >= 10:
                marks.append((round(t, 2), c["title"]))
            if t >= 60 and t - (mids[-1] if mids else 0.0) >= 60:
                mids.append(round(t, 2))
        t += c["duration"]
    return marks, mids


def chapters_text(marks, mids):
    return ("\n".join(f"{stamp(t)} {name}" for t, name in marks) + "\n\nMid-roll ad slots (at chapter cards):\n"
            + "\n".join(stamp(t) for t in mids) + "\n")


# ---- Stages (longform.run_all calls these for kind == "stickman") ------------------------------------------------

def new_film(topic, minutes=9, gates=False):
    """A film folder the Long video page lists (lf.FILMS/<stamp>-<slug>/film.json)."""
    import longform as lf
    minutes = int(minutes) if int(minutes) in (8, 9, 10) else 9
    try:
        import daily_shorts as e
        speed = max(0.9, min(1.15, float(e.load_settings().get("lf_voice_rate", 1.0))))
    except Exception:                                    # settings unreadable: the default speed
        speed = 1.0
    folder = lf.FILMS / f"{datetime.now():%Y%m%d-%H%M%S}-{lf.slug(topic)}"
    folder.mkdir(parents=True)
    film = lf.Film.__new__(lf.Film)
    film.dir, film.meta = folder, {}
    film.update(kind="stickman", format="long", topic=topic, minutes=minutes, target_seconds=max(TARGET[0], min(TARGET[1], minutes * 60)),
                limits=dict(LIMITS), seconds=0, stage="new", gates=bool(gates), approved=[], title=topic, wps=sm.WPS, speed=speed,
                chunks_done=[], cast_size=0, style="stickman", message="", progress=0.0, error="", created=datetime.now().isoformat(timespec="seconds"))
    return film


def write(film, ask_llm):
    """The outline (saved at once), then one call per part, each saved as it lands; a part already written is skipped."""
    import daily_shorts as e
    import explainer
    m = film.meta
    if film.screenplay.exists():
        sp = sc.load(film.screenplay)
    else:
        history = recent_signatures(10, skip=film.dir)
        outline = explainer.retrying(ask_llm, outline_prompt(m["topic"], m["minutes"], m.get("speed", 1.0), history, e.drawn_lessons()),
                                     lambda raw: check_outline(raw, m.get("speed", 1.0), history), "outline", film.say, film.dir)
        sp = new_screenplay(outline, m["topic"], m["minutes"])
        sc.save(sp, film.screenplay)
    names, prev = set(sm.props_list()), None
    hook = lambda: sp["parts"][0]["stick"][0]["slots"].get("props", []) if sp["parts"][0]["stick"] else []     # noqa: E731
    for k, p in enumerate(sp["parts"]):
        if not p["stick"]:
            cold_first = sc.sentences(sp["parts"][0]["stick"][0]["vo"])[0] if sp["parts"][0]["stick"] else ""
            p["stick"] = explainer.retrying(
                ask_llm, part_prompt(sp["outline"], p, sorted(names), prev),
                lambda raw, p=p, prev=prev: check_part(raw, p, sp["outline"], names, prev, hook() if p["kind"] == "close" else (), cold_first),
                f"{p['title']} scenes", lambda msg, k=k: film.say(msg, k / len(sp["parts"])), film.dir)
            sp = page_view(sp)
            sc.save(sp, film.screenplay)
        prev = p["stick"][-1]["template"]
    film.update(stage="screenplay", title=sp["title"], words=sc.spoken_words(sp), progress=1.0, error="",
                message=f"script ready: {len(clip_list(sp))} clips, {sc.spoken_words(sp)} words")


def vo_durations(kdir):
    vo = json.loads((Path(kdir) / "assets" / "audio.json").read_text(encoding="utf-8"))["vo"]
    return {k: float(v["duration"]) for k, v in vo.items()}


def sync_beats(sp):
    """A line edited in screenplay.json's beats (the page's "Edit screenplay", then Redo) is the line that gets spoken."""
    rows = {r["id"]: r for r in sp.get("scenes", [])}
    for p in sp["parts"]:
        beats = rows.get(p["id"], {}).get("beats", [])
        if len(beats) == len(p["stick"]):
            for s, b in zip(p["stick"], beats):
                text = sc.clip(b.get("text"), 400)
                if text and text != s["vo"]:
                    s["vo"] = text
    return page_view(sp)


def voice(film, rate):
    """Kino voices every line (local Kokoro) in kino/. A total outside 510-585 s is voiced once more at a corrected speed
    (0.9-1.15); outside 495-600 s it stops with "shorten" or "lengthen". Old chunks and renders are cleared (a redo)."""
    sp, kdir = sync_beats(sc.load(film.screenplay)), film.dir / "kino"
    sc.save(sp, film.screenplay)
    shutil.rmtree(film.dir / "chunks", ignore_errors=True)
    film.update(chunks_done=[])
    speed, clips = round(max(0.9, min(1.15, float(rate or 1.0))), 3), clip_list(sp)
    for attempt in range(2):
        _write(kdir / "film.json", film_json(sp["title"], clips, speed))
        _write(kdir / "scenes.js", "const film = SM.film();\n")
        film.say(f"voicing {sum(c['kind'] == 'scene' for c in clips)} lines with Kokoro (local)" + (" again" if attempt else ""), 0.1 + 0.4 * attempt)
        sm.cli("audio", kdir, timeout=3600, log=kdir / "kino.log")
        durs = vo_durations(kdir)
        if min(durs.values()) < 1.0:
            raise RuntimeError("a voice line came out under a second: Kino's env.mjs needs the Windows argument-quoting patch")
        total, now = total_of(timed(clips, durs)), sum(durs.values())
        if TARGET[0] <= total <= TARGET[1] or attempt:
            break
        want = (TARGET[0] + TARGET[1]) / 2 - (total - now)
        new = round(max(0.9, min(1.15, speed * now / want)), 3)      # the chunks carry this exact value (Kino's voice cache key)
        if abs(new - speed) < 0.005:
            break
        speed = new
    length_problem(total)
    words = sum(sc.words(c["vo"]) for c in clips if c.get("vo"))
    film.update(stage="voiced", speed=round(speed, 3), wps=round(words / now, 3), seconds=round(total, 1), progress=1.0, error="",
                message=f"voiced: {stamp(total)} at speed {speed:.2f}")


def stack(sheets, dest):
    """Contact sheets one under another (lf.storyboard's stacking), or None."""
    if not sheets:
        return None
    from PIL import Image
    imgs = [Image.open(p).convert("RGB") for p in sheets]
    board = Image.new("RGB", (max(i.width for i in imgs), sum(i.height for i in imgs)), "#1c1c1c")
    y = 0
    for img in imgs:
        board.paste(img, (0, y))
        y += img.height
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    board.save(dest, quality=90)
    return Path(dest)


def snapshot(cdir, mine, log):
    """One frame from every clip of a chunk; its contact sheets. Kino's environment carries no cloud key and HyperFrames'
    describe step is off, so no frame leaves this PC."""
    times, t = [], 0.0
    for c in mine:
        times.append(f"{t + min(c['duration'] * 0.55, c['duration'] - 0.3):.2f}")
        t += c["duration"]
    for old in Path(cdir).rglob("contact-sheet*.jpg"):
        old.unlink()
    try:
        sm.cli("snapshot", cdir, "--at", ",".join(times), "--", "--describe", "false", timeout=1800, log=log)
    except (RuntimeError, subprocess.TimeoutExpired):
        return []
    return sorted(Path(cdir).rglob("contact-sheet*.jpg"), key=lambda p: (p.parent.as_posix(), int(re.sub(r"\D", "", p.stem) or 0)))


def write_chunks(film, clips, js_by_chunk, sfx, speed):
    """chunks/NN/: its own film.json and scenes.js (only its clips: Kino's Scene throws on a missing one) and its voice
    files with their audio.json entries, so Kino's cache keeps them."""
    kdir, root = film.dir / "kino", film.dir / "chunks"
    manifest = json.loads((kdir / "assets" / "audio.json").read_text(encoding="utf-8"))
    shutil.rmtree(root, ignore_errors=True)
    dirs = []
    for n, js in sorted(js_by_chunk.items()):
        cdir, mine = root / f"{n:02d}", [c for c in clips if c["chunk"] == n]
        _write(cdir / "film.json", film_json(film.meta.get("title") or "film", mine, speed, sfx))
        _write(cdir / "scenes.js", js)
        (cdir / "assets" / "vo").mkdir(parents=True, exist_ok=True)
        vo = {}
        for c in mine:
            if c.get("vo"):
                shutil.copy2(kdir / "assets" / "vo" / f"{c['id']}.wav", cdir / "assets" / "vo" / f"{c['id']}.wav")
                vo[c["id"]] = manifest["vo"][c["id"]]
        _write(cdir / "assets" / "audio.json", {"vo": vo, "sfx": {}})
        dirs.append((cdir, mine))
    return dirs


def build(film):
    """Compile, split into chunks, let Kino check each one and snapshot it; a storyboard sheet and the plan checks."""
    m, sp = film.meta, sc.load(film.screenplay)
    clips = timed(clip_list(sp), vo_durations(film.dir / "kino"))
    js_by_chunk, report = compile_clips(clips)
    sfx = clip_sfx(clips, report["seams"])
    _write(film.dir / "compile.json", report)
    dirs = write_chunks(film, clips, js_by_chunk, sfx, m.get("speed", 1.0))
    sheets = []
    for k, (cdir, mine) in enumerate(dirs):
        film.say(f"checking part {k + 1} of {len(dirs)}", k / len(dirs))
        log = cdir / "kino.log"
        sm.cli("audio", cdir, timeout=1800, log=log)              # the voice is cached; the sounds are made
        sm.cli("check", cdir, timeout=1800, log=log)              # a failed check raises (return code)
        sheets += snapshot(cdir, mine, log)
    board = stack(sheets, film.dir / "out" / "storyboard.jpg")
    total = total_of(clips)
    history = recent_signatures(3, skip=film.dir)
    unsure = sum(1 for s in sp["scenes"] for f in s["facts"])
    rows = [("length", LIMITS["min"] <= total <= LIMITS["max"], f"{stamp(total)} planned (wanted {LIMITS['min']}-{LIMITS['max']} s)"),
            ("no frozen stretch", report["max_gap"] <= st.MAX_GAP["16:9"], f"longest still stretch {report['max_gap']:.1f} s"),
            ("layout", report["bbox_ok"] and report["fig_order_ok"], "props clear of the figure, moves in time order" if report["bbox_ok"] else "a prop crosses the figure or the margin"),
            ("claims", unsure == 0, f"{unsure} claim(s) to verify before approving" if unsure else "no claims"),
            ("variation", all((h.get("engine"), h.get("open_type")) != (sp["engine"], sp["open_type"]) for h in history),
             f"{sp['engine']} with a {sp['open_type']} opening, metaphor: {sp['metaphor']}")]
    checks = [{"name": nm, "ok": bool(ok), "detail": d} for nm, ok, d in rows]
    film.update(stage="built", seconds=round(total, 1), chunks=len(dirs), chunks_done=[], storyboard=bool(board), progress=1.0, error="",
                plan_checks={"ok": all(c["ok"] for c in checks), "checks": checks, "seconds": round(total, 1)},
                message=f"built: {len(clips)} clips in {len(dirs)} parts, {stamp(total)}")


def render(film):
    """Each chunk once (resumable through chunks_done), one render at a time on this PC (the shared render lock)."""
    import daily_shorts as e
    import longform as lf
    chunks = sorted(p for p in (film.dir / "chunks").iterdir() if p.is_dir())
    done = list(film.meta.get("chunks_done", []))
    sm.TMP.mkdir(parents=True, exist_ok=True)
    with e.RunLock(wait=3600, path=lf.HERE / "longform" / ".render.lock"):
        for k, cdir in enumerate(chunks):
            n = int(cdir.name)
            if n in done and next((cdir / "renders").glob("*.mp4"), None):
                continue
            free = shutil.disk_usage(sm.TMP).free
            if free < MIN_FREE:
                raise RuntimeError(f"only {free / 1e9:.0f} GB free for {sm.TMP}; rendering a chapter needs about 40 GB")
            film.say(f"rendering part {k + 1} of {len(chunks)} (a few minutes each)", k / len(chunks))
            for old in (cdir / "renders").glob("*.mp4"):
                old.unlink()
            sm.cli("render", cdir, timeout=3600, log=cdir / "kino.log")
            if next((cdir / "renders").glob("*.mp4"), None) is None:
                raise RuntimeError(f"part {k + 1}: render produced no MP4")
            done.append(n)
            film.update(chunks_done=sorted(set(done)))
    film.update(stage="rendered", progress=1.0, error="", message="picture rendered")


def _ff(*args, timeout=1800):
    import footage
    r = footage.run([footage.ffmpeg_exe(), "-y", "-v", "error", *map(str, args)], timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-300:]}")


def _concat(files, dest, *codec):
    lst = Path(dest).with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(f).as_posix()}'\n" for f in files), encoding="utf-8")
    _ff("-f", "concat", "-safe", "0", "-i", lst, *codec, dest)
    lst.unlink()
    return Path(dest)


def music_bed(film, sp, total, settings, audio):
    """(music file or None, [(file, source)]): safe music first; Kino's own synth only when nothing is approved."""
    import daily_shorts as e
    import lf_audio
    if settings.get("music_mode", "auto") == "none":
        return None, []
    entries = [(n, s_, t) for n, s_, t, ok in e.music_entries() if ok]
    files = [e.SAFE_MUSIC / n for n in lf_audio.pick_music(entries, 2, seed=len(film.id))]
    if files:
        src = {n: s_ for n, s_, _ in entries}
        return lf_audio.music_track(files, total, audio / "music.wav", audio), [(f.name, src.get(f.name, "")) for f in files]
    style = st.pick_music(sp["topic"])
    sm.cli("music", "--style", style, "--duration", f"{total:.2f}", "--out", audio / "kino_music.wav", timeout=1800)
    _ff("-i", audio / "kino_music.wav", "-af", "loudnorm=I=-30", "-ar", "48000", audio / "music.wav")
    return audio / "music.wav", [(f"procedural {style}", "Stickman Kino synth, made on this PC")]


def finish(film, settings):
    """Join the chunks (picture copied; sound through WAV, since AAC joins leave gaps), add music under the voice,
    master to -14 LUFS; chapters, subtitles, thumbnail, checks, upload pack and manifest; stage review."""
    import footage
    import lf_audio
    import lf_finish
    import sound
    m, sp = film.meta, sc.load(film.screenplay)
    clips = timed(clip_list(sp), vo_durations(film.dir / "kino"))
    out, audio = film.dir / "out", film.dir / "audio"
    out.mkdir(exist_ok=True)
    audio.mkdir(exist_ok=True)
    chunks = sorted(p for p in (film.dir / "chunks").iterdir() if p.is_dir())
    mp4s = [next((c / "renders").glob("*.mp4"), None) for c in chunks]
    if None in mp4s:
        raise RuntimeError(f"part {mp4s.index(None) + 1} has no render: continue the film to render it")
    total = total_of(clips)
    film.say("joining the parts", 0.1)
    silent = _concat(mp4s, out / "silent.mp4", "-c:v", "copy", "-an")
    got = footage.probe(silent)[0]
    # each part's render may round to a whole frame: 7 parts drifted 0.13 s on a 518 s film, so allow a frame per part
    if abs(got - total) > 0.1 + len(mp4s) / FPS:
        raise RuntimeError(f"the joined picture runs {got:.2f} s, the plan {total:.2f} s")
    wavs = []
    for c, mp4 in zip(chunks, mp4s):
        d = total_of([x for x in clips if x["chunk"] == int(c.name)])
        wavs.append(audio / f"part{c.name}.wav")
        _ff("-i", mp4, "-vn", "-af", "apad", "-t", f"{d:.3f}", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", wavs[-1])
    voice = _concat(wavs, audio / "voice.wav", "-c", "copy")
    film.say("adding music", 0.4)
    music, used = music_bed(film, sp, total, settings, audio)
    mixed = lf_audio.mix(voice, None, music, audio / "mix.wav", float(settings.get("lf_music_gain", 0.32)))
    joined = lf_audio.mux(silent, mixed, out / "joined.mp4")
    film.say("matching the loudness to YouTube", 0.6)
    final = sound.normalize_video_audio(joined, out / "final.mp4")
    joined.unlink(missing_ok=True)
    marks, mids = chapter_marks(clips)
    _write(out / "chapters.txt", chapters_text(marks, mids))
    _write(out / "film.srt", srt(clips))
    film.say("checking the finished film", 0.8)
    t, ch1 = 0.0, []
    for c in clips:
        if c["chunk"] == 1:
            ch1.append(t)
        t += c["duration"]
    lf_finish.make_thumbnail(final, sp["title"], out / "thumb.jpg", at=(ch1[0] + ch1[-1]) / 2 if ch1 else 14.0)
    checks = lf_finish.check_film(final, total, m.get("limits") or LIMITS)
    desc = sp.get("description", "") + "\n\n" + "\n".join(f"{stamp(t)} {name}" for t, name in marks) + "\n\nAI-generated voice and animation."
    _write(film.dir / "upload_pack.json", {"title": sp["title"][:100], "description": desc, "tags": ", ".join(sp.get("tags", [])[:15]),
                                           "file": str(final), "thumbnail": str(out / "thumb.jpg") if (out / "thumb.jpg").exists() else ""})
    _write(film.dir / "manifest.json", manifest(sp, used, m, total))
    film.update(stage="review", progress=1.0, checks=checks, thumb=(out / "thumb.jpg").exists(), error="",
                message="ready to watch" if checks["ok"] else "ready, but some checks need a look")


def steps(film, settings, ask_llm):
    """The five stages for longform.run_all."""
    return {"new": lambda: write(film, ask_llm), "screenplay": lambda: voice(film, float(settings.get("lf_voice_rate", 1.0))),
            "voiced": lambda: build(film), "built": lambda: render(film), "rendered": lambda: finish(film, settings)}


def self_test():
    import stickman_long_test
    stickman_long_test.self_test()


def main(args):
    if args[:1] == ["self-test"]:
        self_test()
        return 0
    if args[:1] != ["new"] or len(args) < 2:
        print(__doc__)
        return 2
    rest = [a for a in args[2:] if a != "--gates"]
    print(new_film(args[1], int(rest[0]) if rest and rest[0].isdigit() else 9, "--gates" in args).id)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
