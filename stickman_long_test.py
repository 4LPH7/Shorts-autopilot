"""stickman_long's self-test and fixtures (no LLM, no Kino): run by stickman_long.self_test()."""

import json
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace

import lf_screenplay as sc
import stick_templates as st
import stick_templates_test as stt
import stickman_long as sl

PROPS = set(stt.PROPS)
OUTLINE = {
    "title": "3 pricing tricks stores use on you", "promise": "3 pricing tricks", "central_question": "Why does the first price stick?",
    "metaphor": "a ship's anchor", "engine": "anchoring", "open_type": "number",
    "titles": ["3 pricing tricks stores hide", "The 3 pricing tricks behind every sale", "Spot these 3 pricing tricks"],
    "thumbs": [{"text": "Fake price tag", "figure": "surprise", "prop": "tag"}], "description": "How anchors set prices.", "tags": ["pricing", "anchoring"],
    "claims": [{"claim": "Arbitrary anchors shift what people will pay", "source": "Ariely, Loewenstein, Prelec 2003"},
               {"claim": "Shoppers paid 40% more after a higher first price (test fixture)", "source": "fixture"}],
    "cold_open": {"words": 65, "purpose": "a fake price tag"},
    "chapters": [{"id": f"ch{k + 1}", "title": t, "question": "q", "answer": "a", "tease": "And then the shelf changes.", "mechanism": "m",
                  "case": "c", "pivot": k == 3, "words": w, "diagram": "number"}
                 for k, (t, w) in enumerate([("The fake tag", 170), ("Anchors at the till", 170), ("Why decoys work", 175),
                                             ("When anchors fail", 175), ("Shelf position games", 175), ("Your own anchor", 175)])],
    "close": {"words": 45, "purpose": "callback"}}
HISTORY = [{"engine": "scarcity", "open_type": "case", "metaphor": "a leaky bucket"}, {"engine": "decoy", "open_type": "object", "metaphor": "a magnet"}]
CHAPTER = {"scenes": [
    {"vo": "Stores print a fake price tag above the real one. Your brain anchors on the first number it sees.", "headline": "Your [brain] anchors",
     "accent": "a1", "template": "props", "slots": {"props": [{"name": "brain", "label": "", "at": "brain"}]}, "action": {"do": "think", "at": "anchors"}},
    {"vo": "Shoppers paid forty percent more after seeing the higher price first. The second number felt like a bargain.",
     "headline": "Forty percent [more]", "accent": "a2", "template": "number",
     "slots": {"value": 40, "prefix": "", "suffix": "%", "label": "paid more", "say": "forty percent", "at": "forty"}, "action": {"do": "surprise", "at": "more"}},
    {"vo": "So the next time a deal looks cheap, stop. Ask what number the shop showed you before you saw any cash.", "headline": "Count your [cash]",
     "accent": "a3", "template": "props", "slots": {"props": [{"name": "cash", "label": "", "at": "cash"}]}, "action": {"do": "point", "at": "number"}}]}
PART = {"id": "ch1", "kind": "chapter", "n": 1, "title": "The fake tag", "question": "q", "words": 57, "stick": []}


def rejects(fn, why):
    try:
        fn()
    except ValueError as err:
        assert why in str(err).lower(), (why, str(err))
        return
    raise AssertionError(f"not rejected: {why}")


def bad_outline(**kw):
    o = json.loads(json.dumps(OUTLINE))
    for k, v in kw.items():
        if k == "pivots":
            for c, p in zip(o["chapters"], v):
                c["pivot"] = p
        elif k == "ch":
            o["chapters"][0].update(v)
        else:
            o[k] = v
    return lambda: sl.check_outline(o, 1.0, HISTORY)


def chapter_with(k, **kw):
    raw = json.loads(json.dumps(CHAPTER))
    raw["scenes"][k].update(kw)
    return lambda: sl.check_part(raw, PART, sl.check_outline(OUTLINE, 1.0, HISTORY), PROPS)


