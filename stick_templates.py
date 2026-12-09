"""Stickman scene templates: a checked scene plan compiled into Stickman Kino's scenes.js. Pure functions, no I/O.
Shared by stickman.py (Shorts) and long films. The LLM only picks a template per scene and fills its slots; every
position comes from LAYOUT and every time is computed here and written as a number (no sc.cue, whose prefix match
lets "a" hit "Ads"). Each figure's calls are emitted in time order (the rig reads its current pose when a call is made),
and quiet stretches get filler moves so no clip holds still for more than MAX_GAP seconds."""

import json
import math
import re
import zlib

GESTURES = ("point", "shrug", "think", "surprise", "celebrate", "thumbsUp", "present", "facepalm", "sad", "cheer", "wave", "nod")
# point, think and surprise hold their pose in Kino: settle back to stand, or the arm stayed up and frozen for the rest
# of the clip (6 s in the 9-minute film, 2026-12-08)
SETTLE = {"point": 1.1, "think": 1.3, "surprise": 0.9}
GESTURE_D = {"point": 1.5, "shrug": 1.2, "think": 1.7, "surprise": 1.3, "celebrate": 1.3, "thumbsUp": 1.1, "present": 1.1,
             "facepalm": 1.2, "sad": 1.2, "cheer": 1.1, "wave": 1.2, "nod": 0.6}
POSED = ("shrug", "thumbsUp", "present", "facepalm", "sad", "cheer")       # gestures drawn as an overshooting pose
EMOTE = {"shrug": "neutral", "think": "neutral", "surprise": "surprised", "celebrate": "grin", "thumbsUp": "grin", "facepalm": "worried",
         "sad": "sad", "cheer": "grin", "point": "happy", "present": "happy", "wave": "happy", "nod": "happy"}
TEMPLATES = ("hook", "props", "versus", "number", "chart", "flow", "icons", "myth", "story", "payoff")
DIAGRAMS = ("number", "chart", "flow", "icons", "versus")
MARKS = ("x", "glow", "grey", "shrink", "grow")
MOVES = ("walk", "run", "sneak", "jump", "sit", "fall")
SETS = ("room", "office", "city", "park", "stage")
CAST = ("classic", "office", "exec", "scientist", "chef", "kid", "builder", "grad")
ACCENTS = ("a1", "a2", "a3")
MUSIC = ("suspense", "calm-piano", "lofi", "uplifting", "playful", "corporate", "ambient", "epic", "pop")
SEAMS = ("slide-up", "iris", "wipe-left", "ink", "zoom")
TYPE_FX = ("words", "wipe", "rise", "letters")
MAX_GAP = {"9:16": 2.5, "16:9": 3.0}
# Kino's ink seam defaults to accent a2: a full-screen blue held about 0.6 s at every ink cut (9-minute film, 2026-12-08)
INK_COLOR = ', color: "soft"'
STEP_PX, DRIFT_PX, BOB_PX = 50, 40, 8
REVEAL_BY = 2.5      # s: the first picture is on screen by then (or by 35 % of a shorter clip)   # filler step and camera drift; prop bob (4 px did not show on a phone)
MUTED = "#9C9CA6"   # Kino dark theme muted: props and tint() take a CSS colour, not a theme name (sc.col is not applied there)
SEAM_D, CAM_TEMPLATES = 0.4, ("hook", "props", "versus", "story", "payoff")   # diagrams: a still camera (a zoom pushed their top rows into the headline)
MONEY = re.compile(r"(?i)\b(money|price|prices|priced|dollars?|cash|pay|paid|pays|cost|costs|cents?|coins?|bucks|spend|spent|\$\d)")
NOT_HEADLINE = re.compile(r"(?i)^\s*\w+(\s\w+)?\s+(is|was|are)\s+(not|never)\b")
# about 30 props: the words that may summon them besides their own name or plural
SYNONYMS = {
    "cash": ["money", "dollars", "dollar", "bills", "bucks"], "coin": ["cents", "cent", "penny", "change"], "coins": ["cents", "change"],
    "moneybag": ["fortune", "profit", "profits", "revenue"], "wallet": ["spend", "spending", "spent", "budget"],
    "creditcard": ["card", "credit", "debit"], "cart": ["shopping", "shopper", "shoppers", "basket"], "shop": ["store", "stores", "mall", "retailer"],
    "tag": ["price", "prices", "sale", "discount", "label"], "receipt": ["checkout", "bill", "total"], "percent": ["discount", "off"],
    "phone": ["smartphone", "app", "apps", "screen", "scroll"], "bell": ["notification", "notifications", "alert", "ping"],
    "clock": ["time", "minutes", "hours", "deadline"], "hourglass": ["limited", "expires", "countdown"], "stopwatch": ["seconds", "timer"],
    "brain": ["mind", "minds", "decision", "decide", "think", "thinking"], "eye": ["see", "sees", "look", "looks", "eyes", "attention", "watch"],
    "users": ["people", "crowd", "everyone", "customers", "others", "buyers"], "user": ["person", "customer", "buyer"],
    "star": ["rating", "ratings", "review", "reviews", "stars"], "thumbsup": ["like", "likes", "approve"], "trophy": ["win", "winner", "best"],
    "crown": ["luxury", "status", "premium", "king"], "gift": ["free", "bonus", "freebie", "present"], "ticket": ["tickets", "seat", "concert"],
    "megaphone": ["ad", "ads", "advert", "advertising", "slogan"], "tv": ["commercial", "commercials", "television"],
    "box": ["package", "product", "products"], "scale": ["compare", "comparison", "weigh"], "house": ["home", "rent", "apartment"],
    "document": ["contract", "form", "study", "research", "paper"], "chartup": ["growth", "rise", "rising", "grew"],
    "chartdown": ["drop", "fell", "falling", "decline"], "shield": ["safe", "safety", "guarantee", "protect"],
    "lock": ["locked", "exclusive", "members", "member"], "magnet": ["attract", "attracts", "pull"], "target": ["aim", "goal", "targets"],
}


def clip(text, n):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:n]


def tokens(text):
    return re.sub(r"[^a-z0-9' ]", " ", str(text or "").lower()).split()


def word(at, vo):
    """A cue word the narration really says (lower case), or None."""
    w = re.sub(r"[^a-z0-9']", "", str(at or "").lower().split(" ")[0]) if at else ""
    return w if w and w in tokens(vo) else None


def prop_matches(name, text):
    """The prop is pictured by these words: its name, its plural, or a synonym."""
    ws = set(tokens(text))
    base = name.replace("-", "")
    return bool({base, base + "s", base + "es"} & ws or ws & set(SYNONYMS.get(name, ())))


def spoken(phrase, vo):
    """Every word of `phrase` is said, in order, in vo (the spoken form of a number, a cue phrase)."""
    p = " ".join(tokens(phrase))
    return bool(p) and f" {p} " in f" {' '.join(tokens(vo))} "


def digits_ok(label, vo, say=""):
    """A label with digits only when those digits are spoken (as digits) or in `say`."""
    ds = re.findall(r"\d+", label or "")
    return all(d in vo or d in say for d in ds)


def cue_time(vo, w, dur, start=0.4):
    """When `w` is said, the way sm-core.js VoCues estimates it: character weights, +3 after , ; : or a dash
    (its class /[,;: - --]$/ is , ; : space -), +6 after . ! ?; the first exact word, else the first prefix match."""
    acc, words = 0.0, []
    for raw in vo.split():
        clean = re.sub(r"[^\w']|_", "", raw).lower()
        words.append((clean, acc))
        acc += max(2, len(clean)) + 1.5 + (3 if re.search(r"[,;: -]$", raw) else 0) + (6 if re.search(r"[.!?]$", raw) else 0)
    if not w:
        return None
    hit = next((a for c, a in words if c == w), None)
    if hit is None:
        hit = next((a for c, a in words if c.startswith(w)), None)
    return None if hit is None else round(start + dur * hit / (acc or 1), 2)


