"""Stickman Shorts: rigged stick figures, props and charts drawn in code by Stickman Kino (MIT, HyperFrames + local Kokoro),
no picture or video generator. The LLM never writes animation code: it fills a small plan per scene (a headline, up to
three props with labels, the figure's gesture, an optional bar chart, a mark on a prop, each timed to a spoken word),
checked here and compiled into Kino's film.json + scenes.js with fixed portrait layouts. Kino then makes the audio,
checks and renders; the MP4 is mastered to -14 LUFS and lands in Review like every Short.

    run_daily.bat --stickman [job.json]       job = {"topic", "niche", "seconds"}
Kino lives in STICKMAN_HOME (default D:/PROJECTS/_ext/stickman-kino). On Windows it needs its own venv Python for
Kokoro, the HyperFrames browser, and the local env.mjs patch that quotes arguments (or a voice line speaks one word)."""

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import lf_screenplay as sc

HOME = Path(os.environ.get("STICKMAN_HOME") or r"D:\PROJECTS\_ext\stickman-kino")
BROWSER = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
WPS = 2.4                                       # Kokoro am_michael at speed 1.0 (measured: 85 words, 35 s of voice)
GESTURES = ("point", "shrug", "think", "surprise", "celebrate", "thumbsUp", "present", "facepalm", "sad", "cheer", "wave", "nod")
EMOTE = {"shrug": "neutral", "think": "neutral", "surprise": "surprised", "celebrate": "grin", "thumbsUp": "grin", "facepalm": "worried",
         "sad": "sad", "cheer": "grin", "point": "happy", "present": "happy", "wave": "happy", "nod": "happy"}
MUSIC = ("suspense", "calm-piano", "lofi", "uplifting", "playful", "corporate", "ambient")
SFX = ("pop", "whoosh", "ding", "coin", "cash", "success", "stamp", "impact", "sparkle")
ACCENTS = ("a1", "a2", "a3")
BIG = 440                                        # figure size in a 1080x1920 frame
# A free model narrates its own outline ("The hidden mechanism is..."): heard on the first automatic stickman Short.
STRUCTURE = re.compile(r"(?i)\b(the hook|hidden mechanism|the mechanism|the twist|the payoff|the reveal|in this video|in this short)\b")
PROP_SIZE = {1: [360], 2: [290, 330], 3: [230, 260, 300]}       # bigger with fewer props; they read on a phone


def env():
    e = {**os.environ, "STICKMAN_HOME": str(HOME)}
    py = HOME / ".stickman" / "venv" / "Scripts" / "python.exe"
    if py.exists():
        e["HYPERFRAMES_PYTHON"] = str(py)
    if BROWSER.exists():
        e["HYPERFRAMES_BROWSER_PATH"] = str(BROWSER)
    return e


