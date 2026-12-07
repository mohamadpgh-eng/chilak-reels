"""Chilak Parvaz kinetic-text reel: no photo, voice-over (ElevenLabs with word timing), animated
Persian text chunks synced to the voice, brand logo on top and a logo reveal at the end.
env: ID, VOICE_TEXT, ELEVEN_KEY, VOICE_ID (optional), VOICE_FILE (local test only)."""
import os, re, json, math, base64, random, hashlib, glob, subprocess, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

W, H, FPS = 1080, 1920, 30
NAVY, BLUE, RED, WHITE, GOLD = (8, 14, 36), (36, 110, 210), (214, 40, 52), (255, 255, 255), (255, 196, 60)
ID = os.environ["ID"]
TEXT = re.sub(r"\s+", " ", os.environ.get("VOICE_TEXT", "")).strip()
VOICE_ID = os.environ.get("VOICE_ID", "").strip() or "pqHfZKP75CvOlQylNhV4"  # Bill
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
    ew = say(TEXT, voice)
    if ew is not None: starts = char_starts(TEXT, ew)
    for model in (() if ew is not None or not os.environ.get("ELEVEN_KEY") else ("eleven_v3", "eleven_multilingual_v2")):
        try:
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}/with-timestamps?output_format=mp3_44100_128",
                data=json.dumps({"text": TEXT, "model_id": model}).encode(),
                headers={"xi-api-key": os.environ["ELEVEN_KEY"], "Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=180).read())
            open(voice, "wb").write(base64.b64decode(r["audio_base64"]))
            al = r.get("alignment") or r.get("normalized_alignment") or {}
            if al.get("characters") and len(al["characters"]) == len(TEXT):
                starts = al["character_start_times_seconds"]
            print("voice ok:", model, "timing", bool(starts)); break
        except Exception as e:
            print("voice failed", model, e)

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


# ---- comic photo panel (news photo, if any) ----
panel = None
PHOTO = os.environ.get("PHOTO", "").strip()
if PHOTO.startswith("http") or os.path.isfile(PHOTO):
    try:
        if os.path.isfile(PHOTO):
            src = Image.open(PHOTO).convert("RGB")
        else:
            req = urllib.request.Request(PHOTO, headers={"User-Agent": "Mozilla/5.0"})
            open(f"{OUT}/{ID}_src", "wb").write(urllib.request.urlopen(req, timeout=60).read())
            src = Image.open(f"{OUT}/{ID}_src").convert("RGB"); os.remove(f"{OUT}/{ID}_src")
        PW, PH = 900, 600
        src = ImageOps.fit(src, (int(PW * 1.12), int(PH * 1.12)), Image.LANCZOS)
        col = ImageOps.posterize(ImageEnhance.Color(ImageEnhance.Contrast(src).enhance(1.35)).enhance(1.5), 3)
        edge = src.convert("L").filter(ImageFilter.FIND_EDGES).point(lambda v: 0 if v > 38 else 255)
        edge = edge.filter(ImageFilter.MinFilter(3))
        comic = Image.composite(col, Image.new("RGB", col.size, INK), edge)
        ht = Image.new("RGBA", col.size, (0, 0, 0, 0))
        hd = ImageDraw.Draw(ht)
        for yy in range(0, col.size[1], 12):
            for xx in range((yy // 12 % 2) * 6, col.size[0], 12):
                hd.ellipse((xx - 2, yy - 2, xx + 2, yy + 2), fill=(0, 0, 0, 40))
        panel = Image.alpha_composite(comic.convert("RGBA"), ht)
    except Exception as e:
        print("photo failed", e)


def panel_frame(t):
    """Ken-Burns crop of the comic photo inside a thick black/white comic frame, slightly tilted."""
    PW, PH = 900, 600
    z = 1.12 - 0.12 * min(1, t / max(1, DUR))
    cw, ch = int(PW * z), int(PH * z)
    ox = (panel.width - cw) // 2; oy = (panel.height - ch) // 2
    im = panel.crop((ox, oy, ox + cw, oy + ch)).resize((PW, PH), Image.BILINEAR)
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


# ---------- 4) frames -> ffmpeg ----------
tracks = sorted(glob.glob("music/*.m4a"))
music = tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)] if tracks else None
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
       "-i", voice]
if music: cmd += ["-stream_loop", "-1", "-i", music]
af = ("[1:a]adelay=350|350,volume=1.6[vo];[2:a]volume=0.16[m];[vo][m]amix=inputs=2:duration=longest:normalize=0,"
      f"atrim=0:{DUR:.2f},afade=t=out:st={DUR - 1.2:.2f}:d=1.2[a]") if music else "[1:a]adelay=350|350[a]"
cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]", "-t", f"{DUR:.2f}",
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
ff.stdin.close(); ff.wait()
(cover or frame).save(f"{OUT}/{ID}.jpg", quality=88)
if voice.startswith(OUT) and os.path.exists(voice): os.remove(voice)
print("done", ID, f"{DUR:.1f}s", "raqm" if RAQM else "basic", "timing" if starts else "proportional")
