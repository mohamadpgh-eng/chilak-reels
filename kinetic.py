"""Chilak Parvaz kinetic-text reel: no photo, voice-over (ElevenLabs with word timing), animated
Persian text chunks synced to the voice, brand logo on top and a logo reveal at the end.
env: ID, VOICE_TEXT, ELEVEN_KEY, VOICE_ID (optional), VOICE_FILE (local test only)."""
import os, re, json, math, base64, random, hashlib, glob, subprocess, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

W, H, FPS = 1080, 1920, 30
NAVY, BLUE, RED, WHITE, GOLD = (8, 14, 36), (36, 110, 210), (214, 40, 52), (255, 255, 255), (255, 196, 60)
ID = os.environ["ID"]
TEXT = re.sub(r"\s+", " ", os.environ.get("VOICE_TEXT", "")).strip()
VOICE_ID = os.environ.get("VOICE_ID", "").strip() or "zfBanOXcD2coG8ktbXsn"  # chosen Persian voice
OUT = "docs/r"; os.makedirs(OUT, exist_ok=True)
RAQM = features.check("raqm")
OUTRO_KEY = "همیشه چیلک پرواز"


def font(name, size):
    return ImageFont.truetype(f"fonts/Vazirmatn-{name}.ttf", size,
                              layout_engine=ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC)


def fa(s):
    if RAQM: return s
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(s))


KW = {"direction": "rtl", "language": "fa"} if RAQM else {}

# ---------- 1) voice + per-character timing ----------
voice = f"{OUT}/{ID}_voice.mp3"
starts = None
if os.environ.get("VOICE_FILE"):
    voice = os.environ["VOICE_FILE"]
