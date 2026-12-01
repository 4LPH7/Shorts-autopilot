"""Stickman Shorts: rigged stick figures, props and charts drawn in code by Stickman Kino (MIT, HyperFrames + local Kokoro),
no picture or video generator. The LLM never writes animation code: per scene it picks one template from
stick_templates.py (hook, props, versus, number, chart, flow, icons, myth, story, payoff) and fills its slots; the plan is
checked here and compiled by stick_templates into Kino's scenes.js with fixed portrait layouts and numeric times. Kino
voices (Kokoro, local), checks and renders at 60 fps; the MP4 gets a 3-frame motion blur down to 30 fps, is mastered to
-14 LUFS and lands in Review like every Short.

    run_daily.bat --stickman [job.json]       job = {"topic", "niche", "seconds", "speed", "resume": film folder}
Kino lives in STICKMAN_HOME (default D:/PROJECTS/_ext/stickman-kino). On Windows it needs its own venv Python for
Kokoro, the HyperFrames browser and two local patches (see README "Local Stickman Kino patches").
A film folder resumes from its stage markers: plan.json, assets/audio.json, renders/*.mp4, done."""

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import lf_screenplay as sc
import stick_templates as st
import stick_templates_test as stt

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("STICKMAN_HOME") or r"D:\PROJECTS\_ext\stickman-kino")
BROWSER = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
TMP = HERE / "work" / "kino-tmp"                # HyperFrames' frames: ~11 GB per 40 s Short at 30 fps; C: has too little room
WPS = 2.4                                       # Kokoro am_michael words per second at speed 1.0 (85 words, 35 s of voice)
VOICE = "am_michael"
FPS = 60
# Off: blending 3 frames into one ghosted every caption and headline change (two texts at once, seen on the first
# rendered template Short). The 60 fps render is delivered as it is: smooth, and YouTube Shorts plays 60 fps.
MOTION_BLUR = False
MOTION_GATE = False                             # write index.motion.json; on only after a trial film passes on HyperFrames 0.8.43
STYLE_LINE = "stick-figure animation: one figure, a few props, a chart or a number; pick topics one object or one number can show"
# A free model narrates its own outline ("The hidden mechanism is..."): heard on the first automatic stickman Short.
STRUCTURE = re.compile(r"(?i)\b(the hook|hidden mechanism|the mechanism|the twist|the payoff|the reveal|in this video|in this short)\b")


def env():
    """Kino's environment: its venv Python and browser, temp files on D:, and no cloud keys (HyperFrames' snapshot
    sends frames to Gemini whenever GEMINI_API_KEY is set; nothing may leave this PC)."""
    TMP.mkdir(parents=True, exist_ok=True)
    e = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
    e.update(STICKMAN_HOME=str(HOME), TMP=str(TMP), TEMP=str(TMP), TMPDIR=str(TMP))
    py = HOME / ".stickman" / "venv" / "Scripts" / "python.exe"
    if py.exists():
        e["HYPERFRAMES_PYTHON"] = str(py)
    if BROWSER.exists():
        e["HYPERFRAMES_BROWSER_PATH"] = str(BROWSER)
    return e


KOKORO_MISSING = "kokoro-onnx package is not installed"


def _run(args, timeout, log):
    r = subprocess.run(["node", str(HOME / "bin" / "stickman.mjs"), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env(), timeout=timeout, cwd=str(HOME))
    out = (r.stdout or "") + (r.stderr or "")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"\n==== stickman {' '.join(map(str, args))} (exit {r.returncode}) ====\n{out}")
    return r.returncode, out