# ---- Checking one scene ------------------------------------------------------------------------------------------

def headline_problem(h, vo):
    plain = re.sub(r"[\[\]]", "", h or "")
    n, br = len(plain.split()), re.findall(r"\[([^\]]+)\]", h or "")
    if not 2 <= n <= 6:
        return f"headline '{h}' has {n} words; it needs 2 to 6"
    if len(br) != 1:
        return f"headline '{h}' needs exactly one [bracketed] word"
    said = set(tokens(vo))
    if not all({t, t + "s", t + "es"} & said for t in tokens(br[0])) or not tokens(br[0]):   # plural ok, as prop_matches
        return f"the bracketed word in '{h}' is not said in that scene"
    if NOT_HEADLINE.search(plain):
        return f"headline '{h}' is an 'X is not Y' line; name the concrete thing instead"
    return None


def _props(raw, vo, text, known, uses, callback=()):
    out = []
    for p in (raw or [])[:3]:
        if not isinstance(p, dict) or p.get("name") not in known:
            continue
        name = p["name"]
        if not prop_matches(name, text) and name not in callback:
            continue
        if uses.get(name, 0) >= 2 and name not in callback:
            continue
        label = clip(p.get("label"), 8)
        out.append({"name": name, "label": label if digits_ok(label, vo) else "", "at": word(p.get("at"), vo)})
    return out


def _mark(raw, props, vo):
    m = raw if isinstance(raw, dict) else {}
    if m.get("kind") in MARKS and isinstance(m.get("prop"), int) and 0 <= m["prop"] < len(props):
        return {"kind": m["kind"], "prop": m["prop"], "at": word(m.get("at"), vo)}
    return None


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _slots(t, sl, vo, text, known, uses, fmt):
    """The slots of template t, checked; None when the precondition fails."""
    if t in ("props", "hook"):
        props = _props(sl.get("props"), vo, text, known, uses)
        if not props:
            return None
        out = {"props": props}
        mk = _mark(sl.get("mark"), props, vo)
        return {**out, "mark": mk} if mk else out
    if t == "versus":
        sides = []
        for k in ("left", "right"):
            v = sl.get(k) if isinstance(sl.get(k), dict) else {}
            if v.get("prop") not in known or not prop_matches(v["prop"], text):
                return None
            sides.append({"title": clip(v.get("title"), 12), "prop": v["prop"]})
        return {"left": sides[0], "right": sides[1], "winner": "left" if sl.get("winner") == "left" else "right", "at": word(sl.get("at"), vo)}
    if t == "number":
        val, say = _num(sl.get("value")), clip(sl.get("say"), 40)
        if val is None or not spoken(say, vo):
            return None
        return {"value": val, "prefix": clip(sl.get("prefix"), 2), "suffix": clip(sl.get("suffix"), 3), "label": clip(sl.get("label"), 14),
                "say": say, "at": word(sl.get("at"), vo) or tokens(say)[0]}
    if t == "chart":
        bars = [{"label": clip(b.get("label"), 8), "value": _num(b.get("value"))} for b in (sl.get("bars") or []) if isinstance(b, dict)]
        bars = [b for b in bars if b["value"] is not None and b["value"] >= 0][:4]
        source, illustrative = clip(sl.get("source"), 80), bool(sl.get("illustrative"))
        if len(bars) < 2 or not (source or illustrative) or (fmt == "16:9" and not source):
            return None
        return {"kind": "line" if sl.get("kind") == "line" else "bar", "bars": bars, "suffix": clip(sl.get("suffix"), 3),
                "source": source, "illustrative": illustrative and not source, "at": word(sl.get("at"), vo)}
    if t == "flow":
        nodes = [{"label": clip(n.get("label"), 14), "at": word(n.get("at"), vo)} for n in (sl.get("nodes") or [])[:4] if isinstance(n, dict)]
        if len(nodes) < 2 or not all(n["at"] and n["label"] for n in nodes):
            return None
        return {"nodes": nodes}
    if t == "icons":
        k, say = sl.get("k"), clip(sl.get("say"), 40)
        if not isinstance(k, int) or not 1 <= k <= 9 or not spoken(say, vo):
            return None
        return {"prop": sl.get("prop") if sl.get("prop") in known else "user", "n": 10, "k": k, "say": say, "at": word(sl.get("at"), vo) or tokens(say)[0]}
    if t == "myth":
        a, b = word(sl.get("at_strike"), vo), word(sl.get("at_swap"), vo)
        myth, fact = clip(sl.get("myth"), 60), clip(sl.get("fact"), 60)
        if not (a and b and myth and fact) or len(myth.split()) > 6 or len(fact.split()) > 6:
            return None
        return {"myth": myth, "fact": fact, "at_strike": a, "at_swap": b}
    if t == "story":
        mv = sl.get("move") if isinstance(sl.get("move"), dict) else {}
        to = mv.get("to")
        if mv.get("do") not in MOVES or to not in known or not prop_matches(to, vo):
            return None
        out = {"set": sl.get("set") if sl.get("set") in SETS else "room", "move": {"do": mv["do"], "to": to, "at": word(mv.get("at"), vo)},
               "hold": bool(sl.get("hold"))}
        return {**out, "with": sl["with"]} if sl.get("with") in CAST else out
    if t == "payoff":
        g = sl.get("gesture") if sl.get("gesture") in GESTURES else "celebrate"
        return {"gesture": g, "at": word(sl.get("at"), vo)}
    return None


def _why(t, sl, vo, text, known, uses):
    """Why _slots(t) gave None, in words the LLM can act on (its retry message)."""
    def said(w):
        return f"'{w}' is not said" if w else "a cue word is missing"
    if t in ("props", "hook"):
        for p in [p for p in (sl.get("props") or []) if isinstance(p, dict)][:3]:
            name = p.get("name")
            if name not in known:
                return f"'{name}' is not a catalogue prop"
            if not prop_matches(name, text):
                return f"prop '{name}' is not said"
            if uses.get(name, 0) >= 2:
                return f"{name} already shown in 2 scenes"
        return 'no "props" listed'
    if t == "versus":
        sides = [sl.get(k) if isinstance(sl.get(k), dict) else {} for k in ("left", "right")]
        bad = next((s.get("prop") for s in sides if s.get("prop") not in known or not prop_matches(s["prop"], text)), None)
        return f"side prop {bad!r} is missing, not a catalogue prop or not said"
    if t == "number":
        return '"value" is not a number' if _num(sl.get("value")) is None else said(clip(sl.get("say"), 40))
    if t == "chart":
        return 'it needs 2 to 4 bars with numbers and a "source"'
    if t == "flow":
        return 'it needs 2 to 4 nodes, each with a "label" and an "at" word that is said'
    if t == "icons":
        k = sl.get("k")
        return '"k" must be a whole number 1 to 9' if not isinstance(k, int) or not 1 <= k <= 9 else said(clip(sl.get("say"), 40))
    if t == "myth":
        return '"at_strike" and "at_swap" must be said words; myth and fact up to 6 words each'
    if t == "story":
        to = (sl.get("move") or {}).get("to") if isinstance(sl.get("move"), dict) else None
        return f'"move" needs "do" from {list(MOVES)} and "to" a catalogue prop that is said (got {to!r})'
    return "the template is unknown"


def hook_problem(vo, known):
    first = re.split(r"(?<=[.!?])\s", vo.strip())[0]
    if len(first.split()) > 10:
        return f"the first sentence has {len(first.split())} words; the hook needs 10 or fewer"
    if NOT_HEADLINE.search(first):
        return "the hook is an 'X is not Y' line; open on the concrete thing"
    if not (re.search(r"\d", first) or any(prop_matches(p, first) for p in known) or re.search(
            r"(?i)\b(one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|fifty|hundred|thousand|million|half|percent)\b", first)):
        return "the hook's first sentence names no concrete object or number"
    return None


