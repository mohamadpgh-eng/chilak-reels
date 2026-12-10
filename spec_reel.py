"""Spec-card reel (car intro / comparison / history posts) using OUR photos from photos/<slug>/.
Exits 1 (so the workflow falls back to the normal reel) when the post isn't a car-spec topic,
no photo folder matches the car, or fewer than 2 facts are in the caption.
env: ID, TITLE, CAPTION, VOICE_TEXT, GEMINI_KEY, ELEVEN_KEY, VOICE_ID."""
import os, re, sys, json, glob, wave, hashlib, subprocess, urllib.request

ID = os.environ["ID"]; OUT = "docs/r"; TMP = "/tmp"; os.makedirs(OUT, exist_ok=True)
TITLE = os.environ.get("TITLE", ""); CAPTION = re.sub("<[^>]+>", "", os.environ.get("CAPTION", ""))
VOICE_ID = os.environ.get("VOICE_ID", "").strip() or "zfBanOXcD2coG8ktbXsn"
OUTRO = "همیشه چیلک پرواز؛ واردکننده‌ی انواع برندهای خودروهای اروپایی، ژاپنی و چینی"
slugs = sorted(os.path.basename(p) for p in glob.glob("photos/*") if glob.glob(p + "/*.*"))
if not slugs or not os.environ.get("GEMINI_KEY"):
    print("spec: no photos or no Gemini key"); sys.exit(1)
if not re.search(r"معرفی|مقایسه|تاریخچه|نسل|مشخصات|موتور|قدرت|اسب", TITLE + CAPTION):
    print("spec: not a car-spec topic"); sys.exit(1)

PROMPT = f"""You prepare a Persian Instagram reel card for a car-import page.
Post title: {TITLE}
Post text: {CAPTION[:2500]}
Available photo folders (car model slugs): {", ".join(slugs)}

Return ONLY JSON:
{{"slug": the folder that is EXACTLY the car model this post is about, or "" if none matches exactly (a different model/generation = ""),
 "label": 2-3 Persian words like "معرفی خودرو" / "مقایسه" / "تاریخچه",
 "title": short Persian model name WITHOUT the last word/number, e.g. "تویوتا لندکروزر",
 "title_accent": the last word or number, e.g. "۳۰۰",
 "subtitle": one short Persian hook line (max 6 words),
 "en_tag": English model name in capitals,
 "specs": 2-4 pairs [Persian label, Persian value] taken ONLY from facts written in the post text (never invent numbers),
 "voice_intro": one short spoken Persian hook sentence (max 12 words),
 "voice_specs": one short spoken Persian sentence per spec, same order,
 "cta": short Persian question inviting comments, max 7 words, ending with "کامنت کن"}}"""
J = None
for model in ("gemini-3.8-flash", "gemini-flash-latest", "gemini-flash-lite-latest"):
    try:
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key=" + os.environ["GEMINI_KEY"],
            data=json.dumps({"contents": [{"parts": [{"text": PROMPT}]}],
                             "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3}}).encode(),
            headers={"Content-Type": "application/json"})
        J = json.loads(json.loads(urllib.request.urlopen(req, timeout=90).read())["candidates"][0]["content"]["parts"][0]["text"])
        print("gemini ok", model); break
    except Exception as e:
        print("spec: gemini failed", model, e, getattr(e, "read", lambda: b"")()[:200])
if not J: sys.exit(1)
print("spec plan:", json.dumps(J, ensure_ascii=False)[:600])
specs = [s for s in J.get("specs", []) if isinstance(s, list) and len(s) == 2][:4]
if J.get("slug") not in slugs or len(specs) < 2:
    print("spec: no exact photo folder or too few facts"); sys.exit(1)
vs = (J.get("voice_specs") or [])[:len(specs)]
while len(vs) < len(specs): vs.append(f"{specs[len(vs)][0]}: {specs[len(vs)][1]}")
parts = [J.get("voice_intro") or J["title"] + " " + J["title_accent"]] + vs + [J.get("cta", "").replace("کامنت کن", "کامنت کن."), OUTRO]
TEXT = " ".join(p.strip().rstrip(".") + "." for p in parts if p.strip())

# ---- voice (ElevenLabs, free fallback) ----
voice = f"{TMP}/{ID}_spec.mp3"; ok = False
if os.environ.get("ELEVEN_KEY"):
    for model in ("eleven_v3", "eleven_multilingual_v2"):
        try:
            r = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128",
                                       data=json.dumps({"text": TEXT.replace("چیلک پرواز", "چیلَک، پرواز").replace("چیلک", "چیلَک"), "model_id": model}).encode(),
                                       headers={"xi-api-key": os.environ["ELEVEN_KEY"], "Content-Type": "application/json", "Accept": "audio/mpeg"})
            open(voice, "wb").write(urllib.request.urlopen(r, timeout=180).read()); ok = True; print("voice ok", model); break
        except Exception as e:
            print("voice failed", model, e)
if not ok:
    try:
        from free_tts import say
        say(TEXT, voice); ok = os.path.exists(voice)
    except Exception as e:
        print("free voice failed", e)
VD = 0
if ok:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", voice, "-ac", "1", "-ar", "16000", f"{TMP}/sv.wav"], check=True)
    with wave.open(f"{TMP}/sv.wav") as w: VD = w.getnframes() / w.getframerate()
DUR = max(12, VD + 1.5)
# card timing ~ proportional to where each part starts in the spoken text
L = [len(p) for p in parts]; tot = sum(L); acc, starts = 0, []
for n in L: starts.append(acc / tot * (VD or DUR - 3)); acc += n
row_times = [max(1.6 + i * 0.45, starts[1 + i]) for i in range(len(specs))]
cta_time = max(row_times[-1] + 0.6, starts[1 + len(specs)])

pics = sorted(glob.glob(f"photos/{J['slug']}/*.*"))
photo = pics[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(pics)]
tracks = sorted(glob.glob("music/*.m4a"))
data = {"photo": photo, "logo": "assets/logo-brand.png", "fontdir": "fonts",
        "label": J.get("label") or "معرفی خودرو", "title": J["title"], "title_accent": J.get("title_accent", ""),
        "subtitle": J.get("subtitle", ""), "en_tag": J.get("en_tag", "")[:40], "specs": specs, "highlight": 0,
        "cta": J.get("cta") or "نظرت چیه؟ کامنت کن", "duration": DUR, "row_times": row_times, "cta_time": cta_time,
        "char": ["assets/char/00.png", "assets/char/01.png"], "cover": f"{OUT}/{ID}.jpg"}
if ok: data["voice"] = voice
if tracks: data["music"] = tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)]
json.dump(data, open(f"{TMP}/spec.json", "w"), ensure_ascii=False)
subprocess.run([sys.executable, "spec_card.py", f"{TMP}/spec.json", f"{OUT}/{ID}.mp4"], check=True)
open("/tmp/cover_ms", "w").write(str(int((DUR - 1) * 1000)))
open(f"{OUT}/{ID}_credits.txt", "w").write("📷 Chilak Parvaz")
print("spec reel done", f"{DUR:.1f}s", J["slug"])
