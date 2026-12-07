"""Free Persian TTS. Order: Google Gemini TTS (GEMINI_KEY, free tier) -> Microsoft Edge voices (no key).
say(text, mp3_path) -> list of (start_seconds, word) ([] = no timing) or None on failure."""
import asyncio, base64, json, os, subprocess, urllib.request

EDGE_VOICE = os.environ.get("EDGE_VOICE", "").strip() or "fa-IR-FaridNeural"
EDGE_RATE = os.environ.get("EDGE_RATE", "").strip() or "+5%"
GEMINI_VOICE = os.environ.get("GEMINI_VOICE", "").strip() or "Charon"
GEMINI_STYLE = ("Read this aloud in fluent native Persian (Farsi) with a natural Tehrani accent, "
                "like an energetic, warm Iranian car-news presenter. The brand name «چیلَک» is pronounced "
                "Chi-LAK (rhymes with 'falak'), never 'Chilek'. Read only the text:\n")
FIX = {"چیلک": "چیلَک"}  # pronunciation hints for TTS only (on-screen text unchanged)


def gemini(text, path):
    key = os.environ.get("GEMINI_KEY", "").strip()
    if not key: return False
    for a, b in FIX.items(): text = text.replace(a, b)
    body = json.dumps({
        "contents": [{"parts": [{"text": GEMINI_STYLE + text}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEMINI_VOICE}}}},
    }).encode()
    import time
    for model in [m for _ in range(4) for m in ("gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts")]:
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                data=body, headers={"x-goog-api-key": key, "Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=300).read())
            pcm = base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            open(path + ".pcm", "wb").write(pcm)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
                            "-i", path + ".pcm", "-b:a", "128k", path], check=True)
            os.remove(path + ".pcm")
            print("voice ok: gemini", model, GEMINI_VOICE); return True
        except Exception as e:
            print("gemini voice failed", model, e); time.sleep(20)
    return False


async def _edge(text, path):
    import edge_tts
    try:
        com = edge_tts.Communicate(text, EDGE_VOICE, rate=EDGE_RATE, boundary="WordBoundary")
    except TypeError:  # older edge-tts: word boundaries are the default
        com = edge_tts.Communicate(text, EDGE_VOICE, rate=EDGE_RATE)
    words = []
    with open(path, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, ch["text"]))
    return words


def say(text, path):
    if gemini(text, path): return []
    for _ in range(3):
        try:
            w = asyncio.run(_edge(text, path))
            if os.path.getsize(path) > 1000:
                print("voice ok: edge", EDGE_VOICE, len(w), "words")
                return w
        except Exception as e:
            print("edge voice failed", e)
    return None


def char_starts(text, words):
    """Map Edge word offsets onto per-character start times for TEXT."""
    if not words: return None
    starts, pos, last = [0.0] * len(text), 0, 0.0
    for t, wd in words:
        i = text.find(wd, pos)
        if i < 0: continue
        for k in range(pos, i + len(wd)): starts[k] = t if k >= i else last
        pos, last = i + len(wd), t
    for k in range(pos, len(text)): starts[k] = last
    return starts