def cli(*args, timeout=1800, log=None):
    """One Kino command; its output (all of it appended to `log`), or RuntimeError with the tail. Success is the return code.
    "audio" runs under the shared render lock after a warm-up import of kokoro_onnx: HyperFrames probes the package with a
    10 s import limit that a cold cache or a busy PC overruns (14 s measured), and then calls it "not installed"."""
    if not (HOME / "bin" / "stickman.mjs").exists():
        raise RuntimeError(f"Stickman Kino is not installed at {HOME} (set STICKMAN_HOME)")
    if args[0] != "audio":
        code, out = _run(args, timeout, log)
    else:
        import daily_shorts as e
        with e.RunLock(wait=3600, path=HERE / "longform" / ".render.lock"):
            py = env().get("HYPERFRAMES_PYTHON")
            try:
                if py:
                    subprocess.run([py, "-c", "import kokoro_onnx"], capture_output=True, timeout=300, env=env())
            except (OSError, subprocess.TimeoutExpired):
                pass                                                   # only a warm-up; the real run reports any error
            code, out = _run(args, timeout, log)
            if code and KOKORO_MISSING in out:                         # the probe timed out; the cache is warm now
                code, out = _run(args, timeout, log)
            if code and KOKORO_MISSING in out:
                raise RuntimeError("stickman audio failed: HyperFrames' 10-second kokoro_onnx import check timed out twice "
                                   "(the package is installed; the PC was too busy). Run it again when nothing else renders.")
    if code:
        raise RuntimeError(f"stickman {args[0]} failed: {out[-600:].strip()}")
    return out


