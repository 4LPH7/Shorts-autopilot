"""stick_templates' self-test and fixtures (no LLM, no Kino): run by stick_templates.self_test() and stickman.self_test()."""

import json
import re

from stick_templates import (MAX_GAP, _build, bbox_ok, check_scene, clip_timing, compile_film, cue_time, fig_times, headline_problem,
                             max_uncovered, pick_music, pick_sfx, prop_matches, scene_props, unsourced_figure)

j = json.dumps


PROPS = ["car", "house", "megaphone", "crown", "document", "cash", "coin", "user", "users", "popcorn", "brain", "chair", "trophy"]
# The vo of a real stickman Short (its Kokoro durations below) so the fixture also runs through Kino's check.
FIXTURE = {"title": "Why Luxury Ads Sell Status", "description": "Status for sale.", "tags": ["luxury", "status"], "hashtags": ["Luxury"],
           "claims": [{"claim": "Low power raises status spending", "check": "Journal of Consumer Research"}], "music": "disco",
           "scenes": [
    {"vo": "A new car will not fix your status. It only costs money.", "headline": "A new [car]", "accent": "a1", "template": "hook",
     "slots": {"props": [{"name": "car", "label": "$80k", "at": "car"}, {"name": "cash", "label": "", "at": "money"}, {"name": "dragon"}],
               "mark": {"kind": "x", "prop": 0, "at": "fix"}}, "action": {"do": "shrug", "at": "status"}, "sfx": {"name": "cash", "at": "car"}},
    {"vo": "Men think a bigger apartment proves they matter. They borrow for the lease.", "headline": "A bigger [apartment]", "accent": "a1",
     "template": "props", "slots": {"props": [{"name": "house", "label": "rent", "at": "apartment"}, {"name": "popcorn", "at": "think"}]},
     "action": {"do": "think", "at": "think"}},
    {"vo": "Ads pair a car with power so men feel important. The logo promises respect.", "headline": "Ads sell [power]", "accent": "a2",
     "template": "versus", "slots": {"left": {"title": "Ads", "prop": "megaphone"}, "right": {"title": "Car", "prop": "car"}, "winner": "left", "at": "power"},
     "action": {"do": "point", "at": "logo"}},
    {"vo": "A Journal of Consumer Research study links low power to higher status spending. They bid higher when they feel small.",
     "headline": "Low power spends [higher]", "accent": "a2", "template": "chart",
     "slots": {"kind": "bar", "bars": [{"label": "Low", "value": 70}, {"label": "High", "value": 40}], "suffix": "%", "illustrative": True, "at": "links"},
     "action": {"do": "surprise", "at": "higher"}},
    {"vo": "A tax form does not care what you drive. It asks for income, not image.", "headline": "It asks for [income]", "accent": "a3",
     "template": "myth", "slots": {"myth": "Your car impresses the taxman", "fact": "Income, not image", "at_strike": "care", "at_swap": "income"},
     "action": {"do": "present", "at": "asks"}},
    {"vo": "So drive the car, but know it cannot buy your worth. Your worth was never for sale.", "headline": "Not for [sale]", "accent": "a3",
     "template": "payoff", "slots": {"gesture": "celebrate", "at": "worth"}, "action": {"do": "wave", "at": "drive"}}]}
DURATIONS = {"c1": 4.032, "c2": 4.395, "c3": 5.504, "c4": 7.765, "c5": 5.035, "c6": 5.291}
EXTRA = [   # templates the fixture lacks, compiled on their own
    {"vo": "Seven in ten shoppers pay twenty dollars more for the same chair.", "headline": "Twenty dollars [more]", "accent": "a1", "template": "number",
     "slots": {"value": 20, "prefix": "$", "suffix": "", "label": "more per chair", "say": "twenty dollars", "at": "twenty"}, "action": {"do": "surprise", "at": "more"}},
    {"vo": "Seven in ten shoppers pay twenty dollars more for the same chair.", "headline": "Seven in [ten]", "accent": "a2", "template": "icons",
     "slots": {"prop": "user", "n": 10, "k": 7, "say": "seven in ten", "at": "seven"}, "action": {"do": "nod", "at": "shoppers"}},
    {"vo": "You see the price, you feel the loss, then you pay to stop it.", "headline": "Price then [loss]", "accent": "a2", "template": "flow",
     "slots": {"nodes": [{"label": "See price", "at": "price"}, {"label": "Feel loss", "at": "loss"}, {"label": "Pay", "at": "pay"}]},
     "action": {"do": "point", "at": "feel"}},
    {"vo": "He walks to the chair and sits down before anyone else can.", "headline": "Grab the [chair]", "accent": "a3", "template": "story",
     "slots": {"set": "room", "move": {"do": "walk", "to": "chair", "at": "walks"}, "hold": False}, "action": {"do": "cheer", "at": "anyone"}},
]


def checked_fixture():
    scenes, uses, n = [], {}, len(FIXTURE["scenes"])
    for i, raw in enumerate(FIXTURE["scenes"]):
        s = check_scene(json.loads(j(raw)), i, n, set(PROPS), uses, hook_props=scenes[0]["slots"]["props"] if scenes else ())
        for name in scene_props(s):
            uses[name] = uses.get(name, 0) + 1
        scenes.append(s)
    return scenes