RESCUE_PROPS = ("brain", "question", "star")          # neutral props for a scene nothing else can picture


def check_scene(raw, i, n, known, uses, fmt="9:16", hook_props=()):
    """One scene as the compiler takes it. Scene 1 is the hook and the last the payoff; a template whose precondition
    fails becomes `props`; ValueError when the headline is bad or nothing can be shown."""
    if not isinstance(raw, dict):
        raise ValueError(f"scene {i + 1} is not an object")
    vo = clip(raw.get("vo"), 400)
    if not vo:
        raise ValueError(f"scene {i + 1} has no vo")
    headline = clip(raw.get("headline"), 60)
    problem = headline_problem(headline, vo)
    if problem:
        raise ValueError(problem)
    t = "hook" if i == 0 else "payoff" if i == n - 1 and fmt == "9:16" else raw.get("template")
    if t not in TEMPLATES or (i and t == "hook") or (t == "payoff" and i != n - 1):
        t = "props"
    if t == "hook":
        problem = hook_problem(vo, known)
        if problem:
            raise ValueError(problem)
    sl = raw.get("slots") if isinstance(raw.get("slots"), dict) else {}
    text = vo + " " + headline
    slots, why, rescued = _slots(t, sl, vo, text, known, uses, fmt), "", False
    if slots is None and t not in ("hook", "props", "payoff"):
        why = f"{t}: {_why(t, sl, vo, text, known, uses)}; "
        t, slots = "props", _slots("props", sl, vo, text, known, uses, fmt)
    if slots is None:                                  # rescue: one scene a free model cannot fill must not sink a whole film
        spoken = [p for p in sorted(known) if prop_matches(p, text) and uses.get(p, 0) < 3][:2]
        rescue = spoken or [p for p in RESCUE_PROPS if p in known][:1]
        if rescue:
            t, slots, rescued = "props", {"props": [{"name": p, "label": "", "at": None} for p in rescue]}, True
    if slots is None:
        raise ValueError(f"scene {i + 1} shows nothing ({why}{t}: {_why(t, sl, vo, text, known, uses)}): "
                         "name a catalogue prop it says, or fill a template it can meet")
    a = raw.get("action") if isinstance(raw.get("action"), dict) else {}
    out = {"vo": vo, "headline": headline, "accent": raw.get("accent") if raw.get("accent") in ACCENTS else "a2", "template": t,
           "action": {"do": a.get("do") if a.get("do") in GESTURES else "present", "at": word(a.get("at"), vo)},
           "slots": slots, "cast": raw.get("cast") if raw.get("cast") in CAST else "classic"}
    if t == "payoff":
        out["slots"] = {**slots, "props": [dict(p, at=None) for p in hook_props]}
    if rescued:
        out["rescued"] = True                          # the plan's "never twice in a row" rule skips it
    return out


def repeated_template(scenes, prev=None):
    """The template two scenes in a row share (rescued scenes do not count), or None."""
    kinds = ([prev] if prev else []) + [None if s.get("rescued") else s["template"] for s in scenes]
    return next((a for a, b in zip(kinds, kinds[1:]) if a and a == b), None)


def sourced_claims(claims):
    """Claims with a way to check them ("source" in long films, "check" in Shorts) and not marked illustrative."""
    return [c for c in claims or () if isinstance(c, dict) and c.get("claim") and (c.get("source") or c.get("check"))
            and not c.get("illustrative")]


def unsourced_figure(s, claims):
    """The figure of a checked number or icons scene when no sourced claim states it (digits or as spoken), else None."""
    sl = s["slots"]
    if s["template"] == "number":
        v = sl["value"]
        figs, shown = [str(int(v)) if v == int(v) else str(v)], f"{sl['prefix']}{str(int(v)) if v == int(v) else v}{sl['suffix']}"
    elif s["template"] == "icons":
        k = sl["k"]
        figs, shown = [f"{k} in 10", f"{k} out of 10", f"{k} of 10", f"{k * 10}%", f"{k * 10} percent"], f"{k} in 10"
    else:
        return None
    for c in sourced_claims(claims):
        text = str(c["claim"]).replace(",", "")
        if spoken(sl["say"], text) or any(re.search(rf"(?<![\d.]){re.escape(f)}(?![\d])", text) for f in figs):
            return None
    return shown


def scene_props(s):
    """The catalogue props a checked scene shows (for the at-most-2-scenes rule)."""
    sl = s["slots"]
    names = [p["name"] for p in sl.get("props", [])] if s["template"] != "payoff" else []
    if s["template"] == "versus":
        names = [sl["left"]["prop"], sl["right"]["prop"]]
    if s["template"] == "story":
        names = [sl["move"]["to"]]
    return names


# ---- Layout, timing, picks ---------------------------------------------------------------------------------------

# The plan's numbers, nudged where its own bounding-box asserts failed: the prop band sits at 0.29H (not 0.30H) and two
# props are 340 (not 360) so they clear the 500 px figure's head; three props sit at 0.21/0.47/0.73W (not 0.19W, which
# crossed the 0.08W margin); versus props at 270/800 (not 810); icons at 0.30H (not 0.36H).
LAYOUT = {"9:16": {
    "W": 1080, "H": 1920, "ground": 1267, "headline": {"y": 250, "size": 88, "width": 980},
    "captions": {"style": "pop", "y": 1430, "size": 80, "words": 3}, "band": 0.29,
    "figure": {"size": 500, "x": {"L": 0.18, "R": 0.78}},
    "props": {1: {"L": [(0.56, 440)], "R": [(0.40, 440)]}, 2: [(0.27, 340), (0.66, 340)], 3: [(0.21, 260), (0.47, 260), (0.73, 260)]},
    "label": {"size": 60, "dy": 46}, "counter": {"y": 0.34, "size": 200},
    "chart": {"x": 0.42, "y": 0.31, "w": 760, "h": 460, "fig_x": 0.8, "fig_size": 400, "counter": 120},
    "flow": {"x": 540, "ys": [430, 640, 850], "ys4": [400, 580, 760, 940], "nodeW": 600, "fig_x": 0.86, "fig_size": 380},
    "icons": {"cols": 5, "size": 110, "gap": 160, "y": 0.30}, "versus": {"xs": [270, 800], "size": 220, "title_y": 250},
    "story": {"size": 240}, "margin": (0.08, 0.85)}}


def clip_timing(scenes, durations, fps, first_start=0.0, start=0.05, tail=0.2, last_tail=1.0):
    """New scenes with voStart, dur (the measured voice) and duration quantised to whole frames:
    ceil((voStart + dur + tail) * fps) / fps. Kino adds `tail` only to "auto" durations, so it is folded in here."""
    out = []
    for i, s in enumerate(scenes):
        v0, d = (first_start if i == 0 else start), float(durations[f"c{i + 1}"])
        tl = last_tail if i == len(scenes) - 1 else tail
        out.append({**s, "id": f"c{i + 1}", "voStart": v0, "dur": d, "tail": tl, "duration": math.ceil(round((v0 + d + tl) * fps, 6)) / fps})
    return out


def _t(s, w, frac):
    """When word w is said in scene s, or a fraction of its voice; kept inside the clip."""
    t = cue_time(s["vo"], w, s["dur"], s["voStart"]) if w else None
    t = s["voStart"] + s["dur"] * frac if t is None else t
    return round(min(max(t, 0.1), s["duration"] - 0.8), 2)


def _reveal_by(s):
    """The latest a scene's first picture may appear: a prop keyed to a late word left the frame empty for 9 of a
    10 s clip (9-minute film, 2026-12-08). The emphasis (glow, count, mark) still lands on the spoken word."""
    return round(max(0.15, min(REVEAL_BY, 0.35 * s["duration"])), 2)


