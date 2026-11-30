"""Premium voices behind one small API (voices only: nothing here makes pictures or video). Standard library only
(urllib), so narrate.py and lf_voice.py (which run in .venv-audio) can import it as well as the main engine.

Providers and where their keys come from (environment first, then MoneyPrinterTurbo's config.toml [app] table):
    gemini       GEMINI_API_KEY       / gemini_api_key         Gemini TTS voices (work on the free tier)
    elevenlabs   ELEVENLABS_API_KEY   / elevenlabs_api_key     voices with word timing
    minimax      MINIMAX_API_KEY      / minimax_api_key        voices (speech-02-hd)"""

import base64
import json
import os
import re
import struct
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = "shorts-autopilot/1.0 (+https://github.com)"

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
ELEVEN_BASE = "https://api.elevenlabs.io/v1"
MINIMAX_BASE = "https://api.minimax.io/v1"

GEMINI_TTS = "gemini-2.5-flash-preview-tts"        # takes a spoken-style instruction; the 3.x TTS models read it aloud
ELEVEN_MODEL = "eleven_multilingual_v2"
MINIMAX_MODEL = "speech-02-hd"

# Gemini's prebuilt voices, with Google's one-word character for each: pick by ear with --audition
GEMINI_VOICES = {"Charon": "informative, deep", "Algenib": "gravelly", "Orus": "firm", "Gacrux": "mature", "Enceladus": "breathy",
                 "Sulafat": "warm", "Iapetus": "clear", "Schedar": "even", "Sadaltager": "knowledgeable", "Rasalgethi": "informative",
                 "Kore": "firm", "Aoede": "breezy", "Leda": "youthful", "Zephyr": "bright", "Puck": "upbeat", "Fenrir": "excitable",
                 "Callirrhoe": "easy-going", "Autonoe": "bright", "Umbriel": "easy-going", "Algieba": "smooth", "Despina": "smooth",
                 "Erinome": "clear", "Laomedeia": "upbeat", "Achernar": "soft", "Alnilam": "firm", "Pulcherrima": "forward",
                 "Achird": "friendly", "Zubenelgenubi": "casual", "Vindemiatrix": "gentle", "Sadachbia": "lively"}
# ElevenLabs premade voices (name -> voice id) and MiniMax system voices, so a name can be typed in Settings
ELEVEN_VOICES = {"George": "JBFqnCBsd6RMkjVDRZzb", "Daniel": "onwK4e9ZLuTAKqWW03F9", "Brian": "nPczCjzI2devNBz1zQrb",
                 "Adam": "pNInz6obpnxaLZgGdU7j", "Liam": "TX3LPaxmHKxFdv7VOQHJ", "Charlie": "IKne3meq5aSn9XLyUdCD",
                 "Rachel": "21m00Tcm4TlvDq8ikWAM", "Bella": "EXAVITQu4vr4xnSDxMaL", "Sarah": "EXAVITQu4vr4xnSDxMaL",
                 "Matilda": "XrExE9yKIg1WjnnlVkGX"}
MINIMAX_VOICES = ["English_expressive_narrator", "English_Trustworthy_Man", "English_magnetic_voiced_man", "English_Graceful_Lady",
                  "English_CalmWoman", "English_Gentle-voiced_man", "English_Deep-VoicedGentleman", "English_Wiselady",
                  "English_CaptivatingStoryteller", "English_Persuasive_Man"]


class GenError(RuntimeError):
    """A provider said no (bad key, no credits, a hard quota): the caller should try the next provider, not again."""

    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


# ---- Keys and config --------------------------------------------------------------------------------

def mpt_dir():
    env = HERE / "env.bat"
    if env.exists():
        m = re.search(r'^\s*set\s+"?MPT_DIR\s*=\s*([^"\r\n]+)', env.read_text(encoding="utf-8", errors="replace"), re.M | re.I)
        if m and m.group(1).strip():
            return Path(m.group(1).strip())
    return Path(os.environ.get("MPT_DIR", r"D:\MPT"))


_CONFIG = {}


def mpt_app_config():
    """MoneyPrinterTurbo's [app] table (where the Setup tab saves keys), read once per process."""
    if "app" not in _CONFIG:
        app = {}
        try:
            import tomllib
            app = tomllib.loads((mpt_dir() / "config.toml").read_text(encoding="utf-8")).get("app", {})
        except Exception:
            pass
        _CONFIG["app"] = app
    return _CONFIG["app"]