def cli(*args, timeout=1800):
    """One Kino command; its output, or RuntimeError with the tail of what it said."""
    if not (HOME / "bin" / "stickman.mjs").exists():
        raise RuntimeError(f"Stickman Kino is not installed at {HOME} (set STICKMAN_HOME)")
    r = subprocess.run(["node", str(HOME / "bin" / "stickman.mjs"), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env(), timeout=timeout, cwd=str(HOME))
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode:
        raise RuntimeError(f"stickman {args[0]} failed: {out[-600:].strip()}")
    return out


def props_list():
    """Kino's prop names ("stickman list props" prints them comma- or space-separated after a heading)."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", cli("list", "props", timeout=120))
    return sorted({w for w in re.split(r"[\s,]+", text) if re.fullmatch(r"[a-z][a-z0-9-]*", w)})


# ---- The plan --------------------------------------------------------------------------------------------------

def plan_prompt(topic, seconds, props, lessons=""):
    words = int(seconds * WPS)
    return f"""You direct a faceless vertical YouTube Short (9:16, about {seconds} seconds, about {words} spoken words) made of
animated stick figures, props and charts on a dark background. One narrator. Original writing only.
Topic: {topic}
{lessons}
Rules:
- 4 to 6 scenes. Shape: hook, what people assume, the hidden mechanism, the proof (a real number or study), a payoff whose last sentence loops back to the hook.
- The first sentence is the hook: 10 words or fewer, a plain surprising statement, no question, never Did you know, Imagine or Today. No sentence over 18 words. No call to action, no subscribe or comment request.
- Never say the structure out loud: no 'hook', 'hidden mechanism', 'the twist', 'payoff', 'in this video' in "vo"; just tell it.
- Facts: only what you are confident is true. Illustrative numbers must be called illustrative in "note".
- The proof scene uses a "chart" whenever the script states real numbers (two or more).
- Headlines name the concrete thing or the number ('84% chose the bundle', 'The $6.50 decoy'), never an abstraction ('Peace costs sleep').
- Props must picture exactly what that scene says (a popcorn for popcorn, coins for money); fewer props are better than loose ones.
- Per scene: "vo" (what is said), "headline" (2 to 6 words on screen, put the key word in [brackets]), "accent" (a1 red problem, a2 blue answer, a3 gold reward),
  up to 3 "props" from THIS LIST ONLY: {", ".join(props)}; each prop {{"name","label" (optional, up to 8 characters, like "$3"),"at" (a word from vo when it appears)}};
  "action": {{"do": one of {list(GESTURES)}, "at": a word from vo}};
  optional "mark": {{"kind": "x" or "glow", "prop": index of the prop, "at": a word}};
  optional "chart" instead of props: {{"bars": [{{"label","value"}}] (2 to 4 real numbers), "suffix": "%" or "", "at": a word}};
  optional "sfx": {{"name": one of {list(SFX)}, "at": a word}} on at most half the scenes.
- "music": one of {list(MUSIC)}.
JSON rules: valid JSON only; inside strings use single quotes for quoted phrases and no line breaks.
Reply with ONLY this JSON:
{{"title":"accurate title under 70 characters","description":"1-2 sentences","tags":["#Shorts","#..."],"music":"suspense","note":"",
 "scenes":[{{"vo":"...","headline":"Nobody buys the [medium]","accent":"a1","props":[{{"name":"...","label":"","at":"..."}}],
   "action":{{"do":"shrug","at":"..."}},"mark":{{"kind":"x","prop":1,"at":"..."}},"sfx":{{"name":"pop","at":"..."}}}}]}}"""


def _word(at, vo):
    """A cue word that the narration really says (lower case, letters only), or None."""
    w = re.sub(r"[^a-z0-9']", "", str(at or "").lower().split(" ")[0]) if at else ""
    return w if w and w in re.sub(r"[^a-z0-9' ]", " ", vo.lower()).split() else None


def check_plan(raw, seconds, props):
    """The plan as the compiler takes it: every name, gesture, cue word and number checked; unusable parts dropped."""
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list):
        raise ValueError('the reply needs a list of "scenes"')
    known, scenes = set(props), []
    for s in raw["scenes"][:6]:
        vo = sc.clip(s.get("vo"), 400) if isinstance(s, dict) else ""
        if not vo:
            continue
        out = {"vo": vo, "headline": sc.clip(s.get("headline"), 60), "accent": s.get("accent") if s.get("accent") in ACCENTS else "a2", "props": []}
        for p in (s.get("props") or [])[:3]:
            if isinstance(p, dict) and p.get("name") in known:
                out["props"].append({"name": p["name"], "label": sc.clip(p.get("label"), 10), "at": _word(p.get("at"), vo)})
        a = s.get("action") if isinstance(s.get("action"), dict) else {}
        out["action"] = {"do": a.get("do") if a.get("do") in GESTURES else "present", "at": _word(a.get("at"), vo)}
        m = s.get("mark") if isinstance(s.get("mark"), dict) else {}
        if m.get("kind") in ("x", "glow") and isinstance(m.get("prop"), int) and 0 <= m["prop"] < len(out["props"]):
            out["mark"] = {"kind": m["kind"], "prop": m["prop"], "at": _word(m.get("at"), vo)}
        c = s.get("chart") if isinstance(s.get("chart"), dict) else {}
        bars = [{"label": sc.clip(b.get("label"), 16), "value": float(b["value"])} for b in (c.get("bars") or [])
                if isinstance(b, dict) and isinstance(b.get("value"), (int, float)) and b["value"] >= 0][:4]
        if len(bars) >= 2:
            out.update(chart={"bars": bars, "suffix": sc.clip(c.get("suffix"), 3), "at": _word(c.get("at"), vo)}, props=[])
            out.pop("mark", None)
        x = s.get("sfx") if isinstance(s.get("sfx"), dict) else {}
        if x.get("name") in SFX:
            out["sfx"] = {"name": x["name"], "at": _word(x.get("at"), vo)}
        scenes.append(out)
    if not 4 <= len(scenes) <= 6:
        raise ValueError(f"the plan has {len(scenes)} usable scenes; it needs 4 to 6")
    text = " ".join(s["vo"] for s in scenes)
    lo, hi = int(seconds * WPS * 0.85), int(seconds * WPS * 1.15)
    if not lo <= sc.words(text) <= hi:
        raise ValueError(f"the narration has {sc.words(text)} words; it must have {lo} to {hi}")
    problem = sc.narration_problem(text)
    if problem:
        raise ValueError(problem)
    named = STRUCTURE.search(text)
    if named:
        raise ValueError(f"the narration names its own structure ('{named.group(0)}'); just tell the story")
    return {"title": sc.clip(raw.get("title"), 70) or "Untitled", "description": sc.clip(raw.get("description"), 400),
            "tags": [t for t in (raw.get("tags") or []) if isinstance(t, str) and t.startswith("#")][:3] or ["#Shorts"],
            "music": raw.get("music") if raw.get("music") in MUSIC else "suspense", "note": sc.clip(raw.get("note"), 40), "scenes": scenes}


# ---- Kino's files ----------------------------------------------------------------------------------------------

def cue_time(vo, word, dur, start=0.4):
    """When the narrator says `word` in a clip, the way Kino's engine estimates it (sm-core.js VO.cue)."""
    acc, at = 0.0, None
    for w in vo.split():
        clean = re.sub(r"[^\w']", "", w).lower()
        weight = max(2, len(clean)) + 1.5 + (3 if re.search(r"[,;:]$", w) else 0) + (6 if re.search(r"[.!?]$", w) else 0)
        if at is None and word and (clean == word or clean.startswith(word)):
            at = acc
        acc += weight
    return round(start + dur * ((at or 0) / (acc or 1)), 2)


def film_json(plan, durations=None):
    clips = []
    for i, s in enumerate(plan["scenes"]):
        clip = {"id": f"c{i + 1}", "label": s["headline"][:30], "duration": "auto", "vo": s["vo"]}
        if i == len(plan["scenes"]) - 1:
            clip["tail"] = 1.2
        if s.get("sfx") and durations and f"c{i + 1}" in durations:
            clip["sfx"] = [{"at": cue_time(s["vo"], s["sfx"]["at"], durations[f"c{i + 1}"]), "name": s["sfx"]["name"], "volume": 0.3}]
        clips.append(clip)
    return {"title": plan["title"], "format": "9:16", "theme": "dark", "captions": "pop",
            "voice": {"provider": "kokoro", "voice": "am_michael", "speed": 1.0}, "music": {"style": plan["music"], "volume": 0.7}, "clips": clips}


def scenes_js(plan):
    """scenes.js from the plan: fixed portrait layouts (headline at the top, a row of props, the figure below; or a chart
    with the figure at the side). Every time is a cue word or a fraction of the voice, so it follows the real audio."""
    j = json.dumps
    cue = lambda w, off=0.0: (f"sc.cue({j(w)}){off:+.2f}" if w else f"sc.cue(0.3){off:+.2f}")   # noqa: E731
    out = ["// Generated by shorts-autopilot stickman.py from a checked plan. Edit the plan, not this file.", "const film = SM.film();"]
    n = len(plan["scenes"])
    for i, s in enumerate(plan["scenes"]):
        L = [f'film.scene("c{i + 1}", sc => {{']
        if i:
            L.append('  sc.enter("slide-up", { d: 0.35 });')
        L.append("  sc.ground();")
        L.append(f'  sc.text({j(s["headline"])}, {{ x: sc.cx, y: sc.H * 0.13, size: 88, accent: {j(s["accent"])}, width: 980 }}).in({0.1 if i == 0 else 0.2}, "{"slam" if i == 0 else "words"}");')
        if i == 0 and plan.get("note"):
            L.append(f'  sc.text({j(plan["note"])}, {{ x: sc.cx, y: sc.H * 0.185, size: 40, color: "muted" }}).in(0.6, "fade");')
        fig_x, size, look_y = "sc.W * 0.5", BIG, "sc.H * 0.33"
        if s.get("chart"):
            c = s["chart"]
            data = [{"label": b["label"], "value": b["value"], "color": ACCENTS[(k + 1) % 3]} for k, b in enumerate(c["bars"])]
            top = max(b["value"] for b in c["bars"]) or 1
            L.append(f'  const chart = sc.barChart({{ x: sc.cx, y: sc.H * 0.34, w: 760, h: 460, data: {j(data)}, max: {j(top * 1.15)}, suffix: {j(c["suffix"])}, values: true }});')
            L.append(f"  chart.grow({cue(c['at'], -0.2)}, 1.0, 0.6);")
            fig_x, size = "sc.W * 0.8", int(BIG * 0.8)
        else:
            xs = {1: [0.5], 2: [0.27, 0.73], 3: [0.2, 0.5, 0.8]}.get(len(s["props"]), [])
            for k, p in enumerate(s["props"]):
                sz = PROP_SIZE[len(s["props"])][k]
                L.append(f'  const p{k} = sc.prop({j(p["name"])}, {{ x: sc.W * {xs[k]}, y: sc.H * 0.33, size: {sz}, hidden: true }});')
                L.append(f"  p{k}.{'rise' if i == 0 or not p['at'] else 'pop'}({cue(p['at'], -0.1) if p['at'] else round(0.15 + 0.1 * k, 2)});")
                L.append(f"  p{k}.bob(1.0, sc.dur, 10, {2.2 + 0.4 * k:.1f});")      # props float gently: the frame never freezes
                if p["label"]:
                    L.append(f'  sc.text({j(p["label"])}, {{ x: sc.W * {xs[k]}, y: sc.H * 0.33 + {sz // 2 + 90}, size: 80, color: {j(ACCENTS[(k + 1) % 3])} }}).in({cue(p["at"]) if p["at"] else 0.6}, "pop");')
            m = s.get("mark")
            if m:
                if m["kind"] == "x":
                    L.append(f'  sc.text("✕", {{ x: sc.W * {xs[m["prop"]]}, y: sc.H * 0.33, size: 260, color: "a1" }}).in({cue(m["at"], -0.1)}, "slam");')
                else:
                    L.append(f'  p{m["prop"]}.glow({cue(m["at"])}, 1.4, "a3"); p{m["prop"]}.pulse({cue(m["at"], 0.2)}, 1.12);')
            if s["props"]:
                look_y = "sc.H * 0.33"
        a = s["action"]
        start_x = fig_x if s.get("chart") else ("sc.W * 0.32" if i % 2 else "sc.W * 0.68")     # sides alternate scene to scene
        L.append(f'  const me = sc.figure({{ x: {start_x}, size: {size}, face: "dots", facing: {1 if i % 2 else -1} }});')
        if not s.get("chart"):                                # a step toward the props before the beat: never a statue
            L.append(f"  me.walkTo(sc.W * 0.5, 0.25, {{ d: 0.9 }});")
        L.append(f"  me.lookAt(sc.W * 0.5, {look_y}, 1.2);")
        L.append("  me.blinks(0.5, sc.dur);")
        # one figure's actions must be scheduled in time order: every beat lands after the walk, the nod only before the gesture
        L.append(f"  const tA = Math.max(1.4, {cue(a['at'], -0.1)});")
        first_at = next((p["at"] for p in s["props"] if p["at"]), None)
        if first_at and first_at != a["at"]:                 # a second beat: the figure reacts as the first prop arrives
            L.append(f"  const tN = Math.max(1.3, {cue(first_at, 0.1)});")
            L.append("  if (tN < tA - 0.9) me.nod(tN, 1);")
        if a["do"] == "point":
            L.append(f"  me.point(sc.W * 0.5, {look_y}, tA);")
        elif a["do"] in ("think", "wave", "nod"):
            L.append(f"  me.{a['do']}(tA, 1);")
        else:
            L.append(f"  me.{a['do']}(tA{', { hold: true }' if a['do'] == 'celebrate' else ''});")
        L.append(f'  me.emote({j(EMOTE[a["do"]])}, tA + 0.1);')
        L.append("  sc.camera.push(0.2, sc.dur - 0.3, 1.05);")
        if i < n - 1:
            L.append('  sc.exit("slide-up", { d: 0.35 });')
        L.append("});")
        out.append("\n".join(L))
    return "\n\n".join(out) + "\n"


# ---- Making one ------------------------------------------------------------------------------------------------

def films():
    return HOME / "videos"


def used():
    """Topics already made: the explainers' list plus every stickman film's plan."""
    import explainer
    topics = explainer.used_topics()
    for p in films().glob("*/plan.json"):
        try:
            topics.append(json.loads(p.read_text(encoding="utf-8")).get("topic", ""))
        except (OSError, ValueError):
            continue
    return [t for t in topics if t]


def master(src, dest):
    """-14 LUFS, true peak -1.5 dB (YouTube's level), picture copied untouched."""
    import footage
    r = subprocess.run([footage.ffmpeg_exe(), "-v", "error", "-y", "-i", str(src), "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dest)], capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError(f"couldn't master the stickman Short: {r.stderr[-300:]}")


def make(job, ask_llm, say=print):
    """One stickman Short into Review: (review stem, folder). Resumes a folder whose plan is already written."""
    import daily_shorts as e
    import explainer
    seconds = max(25, min(55, int(job.get("seconds") or 40)))
    topic = str(job.get("topic") or "").strip() or explainer.pick_topic(ask_llm, job.get("niche", ""), used())
    folder = films() / f"{datetime.now():%Y%m%d-%H%M%S}-{explainer.lf.slug(topic)}"
    folder.mkdir(parents=True)
    say(f"stickman Short: {topic} ({folder.name})")
    plan = explainer.retrying(ask_llm, plan_prompt(topic, seconds, props_list(), e.drawn_lessons()),
                              lambda raw: check_plan(raw, seconds, set(props_list())), "stickman plan", say, folder)
    plan["topic"] = topic
    (folder / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    (folder / "film.json").write_text(json.dumps(film_json(plan), indent=1, ensure_ascii=False), encoding="utf-8")
    (folder / "scenes.js").write_text(scenes_js(plan), encoding="utf-8")
    say("voicing"); cli("audio", folder)                                     # noqa: E702
    durations = {k: v["duration"] for k, v in json.loads((folder / "assets" / "audio.json").read_text(encoding="utf-8"))["vo"].items()}
    if min(durations.values()) < 1.0:
        raise RuntimeError("a voice line came out under a second: Kino's env.mjs needs the Windows argument-quoting patch")
    (folder / "film.json").write_text(json.dumps(film_json(plan, durations), indent=1, ensure_ascii=False), encoding="utf-8")
    cli("audio", folder)                                                     # the sounds now sit on their words; the voice is cached
    say("checking"); out = cli("check", folder)                              # noqa: E702
    if "Check passed" not in out:
        raise RuntimeError(f"stickman check failed: {out[-600:]}")
    say("rendering"); cli("render", folder, timeout=3600)                    # noqa: E702
    mp4 = next((folder / "renders").glob("*.mp4"))
    stem = f"{datetime.now():%Y%m%d-%H%M}-{explainer.lf.slug(topic)}"
    e.REVIEW.mkdir(exist_ok=True)
    master(mp4, e.REVIEW / f"{stem}.mp4")
    (e.REVIEW / f"{stem}.json").write_text(json.dumps({
        "topic": topic, "title": plan["title"], "description": plan["description"], "tags": plan["tags"],
        "script": " ".join(s["vo"] for s in plan["scenes"]), "music": f"procedural ({plan['music']})", "look": "stickman",
        "visuals": {"mode": "stickman", "used": "stickman-kino"}, "credits": ["Animation: Stickman Kino (MIT), drawn in code on this PC"],
        "rendered": datetime.now().isoformat(timespec="seconds"), "film": str(folder)}, indent=2, ensure_ascii=False), encoding="utf-8")
    say(f"STICKMAN QUEUED: {plan['title']}")
    return stem, folder


def main(args):
    """--stickman [job.json]"""
    import daily_shorts as e
    M = e.load_mpt()
    job = json.loads(Path(args[0]).read_text(encoding="utf-8")) if args and args[0].lower().endswith(".json") else {"topic": " ".join(args)}
    job.setdefault("niche", e.load_settings()["niche"])
    try:
        make(job, lambda prompt: e.ask(M.llm, prompt))
    except Exception as err:
        print(f"STICKMAN FAILED: {type(err).__name__}: {err}")
        return 1
    return 0


# ---- Self-test (no LLM, no Kino) --------------------------------------------------------------------------------

def self_test():
    props = ["popcorn", "coin", "question", "brain"]
    vo = ["Nobody buys the medium popcorn.", "Picture the menu with two sizes and two prices on it.",
          "Now add a medium for six fifty and the large suddenly looks cheap.",
          "Dan Ariely saw eighty four percent pick the bundle with a decoy present.",
          "The medium is not for you, it makes the large look smart."]
    raw = {"title": "T", "tags": ["#Shorts", "nope"], "music": "disco", "scenes": [
        {"vo": vo[0], "headline": "Nobody buys the [medium]", "accent": "a1", "props": [{"name": "popcorn", "at": "nobody"}, {"name": "dragon"},
                                                                                       {"name": "popcorn", "label": "$6.50", "at": "zzz"}],
         "action": {"do": "shrug", "at": "medium"}, "mark": {"kind": "x", "prop": 1, "at": "medium"}, "sfx": {"name": "pop", "at": "medium"}},
        {"vo": vo[1], "headline": "Two sizes", "props": [{"name": "coin", "label": "$3", "at": "prices"}], "action": {"do": "dance", "at": "menu"}},
        {"vo": vo[2], "headline": "Add a [medium]", "accent": "a3", "props": [{"name": "popcorn", "at": "medium"}], "action": {"do": "point", "at": "large"},
         "mark": {"kind": "glow", "prop": 0, "at": "large"}},
        {"vo": vo[3], "headline": "A real test", "chart": {"bars": [{"label": "with", "value": 84}, {"label": "without", "value": 32}], "suffix": "%", "at": "eighty"},
         "action": {"do": "surprise", "at": "eighty"}},
        {"vo": vo[4], "headline": "Looks [smart]", "props": [{"name": "question", "at": "smart"}], "action": {"do": "celebrate", "at": "smart"}}]}
    secs = round(sc.words(" ".join(vo)) / WPS)
    plan = check_plan(json.loads(json.dumps(raw)), secs, props)
    s0, s1, s3 = plan["scenes"][0], plan["scenes"][1], plan["scenes"][3]
    assert [p["name"] for p in s0["props"]] == ["popcorn", "popcorn"] and s0["props"][1]["at"] is None          # unknown prop and cue word dropped
    assert s0["mark"] == {"kind": "x", "prop": 1, "at": "medium"} and s1["action"]["do"] == "present" and s1["accent"] == "a2"
    assert s3["props"] == [] and "mark" not in s3 and s3["chart"]["bars"][0]["value"] == 84.0
    assert plan["music"] == "suspense" and plan["tags"] == ["#Shorts"]
    for bad, why in ((dict(raw, scenes=raw["scenes"][:3]), "4 to 6"), (raw, "words"),
                     (dict(raw, scenes=[dict(raw["scenes"][0], vo="Did you know that nobody ever buys the medium popcorn?")] + raw["scenes"][1:]), "hook")):
        try:
            check_plan(json.loads(json.dumps(bad)), secs if why != "words" else 120, props)
            raise AssertionError(f"accepted a bad plan ({why})")
        except ValueError as err:
            assert why in str(err), err
    js = scenes_js(plan)
    assert js.count("film.scene(") == 5 and 'sc.cue("medium")' in js and "sc.barChart(" in js and "me.celebrate(" in js and "{ hold: true }" in js
    assert "Math.random" not in js and "Date" not in js and js.count('sc.exit("slide-up"') == 4
    assert js.count("me.walkTo(") == 4 and js.count("me.blinks(") == 5 and ".bob(1.0" in js and "if (tN < tA - 0.9) me.nod(tN, 1);" in js
    named = dict(raw, scenes=raw["scenes"][:2] + [dict(raw["scenes"][2], vo="The hidden mechanism is a medium for six fifty that makes large look cheap.")] + raw["scenes"][3:])
    try:
        check_plan(json.loads(json.dumps(named)), secs, props)
        raise AssertionError("accepted a script that names its own structure")
    except ValueError as err:
        assert "names its own structure" in str(err), err
    fj = film_json(plan, {"c1": 3.0})
    assert fj["format"] == "9:16" and fj["clips"][0]["sfx"][0]["name"] == "pop" and fj["clips"][-1]["tail"] == 1.2 and "sfx" not in fj["clips"][1]
    # weights as sm-core.js: Nobody 7.5, buys 5.5, the 4.5 -> "medium" starts at 17.5 of 39.5 (popcorn. carries +6 for the stop)
    assert cue_time("Nobody buys the medium popcorn.", "medium", 3.0) == round(0.4 + 3.0 * 17.5 / 39.5, 2)
    print("stickman self-test passed")


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else main(sys.argv[1:]))
