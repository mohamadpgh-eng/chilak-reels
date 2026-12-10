"""Chilak Parvaz HOOK reel (20-30s): real photos of the exact model, hook from second 0,
punch zoom, photo change every ~2s with whoosh, voice-synced subtitles, brand only at the end.
env: ID, VOICE_TEXT (narration, starts with the hook), HOOK (big on-screen hook text),
     QUERY (Wikimedia Commons search, e.g. "Toyota Land Cruiser"), MUST (words a photo title must contain, e.g. "Land Cruiser"),
     PHOTOS (optional, '|' separated image URLs instead of searching), ELEVEN_KEY, VOICE_ID, VOICE_FILE (local test)."""
import os, re, io, json, math, base64, random, glob, hashlib, subprocess, urllib.request, urllib.parse, wave
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

W, H, FPS = 1080, 1920, 30
ID = os.environ["ID"]
TEXT = re.sub(r"\s+", " ", os.environ.get("VOICE_TEXT", "")).strip()
HOOK = os.environ.get("HOOK", "").strip() or re.split(r"(?<=[؟?!])\s", TEXT)[0]
ASK = "نظر تو چیه؟ تو کامنتا برامون بنویس."  # comment question instead of asking for likes
if TEXT and ASK not in TEXT:
    _k = TEXT.find("همیشه چیلک")
    TEXT = (TEXT[:_k] + ASK + " " + TEXT[_k:]) if _k > 0 else (TEXT + " " + ASK)
QUERY = os.environ.get("QUERY", "").strip()
if not QUERY and os.environ.get("STYLE", "").strip() == "toy" and os.environ.get("GEMINI_KEY"):
    try:  # English make/model for the image prompt, from the Persian title/narration
        _q = ("From this Persian car news/story, return ONLY the main car's English make, model and generation/year "
              "(e.g. 'Toyota Corolla Cross 2026'). If no specific car, return a fitting generic car type.\n\n"
              + os.environ.get("TITLE", "") + "\n" + os.environ.get("VOICE_TEXT", ""))
        _r = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent?key=" + os.environ["GEMINI_KEY"],
            data=json.dumps({"contents": [{"parts": [{"text": _q}]}]}).encode(), headers={"Content-Type": "application/json"})
        QUERY = json.loads(urllib.request.urlopen(_r, timeout=60).read())["candidates"][0]["content"]["parts"][0]["text"].strip().splitlines()[0][:80]
        print("auto query:", QUERY)
    except Exception as e:
        print("auto query failed", e)
MUST = [w.lower() for w in (os.environ.get("MUST", "") or QUERY).split() if len(w) > 2]
VOICE_ID = os.environ.get("VOICE_ID", "").strip() or "zfBanOXcD2coG8ktbXsn"
OUT = "docs/r"; os.makedirs(OUT, exist_ok=True)
TMP = "/tmp/hook"; os.makedirs(TMP, exist_ok=True)
RAQM = features.check("raqm")
KW = {"direction": "rtl", "language": "fa"} if RAQM else {}
YEL, WHITE, BLACK, NAVY = (255, 206, 40), (255, 255, 255), (0, 0, 0), (8, 14, 36)
STYLE = os.environ.get("STYLE", "").strip()
ANIM = STYLE == "anim"
TOY = STYLE == "toy"
UA = {"User-Agent": "ChilakReels/1.0 (https://github.com/mohamadpgh-eng/chilak-reels)"}


def font(name, size):
    return ImageFont.truetype(f"fonts/Vazirmatn-{name}.ttf", size,
                              layout_engine=ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC)


def fa(s):
    if RAQM: return s
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(s))


