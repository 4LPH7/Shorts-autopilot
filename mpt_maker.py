"""The plain MoneyPrinterTurbo Short: MPT makes the whole video its own way (Pixabay clips, its voice, its captions).

daily_shorts.make_short calls render() when the Short maker is "mpt". Our parts stay around it: the topic, the
playbook script prompt, approved music only (never MPT's random songs), loudness, quality checks and Review.
"""
import json
import shutil
import uuid
from datetime import datetime
from pathlib import Path


EDGE_FALLBACK = "en-US-AndrewNeural"      # MPT speaks Microsoft Edge voices only; a Gemini name like Charon fails


def mpt_voice(name):
    return name if "Neural" in str(name) else EDGE_FALLBACK


def mpt_song(M, track_path):
    """A copy of an approved track inside MPT's resource/songs: MPT 1.3.13 refuses music from any other folder."""
    songs = Path(M.config.root_dir) / "resource" / "songs"
    songs.mkdir(parents=True, exist_ok=True)
    dest = songs / f"autopilot-{Path(track_path).name}"
    shutil.copyfile(track_path, dest)
    return dest


def params(M, s, topic, script, music=None):
    """MPT's job for one 9:16 Short. music is an approved track's path, or None for voice only."""
    return M.VideoParams(
        video_subject=topic, video_script=script, video_language=s["language"], voice_name=mpt_voice(s["voice"]),
        voice_rate=float(s["voice_rate"]), video_aspect="9:16", video_source="pixabay", video_count=1,
        subtitle_enabled=True, subtitle_position="center",       # bottom gets covered by the Shorts UI
        font_name="BeVietnamPro-Bold.ttf", font_size=90, stroke_width=5,
        bgm_type="custom" if music else "none", bgm_file=str(music or ""), bgm_volume=float(s["music_volume"]))


def render(M, s, ds):
    """Make one Short with MPT and put it in Review. ds is the daily_shorts module (its helpers and folders)."""
    ask_llm = lambda prompt: ds.ask(M.llm, prompt)           # noqa: E731
    lessons = ds.build_lessons(ask_llm)
    topic = ds.pick_topic(M.llm, s, lessons)
    prompt = ds.stock_script_prompt(s, ds.lessons_block(lessons, "script"), ds.recent_openings())
    script = M.llm.generate_script(video_subject=topic, language=s["language"], video_script_prompt=prompt)
    if not script or script.startswith("Error"):
        raise RuntimeError(f"script failed: {script}")
    print("Topic:", topic)
    track = ds.choose_track(s, ds.usable_tracks(), ask_llm, topic, script, ds.recent_tracks())
    print("Music:", track or "none (voice only)")

    music = mpt_song(M, ds.SAFE_MUSIC / track) if track else None
    result = M.tm.start(str(uuid.uuid4()), params(M, s, topic, script, music))
    videos = (result or {}).get("videos") or []
    if not videos:
        raise RuntimeError("MoneyPrinterTurbo made no video")

    stem = f"{datetime.now():%Y%m%d-%H%M}-{ds.slugify(topic)}"
    work = ds.WORK / stem
    work.mkdir(parents=True, exist_ok=True)
    final = work / "final.mp4"
    shutil.copyfile(videos[0], final)
    try:                                                     # YouTube's -14 LUFS, like every other maker
        import sound
        loud = work / "loud.mp4"
        sound.normalize_video_audio(final, loud)
        loud.replace(final)
    except Exception as err:
        print(f"Loudness match skipped ({type(err).__name__}: {str(err)[:120]})")
    qa_report = ds.quality_checks(final, work)

    social = M.llm.generate_social_metadata(video_subject=topic, video_script=script,
                                            language=s["language"], platform="youtube_shorts")
    ds.REVIEW.mkdir(exist_ok=True)
    shutil.copyfile(final, ds.REVIEW / f"{stem}.mp4")
    (ds.REVIEW / f"{stem}.json").write_text(json.dumps({
        "topic": topic, "title": social.get("title") or topic, "description": social.get("caption", ""),
        "tags": social.get("hashtags", [])[:5], "music": track or "none", "motion": "off", "look": "mpt",
        "narration": {"engine": "mpt", "voice": mpt_voice(s["voice"])}, "visuals": {"mode": "mpt", "used": "MoneyPrinterTurbo"},
        "qa": qa_report, "credits": ["Footage: Pixabay"], "script": script,
        "rendered": datetime.now().isoformat(timespec="seconds"),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    with ds.HISTORY.open("a", encoding="utf-8") as f:
        f.write(topic + "\n")
    print(f"READY FOR REVIEW: {ds.REVIEW / (stem + '.mp4')}")
    return ds.REVIEW / f"{stem}.mp4"


def self_test():
    from types import SimpleNamespace as NS
    M = NS(VideoParams=lambda **kw: kw)
    s = {"language": "en-US", "voice": "en-US-AndrewNeural", "voice_rate": 1.1, "music_volume": 0.2}
    p = params(M, s, "t", "words")
    assert p["bgm_type"] == "none" and p["bgm_file"] == "" and p["video_aspect"] == "9:16" and p["video_source"] == "pixabay"
    p = params(M, s, "t", "words", "C:/m/track.mp3")
    assert p["bgm_type"] == "custom" and p["bgm_file"].endswith("track.mp3")     # never MPT's random songs
    assert params(M, {**s, "voice": "Charon"}, "t", "w")["voice_name"] == EDGE_FALLBACK and p["voice_name"] == s["voice"]
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        src = Path(t) / "track.mp3"
        src.write_bytes(b"x")
        got = mpt_song(NS(config=NS(root_dir=t)), src)
        assert got == Path(t) / "resource" / "songs" / "autopilot-track.mp3" and got.read_bytes() == b"x"
    print("mpt_maker self-test passed")


if __name__ == "__main__":
    self_test()