def fixture_sp():
    """A whole film from fixture scenes: cold open (hook + props), 6 chapters of 3 scenes, close (props + payoff)."""
    o = sl.check_outline(OUTLINE, 1.0, HISTORY)
    sp = sl.new_screenplay(o, "pricing", 9)
    fx = stt.FIXTURE["scenes"]
    hook = st.check_scene(fx[0], 0, 999, PROPS, {}, "16:9")
    number, icons, flow, story = stt.EXTRA
    chart = dict(fx[3], slots={k: v for k, v in fx[3]["slots"].items() if k != "illustrative"} | {"source": "Rucker and Galinsky 2008"})
    pool = [st.check_scene(s, 1, 999, PROPS, {}, "16:9") for s in            # no template twice in a row, wrapping included
            (number, chart, fx[1], icons, fx[2], flow, CHAPTER["scenes"][0], story, CHAPTER["scenes"][1], fx[4])]
    assert pool[1]["template"] == "chart"
    for p in sp["parts"]:
        if p["kind"] == "cold":
            p["stick"] = [hook, st.check_scene(fx[1], 1, 999, PROPS, {}, "16:9")]
        elif p["kind"] == "chapter":
            p["stick"] = [pool[(3 * p["n"] + k) % len(pool)] for k in range(3)]
        else:
            p["stick"] = [st.check_scene(CHAPTER["scenes"][2], 1, 3, PROPS, {}, "16:9"),
                          st.check_scene(fx[5], 2, 3, PROPS, {}, "16:9", hook_props=hook["slots"]["props"])]
    return sl.page_view(sp)