def get(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


# ---------- 1) voice + per-character timing ----------
voice, starts = f"{TMP}/{ID}_voice.mp3", None
if os.environ.get("VOICE_FILE"):
    voice = os.environ["VOICE_FILE"]
else:
    TT, ok = TEXT.replace("چیلک پرواز", "چیلَک، پرواز").replace("چیلک", "چیلَک"), False
    for model in (("eleven_v3", "eleven_multilingual_v2") if os.environ.get("ELEVEN_KEY") else ()):
        try:
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}/with-timestamps?output_format=mp3_44100_128",
                data=json.dumps({"text": TT, "model_id": model}).encode(),
                headers={"xi-api-key": os.environ["ELEVEN_KEY"], "Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=180).read())
            open(voice, "wb").write(base64.b64decode(r["audio_base64"]))
            al = r.get("alignment") or r.get("normalized_alignment") or {}
            pairs = [(c, s) for c, s in zip(al.get("characters") or [], al.get("character_start_times_seconds") or [])
                     if c != "َ" or "َ" in TEXT]
            if len(pairs) == len(TEXT): starts = [s for _, s in pairs]
            ok = True; print("voice ok:", model, VOICE_ID, "timing", bool(starts)); break
        except Exception as e:
            print("voice failed", model, e, getattr(e, "read", lambda: b"")()[:300])
    if not ok and os.environ.get("ELEVEN_KEY"):  # plain endpoint (no timing)
        try:
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128",
                data=json.dumps({"text": TT, "model_id": "eleven_multilingual_v2"}).encode(),
                headers={"xi-api-key": os.environ["ELEVEN_KEY"], "Content-Type": "application/json", "Accept": "audio/mpeg"})
            open(voice, "wb").write(urllib.request.urlopen(req, timeout=180).read()); ok = True; print("voice ok: plain")
        except Exception as e:
            print("voice failed plain", e, getattr(e, "read", lambda: b"")()[:300])
    if not ok:
        from free_tts import say, char_starts
        ew = say(TEXT, voice)
        if ew: starts = char_starts(TEXT, ew)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", voice, "-ac", "1", "-ar", "16000", f"{TMP}/v.wav"], check=True)
with wave.open(f"{TMP}/v.wav") as w: VDUR = w.getnframes() / w.getframerate()
OUTRO = 2.8
DUR = VDUR + 0.6 + OUTRO
NF = int(DUR * FPS)
if not starts:  # even spread fallback
    starts = [VDUR * i / max(1, len(TEXT)) for i in range(len(TEXT))]

# ---------- 2) photos of the exact model ----------
credits, photos = [], []
urls = [u for u in os.environ.get("PHOTOS", "").split("|") if u.strip()]
TOY_STYLE = ("as a cute 3D designer toy, soft clay-like matte plastic material, chunky rounded proportions with big wheels, "
             "accurate recognizable shape and details of the real model, full car visible, plain solid light-grey background, "
             "soft studio lighting, Pixar style 3D render, high detail, centered")
TOY_VIEWS = ["three-quarter front view", "side view", "three-quarter rear view", "front view", "three-quarter front view, low angle"]


def ai_image(prompt, seed):
    """free text-to-image: Cloudflare Workers AI (flux-1-schnell) -> Pollinations fallback."""
    acc, tok = os.environ.get("CF_ACCOUNT_ID"), os.environ.get("CF_API_TOKEN")
    if acc and tok:
        try:
            req = urllib.request.Request(
                f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                data=json.dumps({"prompt": prompt, "steps": 8, "seed": seed}).encode(),
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            return Image.open(io.BytesIO(base64.b64decode(r["result"]["image"]))).convert("RGB")
        except Exception as e:
            print("cloudflare image failed", e, getattr(e, "read", lambda: b"")()[:200])
    try:
        u = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt) + f"?width=1024&height=1024&seed={seed}&nologo=true&model=flux"
        return Image.open(io.BytesIO(get(u, timeout=180))).convert("RGB")
    except Exception as e:
        print("pollinations failed", e)
    return None


def cutout(im):
    """remove the plain background -> RGBA (rembg); keeps the toy only."""
    try:
        from rembg import remove, new_session
        global _RS
        if "_RS" not in globals(): _RS = new_session("isnet-general-use")
        return remove(im, session=_RS).convert("RGBA")
    except Exception as e:
        print("rembg failed", e); return im.convert("RGBA")


TOYCARS = []
if TOY and QUERY:
    import time
    from motion import good_cutout, ensure_n
    cf = bool(os.environ.get("CF_ACCOUNT_ID") and os.environ.get("CF_API_TOKEN"))
    for k in range(8):
        if len(TOYCARS) >= 5: break
        view = TOY_VIEWS[k % len(TOY_VIEWS)]
        im = ai_image(f"{QUERY} {TOY_STYLE}, {view}", 1000 + k * 7)
        if im:
            c = cutout(im)
            if good_cutout(c): TOYCARS.append(c)
            else: print("rejected image", k)
        if not cf: time.sleep(16)  # anonymous Pollinations: 1 request / 15 s
    TOYCARS = ensure_n(TOYCARS, 4)
    print("toy cars:", len(TOYCARS))