else:
    from free_tts import say, char_starts
    TT = TEXT.replace("چیلک پرواز", "چیلَک، پرواز").replace("چیلک", "چیلَک")  # pronunciation hint (Chi-LAK)
    ok = False
    for model in (("eleven_v3", "eleven_multilingual_v2") if os.environ.get("ELEVEN_KEY") else ()):
        try:
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}/with-timestamps?output_format=mp3_44100_128",
                data=json.dumps({"text": TT, "model_id": model}).encode(),
                headers={"xi-api-key": os.environ["ELEVEN_KEY"], "Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=180).read())
            open(voice, "wb").write(base64.b64decode(r["audio_base64"]))
            al = r.get("alignment") or r.get("normalized_alignment") or {}
            ch, st = al.get("characters") or [], al.get("character_start_times_seconds") or []
            if "\u064e" not in TEXT:
                pairs = [(c, s) for c, s in zip(ch, st) if c != "\u064e"]
                ch, st = [c for c, _ in pairs], [s for _, s in pairs]
            if ch and len(ch) == len(TEXT):
                starts = st
            ok = True
            print("voice ok:", model, VOICE_ID, "timing", bool(starts)); break
        except Exception as e:
            print("voice failed", model, e)
    if not ok:  # fallback: free voices (Gemini / Edge)
        ew = say(TEXT, voice)
        if ew is not None: starts = char_starts(TEXT, ew)

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", voice, "-ac", "1", "-ar", "16000", f"{OUT}/{ID}_v.wav"], check=True)
import wave
with wave.open(f"{OUT}/{ID}_v.wav") as w:
    VDUR = w.getnframes() / w.getframerate()
os.remove(f"{OUT}/{ID}_v.wav")
DUR = VDUR + 2.0
NF = int(DUR * FPS)

# ---------- 2) split text into short chunks with start times ----------
words, pos = [], 0
for m in re.finditer(r"\S+", TEXT):
    words.append((m.group(), m.start()))
chunks, cur = [], []
for wd, p in words:
    cur.append((wd, p))
    if len(cur) >= 4 or re.search(r"[.،؛:!؟?]$", wd):
        chunks.append(cur); cur = []
if cur: chunks.append(cur)


def t_at(char_pos):
    if starts: return starts[min(char_pos, len(starts) - 1)]
    return VDUR * char_pos / max(1, len(TEXT))   # fallback: proportional


timeline = []
outro_t = None
oi = TEXT.find(OUTRO_KEY)
for c in chunks:
    t0 = t_at(c[0][1]) + 0.35   # voice starts after 0.35 s
    if oi >= 0 and c[0][1] >= oi:
        if outro_t is None: outro_t = t0
        continue
    timeline.append((t0, " ".join(w for w, _ in c)))
if outro_t is None: outro_t = DUR - 2.5

HOT = re.compile(r"(تعرفه|قیمت|دلار|درهم|یورو|گمرک|واردات|صد|هزار|میلیون|میلیارد|درصد|ثبت‌?سفارش|کارکرده|صفر|ممنوع|آزاد|جدید|ارزان|گران|حذف|افزایش|کاهش|\d+)")

# ---------- 3) static layers (comic style) ----------
from PIL import ImageOps, ImageEnhance
INK, PAPER = (18, 18, 28), (255, 255, 255)
bg = Image.new("RGB", (W, H), NAVY)
gd = ImageDraw.Draw(bg)
for y in range(H):
    k = y / H
    gd.line((0, y, W, y), fill=(int(10 + 20 * k), int(20 + 14 * k), int(60 + 40 * (1 - abs(k - .5) * 2))))
# halftone dots (comic print feel)
dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
dd = ImageDraw.Draw(dots)
for yy in range(0, H, 34):
    for xx in range((yy // 34 % 2) * 17, W, 34):
        r = 3 + 5 * (yy / H)
        dd.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(90, 140, 255, 38))
bg = Image.alpha_composite(bg.convert("RGBA"), dots)
# sunburst rays, rotated per frame
RS = 1400
rays = Image.new("RGBA", (RS, RS), (0, 0, 0, 0))
rd = ImageDraw.Draw(rays)
for i in range(24):
    a0, a1 = math.radians(i * 15), math.radians(i * 15 + 7)
    rd.polygon([(RS / 2, RS / 2), (RS / 2 + RS * math.cos(a0), RS / 2 + RS * math.sin(a0)),
                (RS / 2 + RS * math.cos(a1), RS / 2 + RS * math.sin(a1))], fill=(120, 170, 255, 22))

logo = Image.open("logo.png").convert("RGBA")
small = logo.resize((230, int(logo.height * 230 / logo.width)), Image.LANCZOS)
f_chunk = font("Black", 76)
f_tag = font("Black", 40)
f_burst = font("Black", 64)
f_out = font("Black", 54)
f_out2 = font("Medium", 40)
rng = random.Random(int(hashlib.md5(ID.encode()).hexdigest(), 16) % 9999)


def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3


def backout(x):
    x = max(0.0, min(1.0, x)); c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


MD = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def wrap(text, f, maxw, d=MD):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(fa(t), font=f, **KW) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur: lines.append(cur)
    return lines


# ---- photo panel (news photo, if any): a random art style per video ----
import numpy as np
from PIL import ImageChops
panel = None
RAW_PHOTO = None
PHOTO = os.environ.get("PHOTO", "").strip()
STYLES = ["comic", "anime", "cinematic", "fantasy", "sketch", "retro", "popart", "painting"]  # neon removed
STYLE = os.environ.get("PHOTO_STYLE", "").strip() or random.Random(ID + "style").choice(STYLES)
PW, PH = 900, 600


def edges(src, thr, thick=0):
    e = src.convert("L").filter(ImageFilter.SMOOTH).filter(ImageFilter.FIND_EDGES).point(lambda v: 0 if v > thr else 255)
    return e.filter(ImageFilter.MinFilter(thick)) if thick else e


def grade(im, lo, hi, k=0.45):
    return Image.blend(im, ImageOps.colorize(im.convert("L"), lo, hi), k)


def vignette(size, strength):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).ellipse((-size[0] * 0.15, -size[1] * 0.2, size[0] * 1.15, size[1] * 1.2), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(min(size) // 5))
    return Image.eval(m, lambda v: int(255 - (255 - v) * strength))


def halftone(size, step, r, col):
    ht = Image.new("RGBA", size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(ht)
    for yy in range(0, size[1], step):
        for xx in range((yy // step % 2) * step // 2, size[0], step):
            hd.ellipse((xx - r, yy - r, xx + r, yy + r), fill=col)
    return ht


def to_comic(src):
    col = ImageOps.posterize(ImageEnhance.Color(ImageEnhance.Contrast(src).enhance(1.35)).enhance(1.5), 3)
    out = Image.composite(col, Image.new("RGB", col.size, INK), edges(src, 38, 3))
    return Image.alpha_composite(out.convert("RGBA"), halftone(col.size, 12, 2, (0, 0, 0, 40)))


def to_anime(src):
    s = src.filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.SMOOTH_MORE)
    s = ImageEnhance.Brightness(ImageEnhance.Color(s).enhance(1.7)).enhance(1.08)
    flat = s.quantize(colors=14, method=Image.Quantize.MEDIANCUT).convert("RGB").filter(ImageFilter.ModeFilter(5))
    out = Image.composite(flat, Image.new("RGB", flat.size, (40, 30, 70)), edges(src, 46))
    out = Image.blend(out, ImageEnhance.Brightness(out.filter(ImageFilter.GaussianBlur(14))).enhance(1.25), 0.22)
    return grade(out, (90, 120, 200), (255, 240, 250), 0.12).convert("RGBA")


def to_cinematic(src):
    s = ImageEnhance.Contrast(ImageEnhance.Color(src).enhance(1.15)).enhance(1.25)
    s = grade(s, (10, 40, 55), (255, 190, 120))
    return Image.composite(s, Image.new("RGB", s.size, (0, 0, 0)), vignette(s.size, 0.75)).convert("RGBA")


def to_fantasy(src):
    s = grade(ImageEnhance.Color(src).enhance(1.4), (40, 10, 90), (255, 215, 150))
    s = Image.blend(s, ImageEnhance.Brightness(s.filter(ImageFilter.GaussianBlur(18))).enhance(1.4), 0.35)
    return Image.composite(s, Image.new("RGB", s.size, (30, 0, 60)), vignette(s.size, 0.55)).convert("RGBA")


def to_neon(src):
    """cyberpunk night: dark purple base + glowing magenta/cyan outlines."""
    base = grade(ImageEnhance.Brightness(src).enhance(0.45), (5, 0, 25), (90, 60, 150), 0.7)
    e = ImageOps.invert(edges(src, 40)).filter(ImageFilter.MaxFilter(3))
    w, h = e.size
    ramp = Image.linear_gradient("L").rotate(90).resize((w, h))
    neon = Image.merge("RGB", (Image.eval(ramp, lambda v: 255 - v // 3), Image.eval(ramp, lambda v: v), Image.new("L", (w, h), 255)))
    lines = Image.composite(neon, Image.new("RGB", (w, h)), e)
    glow = ImageEnhance.Brightness(lines.filter(ImageFilter.GaussianBlur(9))).enhance(2.2)
    return ImageChops.screen(ImageChops.screen(base, glow), lines).convert("RGBA")


def to_sketch(src):
    """pencil drawing on warm paper (colour dodge)."""
    g = np.asarray(src.convert("L"), dtype=np.float32)
    b = np.asarray(ImageOps.invert(src.convert("L")).filter(ImageFilter.GaussianBlur(14)), dtype=np.float32)
    sk = np.clip(g * 255.0 / np.maximum(1.0, 255.0 - b), 0, 255).astype(np.uint8)
    sk = ImageEnhance.Contrast(Image.fromarray(sk)).enhance(1.6)
    paper = Image.new("RGB", sk.size, (246, 238, 222))
    out = ImageChops.multiply(paper, sk.convert("RGB"))
    tint = Image.blend(out, ImageEnhance.Color(src).enhance(0.6), 0.12)
    return tint.convert("RGBA")


def to_retro(src):
    """faded 70s photo: warm, lifted blacks, low contrast, grain."""
    s = ImageEnhance.Contrast(src).enhance(0.8)
    s = grade(s, (70, 40, 30), (255, 236, 196), 0.55)
    s = Image.eval(s, lambda v: int(28 + v * 0.86))
    n = Image.effect_noise(s.size, 30).convert("RGB")
    s = Image.blend(s, ImageChops.overlay(s, n), 0.25)
    return Image.composite(s, Image.new("RGB", s.size, (60, 35, 20)), vignette(s.size, 0.45)).convert("RGBA")


def to_popart(src):
    """Warhol-style: 4 bold flat colours + big halftone dots."""
    g = ImageEnhance.Contrast(src.convert("L")).enhance(1.5)
    pal = [(25, 20, 70), (230, 30, 90), (255, 210, 0), (60, 200, 230)]
    lut = [pal[min(3, v // 64)] for v in range(256)]
    out = Image.merge("RGB", [g.point([c[i] for c in lut]) for i in range(3)])
    out = Image.composite(out, Image.new("RGB", out.size, INK), edges(src, 44, 3))
    return Image.alpha_composite(out.convert("RGBA"), halftone(out.size, 18, 4, (0, 0, 0, 55)))


def to_painting(src):
    """oil painting: brush-like colour patches, rich colours, canvas texture."""
    s = src.filter(ImageFilter.ModeFilter(9)).filter(ImageFilter.MedianFilter(5))
    s = ImageEnhance.Color(s.filter(ImageFilter.EDGE_ENHANCE_MORE)).enhance(1.35)
    tex = Image.effect_noise(s.size, 25).filter(ImageFilter.EMBOSS).convert("RGB")
    return Image.blend(s, ImageChops.overlay(s, tex), 0.35).convert("RGBA")


GRAIN = []
if STYLE in ("cinematic", "retro"):
    for k in range(4):
        n = Image.effect_noise((PW // 2, PH // 2), 40).resize((PW, PH))
        GRAIN.append(Image.merge("RGBA", (n, n, n, Image.new("L", (PW, PH), 24))))
FLOAT = [(rng.uniform(0, PW + 40), rng.uniform(0, PH + 40), rng.uniform(8, 26), rng.uniform(8, 30), rng.uniform(0, 6.3),
          rng.choice([(255, 220, 140), (255, 150, 220), (170, 200, 255)])) for _ in range(18)]

if PHOTO.startswith("http") or os.path.isfile(PHOTO):
    try:
        if os.path.isfile(PHOTO):
            src = Image.open(PHOTO).convert("RGB")
        else:
            req = urllib.request.Request(PHOTO, headers={"User-Agent": "Mozilla/5.0"})
            open(f"{OUT}/{ID}_src", "wb").write(urllib.request.urlopen(req, timeout=60).read())
            src = Image.open(f"{OUT}/{ID}_src").convert("RGB"); os.remove(f"{OUT}/{ID}_src")
        src = ImageOps.fit(src, (int(PW * 1.12), int(PH * 1.12)), Image.LANCZOS)
        RAW_PHOTO = ImageOps.fit(src, (PW, PH), Image.LANCZOS).convert("RGBA")
        panel = globals().get("to_" + STYLE, to_comic)(src)
        print("photo style:", STYLE)
    except Exception as e:
        print("photo failed", STYLE, e)
        try: panel = to_comic(src); STYLE = "comic"
        except Exception: panel = None


def sparkle(d, x, y, r, a, col=(255, 255, 255)):
    pts = []
    for k in range(8):
        rr = r if k % 2 == 0 else r * 0.28
        ang = math.pi / 4 * k
        pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
    d.polygon(pts, fill=col + (int(255 * a),))


def rounded(im, rad):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), rad, fill=255)
    return m


def panel_frame(t):
    """Ken-Burns crop of the stylised photo inside a frame that matches the style."""
    z = 1.12 - 0.12 * min(1, t / max(1, DUR))
    cw, ch = int(PW * z), int(PH * z)
    ox = (panel.width - cw) // 2; oy = (panel.height - ch) // 2
    im = panel.crop((ox, oy, ox + cw, oy + ch)).resize((PW, PH), Image.BILINEAR)
    if GRAIN: im.alpha_composite(GRAIN[int(t * 12) % len(GRAIN)])
    fr = Image.new("RGBA", (PW + 40, PH + 40), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fr)
    if STYLE == "anime":
        fd.rounded_rectangle((0, 0, PW + 39, PH + 39), 40, fill=PAPER + (255,), outline=(255, 120, 170, 255), width=6)
        fr.paste(im, (20, 20), rounded(im, 28))
        ov = Image.new("RGBA", fr.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        for (sx, sy, sr, _, ph, _) in FLOAT[:9]:
            a = max(0.0, math.sin(t * 3 + ph))
            if a > 0.05: sparkle(od, sx, sy, sr * (0.6 + 0.4 * a), a)
        fr.alpha_composite(ov)
        return fr
    if STYLE == "cinematic":
        fr.paste(im, (20, 20))
        fd.rectangle((20, 20, PW + 19, 20 + 64), fill=(0, 0, 0, 255))
        fd.rectangle((20, PH + 20 - 64, PW + 19, PH + 19), fill=(0, 0, 0, 255))
        fd.rectangle((18, 18, PW + 21, PH + 21), outline=(255, 190, 120, 255), width=3)
        return fr
    if STYLE == "fantasy":
        fd.rounded_rectangle((0, 0, PW + 39, PH + 39), 44, fill=(255, 215, 150, 255))
        fd.rounded_rectangle((8, 8, PW + 31, PH + 31), 38, fill=(120, 60, 170, 255))
        fr.paste(im, (20, 20), rounded(im, 30))
        ov = Image.new("RGBA", fr.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        for (bx, by, br, sp, ph, col) in FLOAT:
            y = (by - t * sp) % (PH + 40)
            a = 0.45 + 0.4 * math.sin(t * 2 + ph)
            od.ellipse((bx - br, y - br, bx + br, y + br), fill=col + (int(130 * a),))
            if br > 18: sparkle(od, bx, y, br * 1.1, min(1, a + 0.3), (255, 255, 255))
        fr.alpha_composite(ov.filter(ImageFilter.GaussianBlur(1.5)))
        return fr
    if STYLE == "neon":
        fr = Image.new("RGBA", (PW + 80, PH + 80), (0, 0, 0, 0))
        g = Image.new("RGBA", fr.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((30, 30, PW + 49, PH + 49), 26, outline=(255, 40, 200, 255), width=10)
        a = 0.6 + 0.4 * math.sin(t * 6)
        gb = g.filter(ImageFilter.GaussianBlur(14)); gb.putalpha(Image.eval(gb.getchannel("A"), lambda v: int(min(255, v * 2 * a))))
        fr.alpha_composite(gb)
        fr.paste(im, (40, 40), rounded(im, 20))
        ImageDraw.Draw(fr).rounded_rectangle((34, 34, PW + 45, PH + 45), 24, outline=(80, 240, 255, 255), width=4)
        return fr
    if STYLE == "sketch":
        fd.rectangle((0, 0, PW + 39, PH + 39), fill=(250, 246, 236, 255), outline=(120, 110, 100, 255), width=2)
        fr.paste(im, (20, 20))
        for (x0, y0, ang) in ((-10, -6, 35), (PW - 50, -6, -35)):
            tape = Image.new("RGBA", (110, 34), (240, 225, 170, 190)).rotate(ang, expand=True)
            fr.alpha_composite(tape, (max(0, x0), max(0, y0)))
        return fr.rotate(1.5, expand=True, resample=Image.BICUBIC)
    if STYLE == "retro":
        fr = Image.new("RGBA", (PW + 60, PH + 150), (0, 0, 0, 0))
        ImageDraw.Draw(fr).rectangle((0, 0, PW + 59, PH + 149), fill=(244, 236, 214, 255), outline=(180, 165, 140, 255), width=2)
        fr.paste(im, (30, 30))
        return fr.rotate(3, expand=True, resample=Image.BICUBIC)
    if STYLE == "popart":
        fd.rectangle((14, 14, PW + 39, PH + 39), fill=INK + (255,))
        fd.rectangle((0, 0, PW + 25, PH + 25), fill=(255, 210, 0, 255), outline=INK + (255,), width=7)
        fr.paste(im, (13, 13))
        return fr
    if STYLE == "painting":
        fr = Image.new("RGBA", (PW + 80, PH + 80), (0, 0, 0, 0))
        fdd = ImageDraw.Draw(fr)
        for k in range(40):
            c = int(150 + 80 * math.sin(k / 6))
            fdd.rectangle((k, k, PW + 79 - k, PH + 79 - k), outline=(c, int(c * 0.78), int(c * 0.35), 255))
        fr.paste(im, (40, 40))
        return fr
    # comic (default)
    fr = Image.new("RGBA", (PW + 40, PH + 40), PAPER + (255,))
    ImageDraw.Draw(fr).rectangle((0, 0, PW + 39, PH + 39), outline=INK, width=8)
    fr.paste(im, (20, 20))
    ImageDraw.Draw(fr).rectangle((18, 18, PW + 21, PH + 21), outline=INK, width=6)
    return fr.rotate(-2, expand=True, resample=Image.BICUBIC)


# ---- speech-bubble cards ----
CARD, GLOW = {}, {}


def card(i, text, nw=None):
    key = (i, nw)
    if key in CARD: return CARD[key]
    lines = wrap(text, f_chunk, 800)
    lh = 104
    widths = [MD.textlength(fa(l), font=f_chunk, **KW) for l in lines]
    bw, bh = int(max(widths) + 110), int(len(lines) * lh + 70)
    im = Image.new("RGBA", (bw + 40, bh + 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tx = int(bw * (0.28 if i % 2 else 0.66))          # tail position alternates left/right
    d.rounded_rectangle((22, 22, bw + 22, bh + 22), 46, fill=INK)          # hard comic shadow
    d.polygon([(tx, bh - 10), (tx + 64, bh - 10), (tx + (-30 if i % 2 else 90), bh + 96)], fill=INK)
    d.rounded_rectangle((8, 8, bw + 8, bh + 8), 46, fill=PAPER, outline=INK, width=8)
    d.polygon([(tx + 9, bh - 6), (tx + 55, bh - 6), (tx + (-18 if i % 2 else 80), bh + 76)], fill=PAPER)
    shown = 0
    for li, ln in enumerate(lines):
        y = 8 + 30 + li * lh
        x = 8 + bw / 2 + widths[li] / 2
        for w in ln.split():
            ww = d.textlength(fa(w), font=f_chunk, **KW)
            if nw is None or shown < nw:
                hot = bool(HOT.search(w))
                if hot:
                    d.rectangle((x - ww - 8, y + 18, x + 8, y + 96), fill=GOLD)
                num = bool(re.search(r"[\d۰-۹]", w))
                d.text((x - ww, y), fa(w), font=f_chunk, fill=RED if num else INK, **KW)
            shown += 1
            x -= ww + d.textlength(" ", font=f_chunk)
    CARD[key] = im
    return im


def glow_of(i, text):
    if i in GLOW: return GLOW[i]
    c = card(i, text)
    a = c.getchannel("A").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22))
    g = Image.new("RGBA", c.size, GOLD + (0,)); g.putalpha(a)
    GLOW[i] = g
    return g


def burst(word, p):
    """jagged comic starburst sticker with a hot word/number."""
    S = 330
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    for k in range(28):
        r = S / 2 - 8 if k % 2 == 0 else S / 2 - 52
        a = math.pi * 2 * k / 28
        pts.append((S / 2 + r * math.cos(a), S / 2 + r * math.sin(a)))
    d.polygon(pts, fill=GOLD, outline=INK)
    d.line(pts + [pts[0]], fill=INK, width=7)
    s = fa(word); tw = d.textlength(s, font=f_burst, **KW)
    d.text((S / 2 - tw / 2, S / 2 - 52), s, font=f_burst, fill=RED, **KW)
    sc = max(0.05, backout(p / 0.3))
    im = im.resize((int(S * sc), int(S * sc)), Image.BILINEAR).rotate(12 + 8 * math.sin(p * 5), expand=True, resample=Image.BICUBIC)
    return im


def place(img, im, cx, cy):
    img.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def draw_chunk(img, i, text, p, cx, cy):
    """4 entrance effects in turn: pop, typewriter, slide+rotate, glow."""
    fx = i % 4
    c = card(i, text)
    if fx == 0:                                   # pop + grow
        s = max(0.05, backout(p / 0.35))
        place(img, c if s == 1 else c.resize((max(1, int(c.width * s)), max(1, int(c.height * s))), Image.BILINEAR), cx, cy)
    elif fx == 1:                                 # typewriter, word by word
        n = len(text.split())
        nw = min(n, 1 + int(p / 0.16))
        cc = card(i, text, nw if nw < n else None)
        if p < 0.15:
            cc = cc.copy(); cc.putalpha(Image.eval(cc.getchannel("A"), lambda v, a=p / 0.15: int(v * a)))
        place(img, cc, cx, cy)
    elif fx == 2:                                 # slide in from the right with rotation
        e = ease(p / 0.45)
        cc = c if e >= 1 else c.rotate((1 - e) * -16, expand=True, resample=Image.BICUBIC)
        place(img, cc, cx + (1 - e) * 950, cy)
    else:                                         # glow / shine
        g = glow_of(i, text)
        ga = 0.55 + 0.45 * math.sin(p * 7)
        gg = g.copy(); gg.putalpha(Image.eval(g.getchannel("A"), lambda v, a=ga: int(v * a)))
        place(img, gg, cx, cy)
        cc = c
        if p < 0.25:
            cc = c.copy(); cc.putalpha(Image.eval(c.getchannel("A"), lambda v, a=p / 0.25: int(v * a)))
        place(img, cc, cx, cy)


def make_cover():
    """branded reel banner: style photo + big headline + logo (key content kept in the centre for the grid crop)."""
    img = bg.copy()
    img.alpha_composite(rays.resize((2200, 2200), Image.BILINEAR), ((W - 2200) // 2, (H - 2200) // 2 - 150))
    d = ImageDraw.Draw(img)
    img.alpha_composite(small, ((W - small.width) // 2, 60))
    tag = fa("مجله واردات خودرو")
    tw = d.textlength(tag, font=f_tag, **KW)
    d.rectangle((W / 2 - tw / 2 - 26 + 8, 276, W / 2 + tw / 2 + 34, 344), fill=INK)
    d.rectangle((W / 2 - tw / 2 - 26, 268, W / 2 + tw / 2 + 26, 336), fill=GOLD, outline=INK, width=5)
    d.text((W / 2 - tw / 2, 274), tag, font=f_tag, fill=INK, **KW)
    if RAW_PHOTO is not None:                       # real photo, no art filter
        fr = Image.new("RGBA", (PW + 40, PH + 40), (0, 0, 0, 0))
        ImageDraw.Draw(fr).rounded_rectangle((0, 0, PW + 39, PH + 39), 34, fill=PAPER + (255,), outline=INK + (255,), width=6)
        fr.paste(RAW_PHOTO, (20, 20), rounded(RAW_PHOTO, 24))
        sh = Image.new("RGBA", fr.size, INK + (255,)); sh.putalpha(fr.getchannel("A"))
        place(img, sh, W / 2 + 14, 754); place(img, fr, W / 2, 740)
    title = re.sub(r"<[^>]+>", "", os.environ.get("TITLE", "")).strip()
    title = re.sub(r"[^\w\s\u0600-\u06FF\u200c،؛:!؟?.\-]", "", title).strip() or re.split(r"[.!؟]", TEXT)[0]
    f_big = font("Black", 84)
    lines = wrap(title, f_big, 880)[:3]
    lh = 120
    bh = len(lines) * lh + 70
    y0 = 1150 if panel is not None else 820
    d.rectangle((60 + 14, y0 + 14, W - 60 + 14, y0 + bh + 14), fill=INK)
    d.rectangle((60, y0, W - 60, y0 + bh), fill=GOLD, outline=INK, width=8)
    for i, ln in enumerate(lines):
        s = fa(ln); tw = d.textlength(s, font=f_big, **KW)
        d.text((W / 2 - tw / 2, y0 + 22 + i * lh), s, font=f_big, fill=INK, **KW)
    # call to action: like + support, with a heart and an arrow pointing to the like button (bottom-right)
    f_cta = font("Black", 46)
    l1, l2 = fa("این پست رو لایک کنید"), fa("و از ما حمایت کنید")
    w1, w2 = d.textlength(l1, font=f_cta, **KW), d.textlength(l2, font=f_cta, **KW)
    bw2 = max(w1, w2) + 150
    ly = y0 + bh + 46
    bx0, bx1 = W / 2 - bw2 / 2, W / 2 + bw2 / 2
    d.rounded_rectangle((bx0 + 10, ly + 10, bx1 + 10, ly + 170), 40, fill=INK)
    d.rounded_rectangle((bx0, ly, bx1, ly + 160), 40, fill=RED, outline=INK, width=6)
    d.text((W / 2 - w1 / 2 + 30, ly + 16), l1, font=f_cta, fill=WHITE, **KW)
    d.text((W / 2 - w2 / 2 + 30, ly + 84), l2, font=f_cta, fill=WHITE, **KW)
    hx, hy, r = bx0 + 62, ly + 80, 22                       # heart
    d.ellipse((hx - 2 * r, hy - r - 10, hx, hy + r - 10), fill=WHITE)
    d.ellipse((hx - 4, hy - r - 10, hx + 2 * r - 4, hy + r - 10), fill=WHITE)
    d.polygon([(hx - 2 * r + 2, hy + 2), (hx + 2 * r - 6, hy + 2), (hx - 2, hy + 2 * r + 12)], fill=WHITE)
    # arrow from the box towards the like button
    ax0, ay0, ax1, ay1 = bx1 - 40, ly + 175, W - 110, H - 230
    d.line((ax0, ay0, ax1, ay1), fill=GOLD, width=22)
    ang = math.atan2(ay1 - ay0, ax1 - ax0)
    tip = [(ax1 + 34 * math.cos(ang), ay1 + 34 * math.sin(ang)),
           (ax1 + 46 * math.cos(ang + 2.5), ay1 + 46 * math.sin(ang + 2.5)),
           (ax1 + 46 * math.cos(ang - 2.5), ay1 + 46 * math.sin(ang - 2.5))]
    d.polygon(tip, fill=GOLD, outline=INK)
    hx, hy, r = W - 110, H - 160, 30                         # small heart at the arrow tip
    d.ellipse((hx - 2 * r, hy - r - 12, hx, hy + r - 12), fill=RED, outline=WHITE)
    d.ellipse((hx - 4, hy - r - 12, hx + 2 * r - 4, hy + r - 12), fill=RED, outline=WHITE)
    d.polygon([(hx - 2 * r + 2, hy), (hx + 2 * r - 6, hy), (hx - 2, hy + 2 * r + 10)], fill=RED)
    s = fa("چیلک پرواز"); tw = d.textlength(s, font=f_out2, **KW)
    d.text((W / 2 - tw / 2, H - 120), s, font=f_out2, fill=WHITE, **KW)
    return img.convert("RGB")


END_SEC = 2.0   # banner end card
# ---------- 4) frames -> ffmpeg ----------
tracks = sorted(glob.glob("music/*.m4a"))
music = tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)] if tracks else None
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
       "-i", voice]
if music: cmd += ["-stream_loop", "-1", "-i", music]
af = ("[1:a]adelay=350|350,volume=1.6[vo];[2:a]volume=0.16[m];[vo][m]amix=inputs=2:duration=longest:normalize=0,"
      f"atrim=0:{DUR:.2f},afade=t=out:st={DUR - 1.2:.2f}:d=1.2,apad[a]") if music else "[1:a]adelay=350|350,apad[a]"
cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]", "-t", f"{DUR + END_SEC:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-movflags", "+faststart", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", f"{OUT}/{ID}.mp4"]
ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

BUB_Y = 1420 if panel is not None else 1080
cover = None
for fi in range(NF):
    t = fi / FPS
    img = bg.copy()
    rr = rays.rotate(t * 6, resample=Image.BILINEAR).resize((2200, 2200), Image.BILINEAR)
    img.alpha_composite(rr, ((W - 2200) // 2, (H - 2200) // 2 - 150))
    d = ImageDraw.Draw(img)
    if t < outro_t:
        # top brand: logo + comic tag
        img.alpha_composite(small, ((W - small.width) // 2, 60))
        tag = fa("مجله واردات خودرو")
        tw = d.textlength(tag, font=f_tag, **KW)
        d.rectangle((W / 2 - tw / 2 - 26 + 8, 268 + 8, W / 2 + tw / 2 + 26 + 8, 336 + 8), fill=INK)
        d.rectangle((W / 2 - tw / 2 - 26, 268, W / 2 + tw / 2 + 26, 336), fill=GOLD, outline=INK, width=5)
        d.text((W / 2 - tw / 2, 274), tag, font=f_tag, fill=INK, **KW)
        if panel is not None:
            pf = panel_frame(t)
            e = backout(t / 0.6)
            pf2 = pf if e >= 1 else pf.resize((max(1, int(pf.width * e)), max(1, int(pf.height * e))), Image.BILINEAR)
            place(img, pf2, W / 2, 770)
        cur = None
        for ci, (ts, txt) in enumerate(timeline):
            if t >= ts: cur = (ci, ts, txt)
        if cur:
            ci, ts, txt = cur
            draw_chunk(img, ci, txt, t - ts, W / 2, BUB_Y)
            m = re.search(r"\S*[\d۰-۹]\S*", txt)
            if m and t - ts < 2.2:
                place(img, burst(m.group().strip("،.؛:!؟"), t - ts), W - 190, 520 if panel is not None else 560)
        # progress bar
        d.rectangle((0, H - 16, W * min(1, t / outro_t), H), fill=RED)
        d.line((0, H - 17, W, H - 17), fill=INK, width=3)
    else:
        # outro: big logo reveal
        p = (t - outro_t) / 0.8
        s = 0.6 + 0.4 * ease(p)
        lw = int(720 * s); big = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
        big.putalpha(Image.eval(big.getchannel("A"), lambda v, a=ease(p): int(v * a)))
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse((W / 2 - 430, 560, W / 2 + 430, 1300), fill=(60, 120, 255, int(70 * ease(p))))
        img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(90)))
        img.alpha_composite(big, ((W - big.width) // 2, 930 - big.height // 2))
        q = ease((t - outro_t - 0.5) / 0.6)
        for i, (txt, f, col) in enumerate((("همیشه چیلک پرواز", f_out, WHITE),
                                            ("واردکننده‌ی خودروهای اروپایی، ژاپنی و چینی", f_out2, (190, 205, 235)))):
            s2 = fa(txt); tw = d.textlength(s2, font=f, **KW)
            d.text((W / 2 - tw / 2, 1290 + i * 90 + (1 - q) * 40), s2, font=f, fill=col + (int(255 * q),), **KW)
    frame = img.convert("RGB")
    if cover is None and t >= 1.2: cover = frame
    ff.stdin.write(frame.tobytes())
try:
    BANNER = make_cover()
except Exception as e:
    print("cover failed", e); BANNER = None
if BANNER is not None:                      # end card = banner (like + support); Instagram uses it as the reel cover
    for _ in range(int(END_SEC * FPS)): ff.stdin.write(BANNER.tobytes())
    open("/tmp/cover_ms", "w").write(str(int((DUR + END_SEC / 2) * 1000)))
ff.stdin.close(); ff.wait()
(BANNER or cover or frame).save(f"{OUT}/{ID}.jpg", quality=90)
if voice.startswith(OUT) and os.path.exists(voice): os.remove(voice)
print("done", ID, f"{DUR:.1f}s", "raqm" if RAQM else "basic", "timing" if starts else "proportional")