def self_test():
    o = sl.check_outline(OUTLINE, 1.0, HISTORY)
    assert o["chapters"][3]["pivot"] and len(o["titles"]) == 3
    lo, hi = sl.word_window()
    assert 1050 <= lo <= 1120 and 1230 <= hi <= 1300, (lo, hi)
    rejects(bad_outline(chapters=[dict(c, words=280) for c in OUTLINE["chapters"]]), "add up")
    rejects(bad_outline(pivots=[False] * 6), "0 chapters have pivot")
    rejects(bad_outline(pivots=[False, True, False, True, False, False]), "2 chapters have pivot")
    rejects(bad_outline(pivots=[False, True, False, False, False, False]), "pivot chapter starts")
    rejects(bad_outline(titles=["Prices stores hide", *OUTLINE["titles"][1:]]), "promise")
    rejects(bad_outline(titles=["3 pricing tricks " + "x" * 50, *OUTLINE["titles"][1:]]), "under 60")
    rejects(bad_outline(ch={"tease": " ".join(["word"] * 16)}), "tease")
    rejects(bad_outline(ch={"title": "The big twist"}), "structure word")
    assert "anchoring+number" in sl.outline_prompt("x", 9, 1.0, [dict(HISTORY[0], engine="anchoring", open_type="number")])
    for p in (dict(PART, kind="cold", id="o"), PART, dict(PART, kind="close", id="z")):
        assert '"scenes"' in sl.part_prompt(o, p, sorted(PROPS), "number")
    rejects(bad_outline(engine="decoy", open_type="object"), "repeats one of the last 3")
    rejects(bad_outline(metaphor="A Magnet"), "metaphor")
    ok = sl.check_part(json.loads(json.dumps(CHAPTER)), PART, o, PROPS)
    assert [s["template"] for s in ok] == ["props", "number", "props"]
    no_fig = sl.check_outline(dict(OUTLINE, claims=OUTLINE["claims"][:1]), 1.0, HISTORY)
    rejects(lambda: sl.check_part(json.loads(json.dumps(CHAPTER)), PART, no_fig, PROPS), "scene 2 shows 40%, which no sourced claim")
    # a close whose words miss the opening calls it back in pictures (the opening's props return) instead of failing the film
    close = {"scenes": json.loads(json.dumps(CHAPTER["scenes"][1:]))}
    got = sl.check_part(close, dict(PART, kind="close", id="z", words=40), o, PROPS, hook_props=[{"name": "car", "label": "", "at": None}],
                        cold_first="A golden anchor drifts overhead.")
    assert got[-1].get("rescued") and [p["name"] for p in got[-1]["slots"]["props"]] == ["car"], got[-1]
    # an icons scene whose figure is never said is rescued into props (named or neutral), and the chapter still passes
    saved = chapter_with(1, template="icons", slots={"prop": "users", "k": 7, "say": "seven in ten", "at": "paid"})()
    assert saved[1]["template"] == "props" and saved[1].get("rescued") and saved[1]["slots"]["props"], saved[1]
    rejects(chapter_with(1, headline="Forty percent [moore]"), "scene 2: the bracketed word")
    try:
        sc.parse_json('{"slots":{"a":1}},"action":{"do":"nod"}}')
    except ValueError as err:
        assert "invalid JSON: Extra data at char" in str(err), err
    else:
        raise AssertionError("parse_json took a stray brace")
    rejects(chapter_with(1, template="myth", slots={"myth": "The first price is real", "fact": "It is an anchor", "at_strike": "paid", "at_swap": "second"}),
            "diagram")
    rejects(chapter_with(1, template="chart", slots={"kind": "bar", "bars": [{"label": "A", "value": 1}, {"label": "B", "value": 2}],
                                                     "illustrative": True, "at": "paid"}), "source")
    rejects(chapter_with(0, vo="Chapter stores print a fake price tag above the real one. Your brain anchors on the first number it sees."), "structure")

    sp = fixture_sp()
    assert sp["narrator"]["voice"].startswith("am_michael") and sp["cast"] == [] and len(sp["brief"]["titles"]) == 3
    assert sp["scenes"][0]["facts"] and all(b["who"] == "narrator" for s in sp["scenes"] for b in s["beats"])
    clips = sl.clip_list(sp)
    durs = {c["id"]: 6.0 + 0.37 * k for k, c in enumerate(clips) if c["kind"] == "scene"}
    clips = sl.timed(clips, durs)
    assert all(abs(c["duration"] * 30 - round(c["duration"] * 30)) < 1e-6 for c in clips)
    js, rep = sl.compile_clips(clips)
    assert rep["max_gap"] <= 3.0 and all(g <= 3.0 for g in rep["gaps"].values()), rep["gaps"]
    assert rep["bbox_ok"] and rep["fig_order_ok"], rep
    for a, b in zip(clips, clips[1:]):
        assert (a.get("template") or a["kind"]) != (b.get("template") or b["kind"]), (a["id"], b["id"])
        assert not (a["id"] in rep["sides"] and b["id"] in rep["sides"] and rep["sides"][a["id"]] == rep["sides"][b["id"]])
    for n, code in js.items():
        mine = [c for c in clips if c["chunk"] == n]
        assert mine[0]["kind"] == ("card" if n else "scene") and (n or mine[0]["id"] == "os1")
        assert re.findall(r'film\.scene\("([^"]+)"', code) == [c["id"] for c in mine]
        assert not re.search(r"Math\.random|\bDate\b|requestAnimationFrame|sc\.cue\(", code)
    end = js[max(js)].split('film.scene("end"')[1]
    assert "sc.text" not in end and "sc.title" not in end and not clips[-1].get("vo") and clips[-1]["duration"] == sl.END_D
    sfx = sl.clip_sfx(clips, rep["seams"])
    assert all(len(v) == 1 for v in sfx.values())
    with tempfile.TemporaryDirectory() as tmp:
        film = SimpleNamespace(dir=Path(tmp), meta={"title": "t"})
        kv = Path(tmp) / "kino" / "assets" / "vo"
        kv.mkdir(parents=True)
        man = {"vo": {k: {"file": f"assets/vo/{k}.wav", "duration": d, "hash": k} for k, d in durs.items()}}
        (kv.parent / "audio.json").write_text(json.dumps(man), encoding="utf-8")
        for k in durs:
            (kv / f"{k}.wav").write_bytes(b"")
        for cdir, mine in sl.write_chunks(film, clips, js, sfx, 1.0):
            sub = json.loads((cdir / "assets" / "audio.json").read_text(encoding="utf-8"))["vo"]
            assert sub == {c["id"]: man["vo"][c["id"]] for c in mine if c.get("vo")}
            fj = json.loads((cdir / "film.json").read_text(encoding="utf-8"))
            assert [c["id"] for c in fj["clips"]] == [c["id"] for c in mine] and fj["fps"] == 30 and fj["captions"] is False
            assert fj["voice"] == sl.film_json("t", clips, 1.0)["voice"]          # the master's voice object: Kino's cache holds
    edited = json.loads(json.dumps(sp))
    edited["scenes"][1]["beats"][0]["text"] = "A changed line about the price tag."
    assert sl.sync_beats(edited)["parts"][1]["stick"][0]["vo"] == "A changed line about the price tag."
    for bad in (494.0, 601.0):
        try:
            sl.length_problem(bad)
        except RuntimeError:
            continue
        raise AssertionError(f"length {bad} passed")
    sl.length_problem(540.0)
    marks, mids = sl.chapter_marks(clips)
    assert marks[0] == (0.0, "Intro") and len(marks) >= 3 and all(b[0] - a[0] >= 10 for a, b in zip(marks, marks[1:]))
    assert all(b - a >= 60 for a, b in zip(mids, mids[1:])) and sl.chapters_text(marks, mids).startswith("00:00 Intro")
    text = sl.srt(clips)
    blocks = text.strip().split("\n\n")
    assert blocks and all(re.fullmatch(r"\d+\n\d\d:\d\d:\d\d,\d{3} --> \d\d:\d\d:\d\d,\d{3}\n.+", b, re.S) for b in blocks)
    assert all(len(b.split("\n", 2)[2].split()) <= 7 for b in blocks)
    man = sl.manifest(sp, [("a.mp3", "cleared")], {}, 540.0)
    assert {"script", "voices", "picture", "sound_effects", "music", "disclosure"} <= set(man) and isinstance(man["voices"], dict)
    print("stickman_long self-test passed")