if not urls and QUERY and not TOYCARS:
    try:
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 50,
            "gsrsearch": f"{QUERY} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1600})
        pages = json.loads(get(api))["query"]["pages"].values()
        bad = ("interior", "engine", "dashboard", "badge", "logo", "emblem", "wheel", "seat", "toy", "model", "diecast", "lego")
        cand = []
        for p in sorted(pages, key=lambda p: p.get("index", 99)):
            t = p["title"].lower().replace("_", " ")
            ii = (p.get("imageinfo") or [{}])[0]
            md = ii.get("extmetadata", {})
            lic = md.get("LicenseShortName", {}).get("value", "")
            if not all(m in t for m in MUST) or any(re.search(rf"\b{b}\b", t) for b in bad): continue
            if ii.get("width", 0) < 1000 or ii.get("width", 0) < ii.get("height", 1): continue
            if not re.search(r"CC0|Public domain|CC BY", lic, re.I): continue
            artist = re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", "")).strip()[:60]
            cand.append((ii.get("thumburl") or ii["url"], f"{artist or 'Wikimedia Commons'} ({lic})"))
        for u, c in cand[:9]:
            urls.append(u); credits.append(c)
    except Exception as e:
        print("photo search failed", e)
for u in urls[:9]:
    try:
        photos.append(Image.open(io.BytesIO(get(u))).convert("RGB"))
    except Exception as e:
        print("photo failed", u, e)
if not photos and os.environ.get("PHOTO"):
    try: photos.append(Image.open(io.BytesIO(get(os.environ["PHOTO"]))).convert("RGB"))
    except Exception as e: print("payload photo failed", e)
if not photos:
    photos = [Image.new("RGB", (1600, 1000), NAVY)]
while len(photos) < 4:
    photos.append(photos[len(photos) % max(1, len(photos))].transpose(Image.FLIP_LEFT_RIGHT))
print("photos:", len(photos), "candidates:", len(urls))
open(f"{OUT}/{ID}_credits.txt", "w").write("\n".join(f"📷 {c}" for c in credits))


def layer(src):
    """photo fitted fully (whole car visible) over a blurred, darkened copy filling the frame."""
    bg = src.copy(); s = max(W / bg.width, H / bg.height)
    bg = bg.resize((int(bg.width * s) + 1, int(bg.height * s) + 1)).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.45)
    s = W * 1.0 / src.width
    fg = src.resize((W, int(src.height * s)), Image.LANCZOS)
    return bg, fg


def cartoon(src):
    """real photo -> bright flat cartoon look (keeps the exact car shape)."""
    from PIL import ImageOps, ImageEnhance
    src = ImageOps.autocontrast(src, cutoff=1)
    src = ImageEnhance.Brightness(src).enhance(1.15)
    sm = src.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.SMOOTH_MORE)
    q = sm.quantize(colors=18, method=Image.Quantize.MEDIANCUT).convert("RGB")
    q = ImageEnhance.Color(q).enhance(1.5)
    g = src.convert("L").filter(ImageFilter.SMOOTH)
    e = g.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 38 else 0).filter(ImageFilter.MaxFilter(3))
    return Image.composite(Image.new("RGB", q.size, (25, 22, 35)), q, e)


def anim_bg(i):
    """bright brand-colour background with soft rays (changes hue per shot)."""
    cols = [((255, 214, 70), (255, 150, 40)), ((90, 190, 255), (30, 110, 210)), ((255, 120, 120), (214, 40, 52))]
    c1, c2 = cols[i % len(cols)]
    bg = Image.new("RGB", (W, H), c1); d = ImageDraw.Draw(bg)
    for y in range(0, H, 8):
        k = y / H; d.rectangle((0, y, W, y + 8), fill=tuple(int(c1[j] * (1 - k) + c2[j] * k) for j in range(3)))
    cx, cy = W / 2, H * 0.33
    for a in range(0, 360, 20):
        r = math.radians(a); r2 = math.radians(a + 9)
        d.polygon([(cx, cy), (cx + 2000 * math.cos(r), cy + 2000 * math.sin(r)), (cx + 2000 * math.cos(r2), cy + 2000 * math.sin(r2))],
                  fill=tuple(min(255, v + 18) for v in c1))
    return bg


if ANIM:
    photos = [cartoon(p) for p in photos]
LAYERS = [layer(p) for p in photos]
if TOY and TOYCARS:
    LAYERS = [(None, c) for c in TOYCARS]
MCARS = []
if TOY:
    from motion import Car
    src = TOYCARS or [p.convert("RGBA") for p in photos]
    if not TOYCARS:  # real photos: cut the car out so it can move
        src = [cutout(p) for p in photos]
    MCARS = [Car(c, int(W * 0.92)) for c in src]
    print("motion cars:", len(MCARS))

