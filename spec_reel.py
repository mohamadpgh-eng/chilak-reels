"""Card reel for EVERY post (news, prices, car intro, comparison...): branded card template
(logo, short title, real car photo, 2-4 animated fact cards, CTA).
Photo: our own photos/<slug>/ when the car matches exactly, else the post's photo (PHOTO), else Wikimedia Commons.
Exits 1 (so the workflow falls back to the kinetic-text reel) only when there's no Gemini key,
no photo at all, or fewer than 2 facts.
env: ID, TITLE, CAPTION, VOICE_TEXT, PHOTO, GEMINI_KEY, ELEVEN_KEY, VOICE_ID."""
import os, re, io, sys, json, base64, glob, wave, hashlib, subprocess, urllib.request, urllib.parse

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
 "subtitle": one short formal Persian line summarising the news (max 6 words),
 "en_tag": English make + model of the main car in capitals (e.g. "TOYOTA CAMRY"), or "" if the post is not about one car,
 "photo_query": English Wikimedia Commons search for a real photo of that exact car (e.g. "Toyota Camry XV70"), or a fitting generic one,
 "specs": 2-4 pairs [Persian label max 3 words, Persian value max 5 words] = the key facts/numbers taken ONLY from the post text (never invent numbers), ordered so the MOST important or surprising fact is LAST,
 "hook": an on-screen hook in FORMAL Persian, max 7 words, that makes viewers watch to the end and points to that last fact, e.g. "نکته‌ی آخر از همه مهم‌تر است" / "تا پایان ببینید؛ رقم آخر مهم است" / "مهم‌ترین بخش خبر در انتهاست" (no slang, no exclamation mark),
 "generic_query": 2-3 plain English words for a generic Wikimedia Commons photo of the story's subject, no country or place names (e.g. "trucks queue border", "container port cranes", "car carrier ship", "customs inspection cars"),
 "model_words": the model name word(s) in English that a photo file name must contain, e.g. "Camry" or "Land Cruiser", or "",
 "cta": short FORMAL Persian line inviting comments, max 7 words, e.g. "نظر شما چیست؟ در کامنت بنویسید"}}