KEY_SOURCES = {"gemini": (("GEMINI_API_KEY", "GOOGLE_API_KEY"), ("gemini_api_key",)),
               "elevenlabs": (("ELEVENLABS_API_KEY", "ELEVEN_API_KEY"), ("elevenlabs_api_key",)),
               "minimax": (("MINIMAX_API_KEY",), ("minimax_api_key",))}


def key_for(provider):
    """The API key for a provider, or ''."""
    envs, keys = KEY_SOURCES[provider]
    for name in envs:
        if os.environ.get(name, "").strip():
            return os.environ[name].strip()
    app = mpt_app_config()
    for k in keys:
        v = app.get(k)
        if isinstance(v, list):
            v = v[0] if v else ""
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def has(provider):
    return bool(key_for(provider))


# ---- HTTP -------------------------------------------------------------------------------------------

def http(method, url, headers=None, data=None, timeout=120, retries=3, retry_on=(429, 500, 502, 503, 504)):
    """(status, body bytes, headers). Retries transient failures with backoff; raises GenError on a final 4xx/5xx."""
    last = None
    tries = max(retries, 6) if 429 in retry_on else retries         # a rate limit is worth waiting out a few times
    for attempt in range(tries):
        req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": UA, **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as err:
            body = err.read()
            text = body[:1200].decode("utf-8", "replace")
            if err.code == 429 and ("limit: 0" in text or "INSUFFICIENT" in text.upper() or "PerDay" in text or "per day" in text):
                raise GenError(f"HTTP 429: {text[:200]}", 429)      # a hard quota: waiting changes nothing
            can_retry = err.code in retry_on and attempt < (tries if err.code == 429 else retries) - 1
            if can_retry:
                wait = _retry_after(text, err.headers) or (6.0 * (attempt + 1) if err.code == 429 else 2.0 * (attempt + 1))
                time.sleep(min(wait, 75))
                last = GenError(f"HTTP {err.code}: {text[:200]}", err.code)
                continue
            raise GenError(f"HTTP {err.code}: {text[:300]}", err.code)
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            last = GenError(f"{type(err).__name__}: {err}")
            if attempt < retries - 1:
                time.sleep(2.0 * (attempt + 1))
    raise last or GenError("request failed")


def _retry_after(text, headers):
    """Seconds a service asked us to wait: 'Retry after Ns', Gemini's retryDelay / 'retry in N.Ns', or Retry-After."""
    m = re.search(r"[Rr]etry after (\d+)s|retryDelay\"?\s*:\s*\"?(\d+)|retry in (\d+(?:\.\d+)?)s", text)
    if m:
        return float(next(g for g in m.groups() if g)) + 1
    try:
        return float(headers.get("Retry-After", "")) if headers else None
    except (TypeError, ValueError):
        return None


def post_json(url, body, headers=None, timeout=120, retries=3):
    status, data, _ = http("POST", url, {"Content-Type": "application/json", **(headers or {})},
                           json.dumps(body).encode("utf-8"), timeout, retries)
    return json.loads(data.decode("utf-8"))


# ---- Gemini voices ----------------------------------------------------------------------------------

def gemini_headers():
    key = key_for("gemini")
    if not key:
        raise GenError("no Gemini key (GEMINI_API_KEY, or the Setup tab)")
    return {"x-goog-api-key": key}


def gemini_generate(model, body, timeout=180):
    return post_json(f"{GEMINI_BASE}/models/{model}:generateContent", body, gemini_headers(), timeout=timeout, retries=2)


def _inline_part(reply, prefix):
    for cand in reply.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            data = part.get("inlineData")
            if data and str(data.get("mimeType", "")).startswith(prefix):
                return base64.b64decode(data["data"]), data["mimeType"]
    reason = (reply.get("candidates") or [{}])[0].get("finishReason") or reply.get("promptFeedback", {}).get("blockReason")
    raise GenError(f"Gemini returned no {prefix} ({reason or 'empty reply'})")


def wav_bytes(pcm, rate=24000, channels=1, width=2):
    """A WAV file around raw 16-bit PCM."""
    n = len(pcm)
    header = b"RIFF" + struct.pack("<I", 36 + n) + b"WAVE" + b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, rate,
                                                                                    rate * channels * width, channels * width, 8 * width)
    return header + b"data" + struct.pack("<I", n) + pcm


