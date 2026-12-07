"""Free Persian TTS (Microsoft Edge neural voices, no key).
say(text, mp3_path) -> list of (start_seconds, word) or None on failure."""
import asyncio, os

EDGE_VOICE = os.environ.get("EDGE_VOICE", "").strip() or "fa-IR-FaridNeural"
EDGE_RATE = os.environ.get("EDGE_RATE", "").strip() or "+5%"


async def _run(text, path):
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
    for _ in range(3):
        try:
            w = asyncio.run(_run(text, path))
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