All Persian text must be formal written Persian (رسمی), no slang, no exclamations, no words like «واو» or «وای»."""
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
CAR = (J.get("en_tag") or "").strip()
MODEL_WORDS = [w.lower() for w in (J.get("model_words") or "").split() if len(w) > 1]


def fetch_photo(url, path):
    from PIL import Image
    m = re.search(r"drive\.google\.com/.*?(?:id=|/d/)([\w-]{20,})", url)
    if m: url = f"https://drive.google.com/thumbnail?id={m.group(1)}&sz=w1600"   # Drive download links can return an HTML page
    im = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())).convert("RGB")
    if im.width < 500: raise ValueError("photo too small")
    im.save(path, quality=92); return path


def is_exact_car(path):
    """Gemini vision check: is this really a photo of exactly this car model? (unrelated photos are never used)"""
    from PIL import Image
    im = Image.open(path).convert("RGB"); im.thumbnail((768, 768)); buf = io.BytesIO(); im.save(buf, "JPEG", quality=85)
    q = (f"Is this a real photograph whose main subject is the exterior of a {CAR}? It must be this make and model name; any generation, "
         "facelift, year or trim of the same model is fine (a different model of the same brand = NO; a toy, drawing, 3D render, interior-only or engine-only photo = NO). "
         "Answer only YES or NO.")
    for model in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key=" + os.environ["GEMINI_KEY"],
                data=json.dumps({"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}},
                                                         {"text": q}]}], "generationConfig": {"temperature": 0}}).encode(),
                headers={"Content-Type": "application/json"})
            ans = json.loads(urllib.request.urlopen(req, timeout=60).read())["candidates"][0]["content"]["parts"][0]["text"]
            print("photo check", model, os.path.basename(path), ans.strip()[:20]); return ans.strip().upper().startswith("YES")
        except Exception as e:
            print("photo check failed", model, e)
    return None  # could not ask (quota / error)


def is_topic_photo(path):
    """news that is not about one car model: the photo must clearly fit the story (trucks, port, customs...), calm and neutral"""
    from PIL import Image
    im = Image.open(path).convert("RGB"); im.thumbnail((768, 768)); buf = io.BytesIO(); im.save(buf, "JPEG", quality=85)
    topic = f"{TITLE} — {J.get('subtitle', '')} ({J.get('photo_query', '')})"
    q = (f"News story: {topic}\nIs this a real, calm photograph whose main subject clearly fits this story (for example trucks for trucking news, "
         "a port or ship for shipping news, a customs area for customs news, cars for car-market news)? Answer NO for accidents, fire, smoke, "
         "explosions, war, weapons, soldiers, police, people or faces as the main subject, maps, charts, documents, text, logos, drawings, "
         "old black-and-white photos or anything unrelated. Answer only YES or NO.")
    for model in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key=" + os.environ["GEMINI_KEY"],
                data=json.dumps({"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}},
                                                         {"text": q}]}], "generationConfig": {"temperature": 0}}).encode(),
                headers={"Content-Type": "application/json"})
            ans = json.loads(urllib.request.urlopen(req, timeout=60).read())["candidates"][0]["content"]["parts"][0]["text"]
            print("topic photo check", model, os.path.basename(path), ans.strip()[:20]); return ans.strip().upper().startswith("YES")
        except Exception as e:
            print("topic photo check failed", model, e)
    return None


photo = None
if os.environ.get("USER_PHOTO", "").startswith("http"):  # photo the admin sent in Bale as a replacement: always used
    try: photo = fetch_photo(os.environ["USER_PHOTO"], f"{TMP}/{ID}_u.jpg")
    except Exception as e: print("spec: admin photo failed", e)
if not photo and J.get("slug") in slugs:  # our own photos of this exact car
    pics = sorted(glob.glob(f"photos/{J['slug']}/*.*"))
    photo = pics[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(pics)]
CHECK = is_exact_car if CAR else is_topic_photo   # one car -> exactly that model; general news -> a photo that fits the story
if not photo and os.environ.get("PHOTO", "").startswith("http"):  # the post's photo, only if it passes the check
    try:
        pp = fetch_photo(os.environ["PHOTO"], f"{TMP}/{ID}_p.jpg")
        ok = CHECK(pp)
        if ok or (ok is None and CAR): photo = pp   # car post: the bot already checked this photo when the post went out; keep it if vision is down
    except Exception as e: print("spec: post photo failed", e)
QUERIES = [J.get("photo_query") or ""] + ([] if CAR else [J.get("generic_query") or "", " ".join((J.get("generic_query") or "").split()[:2])])
for q in [q for i, q in enumerate(QUERIES) if q.strip() and q not in QUERIES[:i]]:  # Wikimedia Commons: file name must name the model + vision check
  if photo: break
  print("spec: commons search", q)
  if True:
    try:
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 40,
            "gsrsearch": f"{q} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1600})
        pages = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers=UA), timeout=60).read()).get("query", {}).get("pages", {}).values()
        tried = 0
        for p in sorted(pages, key=lambda p: p.get("index", 99)):
            if tried >= 6: break
            ii = (p.get("imageinfo") or [{}])[0]; title = p["title"].lower().replace("_", " ")
            lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")
            if ii.get("width", 0) < 1000 or ii.get("width", 0) < ii.get("height", 1) or not re.search(r"CC0|Public domain|CC BY", lic, re.I):
                continue
            if MODEL_WORDS and not all(w in title for w in MODEL_WORDS): continue
            if re.search(r"interior|engine|dashboard|badge|logo|emblem|seat|toy|diecast|lego|model car", title): continue
            try:
                tried += 1; pp = fetch_photo(ii.get("thumburl") or ii["url"], f"{TMP}/{ID}_c{tried}.jpg")
                ok = CHECK(pp)
                if ok or (ok is None and CAR and MODEL_WORDS): photo = pp; break   # vision down: file name already names the exact model
            except Exception as e: print("spec: commons photo failed", e)
    except Exception as e:
        print("spec: commons search failed", e)
if photo and CAR:  # remove the photo's background -> car alone on the white card (like the website)
    try:
        from PIL import Image
        from rembg import remove, new_session
        src_im = Image.open(photo).convert("RGB")
        cut = remove(src_im, session=new_session("isnet-general-use")).convert("RGBA")
        bb = cut.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
        cover = 0 if not bb else (bb[2] - bb[0]) * (bb[3] - bb[1]) / (cut.width * cut.height)
        if 0.06 < cover < 0.9:
            cut = cut.crop(bb); photo = f"{TMP}/{ID}_cut.png"; cut.save(photo)
        else: print("cutout rejected, cover", round(cover, 2))
    except Exception as e:
        print("cutout failed, keeping full photo", e)
print("photo:", photo or "none (branded card without photo)")

# ---- narration: formal voice text from the bot (VOICE_TEXT), else the post text without source / ads / bio lines ----
ONES = ["", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده"]
TENS = ["", "", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود"]
HUNDS = ["", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد"]
def words3(n):
    out = []
    if n >= 100: out.append(HUNDS[n // 100]); n %= 100
    if n >= 20: out.append(TENS[n // 10]); n %= 10
    if n: out.append(ONES[n])
    return " و ".join(out)
def fa_words(n):
    if n == 0: return "صفر"
    out = []
    for size, name in ((10 ** 12, "هزار میلیارد"), (10 ** 9, "میلیارد"), (10 ** 6, "میلیون"), (1000, "هزار"), (1, "")):
        if n >= size:
            k, n = divmod(n, size); out.append((words3(k) + " " + name).strip() if not (size == 1000 and k == 1) else "هزار")
    return " و ".join(out)
def say_numbers(t):  # 9500 -> نه هزار و پانصد (the voice misreads digits), 2.5 -> دو ممیز پنج, 20% -> بیست درصد
    t = t.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    t = re.sub(r"(?<=\d)[,٬،](?=\d{3}\b)", "", t)
    t = re.sub(r"(\d+)[.٫/](\d+)", lambda m: fa_words(int(m.group(1))) + " ممیز " + fa_words(int(m.group(2))), t)
    t = re.sub(r"\d+", lambda m: fa_words(int(m.group())) if len(m.group()) <= 15 else m.group(), t)
    return t.replace("٪", " درصد").replace("%", " درصد")
VT = os.environ.get("VOICE_TEXT", "").strip()
if VT:
    src = VT
else:
    lines = []
    for l in re.sub("<[^>]+>", "", os.environ.get("CAPTION", "")).split("\n"):
        l = l.strip()
        if not l or re.search(r"منبع|لینک|بیو|مشاوره|تلگرام|روبیکا|ربات|کامنت|نظرت|سؤال واردات|سوال واردات|@|#|https?://", l): continue
        lines.append(l if re.search(r"[.؟?!؛:]$", l) else l + ".")   # each line its own sentence -> correct pauses
    src = " ".join(lines)
src = re.sub(r"https?://\S+|[@#]\S+", " ", src)
src = re.sub(r"[^\u0600-\u06FF\u200c0-9A-Za-z.,،؛:؟?!()«»%٪\-\s]", " ", src)   # emojis / symbols out
src = re.sub(r"\s+", " ", src).replace("!", ".").strip()
sents, n = [], 0
for snt in re.split(r"(?<=[.؟?؛])\s+", src):
    k = len(snt.split())
    if k < 2: continue
    if n + k > (130 if VT else 75) and sents: break
    sents.append(snt.strip()); n += k
body = " ".join(sents) or (J.get("title", "") + " " + J.get("title_accent", ""))
parts = [body] if "چیلک پرواز" in body else [body, OUTRO]
TEXT = say_numbers(" ".join(p.strip().rstrip(".") + "." for p in parts if p.strip()))
print("narration:", TEXT)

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
# cards appear one by one across the narration; CTA near the end
span = max(3.0, (VD or DUR - 3) * 0.75)
row_times = [1.6 + i * span / len(specs) for i in range(len(specs))]
cta_time = max(row_times[-1] + 0.8, (VD or DUR) - 4)

tracks = sorted(glob.glob("music/*.m4a"))
data = {"photo": photo or "", "logo": "assets/logo-brand.png", "fontdir": "fonts",
        "label": J.get("label") or "مجله واردات خودرو", "title": J.get("title", ""), "title_accent": J.get("title_accent", ""),
        "subtitle": J.get("subtitle", ""), "en_tag": J.get("en_tag", "")[:40], "specs": specs, "highlight": len(specs) - 1,
        "hook": re.sub(r"[!！]+", "", J.get("hook") or "نکته‌ی آخر از همه مهم‌تر است")[:60],
        "cta": J.get("cta") or "نظر شما چیست؟ در کامنت بنویسید", "duration": DUR, "row_times": row_times, "cta_time": cta_time,
        "char": ["assets/char/00.png", "assets/char/01.png"], "cover": f"{OUT}/{ID}.jpg"}
if ok: data["voice"] = voice
if tracks: data["music"] = tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)]
json.dump(data, open(f"{TMP}/spec.json", "w"), ensure_ascii=False)
subprocess.run([sys.executable, "spec_card.py", f"{TMP}/spec.json", f"{OUT}/{ID}.mp4"], check=True)
open("/tmp/cover_ms", "w").write(str(int((DUR - 1) * 1000)))
open(f"{OUT}/{ID}_credits.txt", "w").write("📷 Chilak Parvaz" if J.get("slug") in slugs else "")
print("card reel done", f"{DUR:.1f}s", J.get("slug") or photo)