def gemini_tts(text, dest, voice="Charon", style="", model=GEMINI_TTS):
    """One passage in a Gemini voice -> a WAV file (24 kHz mono). `style` is a plain-language delivery note; the 2.5
    TTS models follow it, the 3.x TTS models would read it aloud, so it is only sent to models that take it."""
    takes_style = model.startswith("gemini-2.5")
    prompt = f"{style.strip()}\n\n{text}" if style and takes_style else text
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    data, mime = _inline_part(gemini_generate(model, body, timeout=120), "audio/")
    if data[:4] != b"RIFF":
        rate = int((re.search(r"rate=(\d+)", mime) or [None, 24000])[1])
        data = wav_bytes(data, rate)
    Path(dest).write_bytes(data)
    return Path(dest)


# ---- ElevenLabs and MiniMax voices -------------------------------------------------------------------

def elevenlabs_tts(text, dest, voice="George", model=ELEVEN_MODEL, rate=1.0, style=0.3, stability=0.5):
    """One passage -> mp3 plus [(word, start, end)] from the character alignment (None if the API gave none)."""
    key = key_for("elevenlabs")
    if not key:
        raise GenError("no ElevenLabs key (ELEVENLABS_API_KEY, or the Setup tab)")
    voice_id = ELEVEN_VOICES.get(voice, voice)
    body = {"text": text, "model_id": model,
            "voice_settings": {"stability": stability, "similarity_boost": 0.8, "style": style, "use_speaker_boost": True,
                               "speed": max(0.7, min(1.2, float(rate)))}}
    headers = {"xi-api-key": key}
    try:
        res = post_json(f"{ELEVEN_BASE}/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128", body, headers, 180, 2)
        audio, align = base64.b64decode(res["audio_base64"]), res.get("alignment") or {}
        words = _words_from_chars(align.get("characters") or [], align.get("character_start_times_seconds") or [],
                                  align.get("character_end_times_seconds") or [])
    except (GenError, KeyError):
        _, audio, _ = http("POST", f"{ELEVEN_BASE}/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                           {"Content-Type": "application/json", **headers}, json.dumps(body).encode(), 180, 2)
        words = None
    Path(dest).write_bytes(audio)
    return Path(dest), words


def _words_from_chars(chars, starts, ends):
    words, cur, s0, e0 = [], "", None, None
    for ch, a, b in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                words.append((cur, s0, e0))
            cur, s0 = "", None
            continue
        cur += ch
        s0 = a if s0 is None else s0
        e0 = b
    if cur:
        words.append((cur, s0, e0))
    return words or None


def minimax_tts(text, dest, voice="English_expressive_narrator", model=MINIMAX_MODEL, rate=1.0, emotion=""):
    """One passage -> mp3 from MiniMax's speech model (not run on this account yet)."""
    key = key_for("minimax")
    if not key:
        raise GenError("no MiniMax key (MINIMAX_API_KEY, or the Setup tab)")
    group = os.environ.get("MINIMAX_GROUP_ID") or str(mpt_app_config().get("minimax_group_id") or "")
    url = f"{MINIMAX_BASE}/t2a_v2" + (f"?GroupId={group}" if group else "")
    voice_setting = {"voice_id": voice, "speed": max(0.5, min(2.0, float(rate))), "vol": 1.0, "pitch": 0}
    if emotion:
        voice_setting["emotion"] = emotion
    body = {"model": model, "text": text, "stream": False, "voice_setting": voice_setting,
            "audio_setting": {"sample_rate": 32000, "bitrate": 128000, "format": "mp3", "channel": 1}}
    res = post_json(url, body, {"Authorization": f"Bearer {key}"}, 180, 2)
    status = (res.get("base_resp") or {}).get("status_code", 0)
    if status:
        raise GenError(f"MiniMax: {(res.get('base_resp') or {}).get('status_msg', status)}")
    hexed = (res.get("data") or {}).get("audio") or ""
    if not hexed:
        raise GenError("MiniMax returned no audio")
    Path(dest).write_bytes(bytes.fromhex(hexed))
    return Path(dest)


def status():
    """Which premium voices have a key, for the Setup page and --doctor: {provider: 'key set' | 'no key'}."""
    return {p: "key set" if has(p) else "no key" for p in ("gemini", "elevenlabs", "minimax")}