def self_test():
    from stick_templates import accent_whole
    assert accent_whole("Slow songs, [38]% more") == "Slow songs, [38%] more" and accent_whole("More [time,] more") == "More [time,] more"
    # cue weights as sm-core.js: A 3.5, new 4.5, car 4.5 ... 27 in all; a lone dash token weighs 2+1.5+3
    assert cue_time("A new car will not fix", "car", 2.0, 0.0) == round(2.0 * 8.0 / 27.0, 2)
    assert cue_time("Price - then pay.", "pay", 1.0, 0.0) == round(1.0 * (6.5 + 6.5 + 5.5) / (6.5 + 6.5 + 5.5 + 10.5), 2)
    assert cue_time("Ads are a trap", "a", 1.0, 0.0) == round(9.0 / 18.0, 2)      # the exact word, not "Ads"
    assert prop_matches("house", "a bigger apartment") and not prop_matches("car", "a scarf") and prop_matches("coin", "two coins")
    assert headline_problem("Low power spends [higher]", "spend higher") is None
    assert headline_problem("One [chair] taken", "the chairs are taken") is None and headline_problem("One [chair] taken", "a stool")
    icons = check_scene(json.loads(j(EXTRA[1])), 1, 4, set(PROPS), {})
    assert unsourced_figure(icons, []) == "7 in 10" and unsourced_figure(icons, [{"claim": "Seven in ten shoppers do it", "check": "a survey"}]) is None
    assert unsourced_figure(icons, [{"claim": "7 in 10 shoppers", "source": "x", "illustrative": True}]) == "7 in 10"
    number = check_scene(json.loads(j(EXTRA[0])), 1, 4, set(PROPS), {})
    assert unsourced_figure(number, [{"claim": "They pay $20 more", "check": "x"}]) is None and unsourced_figure(number, [{"claim": "$200", "check": "x"}]) == "$20"
    scenes = checked_fixture()
    assert [s["template"] for s in scenes] == ["hook", "props", "versus", "chart", "myth", "payoff"]
    assert [p["name"] for p in scenes[0]["slots"]["props"]] == ["car", "cash"] and scenes[0]["slots"]["props"][0]["label"] == ""
    assert [p["name"] for p in scenes[1]["slots"]["props"]] == ["house"]                       # popcorn is not in the words
    timed = clip_timing(scenes, DURATIONS, 60)
    js, rep = compile_film(timed, "9:16", 60)
    assert rep["max_gap"] <= MAX_GAP["9:16"], rep
    assert rep["fig_order_ok"] and rep["bbox_ok"], rep
    assert all(a <= b for ts in fig_times(js) for a, b in zip(ts, ts[1:]))
    first = js.split("film.scene(")[1]
    assert all(float(t) <= 0.6 for t in re.findall(r"p\d\.pop\(([\d.]+)", first))
    for k, seam in enumerate(rep["seams"]):
        if seam != "cut":
            assert f'sc.exit("{seam}"' in js.split("film.scene(")[k + 1] and f'sc.enter("{seam}"' in js.split("film.scene(")[k + 2]
    assert len(set(rep["seams"])) >= 3 and rep["seams"][-1] == "cut"
    assert not re.search(r"Math\.random|\bDate\b|requestAnimationFrame|sc\.cue\(", js)
    assert '"slam"' in first and js.count('"slam"') == 1 and 'me.pose("crouch"' in js and 'back.out(1.4)' in js
    for k, s in enumerate(EXTRA):
        c = check_scene(json.loads(j(s)), 1, 4, set(PROPS), {})
        assert c["template"] == s["template"], (c["template"], s["template"])
        t = clip_timing([c], {"c1": 3.6}, 60)[0]
        b = _build(t, "9:16", 1, 4, {"side": "L" if k % 2 else "R", "seam_in": "iris", "seam_out": "ink"})
        assert max_uncovered(b.iv, t["duration"]) <= MAX_GAP["9:16"] and bbox_ok(b), (s["template"], b.iv)
        assert '"muted"' not in "\n".join(b.decl + [x for _, _, x in b.ev]) or s["template"] != "icons"   # props and tint() take a CSS colour
    house = _build(timed[1], "9:16", 1, 6, {"side": "R", "seam_in": "iris", "seam_out": "ink"})   # one 440 px prop under the headline
    assert bbox_ok(house) and house.zmax < 1.12, house.zmax                                     # the zoom stops short of the headline
    bad_number = dict(EXTRA[0], slots=dict(EXTRA[0]["slots"], say="thirty dollars"), headline="Twenty dollars [more]")
    bad_number["slots"]["props"] = [{"name": "chair", "at": "chair"}]
    assert check_scene(bad_number, 1, 4, set(PROPS), {})["template"] == "props"               # unspoken number: props instead
    sfx = pick_sfx(timed)
    assert len(sfx) <= 3 and all(x["volume"] == 0.3 for v in sfx.values() for x in v)
    assert sfx["c1"][0]["name"] == "impact" and pick_music("x", pick_music("x")) != pick_music("x")
    print("stick_templates self-test passed")