def props_list():
    """Kino's prop names ("stickman list props" prints them comma- or space-separated after a heading)."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", cli("list", "props", timeout=120))
    return sorted({w for w in re.split(r"[\s,]+", text) if re.fullmatch(r"[a-z][a-z0-9-]*", w)})


# ---- The plan --------------------------------------------------------------------------------------------------

def min_scenes(seconds):
    return 4 if seconds < 50 else 6                    # a 60-65 s Short needs more beats: a scene every 8-11 s keeps it moving


def max_scenes(seconds):
    return 6 if seconds < 50 else 8


LENGTH = (60.0, 65.0)                                  # a 60-65 s Short (daily_shorts.SHORT_SECONDS 62) lands inside this


def length_fix(total, speed, lo=LENGTH[0], hi=LENGTH[1]):
    """The voice speed for a second voicing when the film runs `total` s outside [lo, hi], or None when it is inside or no
    speed in 0.9-1.15 can land it (Kokoro's length is close to proportional to 1/speed)."""
    if lo <= total <= hi:
        return None
    want = total * speed / ((lo + hi) / 2)
    return round(want, 3) if 0.9 <= want <= 1.15 else None


def plan_prompt(topic, seconds, props, lessons="", avoid=(), speed=1.0):
    words = int(seconds * WPS * speed)
    recent = f"\n- Recent Shorts opened with: {list(avoid)}. Open with different first five words." if avoid else ""
    return f"""You direct a faceless vertical YouTube Short (9:16, about {seconds} seconds, about {words} spoken words) made of
animated stick figures, props and charts on a dark background. One narrator. Original writing only.
Topic: {topic}
{lessons}
Rules:
- {min_scenes(seconds)} to {max_scenes(seconds)} scenes, each one sentence or two. Scene 1 hooks: its first sentence has 10 words or fewer and names a concrete
  object or a number; never a question, never 'X is not Y', never Did you know, Imagine or Today. The last scene pays off
  the hook and calls back its object, and its last sentence leads straight back into the first, so the Short loops when
  it replays. No sentence over 18 words. No call to action.{recent}
- Never say the structure out loud ('hook', 'hidden mechanism', 'the twist', 'payoff', 'in this video'); just tell it.
- Facts: only what you are confident is true. List each fact in "claims" with how to check it. A chart with made-up
  numbers says "illustrative": true.
- "headline": 2 to 6 words on screen naming the concrete thing or the number, exactly one word in [brackets], and that
  word is said in the scene. Never 'X is not Y'.
- "template" per scene (scene 1 is always "hook", the last always "payoff"; never the same template twice in a row; at
  least 3 different ones) and its "slots":
  hook / props: {{"props":[{{"name","label" (up to 8 characters; digits only if said),"at"}}] 1 to 3,"mark":{{"kind":"x|glow|grey|shrink|grow","prop":index,"at"}}}}
    a prop must be named in that scene's words (its name or a plain synonym: cash for money, shop for store)
  versus: {{"left":{{"title","prop"}},"right":{{"title","prop"}},"winner":"left|right","at"}}  (both props said)
  number: {{"value":<the number said>,"prefix":"","suffix":"%","label","say":"<the number exactly as spoken>","at"}}  (the figure must be in "claims")
  chart: {{"kind":"bar|line","bars":[{{"label" (up to 8 characters),"value"}}] 2 to 4,"suffix","source" or "illustrative":true,"at"}}
  flow: {{"nodes":[{{"label" (up to 14 characters),"at"}}] 2 to 4}}  (one step per spoken cue word)
  icons: {{"prop","k":<k>,"say":"<k> in ten, as spoken","at"}}  (k of 10 people or things; the figure must be in "claims")
  myth: {{"myth" (up to 6 words),"fact" (up to 6 words),"at_strike","at_swap"}}
  story: {{"set":"room|office|city|park|stage","move":{{"do":"walk|run|sneak|jump|sit|fall","to":prop said,"at"}},"hold":false}}
  payoff: {{"gesture":one of {list(st.GESTURES)},"at"}}  (the hook's props come back by themselves)
- Every "at" is one word from that scene's "vo", when the thing appears.
- Props ONLY from this list: {", ".join(props)}
- "action": {{"do": one of {list(st.GESTURES)}, "at": a word from vo}}.
- "tags": up to 15 search keywords; "hashtags": 1 to 3 single words; "note": anything a viewer should know (goes in the description).
JSON rules: valid JSON only; inside strings use single quotes for quoted phrases and no line breaks.
Reply with ONLY this JSON:
{{"title":"accurate title under 70 characters","description":"1-2 sentences","tags":["..."],"hashtags":["..."],"note":"",
 "claims":[{{"claim":"...","check":"where to verify it"}}],
 "scenes":[{{"vo":"...","headline":"The $6.50 [popcorn]","accent":"a1|a2|a3","template":"hook","slots":{{...}},"action":{{"do":"shrug","at":"..."}}}}]}}"""


def check_plan(raw, seconds, props, speed=1.0, avoid=()):
    """The plan as the compiler takes it: every scene through stick_templates.check_scene (unusable parts dropped,
    failed templates turned into props), then the whole-plan rules. The LLM's music and sound picks are ignored."""
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list):
        raise ValueError('the reply needs a list of "scenes"')
    lo_n, hi_n = min_scenes(seconds), max_scenes(seconds)
    rows = [s for s in raw["scenes"] if isinstance(s, dict) and sc.clip(s.get("vo"), 400)][:hi_n]
    if not lo_n <= len(rows) <= hi_n:
        raise ValueError(f"the plan has {len(rows)} usable scenes; it needs {lo_n} to {hi_n}")
    known, uses, scenes = set(props), {}, []
    for i, r in enumerate(rows):
        s = st.check_scene(r, i, len(rows), known, uses, "9:16", hook_props=scenes[0]["slots"]["props"] if scenes else ())
        for name in st.scene_props(s):
            uses[name] = uses.get(name, 0) + 1
        scenes.append(s)
    kinds = [s["template"] for s in scenes]
    twice = st.repeated_template(scenes)
    if twice:
        raise ValueError(f"two scenes in a row use the '{twice}' template; never the same template twice in a row")
    if len(set(kinds)) < 3:
        raise ValueError(f"the plan uses only {sorted(set(kinds))}; use at least 3 different templates")
    text = " ".join(s["vo"] for s in scenes)
    lo, hi = int(seconds * WPS * speed * 0.85), int(seconds * WPS * speed * 1.15)
    if not lo <= sc.words(text) <= hi:
        raise ValueError(f"the narration has {sc.words(text)} words; it must have {lo} to {hi}")
    problem = sc.narration_problem(text)
    if problem:
        raise ValueError(problem)
    named = STRUCTURE.search(text)
    if named:
        raise ValueError(f"the narration names its own structure ('{named.group(0)}'); just tell the story")
    first = st.tokens(text)[:5]
    if any(first == st.tokens(a)[:5] for a in avoid):
        raise ValueError(f"the opening '{' '.join(first)}' repeats a recent Short; open differently")
    tags = list(dict.fromkeys(t.strip().lstrip("#") for t in (raw.get("tags") or []) if isinstance(t, str) and t.strip()))[:15]
    hashtags = [h.strip().lstrip("#") for h in (raw.get("hashtags") or []) if isinstance(h, str) and re.fullmatch(r"#?\w{2,30}", h.strip())][:3]
    claims = [{"claim": sc.clip(c.get("claim"), 200), "check": sc.clip(c.get("check"), 200)} for c in (raw.get("claims") or [])
              if isinstance(c, dict) and c.get("claim")][:8]
    for k, s in enumerate(scenes):
        fig = st.unsourced_figure(s, claims)
        if fig:
            raise ValueError(f"scene {k + 1} shows {fig} but no claim states that figure with how to check it; "
                             "add the claim or use another template")
    notes = [sc.clip(raw.get("note"), 200)] + ["The chart's numbers are illustrative." for s in scenes if s["slots"].get("illustrative")][:1]
    desc = " ".join(x for x in [sc.clip(raw.get("description"), 400)] + notes if x)          # the note goes here, never on screen
    desc += ("\n\n" + " ".join(f"#{h}" for h in ["Shorts"] + hashtags)) if hashtags else "\n\n#Shorts"
    return {"title": sc.clip(raw.get("title"), 70) or "Untitled", "description": desc, "tags": tags, "hashtags": hashtags,
            "claims": claims, "note": notes[0], "scenes": scenes}


