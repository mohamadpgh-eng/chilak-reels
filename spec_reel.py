"""Card reel for EVERY post (news, prices, car intro, comparison...): branded card template
(logo, short title, real car photo, 2-4 animated fact cards, CTA).
Photo: our own photos/<slug>/ when the car matches exactly, else the post's photo (PHOTO), else Wikimedia Commons.
Exits 1 (so the workflow falls back to the kinetic-text reel) only when there's no Gemini key,
no photo at all, or fewer than 2 facts.
env: ID, TITLE, CAPTION, VOICE_TEXT, PHOTO, GEMINI_KEY, ELEVEN_KEY, VOICE_ID."""
import os, re, io, sys, json, glob, wave, hashlib, subprocess, urllib.request, urllib.parse

ID = os.environ["ID"]; OUT = "docs/r"; TMP = "/tmp"; os.makedirs(OUT, exist_ok=True)
TITLE = os.environ.get("TITLE", ""); CAPTION = re.sub("<[^>]+>", "", os.environ.get("CAPTION", ""))
VOICE_ID = os.environ.get("VOICE_ID", "").strip() or "zfBanOXcD2coG8ktbXsn"
OUTRO = "همیشه چیلک پرواز؛ واردکننده‌ی انواع برندهای خودروهای اروپایی، ژاپنی و چینی"
slugs = sorted(os.path.basename(p) for p in glob.glob("photos/*") if glob.glob(p + "/*.*"))
if not os.environ.get("GEMINI_KEY"):
    print("spec: no Gemini key"); sys.exit(1)

PROMPT = f"""You prepare a Persian Instagram reel card for a car-import page.
Post title: {TITLE}
Post text: {CAPTION[:2500]}
Available photo folders (car model slugs): {", ".join(slugs) or "(none)"}

The post may be car news, import rules, prices, a car intro or a comparison. Return ONLY JSON:
{{"slug": the folder that is EXACTLY the car model this post is about, or "" if none matches exactly (a different model/generation = ""),
 "label": 2-3 Persian words for the post type, e.g. "خبر واردات" / "قیمت روز" / "معرفی خودرو" / "مقایسه" / "قانون جدید",
 "title": the card headline in Persian, max 3 short words, WITHOUT its last word, e.g. "تویوتا لندکروزر" or "تعرفه واردات",
 "title_accent": the last word or number of the headline (shown in red), e.g. "۳۰۰" or "خودرو",
 "subtitle": one short Persian hook line (max 6 words),
 "en_tag": English make + model of the main car in capitals (e.g. "TOYOTA CAMRY"), or "" if the post is not about one car,
 "photo_query": English Wikimedia Commons search for a real photo of that exact car (e.g. "Toyota Camry XV70"), or a fitting generic one,
 "specs": 2-4 pairs [Persian label max 3 words, Persian value max 5 words] = the key facts/numbers taken ONLY from the post text (never invent numbers),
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
if len(specs) < 2:
    print("spec: too few facts"); sys.exit(1)
UA = {"User-Agent": "ChilakReels/1.0 (https://github.com/mohamadpgh-eng/chilak-reels)"}


def fetch_photo(url, path):
    from PIL import Image
    im = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())).convert("RGB")
    if im.width < 500: raise ValueError("photo too small")
    im.save(path, quality=92); return path


photo = None
if J.get("slug") in slugs:  # our own photos of this exact car
    pics = sorted(glob.glob(f"photos/{J['slug']}/*.*"))
    photo = pics[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(pics)]
if not photo and os.environ.get("PHOTO", "").startswith("http"):  # the post's own (relevant) photo
    try: photo = fetch_photo(os.environ["PHOTO"], f"{TMP}/{ID}_p.jpg")
    except Exception as e: print("spec: post photo failed", e)
if not photo and J.get("photo_query"):  # Wikimedia Commons, free licences, landscape
    try:
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 30,
            "gsrsearch": f"{J['photo_query']} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1600})
        pages = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers=UA), timeout=60).read())["query"]["pages"].values()
        for p in sorted(pages, key=lambda p: p.get("index", 99)):
            ii = (p.get("imageinfo") or [{}])[0]
            lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")
            if ii.get("width", 0) < 1000 or ii.get("width", 0) < ii.get("height", 1) or not re.search(r"CC0|Public domain|CC BY", lic, re.I):
                continue
            if re.search(r"interior|engine|dashboard|badge|logo|emblem|seat|toy|diecast|lego", p["title"], re.I): continue
            try: photo = fetch_photo(ii.get("thumburl") or ii["url"], f"{TMP}/{ID}_p.jpg"); break
            except Exception as e: print("spec: commons photo failed", e)
    except Exception as e:
        print("spec: commons search failed", e)
if not photo:
    print("spec: no photo"); sys.exit(1)
vs = (J.get("voice_specs") or [])[:len(specs)]
while len(vs) < len(specs): vs.append(f"{specs[len(vs)][0]}: {specs[len(vs)][1]}")
parts = [J.get("voice_intro") or J.get("title", "") + " " + J.get("title_accent", "")] + vs + [J.get("cta", "").replace("کامنت کن", "کامنت کن."), OUTRO]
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

tracks = sorted(glob.glob("music/*.m4a"))
data = {"photo": photo, "logo": "assets/logo-brand.png", "fontdir": "fonts",
        "label": J.get("label") or "مجله واردات خودرو", "title": J.get("title", ""), "title_accent": J.get("title_accent", ""),
        "subtitle": J.get("subtitle", ""), "en_tag": J.get("en_tag", "")[:40], "specs": specs, "highlight": 0,
        "cta": J.get("cta") or "نظرت چیه؟ کامنت کن", "duration": DUR, "row_times": row_times, "cta_time": cta_time,
        "char": ["assets/char/00.png", "assets/char/01.png"], "cover": f"{OUT}/{ID}.jpg"}
if ok: data["voice"] = voice
if tracks: data["music"] = tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)]
json.dump(data, open(f"{TMP}/spec.json", "w"), ensure_ascii=False)
subprocess.run([sys.executable, "spec_card.py", f"{TMP}/spec.json", f"{OUT}/{ID}.mp4"], check=True)
open("/tmp/cover_ms", "w").write(str(int((DUR - 1) * 1000)))
open(f"{OUT}/{ID}_credits.txt", "w").write("📷 Chilak Parvaz" if J.get("slug") in slugs else "")
print("card reel done", f"{DUR:.1f}s", J.get("slug") or photo)