def beat_times(s, i):
    """The scene's key moments (shared by the compiler and the sound picker)."""
    t, sl = s["template"], s["slots"]
    b = {"action": _t(s, s["action"]["at"], 0.45)}
    if t in ("hook", "props", "payoff"):
        ps = sl.get("props", [])
        b["props"] = ([0.0] * len(ps) if t == "payoff" else [round(0.05 + 0.12 * k, 2) for k in range(len(ps))] if t == "hook"
                      else [min(max(0.15, _t(s, p["at"], 0) - 0.1), _reveal_by(s) + 0.5 * k) if p["at"] else round(0.15 + 0.15 * k, 2)
                            for k, p in enumerate(ps)])
        b["reveal"] = min(b["props"]) if ps else 0.2
        if sl.get("mark"):
            m = sl["mark"]
            b["mark"] = _t(s, m["at"], 0.6) if m["at"] else round(b["props"][m["prop"]] + 0.8, 2)
        if t == "payoff":
            b["reveal"] = b["action"] = _t(s, sl["at"], 0.5)
    elif t == "number":
        b["reveal"] = max(0.15, _t(s, sl["at"], 0.3) - 0.1)
    elif t == "chart":
        b["reveal"] = min(_t(s, sl["at"], 0.3), 0.5)
    elif t == "flow":
        nodes = []
        for k, n in enumerate(sl["nodes"]):                  # in spoken order, at least 0.35 s apart
            at = _t(s, n["at"], 0.2 + 0.2 * k) if k else min(_t(s, n["at"], 0.2), _reveal_by(s))
            nodes.append(round(max(at, nodes[-1] + 0.35 if nodes else 0.15), 2))
        b["nodes"], b["reveal"] = nodes, nodes[0]
    elif t == "icons":
        b["reveal"], b["mark"] = 0.2, max(1.2, _t(s, sl["at"], 0.5))                 # after the grid has popped in
    elif t == "myth":
        b["reveal"], b["strike"] = 0.2, _t(s, sl["at_strike"], 0.35)
        b["swap"] = max(b["strike"] + 0.5, _t(s, sl["at_swap"], 0.7))
    elif t == "versus":
        b["reveal"], b["mark"] = 0.25, _t(s, sl["at"], 0.6)
    elif t == "story":
        b["reveal"] = _t(s, sl["move"]["at"], 0.3)
    return b


def pick_music(topic, last=None):
    """A style from the topic (crc32: Python's hash() changes every run), never the last stickman Short's."""
    k = zlib.crc32(str(topic).encode("utf-8")) % len(MUSIC)
    return MUSIC[(k + 1) % len(MUSIC)] if MUSIC[k] == last else MUSIC[k]


def pick_seams(n, payoff=True):
    """The seam after each scene; the cut into a Short's payoff is a match cut ("cut": no transition)."""
    return ["cut" if payoff and k == n - 2 else SEAMS[k % len(SEAMS)] for k in range(n - 1)]


SFX_RANK = {"impact": 5, "ding": 4, "sparkle": 3, "coin": 2, "pop": 1, "whoosh": 0}


def pick_sfx(scenes, seams=None):
    """{clip id: [{"at", "name", "volume"}]}: one sound on at most ceil(n/2) scenes, the strongest moments first.
    Reveal pop, x mark impact, glow sparkle, number ding, seam whoosh; coin only when money is spoken."""
    n = len(scenes)
    seams = seams or pick_seams(n, scenes[-1]["template"] == "payoff")
    cands = []
    for i, s in enumerate(scenes):
        b, mk = beat_times(s, i), s["slots"].get("mark") or {}
        if mk.get("kind") == "x":
            c = ("impact", b["mark"])
        elif s["template"] == "number":
            c = ("ding", b["reveal"])
        elif mk.get("kind") == "glow" or s["template"] == "payoff":
            c = ("sparkle", b.get("mark", b["reveal"]))
        elif i and seams[i - 1] != "cut":
            c = ("whoosh", 0.0)
        else:
            c = ("coin" if MONEY.search(s["vo"]) else "pop", b["reveal"])
        cands.append((-SFX_RANK[c[0]], i, c))
    keep = sorted(cands)[:math.ceil(n / 2)]
    return {scenes[i]["id"]: [{"at": round(t, 2), "name": name, "volume": 0.3}] for _, i, (name, t) in sorted(keep, key=lambda x: x[1])}


# ---- The compiler ------------------------------------------------------------------------------------------------

j = json.dumps


def n2(x):
    return f"{x:.2f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


class _Clip:
    """One scene being written: declarations, timed lines (props, text, camera) and the figure's own timeline."""

    def __init__(self, s, fmt, side):
        self.s, self.L, self.side, self.dur = s, LAYOUT[fmt], side, s["duration"]
        self.W, self.H, self.G = self.L["W"], self.L["H"], self.L["ground"]
        self.decl, self.ev, self.fig, self.iv, self.busy, self.cam, self.seq = [], [], [], [], [], [], 0
        self.anchor, self.things, self.boxes, self.hd, self.fx = (self.W / 2, self.H * 0.3), [], [], None, None
        self.label_tops = []                               # tops of prop labels: the zoom cap keeps them under the headline too
        self.fsize, self.zmax = self.L["figure"]["size"], 1.0

    def at(self, t, line, d=0.5, kind="action"):
        self.seq += 1
        self.ev.append((round(t, 2), self.seq, line))
        if d:
            self.iv.append((round(t, 2), round(t + d, 2), kind))

    def camera(self, t, line, d):
        if any(a < t + d and t < b for a, b in self.cam) or t + d > self.dur - SEAM_D:
            return False
        self.cam.append((t, t + d))
        self.at(t, line, d)
        return True

    def free(self, t0, t1):
        return t1 < self.dur - 0.4 and not any(a < t1 and t0 < b for a, b in self.busy)

    def me(self, t, lines, d, kind="action"):
        """Figure lines [(t, js)], all at or after the figure's previous action (the rig reads its pose per call)."""
        for tt, line in lines:
            self.seq += 1
            self.fig.append((round(tt, 2), self.seq, line))
        if kind in ("action", "quiet") and d:
            self.busy.append((t, t + d))              # a quiet move (a glance) holds the figure but does not cover a gap
        if kind == "action":
            self.iv.append((round(t, 2), round(t + d, 2), "action"))

    def last_end(self, before):
        return max([b for a, b in self.busy if a < before] or [0.0])

    def js(self, i):
        body = self.decl + [line for _, _, line in sorted(self.ev)] + [line for _, _, line in sorted(self.fig)]
        return f'film.scene("{self.s["id"]}", sc => {{\n' + "\n".join("  " + x for x in body) + "\n});"


def _prop_xy(c, n, k):
    spec = c.L["props"][n]
    x, size = (spec[c.side] if isinstance(spec, dict) else spec)[k]
    return round(c.W * x), round(c.H * c.L["band"]), size


def _place_props(c, props, times, xy, popped=True, labels=True):
    """sc.prop per prop: overshooting pop, a small wobble as it lands, a gentle bob after; labels rise in."""
    for k, p in enumerate(props):
        x, y, size = xy[k]
        c.decl.append(f'const p{k} = sc.prop({j(p["name"])}, {{ x: {x}, y: {y}, size: {size} }});')
        c.things.append((f"p{k}", x, y, size))
        c.boxes.append((x - size / 2, y - size / 2, x + size / 2, y + size / 2))
        tp = times[k]
        if popped:
            c.at(tp, f'p{k}.pop({n2(tp)}, 0.5, {{ ease: "back.out(1.4)" }});', 0.5)
            c.at(tp + 0.35, f"p{k}.wobble({n2(tp + 0.35)}, 0.5, 4);", 0.5)
        c.at(tp + 0.5, f"p{k}.bob({n2(tp + 0.5)}, {n2(c.dur)}, {BOB_PX}, {2.2 + 0.4 * k:.1f});", c.dur - tp - 0.5, "ambient")
        if labels and p.get("label"):
            # above the prop: below it, a label sat on the figure's head (the figure stands under the prop band)
            ly = y - size // 2 - c.L["label"]["size"] // 2 + 12
            c.label_tops.append(ly - c.L["label"]["size"] * 0.6)   # a zoom pushed a label into the headline (kino check, 2026-12-07)
            c.at(tp + 0.2, f'sc.text({j(p["label"])}, {{ x: {x}, y: {ly}, size: {c.L["label"]["size"]}, color: {j(ACCENTS[(k + 1) % 3])}, world: true }}).in({n2(tp + 0.2)}, "rise");', 0.5)
    if xy:
        c.anchor = xy[0][:2]