AMP = None
if ANIM:
    import numpy as _np
    with wave.open(f"{TMP}/v.wav") as w:
        a = _np.frombuffer(w.readframes(w.getnframes()), dtype=_np.int16).astype(_np.float32)
    hop = 16000 // FPS
    AMP = _np.array([_np.sqrt((a[i:i + hop] ** 2).mean() + 1) for i in range(0, len(a), hop)])
    AMP = _np.clip(AMP / (_np.percentile(AMP, 95) + 1), 0, 1)
    from chilak_char import char_frame
    _lg = Image.open("logo.png").convert("RGBA")
    BGS = [anim_bg(k) for k in range(3)]
    CHAR = {(m, b): char_frame(m / 3, b, 0.6 if m else 0.2, _lg) for m in range(4) for b in (False, True)}

POSES = []
if TOY:
    for f in sorted(glob.glob("assets/char/*.png")):
        POSES.append(Image.open(f).convert("RGBA"))
    print("character poses:", len(POSES))
    import numpy as _np2
    with wave.open(f"{TMP}/v.wav") as w:
        a = _np2.frombuffer(w.readframes(w.getnframes()), dtype=_np2.int16).astype(_np2.float32)
    hop = 16000 // FPS
    AMP = _np2.array([_np2.sqrt((a[i:i + hop] ** 2).mean() + 1) for i in range(0, len(a), hop)])
    AMP = _np2.clip(AMP / (_np2.percentile(AMP, 95) + 1), 0, 1)

# ---------- 3) timeline ----------
words = [(m.group(), m.start(), m.end()) for m in re.finditer(r"\S+", TEXT)]
chunks, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) >= 3 or re.search(r"[.،؛:!؟?]$", w[0]):
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
CH = [(" ".join(w for w, _, _ in c), starts[c[0][1]], starts[min(c[-1][2], len(TEXT)) - 1]) for c in chunks]
hook_end = max(2.4, starts[min(len(HOOK), len(TEXT)) - 1] + 0.3) if HOOK and TEXT.startswith(HOOK[:8]) else 2.6
# photo cuts: first photo holds through the hook, then every ~2s, cycling
cuts, t = [0.0, hook_end], hook_end
while t + 2.0 < VDUR + 0.6: t += 2.0; cuts.append(t)
END = VDUR + 0.6


def photo_at(t):
    i = max(k for k, c in enumerate(cuts) if c <= t)
    return i, cuts[i], (cuts[i + 1] if i + 1 < len(cuts) else END)


fH = font("Black", 108); fS = font("Black", 80); fB = font("Black", 76)
logo = Image.open("logo.png").convert("RGBA")


def wrap(text, f, maxw):
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    lines, cur = [], ""
    for wd in text.split():
        tst = (cur + " " + wd).strip()
        if d.textlength(fa(tst), font=f, **KW) <= maxw or not cur: cur = tst
        else: lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines


def text_block(d, text, f, cy, fill, box=None, stroke=6):
    lines = wrap(text, f, W - 140)
    lh = f.size * 1.32
    y = cy - lh * len(lines) / 2
    for ln in lines:
        tw = d.textlength(fa(ln), font=f, **KW)
        x = (W - tw) / 2
        if box:
            d.rounded_rectangle((x - 30, y - 8, x + tw + 30, y + lh - 4), 22, fill=box)
        d.text((x, y), fa(ln), font=f, fill=fill, stroke_width=stroke, stroke_fill=BLACK, **KW)
        y += lh


def ease(x): return 1 - (1 - min(1, max(0, x))) ** 3