# ---- Kino's files ----------------------------------------------------------------------------------------------

def cue_time(vo, word, dur, start=0.4):
    return st.cue_time(vo, word, dur, start)


def timed(plan, durations, fps=FPS):
    return st.clip_timing(plan["scenes"], durations, fps)


def film_json(plan, durations=None, speed=1.0, fps=FPS):
    """Kino's film.json. Before the voice exists durations are "auto"; after it, every clip is a whole number of frames,
    the voice starts at 0.05 s (0.0 on the hook) and the compiler's sounds sit on their beats."""
    speed = max(0.9, min(1.15, float(speed or 1.0)))
    base = {"title": plan["title"], "format": "9:16", "theme": "dark", "fps": fps, "captions": st.LAYOUT["9:16"]["captions"],
            "voice": {"provider": "kokoro", "voice": VOICE, "speed": speed}, "music": {"style": plan.get("music") or "suspense", "volume": 0.7}}
    if not durations:
        return {**base, "clips": [{"id": f"c{i + 1}", "label": s["headline"][:30], "duration": "auto", "vo": s["vo"]}
                                  for i, s in enumerate(plan["scenes"])]}
    scenes = timed(plan, durations, fps)
    sfx = st.pick_sfx(scenes)
    return {**base, "clips": [{"id": s["id"], "label": s["headline"][:30], "duration": s["duration"], "voStart": s["voStart"], "tail": s["tail"],
                               "vo": s["vo"], **({"sfx": sfx[s["id"]]} if s["id"] in sfx else {})} for s in scenes]}


def scenes_js(plan, durations, fps=FPS):
    """scenes.js and the compiler's report (max gap, figure order, layout boxes)."""
    return st.compile_film(timed(plan, durations, fps), "9:16", fps)


# ---- Making one ------------------------------------------------------------------------------------------------

def films():
    return HOME / "videos"


def stickman_topics(root):
    """Topics of finished stickman films (a folder counts only once its `done` marker exists)."""
    out = []
    for p in sorted(Path(root).glob("*/plan.json")):
        if (p.parent / "done").exists():
            try:
                out.append(json.loads(p.read_text(encoding="utf-8")).get("topic", ""))
            except (OSError, ValueError):
                continue
    return [t for t in out if t]


def used():
    """Topics already made: the explainers' list plus every finished stickman film."""
    import explainer
    return [t for t in explainer.used_topics() if t] + stickman_topics(films())


def last_music():
    """The music of the newest finished stickman Short (failed attempts and scratch folders have no `done`)."""
    for p in sorted(films().glob("*/plan.json"), reverse=True):
        if not (p.parent / "done").exists():
            continue
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("music")
        except (OSError, ValueError):
            continue
    return None