def _draw_mark(c, m, t):
    name, x, y, size = c.things[m["prop"]]
    c.anchor = (x, y)
    if m["kind"] == "x":
        r = round(size * 0.4)                                # two drawn strokes, not a glyph: text collided with the headline
        c.decl.append(f'const xm = [sc.line({x - r}, {y - r}, {x + r}, {y + r}, {{ color: "a1", width: 22 }}), sc.line({x + r}, {y - r}, {x - r}, {y + r}, {{ color: "a1", width: 22 }})];')
        c.at(t, f"xm[0].draw({n2(t)}, 0.18); xm[1].draw({n2(t + 0.12)}, 0.18);", 0.4)
        c.camera(t, f"sc.camera.shake({n2(t)}, 0.25, 8);", 0.25)
    elif m["kind"] == "glow":
        c.at(t, f'{name}.glow({n2(t)}, 1.2, "a3"); {name}.pulse({n2(t)}, 1.12, 0.4);', 1.2)
    elif m["kind"] == "grey":
        c.at(t, f'{name}.tint("{MUTED}", {n2(t)}, 0.4);', 0.4)
    else:
        k = 0.6 if m["kind"] == "shrink" else 1.3
        c.at(t, f'{name}.scaleTo({k}, {n2(t)}, 0.5, {j("power3.out" if k < 1 else "back.out(1.4)")});', 0.5)