def frame(n):
    t = n / FPS
    if t >= END:  # outro: brand only at the end
        p = ease((t - END) / 0.5)
        im = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(im)
        lw = int(640 * (0.7 + 0.3 * p)); lg = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
        im.paste(lg, ((W - lw) // 2, int(H * 0.40 - lg.height / 2)), lg)
        if p > 0.3: text_block(d, "همیشه چیلک پرواز", fS, H * 0.62, YEL)
        if p > 0.6: text_block(d, "نظرت چیه؟ کامنت کن", fS, H * 0.74, WHITE)
        return im
    if ANIM:
        return frame_anim(t)
    if TOY:
        return frame_toy(t)
    i, a, b = photo_at(t)
    bg, fg = LAYERS[i % len(LAYERS)]
    lt = t - a
    # punch zoom on every cut (strongest at second 0), then slow push-in
    z = (1.0 + (0.28 if i == 0 else 0.12) * (1 - ease(lt / 0.35))) * (1 + 0.04 * lt / max(0.5, b - a))
    fw, fh = int(fg.width * z), int(fg.height * z)
    im = bg.copy()
    im.paste(fg.resize((fw, fh), Image.BILINEAR), ((W - fw) // 2, int(H * 0.45 - fh / 2)))
    if lt < 0.08 and i > 0:  # white flash on cut
        im = Image.blend(im, Image.new("RGB", (W, H), WHITE), 0.5 * (1 - lt / 0.08))
    d = ImageDraw.Draw(im)
    if t < hook_end:  # big hook text, top third
        p = ease(t / 0.25)
        text_block(d, HOOK, fH, H * 0.17 + (1 - p) * -60, YEL, box=(0, 0, 0, 0) if False else None, stroke=8)
    else:  # voice-synced subtitles
        cur = [c for c in CH if c[1] <= t + 0.05]
        if cur:
            text_block(d, cur[-1][0], fB, H * 0.80, WHITE, stroke=7)
    return im


def bubble(im, text, f, cx, cy, maxw, fill=WHITE, ink=BLACK, tail=None):
    d = ImageDraw.Draw(im)
    lines = wrap(text, f, maxw - 60)
    lh = f.size * 1.3
    bw = max(d.textlength(fa(l), font=f, **KW) for l in lines) + 70
    bh = lh * len(lines) + 40
    x0, y0 = cx - bw / 2, cy - bh / 2
    if tail:
        d.polygon([(tail[0], tail[1]), (cx - 40, y0 + bh - 4), (cx + 10, y0 + bh - 4)], fill=fill, outline=BLACK)
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 40, fill=fill, outline=BLACK, width=6)
    y = y0 + 20
    for l in lines:
        tw = d.textlength(fa(l), font=f, **KW)
        d.text((cx - tw / 2, y), fa(l), font=f, fill=ink, **KW); y += lh


def frame_anim(t):
    i, a, b = photo_at(t)
    _, fg = LAYERS[i % len(LAYERS)]
    lt = t - a
    im = BGS[i % len(BGS)].copy()
    # cartoon photo in a tilted white "card", slides/pops in on every cut
    p = ease(lt / 0.35)
    z = (0.82 + 0.18 * p) * (1 + 0.03 * lt)
    fw, fh = int(fg.width * 0.92 * z), int(fg.height * 0.92 * z)
    card = Image.new("RGBA", (fw + 28, fh + 28), WHITE + (255,))
    card.paste(fg.resize((fw, fh), Image.BILINEAR), (14, 14))
    card = card.rotate((-3 if i % 2 else 3) * (1 - p) + (-1.5 if i % 2 else 1.5), expand=True, resample=Image.BICUBIC)
    off = int((1 - p) * (W if i % 2 else -W) * 0.6)
    im.paste(card, ((W - card.width) // 2 + off, int(H * 0.33 - card.height / 2)), card)
    d = ImageDraw.Draw(im)
    # character (mouth follows the voice, blinks every ~3s, small bob)
    n = int(t * FPS)
    amp = AMP[min(n, len(AMP) - 1)] if AMP is not None and t < VDUR else 0
    m = min(3, int(amp * 4)); blink = (t % 3.1) < 0.12
    ch = CHAR[(m, blink)]
    bob = int(6 * math.sin(t * 6))
    sc = 0.95
    chs = ch.resize((int(ch.width * sc), int(ch.height * sc)))
    im.paste(chs, (-30, H - chs.height + 40 + bob), chs)
    if t < hook_end:  # hook: big pop card
        q = ease(t / 0.3); s2 = 0.6 + 0.4 * q + 0.08 * math.sin(min(1, t / 0.3) * math.pi)
        f2 = font("Black", int(104 * s2))
        bubble(im, HOOK, f2, W / 2, H * 0.62, W - 80, fill=YEL, ink=BLACK)
    else:
        cur = [c for c in CH if c[1] <= t + 0.05]
        if cur:
            age = t - cur[-1][1]; q = ease(age / 0.18)
            f2 = font("Black", int(70 * (0.85 + 0.15 * q)))
            bubble(im, cur[-1][0], f2, W * 0.62, H * 0.64, W * 0.7, tail=(W * 0.40, H * 0.72))
    return im


PASTEL = [((250, 232, 236), (236, 214, 226)), ((226, 238, 252), (204, 222, 246)), ((255, 241, 214), (250, 222, 190)), ((226, 246, 232), (206, 232, 214))]
_BGC = {}


def toy_bg(i):
    if i in _BGC: return _BGC[i]
    c1, c2 = PASTEL[i % len(PASTEL)]
    bg = Image.new("RGB", (W, H), c1); d = ImageDraw.Draw(bg)
    for y in range(0, H, 6):
        k = y / H; d.rectangle((0, y, W, y + 6), fill=tuple(int(c1[j] * (1 - k) + c2[j] * k) for j in range(3)))
    _BGC[i] = bg
    return bg


def frame_toy(t):
    i, a, b = photo_at(t)
    lt = t - a
    im = toy_bg(i).copy()
    # car: drives in, brakes with dust + suspension bounce, then a slow 3D (depth) orbit
    from motion import car_frame
    im = im.convert("RGBA")
    car_frame(im, MCARS[i % len(MCARS)], lt, i, int(H * 0.40), W)
    im = im.convert("RGB")
    # character in the bottom corner: pose changes with each shot, bobs/squashes with the voice
    if POSES:
        n = int(t * FPS)
        amp = AMP[min(n, len(AMP) - 1)] if t < VDUR else 0
        pose = POSES[0] if t < hook_end else POSES[i % len(POSES)]
        sq = 1 + 0.05 * amp
        hgt = int(H * 0.40 * (2 - sq)); wid = int(pose.width * hgt / pose.height * sq)
        ps = pose.resize((wid, hgt), Image.BILINEAR)
        bob = int(-14 * abs(math.sin(t * 5)) * (0.4 + amp))
        im.paste(ps, (W - wid + 30, H - hgt - 20 + bob), ps)
    if t < hook_end:
        q = ease(t / 0.3); s2 = 0.6 + 0.4 * q + 0.08 * math.sin(min(1, t / 0.3) * math.pi)
        bubble(im, HOOK, font("Black", int(100 * s2)), W / 2, H * 0.12, W - 80, fill=YEL, ink=BLACK)
    else:
        cur = [c for c in CH if c[1] <= t + 0.05]
        if cur:
            age = t - cur[-1][1]; q = ease(age / 0.18)
            bubble(im, cur[-1][0], font("Black", int(70 * (0.85 + 0.15 * q))), W * 0.40, H * 0.70, W * 0.66,
                   tail=(W * 0.62, H * 0.76))
    return im


# ---------- 4) audio: voice + whooshes on cuts + quiet music ----------
import numpy as np
sr = 44100
wh = np.zeros(int(DUR * sr) + sr, dtype=np.float32)
rng = np.random.default_rng(1)
for c in cuts[1:] + [END]:
    n = int(0.35 * sr); s0 = int(max(0, c - 0.12) * sr)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    noise = rng.standard_normal(n).astype(np.float32)
    # band-ish sweep: cumulative smoothing changes with time
    k = np.linspace(0.02, 0.4, n)
    y = np.zeros(n, np.float32); acc = 0.0
    for j in range(n): acc += k[j] * (noise[j] - acc); y[j] = acc
    wh[s0:s0 + n] += 0.5 * env * y / (np.abs(y).max() + 1e-6)
wh = (np.clip(wh, -1, 1) * 32767).astype(np.int16)
with wave.open(f"{TMP}/wh.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(wh.tobytes())

tracks = sorted(glob.glob("music/*.m4a"))
mus = ["-i", tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)]] if tracks else \
    ["-f", "lavfi", "-t", str(DUR), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
out = f"{OUT}/{ID}.mp4"
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                       "-r", str(FPS), "-i", "-", "-i", voice, "-i", f"{TMP}/wh.wav", *mus,
                       "-filter_complex", "[1:a]volume=1.0[v];[2:a]volume=0.55[w];[3:a]volume=0.10[m];"
                                          "[v][w][m]amix=inputs=3:duration=longest:normalize=0[a]",
                       "-map", "0:v", "-map", "[a]", "-t", f"{DUR:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                       "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out],
                      stdin=subprocess.PIPE)
for n in range(NF):
    ff.stdin.write(frame(n).tobytes())
ff.stdin.close(); ff.wait()
frame(int(0.5 * FPS)).save(f"{OUT}/{ID}.jpg", quality=88)  # cover = hook frame
open("/tmp/cover_ms", "w").write("500")
print("done", out, f"{DUR:.1f}s", "cuts", len(cuts), "photos", len(photos))