def master(src, dest, blur=MOTION_BLUR):
    """-14 LUFS, true peak -1.5 dB (YouTube's level). A 60 fps render gets 3 frames blended into each of 30 (motion blur
    that follows speed and direction); otherwise the picture is copied untouched."""
    import footage
    video = (["-vf", "tmix=frames=3:weights='1 2 1',fps=30", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"]
             if blur else ["-c:v", "copy"])
    r = subprocess.run([footage.ffmpeg_exe(), "-v", "error", "-y", "-i", str(src), *video, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dest)], capture_output=True, text=True, timeout=1200)
    if r.returncode:
        raise RuntimeError(f"couldn't master the stickman Short: {r.stderr[-300:]}")


def _write(path, data):
    path.write_text(data if isinstance(data, str) else json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def make(job, ask_llm, say=print):
    """One stickman Short into Review: (review stem, folder). job["resume"] continues a film folder from its markers."""
    import daily_shorts as e
    import explainer
    seconds = max(25, min(70, int(job.get("seconds") or 62)))
    speed = max(0.9, min(1.15, float(job.get("speed") or 1.0)))
    names = props_list()
    if job.get("resume"):
        folder = Path(job["resume"])
        topic = json.loads((folder / "plan.json").read_text(encoding="utf-8"))["topic"] if (folder / "plan.json").exists() else str(job.get("topic") or "")
    else:
        topic = str(job.get("topic") or "").strip() or explainer.pick_topic(ask_llm, job.get("niche", ""), used(), style_line=STYLE_LINE)
        folder = films() / f"{datetime.now():%Y%m%d-%H%M%S}-{explainer.lf.slug(topic)}"
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "kino.log"
    say(f"stickman Short: {topic} ({folder.name})")
    if (folder / "plan.json").exists():
        plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    else:
        avoid = e.recent_openings()
        plan = explainer.retrying(ask_llm, plan_prompt(topic, seconds, names, e.drawn_lessons(), avoid, speed),
                                  lambda raw: check_plan(raw, seconds, names, speed, avoid), "stickman plan", say, folder)
        plan.update(topic=topic, music=st.pick_music(topic, last_music()), speed=speed)
        _write(folder / "plan.json", plan)
    audio = folder / "assets" / "audio.json"
    if not audio.exists():
        say("voicing")
        _write(folder / "film.json", film_json(plan, None, plan.get("speed", speed)))
        _write(folder / "scenes.js", "const film = SM.film();\n")
        cli("audio", folder, log=log)
    durations = {k: v["duration"] for k, v in json.loads(audio.read_text(encoding="utf-8"))["vo"].items()}
    if min(durations.values()) < 1.0:
        raise RuntimeError("a voice line came out under a second: Kino's env.mjs needs the Windows argument-quoting patch")
    total = sum(s["duration"] for s in timed(plan, durations, FPS))
    fix = length_fix(total, plan.get("speed", speed)) if seconds >= 55 and not plan.get("length_fixed") else None
    if fix:                                                                # once: speak it again at the speed that lands 60-65 s
        say(f"{total:.1f} s: speaking it again at {fix:.3f}x to land {LENGTH[0]:.0f}-{LENGTH[1]:.0f} s")
        plan.update(speed=fix, length_fixed=True)
        _write(folder / "plan.json", plan)
        _write(folder / "film.json", film_json(plan, None, fix))
        cli("audio", folder, log=log)
        durations = {k: v["duration"] for k, v in json.loads(audio.read_text(encoding="utf-8"))["vo"].items()}
        total = sum(s["duration"] for s in timed(plan, durations, FPS))
    if seconds >= 55 and not LENGTH[0] - 1.5 <= total <= LENGTH[1] + 1.5:
        raise RuntimeError(f"the voiced Short runs {total:.1f} s, outside {LENGTH[0]:.0f}-{LENGTH[1]:.0f} s even after a speed fix")
    _write(folder / "film.json", film_json(plan, durations, plan.get("speed", speed)))
    js, report = scenes_js(plan, durations)
    _write(folder / "scenes.js", js)
    _write(folder / "compile.json", report)
    if MOTION_GATE:
        _write(folder / "index.motion.json", {"keepsMoving": {"maxStaticSec": 2}, "appearsBy": 0.6})
    cli("audio", folder, log=log)                                          # the sounds now sit on their beats; the voice is cached
    say("checking")
    cli("check", folder, log=log)                                          # a failed check raises (return code)
    mp4 = next((folder / "renders").glob("*.mp4"), None)
    if mp4 is None:
        say("rendering")
        with e.RunLock(wait=3600, path=HERE / "longform" / ".render.lock"):
            cli("render", folder, timeout=3600, log=log)
        mp4 = next((folder / "renders").glob("*.mp4"), None)
        if mp4 is None:
            raise RuntimeError("render produced no MP4")
    stem = f"{datetime.now():%Y%m%d-%H%M}-{explainer.lf.slug(topic)}"
    e.REVIEW.mkdir(exist_ok=True)
    master(mp4, e.REVIEW / f"{stem}.mp4")
    _write(e.REVIEW / f"{stem}.json", {
        "topic": topic, "title": plan["title"], "description": plan["description"], "tags": plan["tags"], "hashtags": plan.get("hashtags", []),
        "claims": plan.get("claims", []), "script": " ".join(s["vo"] for s in plan["scenes"]), "music": f"procedural ({plan['music']})",
        "look": "stickman", "visuals": {"mode": "stickman", "used": "stickman-kino"},
        "credits": ["Animation: Stickman Kino (MIT), drawn in code on this PC"], "rendered": datetime.now().isoformat(timespec="seconds"),
        "film": str(folder)})
    _write(folder / "done", stem)
    say(f"STICKMAN QUEUED: {plan['title']}")
    return stem, folder


def main(args):
    """--stickman [job.json]"""
    import daily_shorts as e
    M = e.load_mpt()
    job = json.loads(Path(args[0]).read_text(encoding="utf-8")) if args and args[0].lower().endswith(".json") else {"topic": " ".join(args)}
    s = e.load_settings()
    job.setdefault("niche", s["niche"])
    job.setdefault("speed", s["voice_rate"])
    try:
        make(job, lambda prompt: e.ask(M.llm, prompt))
    except Exception as err:
        print(f"STICKMAN FAILED: {type(err).__name__}: {err}")
        return 1
    return 0


# ---- Self-test (no LLM, no Kino) --------------------------------------------------------------------------------

def _rejects(raw, secs, why, avoid=()):
    try:
        check_plan(json.loads(json.dumps(raw)), secs, stt.PROPS, 1.0, avoid)
    except ValueError as err:
        assert why in str(err), (why, err)
        return
    raise AssertionError(f"accepted a bad plan ({why})")


def self_test():
    import tempfile
    st.self_test()
    raw = stt.FIXTURE
    secs = round(sc.words(" ".join(s["vo"] for s in raw["scenes"])) / WPS)
    # 60-65 s Shorts: 6-8 scenes, a loop ending asked for, and one speed fix that lands the length
    assert (min_scenes(62), max_scenes(62)) == (6, 8) and (min_scenes(40), max_scenes(40)) == (4, 6)
    assert "loops" in plan_prompt("t", 62, ["car"]) and "6 to 8 scenes" in plan_prompt("t", 62, ["car"])
    assert length_fix(62.0, 1.0) is None and length_fix(68.5, 1.0) == round(68.5 / 62.5, 3) and length_fix(58.0, 1.0) == round(58.0 / 62.5, 3)
    assert length_fix(90.0, 1.0) is None                                     # no speed in 0.9-1.15 lands it: the build stops
    plan = check_plan(json.loads(json.dumps(raw)), secs, stt.PROPS)
    s0 = plan["scenes"][0]
    assert [p["name"] for p in s0["slots"]["props"]] == ["car", "cash"] and s0["slots"]["props"][0]["label"] == ""   # dragon gone, $80k unspoken
    assert [p["name"] for p in plan["scenes"][1]["slots"]["props"]] == ["house"]                                         # popcorn never said
    assert "music" not in plan and "sfx" not in s0 and plan["tags"] == ["luxury", "status"] and plan["description"].endswith("#Shorts #Luxury")
    assert "illustrative" in plan["description"] and plan["claims"][0]["check"]
    swapped = dict(raw, scenes=[dict(raw["scenes"][0], template="props")] + raw["scenes"][1:5] + [dict(raw["scenes"][5], template="myth")])
    forced = check_plan(json.loads(json.dumps(swapped)), secs, stt.PROPS)
    assert forced["scenes"][0]["template"] == "hook" and forced["scenes"][-1]["template"] == "payoff"
    sc1 = raw["scenes"][1]
    for head, why in (("A bigger [house]", "not said"), ("Rent is not an [apartment]", "'X is not Y'"), ("A bigger apartment", "exactly one"),
                      ("[A] bigger [apartment]", "exactly one"), ("They borrow for a bigger [apartment] now", "7 words")):
        _rejects(dict(raw, scenes=raw["scenes"][:1] + [dict(sc1, headline=head)] + raw["scenes"][2:]), secs, why)
    _rejects(dict(raw, scenes=[dict(raw["scenes"][0], vo="Nobody really knows why we keep doing this. It only costs money.", headline="It costs [money]")] + raw["scenes"][1:]),
             secs, "names no concrete object or number")
    _rejects(dict(raw, scenes=raw["scenes"][:2] + [dict(raw["scenes"][2], template="props", slots={"props": [{"name": "megaphone", "at": "ads"}]})] + raw["scenes"][3:]),
             secs, "template twice in a row")
    # a scene no template can picture is rescued into props (named or neutral), never rejected: one scene must not sink a film
    unfit = dict(raw, scenes=raw["scenes"][:2] + [dict(raw["scenes"][2], template="number", slots={"value": 9, "say": "nine"})] + raw["scenes"][3:])
    saved = check_plan(json.loads(json.dumps(unfit)), secs, stt.PROPS, 1.0)
    assert saved["scenes"][2]["template"] == "props" and saved["scenes"][2].get("rescued") and saved["scenes"][2]["slots"]["props"]
    _rejects(raw, secs, "repeats a recent Short", avoid=["A new car will not fix the roof"])
    named = dict(raw, scenes=raw["scenes"][:3] + [dict(raw["scenes"][3], vo="The hidden mechanism is " + raw["scenes"][3]["vo"])] + raw["scenes"][4:])
    _rejects(named, secs, "names its own structure")
    plan["music"] = st.pick_music("luxury", None)
    fj = film_json(plan, stt.DURATIONS, 1.3)
    assert fj["fps"] == 60 and fj["voice"] == {"provider": "kokoro", "voice": "am_michael", "speed": 1.15}
    assert all(abs(c["duration"] * 60 - round(c["duration"] * 60)) < 1e-6 for c in fj["clips"])
    assert [c["voStart"] for c in fj["clips"]] == [0.0] + [0.05] * 5 and fj["clips"][-1]["tail"] == 1.0
    assert fj["captions"] == {"style": "pop", "y": 1430, "size": 80, "words": 3}
    with_sfx = [c for c in fj["clips"] if c.get("sfx")]
    assert len(with_sfx) <= 3 and all(len(c["sfx"]) == 1 and c["sfx"][0]["volume"] == 0.3 for c in with_sfx)
    names = [x["sfx"][0]["name"] for x in fj["clips"] if x.get("sfx")]
    assert all(n not in ("coin", "cash") or st.MONEY.search(c["vo"]) for n, c in zip(names, with_sfx))
    assert film_json(plan)["clips"][0]["duration"] == "auto"
    js, rep = scenes_js(plan, stt.DURATIONS)
    assert rep["max_gap"] <= 2.5 and rep["fig_order_ok"] and rep["bbox_ok"] and "sc.cue(" not in js
    with tempfile.TemporaryDirectory() as tmp:
        for name, done in (("a", True), ("b", False)):
            (Path(tmp) / name).mkdir()
            _write(Path(tmp) / name / "plan.json", {"topic": f"topic {name}"})
            if done:
                _write(Path(tmp) / name / "done", "x")
        assert stickman_topics(tmp) == ["topic a"]
    import explainer
    assert explainer.topic_overlap("Smart baby monitors sell peace to tired parents",
                                   "How a mattress company sold peace of mind to exhausted parents") >= 0.5
    assert explainer.topic_overlap("Why luxury ads sell status to insecure men", "Smart baby monitors sell peace to tired parents") < 0.5
    print("stickman self-test passed")


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else main(sys.argv[1:]))