def _visual(c, i, b):
    """The template's own picture; sets c.anchor (what the figure looks at and the camera finds)."""
    s, t, sl, W, H = c.s, c.s["template"], c.s["slots"], c.W, c.H
    if t in ("hook", "props", "payoff"):
        ps = sl.get("props", [])
        xy = c.hook_xy if t == "payoff" and getattr(c, "hook_xy", None) else [_prop_xy(c, len(ps), k) for k in range(len(ps))]
        _place_props(c, ps, b["props"], xy, popped=t != "payoff", labels=t != "payoff")
        if sl.get("mark"):
            _draw_mark(c, sl["mark"], b["mark"])
        if t == "payoff" and c.things:
            nm = c.things[0][0]
            c.at(b["action"], f'{nm}.glow({n2(b["action"])}, 1.2, "a3"); {nm}.pulse({n2(b["action"])}, 1.12, 0.4);', 1.2)
    elif t == "number":
        x, y, sz = round(W * (0.56 if c.side == "L" else 0.44)), round(H * c.L["counter"]["y"]), c.L["counter"]["size"]
        val = sl["value"]
        dec = 0 if float(val).is_integer() else 1
        # a year reads "2008", not "2,008", and ticks up from a few years before instead of counting from zero
        year = dec == 0 and 1500 <= val <= 2100 and not sl["prefix"] and not sl["suffix"]
        extra = f", commas: false, from: {int(val) - 25}" if year else ""
        c.decl.append(f'const cn = sc.counter({j(int(val) if dec == 0 else val)}, {{ x: {x}, y: {y}, size: {sz}, prefix: {j(sl["prefix"])}, suffix: {j(sl["suffix"])}, decimals: {dec}, color: {j(s["accent"])}{extra} }});')
        c.at(b["reveal"], f'cn.count({n2(b["reveal"])}, 1.2);', 1.2)
        if sl["label"]:
            ly = y + round(sz * 0.8) + 30                 # clears the counter at any size (a fixed +150 overlapped a 220 px number)
            c.at(b["reveal"] + 0.3, f'sc.text({j(sl["label"])}, {{ x: {x}, y: {ly}, size: 56, color: "muted" }}).in({n2(b["reveal"] + 0.3)}, "rise");', 0.5)
        c.anchor, c.things = (x, y), [("cn", x, y, sz)]
    elif t == "chart":
        L = c.L["chart"]
        x, y = round(W * L["x"]), round(H * L["y"])
        top = max(bb["value"] for bb in sl["bars"]) or 1
        if sl["kind"] == "line":
            c.decl.append(f'const ch = sc.lineChart({{ x: {x}, y: {y}, w: {L["w"]}, h: {L["h"]}, values: {j([bb["value"] for bb in sl["bars"]])}, labels: {j([bb["label"] for bb in sl["bars"]])}, dots: true, smooth: true }});')
            c.at(b["reveal"], f'ch.draw({n2(b["reveal"])}, 1.2);', 1.2)
        else:
            data = [{"label": bb["label"], "value": bb["value"], "color": ACCENTS[(k + 1) % 3]} for k, bb in enumerate(sl["bars"])]
            c.decl.append(f'const ch = sc.barChart({{ x: {x}, y: {y}, w: {L["w"]}, h: {L["h"]}, data: {j(data)}, max: {j(round(top * 1.15, 2))}, suffix: {j(sl["suffix"])}, values: true }});')
            c.at(b["reveal"], f'ch.grow({n2(b["reveal"])}, 1.0, 0.25);', 1.0 + 0.25 * len(data))
        cy = y + L["h"] // 2 + 150          # +110 put the counter on the bar labels (kino check content_overlap, 2026-12-09)
        c.decl.append(f'const cn = sc.counter({j(top if not float(top).is_integer() else int(top))}, {{ x: {x}, y: {cy}, size: {L["counter"]}, suffix: {j(sl["suffix"])}, color: "a3" }});')
        tc = b["reveal"] + 0.4
        c.at(tc, f"cn.count({n2(tc)}, 1.2);", 1.2)
        c.anchor, c.things = (x, y), [("cn", x, cy, L["counter"])]
    elif t == "flow":
        L = c.L["flow"]
        ys = L["ys"] if len(sl["nodes"]) <= 3 else L["ys4"]
        # label size 40: Kino's default 30 read as a speck in a 1920 frame (the "Menu" node, 2026-12-08)
        nodes = [{"id": f"n{k}", "label": nd["label"], "x": L["x"], "y": ys[k], "size": 40} for k, nd in enumerate(sl["nodes"])]
        edges = [[f"n{k}", f"n{k + 1}"] for k in range(len(nodes) - 1)]
        c.decl.append(f"const fl = sc.flow({{ nodes: {j(nodes)}, edges: {j(edges)}, nodeW: {L['nodeW']} }});")
        for k, tn in enumerate(b["nodes"]):
            c.at(tn, f'fl.nodes.n{k}.pop({n2(tn)}, 0.4, {{ ease: "back.out(1.4)" }});' + (f" fl.edges[{k - 1}].arrow.draw({n2(tn - 0.25)}, 0.3);" if k else ""), 0.5)
        c.anchor, c.things = (L["x"], ys[0]), [(f"fl.nodes.n{k}", L["x"], ys[k], 0) for k in range(len(nodes))]
    elif t == "icons":
        L = c.L["icons"]
        x0, y0 = W / 2 - (L["cols"] - 1) * L["gap"] / 2, H * L["y"] - L["gap"] / 2
        pts = [[round(x0 + (k % L["cols"]) * L["gap"]), round(y0 + (k // L["cols"]) * L["gap"])] for k in range(10)]
        c.decl.append(f'const ic = {j(pts)}.map(([x, y]) => sc.prop({j(sl["prop"])}, {{ x, y, size: {L["size"]} }}));')
        c.at(b["reveal"], f'ic.forEach((p, k) => p.pop({n2(b["reveal"])} + 0.05 * k, 0.4, {{ ease: "back.out(1.4)" }}));', 0.9)
        c.at(b["mark"], f'ic.slice({sl["k"]}).forEach(p => p.tint("{MUTED}", {n2(b["mark"])}, 0.3, "stroke")); '   # the k stay ink, the rest go grey
                        f'ic.slice(0, {sl["k"]}).forEach((p, k) => p.pulse({n2(b["mark"])} + 0.06 * k, 1.15, 0.36));', 0.4 + 0.06 * sl["k"])
        for x, y in pts:
            c.boxes.append((x - L["size"] / 2, y - L["size"] / 2, x + L["size"] / 2, y + L["size"] / 2))
        c.anchor, c.things = (W / 2, H * L["y"]), [("ic[0]", pts[0][0], pts[0][1], L["size"])]
    elif t == "myth":
        x, y = round(W * (0.56 if c.side == "L" else 0.44)), round(H * 0.31)
        c.decl.append(f'const my = sc.text({j(sl["myth"])}, {{ x: {x}, y: {y}, size: 84, width: 640 }});')
        c.decl.append(f'const fc = sc.text({j(sl["fact"])}, {{ x: {x}, y: {y}, size: 84, width: 640, color: {j(s["accent"])} }});')
        c.at(b["reveal"], f'my.in({n2(b["reveal"])}, "rise");', 0.5)
        n_words = len(sl["myth"].split())
        c.at(b["strike"], f"[{', '.join(str(k) for k in range(n_words))}].forEach(k => my.strike(k, {n2(b['strike'])} + 0.05 * k));", 0.4)
        c.at(b["swap"], f'my.out({n2(b["swap"])}, "fade", 0.2); fc.in({n2(b["swap"] + 0.15)}, "rise");', 0.7)
        c.anchor, c.things = (x, y), [("fc", x, y, 0)]
    elif t == "versus":
        L = c.L["versus"]
        y = round(H * c.L["band"])
        for k, key in enumerate(("left", "right")):
            v, x = sl[key], L["xs"][k]
            c.decl.append(f'const v{k} = sc.prop({j(v["prop"])}, {{ x: {x}, y: {y}, size: {L["size"]} }});')
            c.boxes.append((x - L["size"] / 2, y - L["size"] / 2, x + L["size"] / 2, y + L["size"] / 2))
            tk = 0.15 + 0.15 * k
            c.at(tk, f'sc.text({j(v["title"])}, {{ x: {x}, y: {L["title_y"]}, size: 64, color: {j(ACCENTS[k + 1])} }}).in({n2(tk)}, "rise"); v{k}.pop({n2(tk + 0.1)}, 0.5, {{ ease: "back.out(1.4)" }});', 0.6)
            c.at(tk + 0.6, f"v{k}.bob({n2(tk + 0.6)}, {n2(c.dur)}, {BOB_PX}, {2.2 + 0.4 * k:.1f});", c.dur - tk - 0.6, "ambient")
        c.at(0.3, f'sc.text("vs", {{ x: {W // 2}, y: {y}, size: 72, color: "muted" }}).in(0.3, "pop");', 0.4)
        win, lose = (0, 1) if sl["winner"] == "left" else (1, 0)
        c.at(b["mark"], f'v{win}.glow({n2(b["mark"])}, 1.2, "a3"); v{win}.scaleTo(1.15, {n2(b["mark"])}, 0.5, "back.out(1.4)"); v{lose}.tint("{MUTED}", {n2(b["mark"])}, 0.4);', 1.2)
        c.anchor, c.things = (L["xs"][win], y), [(f"v{win}", L["xs"][win], y, L["size"])]
    elif t == "story":
        sz, mv = c.L["story"]["size"], sl["move"]
        x = round(W * (0.74 if c.side == "L" else 0.26))
        y = c.G - sz // 2
        c.decl.append(f"sc.env.{sl['set']}();")
        c.decl.append(f'const tp = sc.prop({j(mv["to"])}, {{ x: {x}, y: {y}, size: {sz} }});')
        c.at(0.15, 'tp.pop(0.15, 0.5, { ease: "back.out(1.4)" });', 0.5)
        c.anchor, c.things = (x, y), [("tp", x, y, sz)]


def accent_whole(h):
    """Kino reads an accent only when "[" and "]" close a whole word: "[38]%" showed as "38]%" (2026-12-09)."""
    return re.sub(r"\[([^\]]+)\]([^\s\[]+)", r"[\1\2]", h)


def _headline(c, i):
    h, L = accent_whole(c.s["headline"]), c.L["headline"]
    fx, t0 = ("slam", 0.05) if c.s["template"] == "hook" else (TYPE_FX[i % 4], 0.2)
    c.decl.append(f'const hd = sc.text({j(h)}, {{ x: sc.cx, y: {L["y"]}, size: {L["size"]}, accent: {j(c.s["accent"])}, width: {L["width"]} }});')
    c.at(t0, f'hd.in({n2(t0)}, "{fx}");', 0.6)
    bw = re.findall(r"\[([^\]]+)\]", h)[0]
    words = [tokens(w) for w in re.sub(r"[\[\]]", "", h).split()]
    c.bracket = next((k for k, w in enumerate(words) if w and w[0] == tokens(bw)[0]), 0)    # a word index: no prefix match
    th = max(_t(c.s, tokens(bw)[0], 0.5), t0 + 0.7)
    c.at(th, f'hd.underline({c.bracket}, {n2(th)}, {j(c.s["accent"])});', 0.35)      # a highlight bar under accent text fails contrast
    c.hd = "hd"


def _gesture(c, g, t, prev):
    """Lines for one gesture at t, with anticipation when it fits after the previous action; its length."""
    ax, ay = c.anchor
    out = []
    if g == "point" and abs(ax - c.fx) < 0.3 * c.fsize:       # pointing straight up drew the arm through the head (2026-12-09)
        g = "present"
    if g == "point" and t - 0.18 > prev:
        out.append((t - 0.18, f'me.pose("stand", {n2(t - 0.18)}, 0.14, "power2.in", {{ uaR: 100, faR: 105 }});'))
    if g in ("surprise", "cheer") and t - 0.15 > prev:
        out.append((t - 0.15, f'me.pose("crouch", {n2(t - 0.15)}, 0.12, "power2.in");'))
    if g == "point":
        out.append((t, f"me.point({round(ax)}, {round(ay)}, {n2(t)});"))
    elif g in POSED:
        out += [(t, f'me.pose("{g}", {n2(t)}, 0.35, "back.out(1.5)");'), (t + 0.9, f'me.pose("stand", {n2(t + 0.9)}, 0.3, "power2.in");')]
    elif g == "think":
        out.append((t, f"me.think({n2(t)}, 1.2);"))
    elif g in ("wave", "nod"):
        out.append((t, f"me.{g}({n2(t)}, 2);"))
    elif g == "celebrate":
        out.append((t, f"me.celebrate({n2(t)}, {{ confetti: false }});"))
    else:
        out.append((t, f"me.{g}({n2(t)});"))
    out.append((t + 0.1, f'me.emote({j(EMOTE[g])}, {n2(t + 0.1)});'))
    if g in SETTLE:
        out.append((t + SETTLE[g], f'me.pose("stand", {n2(t + SETTLE[g])}, 0.35, "power2.inOut");'))
    return out, GESTURE_D[g]


def _figure(c, i, b):
    t, L = c.s["template"], c.L
    size, fx = c.fsize, L["figure"]["x"][c.side]
    if t == "chart":
        size, fx = L["chart"]["fig_size"], L["chart"]["fig_x"]
    elif t == "flow":
        size, fx = L["flow"]["fig_size"], L["flow"]["fig_x"]
    c.fsize, c.fx = size, round(c.W * fx)
    facing = -1 if c.fx > c.W / 2 else 1
    cast = f', character: {j(c.s["cast"])}' if c.s.get("cast", "classic") != "classic" else ""
    c.decl.append(f'const me = sc.figure({{ x: {c.fx}, y: {c.G}, size: {size}, face: "dots", facing: {facing}{cast} }});')
    c.me(0.3, [(0.3, f"me.blinks(0.3, {n2(c.dur)});")], 0, "ambient")
    plan = []                                                # (t, d, fn(t, prev) -> lines)
    if t == "story":
        mv = c.s["slots"]["move"]
        tx = c.anchor[0] - (0.14 * c.W if c.anchor[0] > c.fx else -0.14 * c.W)
        tm, d = b["reveal"], 0.9

        def move(tt, prev, mv=mv, tx=round(tx), d=d):
            e = tt + d
            verb = {"run": "runTo", "sneak": "sneakTo"}.get(mv["do"], "walkTo")
            if mv["do"] == "jump":
                ls = [(tt, f"me.jumpTo({tx}, {c.G}, {n2(tt)}, {{ d: 0.8 }});")]
            else:
                ls = [(tt, f"me.{verb}({tx}, {n2(tt)}, {{ d: {d}, end: false }});")]
                ls.append((e, {"sit": f"me.sitFloor({n2(e)});", "fall": f"me.fall({n2(e)});"}.get(mv["do"], f'me.pose("stand", {n2(e)}, 0.4, "back.out(1.3)");')))
            if c.s["slots"].get("hold") and mv["do"] not in ("sit", "fall"):
                ls.append((e + 0.4, f'tp.hide({n2(e + 0.4)}); me.hold({j(mv["to"])}, {n2(e + 0.4)});'))
            return ls
        plan.append((tm, 1.5, move, "action"))
        c.at(tm + 1.0, f"tp.wobble({n2(tm + 1.0)}, 0.5, 4);", 0.5)
        if c.s["slots"].get("with"):
            ox = round(c.W * (0.9 if c.anchor[0] > c.W / 2 else 0.1))
            c.decl.append(f'const you = sc.figure({{ x: {ox}, y: {c.G}, size: 420, face: "dots", facing: {1 if ox < c.W / 2 else -1}, character: {j(c.s["slots"]["with"])} }});')
            c.at(tm + 1.0, f"you.blinks(0.5, {n2(c.dur)}); you.wave({n2(tm + 1.0)}, 2);", 1.2)
    elif t != "payoff":
        plan.append((b["reveal"] + 0.1, 0.4, lambda tt, prev: [(tt, f"me.lookAt({round(c.anchor[0])}, {round(c.anchor[1])}, {n2(tt)}, 0.3);")], "quiet"))
    g = c.s["slots"]["gesture"] if t == "payoff" else c.s["action"]["do"]
    plan.append((b["action"], GESTURE_D[g], lambda tt, prev, g=g: _gesture(c, g, tt, prev)[0], "action"))
    prev = 0.3
    for tt, d, fn, kind in sorted(plan, key=lambda x: x[0]):
        tt = round(max(tt, prev + 0.05), 2)
        if tt + d > c.dur - 0.3:                             # a late cue word: act earlier rather than not at all
            tt = round(c.dur - 0.3 - d, 2)
            if tt < prev + 0.05:
                continue
        c.me(tt, fn(tt, prev), d, kind)
        prev = tt + d


def _seams(c, i, seam_in, seam_out):
    ax, ay = (round(v) for v in c.anchor)
    xy = lambda kind: f", x: {ax}, y: {ay}" if kind == "iris" else INK_COLOR if kind == "ink" else ""      # noqa: E731
    if seam_in and seam_in != "cut":
        c.decl.insert(0, f'sc.enter("{seam_in}", {{ d: {SEAM_D}{xy(seam_in)} }});')
        c.iv.append((0.0, SEAM_D, "action"))
    if seam_out and seam_out != "cut":
        c.at(c.dur - SEAM_D, f'sc.exit("{seam_out}", {{ d: {SEAM_D}{xy(seam_out)} }});', 0)
        c.iv.append((round(c.dur - SEAM_D, 2), c.dur, "action"))


def _cam_pt(c, z=1.12):
    """Where the camera centres: a third of the way across to the subject, and at the height that keeps the ground line
    where it was under a z zoom (focus() moves its point to the frame's centre; centring the prop band pushed the
    ground and the figure down into the captions)."""
    return round(c.W / 2 + 0.33 * (c.anchor[0] - c.W / 2)), round(c.G - (c.G - c.H / 2) / z)


def _headline_bottom(c):
    """The headline's lower edge (sc.text is centred on y; about 0.48 em a character in snapshots, wrapped at its width),
    or None."""
    if not c.hd:
        return None
    L = c.L["headline"]
    plain = re.sub(r"[\[\]]", "", c.s["headline"])
    lines = max(1, math.ceil(len(plain) * 0.48 * L["size"] / L["width"]))
    return L["y"] + lines * L["size"] * 1.08 / 2


def _art_top(box):
    """A prop's drawn top: props are drawn inside the middle 80% of their 100x100 cell (a 440 monitor's edge sits 53 px in)."""
    return box[1] + 0.1 * (box[3] - box[1])


def _zoom(c, want):
    """The zoom (ground fixed) that keeps every prop's top under the headline: `want`, less, or None when under 1.03.
    A zoom of z puts a point y at G - z (G - y), so the props rise by (z - 1)(G - top)."""
    hb = _headline_bottom(c)
    if hb is None or not c.boxes:
        return want
    top = min([_art_top(b) for b in c.boxes] + c.label_tops)
    z = min(want, (c.G - hb - 24) / max(1.0, c.G - top))
    return round(z, 3) if z >= 1.03 else None


def _focus(c, t, want, d, ease, back=None):
    """sc.camera.focus at the allowed zoom (and a reset `back` s later); False when no zoom fits or the camera is busy."""
    z = _zoom(c, want)
    if z is None:
        return False
    ax, ay = _cam_pt(c, z)
    line = f'sc.camera.focus({ax}, {ay}, {z:g}, {n2(t)}, {d}, "{ease}");' + (f" sc.camera.reset({n2(t + back)}, 0.6);" if back else "")
    if not c.camera(t, line, back + 0.6 if back else d):
        return False
    c.zmax = max(c.zmax, z)
    return True


def max_uncovered(intervals, dur):
    """The longest stretch of the clip with no action (blinks and bobbing are ambient and do not count)."""
    gap, t = 0.0, 0.0
    for a, b, kind in sorted(iv for iv in intervals if iv[2] == "action"):
        gap, t = max(gap, a - t), max(t, b)
    return round(max(gap, dur - t), 2)


def _gaps(c):
    out, t = [], 0.0
    for a, b, kind in sorted(iv for iv in c.iv if iv[2] == "action"):
        if a > t:
            out.append((t, a))
        t = max(t, b)
    return out + ([(t, c.dur)] if c.dur > t else [])


FILL_KINDS = ("explain", "drift", "pulse", "step", "underline", "camera")   # moves that read on a phone, tried first
FILL_QUIET = ("talk", "look")       # mouth dots and a head turn: barely visible at figure size, the last resort
EXPLAIN = ("explainA", "present", "explainB")


def _fill(c, limit):
    """Filler moves in every stretch longer than `limit`. Visible ones first (an explaining gesture, a slow camera
    drift, a prop pulse, a step toward the subject, a circled word, a zoom); talk and a glance only when none fits:
    the 9-minute film held 4 s stills whose only "action" was a 0.3 s glance (still_spans.py, 2026-12-08)."""
    k, used = 0, set()
    n = len(FILL_KINDS)
    for _ in range(60):
        gaps = [g for g in _gaps(c) if g[1] - g[0] > limit]
        if not gaps:
            return
        g0, g1 = gaps[0]
        t = round(g0 + min(0.6, (g1 - g0) / 3), 2)
        for kind in [FILL_KINDS[(k + s) % n] for s in range(n)] + list(FILL_QUIET):
            if _fill_visible(c, kind, t, k, used):
                break
            if kind == "talk" and c.free(t, t + 1.5) and t >= c.last_end(t) + 0.05:
                c.me(t, [(t, f"me.talk({n2(t)}, {n2(t + 1.2)});")], 1.5)
                break
            if kind == "look" and c.free(t, t + 0.5):
                lx = round(c.anchor[0] + (120 if k % 2 else -120))
                c.me(t, [(t, f"me.lookAt({lx}, {round(c.anchor[1])}, {n2(t)}, 0.3);")], 0.5)
                break
        else:
            c.at(t, f"hd.pulse({n2(t)}, 1.04, 0.4);" if c.hd else f"sc.camera.push({n2(t)}, 0.6, 1.02);", 0.5)
        k += 1


def _fill_visible(c, kind, t, k, used):
    """One visible filler move at t; False when it does not fit here."""
    figure_ok = c.free(t, t + 1.4) and t >= c.last_end(t) + 0.05
    if kind == "explain" and figure_ok:
        pose = EXPLAIN[k % len(EXPLAIN)]
        c.me(t, [(t, f'me.pose("{pose}", {n2(t)}, 0.35, "back.out(1.5)");'),
                 (t + 1.0, f'me.pose("stand", {n2(t + 1.0)}, 0.3, "power2.in");')], 1.4)
        return True
    if kind == "step" and figure_ok and "step" not in used and c.s["template"] not in ("story", "versus"):
        used.add("step")                                     # once, toward the subject: never walks into a prop or off frame
        c.me(t, [(t, f"me.walk({STEP_PX}, {n2(t)}, {{ d: 0.7 }});")], 1.0)
        return True
    if kind == "drift" and "drift" not in used:
        sign = 1 if c.anchor[0] >= c.W / 2 else -1        # toward the subject; horizontal only, so no prop meets the headline
        if c.camera(t, f'sc.camera.panBy({sign * DRIFT_PX}, 0, {n2(t)}, 2.0, "sine.inOut");', 2.0):
            used.add("drift")
            return True
    return False if kind in ("explain", "step", "drift") else _fill_marks(c, kind, t, k, used)


def _fill_marks(c, kind, t, k, used):
    """The non-figure, non-drift filler moves: a circled word, a zoom, a prop pulse."""
    if kind == "underline" and c.hd and "ul" not in used:
        used.add("ul")
        c.at(t, f'hd.circle({c.bracket}, {n2(t)}, {j(c.s["accent"])});', 0.5)
        return True
    if kind == "camera" and c.s["template"] in CAM_TEMPLATES:
        return _focus(c, t, 1.08, 0.7, "expo.inOut", back=1.0)
    if kind == "pulse" and c.things:
        nm = c.things[k % len(c.things)][0]
        c.at(t, f"{nm}.pulse({n2(t)}, 1.1, 0.45);", 0.5)
        return True
    return False


def compile_scene(s, fmt, i, n, ctx):
    """(js, intervals) for one checked, timed scene. ctx: side, seam_in, seam_out, hook_xy (the hook's prop spots)."""
    c = _build(s, fmt, i, n, ctx)
    return c.js(i), sorted(c.iv)


def _build(s, fmt, i, n, ctx):
    c = _Clip(s, fmt, ctx["side"])
    c.hook_xy = ctx.get("hook_xy")
    b = beat_times(s, i)
    c.decl.append(f"sc.ground({{ y: {c.G} }});")
    _visual(c, i, b)
    if s["template"] != "versus":
        _headline(c, i)
    _figure(c, i, b)
    tr = 0.1 if s["template"] == "hook" else max(0.2, b["reveal"] - 0.2)
    if s["template"] == "payoff":
        tr = max(0.2, b["action"] - 0.2)
    if s["template"] in CAM_TEMPLATES and _focus(c, tr, 1.12, 0.8, "expo.inOut"):
        tz = round(max(tr + 1.6, min(tr + 2.4, c.dur - SEAM_D - 0.7)), 2)
        if not c.camera(tz, f"sc.camera.reset({n2(tz)}, 0.6);", 0.6):
            c.at(round(c.dur - SEAM_D - 0.7, 2), f"sc.camera.reset({n2(c.dur - SEAM_D - 0.7)}, 0.6);", 0.6)
    _seams(c, i, ctx.get("seam_in"), ctx.get("seam_out"))
    _fill(c, MAX_GAP[fmt])
    return c


def fig_times(js):
    """Each scene's figure call times (time argument per method), to check they never go back."""
    pos = {"lookAt": 2, "point": 2, "walk": 1, "walkTo": 1, "runTo": 1, "sneakTo": 1, "jumpTo": 2, "pose": 1, "hold": 1, "emote": 1}
    out = []
    for body in js.split("film.scene(")[1:]:
        ts = []
        for m, args in re.findall(r"\bme\.(\w+)\(([^;]*?)\);", body):
            parts = [a.strip() for a in args.split(",")]
            k = pos.get(m, 0)
            try:
                ts.append(float(parts[k]))
            except (IndexError, ValueError):
                continue
        out.append(ts)
    return out


def bbox_ok(c):
    W, G, L = c.W, c.G, c.L
    lo, hi = L["margin"][0] * W, L["margin"][1] * W
    fig = (c.fx - 0.2 * c.fsize, G - 1.05 * c.fsize, c.fx + 0.2 * c.fsize, G)
    hb = _headline_bottom(c)
    for x0, y0, x1, y1 in c.boxes:
        if x0 < lo - 0.5 or x1 > hi + 0.5 or y1 > G:
            return False
        if hb is not None and G - c.zmax * (G - _art_top((x0, y0, x1, y1))) < hb - 0.5:   # below the headline at the deepest zoom
            return False
        if c.s["template"] != "story" and x0 < fig[2] and fig[0] < x1 and y0 < fig[3] and fig[1] < y1:
            return False
    return True


def compile_film(scenes, fmt="9:16", fps=60):
    """(scenes.js, report{max_gap, fig_order_ok, bbox_ok, seams, gaps}) for timed scenes (clip_timing)."""
    n = len(scenes)
    payoff = scenes[-1]["template"] == "payoff"
    seams = pick_seams(n, payoff)
    sides = ["L" if k % 2 == 0 else "R" for k in range(n)]
    for k, s in enumerate(scenes):
        if s["template"] in ("chart", "flow"):
            sides[k] = "R"
    if payoff:
        sides[-1] = sides[0]
    out = ["// Generated by shorts-autopilot stick_templates.py from a checked plan. Edit the plan, not this file.",
           "const film = SM.film({ autoSfx: false });"]
    gaps, order, boxes, hook_xy = [], True, True, None
    for k, s in enumerate(scenes):
        ctx = {"side": sides[k], "seam_in": seams[k - 1] if k else None, "seam_out": seams[k] if k < n - 1 else None, "hook_xy": hook_xy}
        c = _build(s, fmt, k, n, ctx)
        js, iv = c.js(k), sorted(c.iv)
        if k == 0:
            hook_xy = [(x, y, sz) for _, x, y, sz in c.things]
        gaps.append(max_uncovered(iv, s["duration"]))
        ts = [t for t, _, _ in sorted(c.fig)]
        order = order and ts == sorted(ts) and all(a <= b for a, b in zip(fig_times(js)[0], fig_times(js)[0][1:]))
        boxes = boxes and bbox_ok(c)
        out.append(js)
    js = "\n\n".join(out) + "\n"
    if re.search(r"Math\.random|\bDate\b|requestAnimationFrame|sc\.cue\(", js):
        raise ValueError("the compiled scenes.js is not a pure function of time")
    return js, {"max_gap": max(gaps), "gaps": gaps, "fig_order_ok": order, "bbox_ok": boxes, "seams": seams}


# ---- Self-test (no LLM, no Kino) ---------------------------------------------------------------------------------

def self_test():
    """The fixtures and asserts live in stick_templates_test.py (keeps this module under 800 lines)."""
    import stick_templates_test
    stick_templates_test.self_test()
