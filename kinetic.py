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

# ---------- 3) static layers ----------
bg = Image.new("RGB", (W, H), NAVY)
gd = ImageDraw.Draw(bg)
for y in range(H):
    k = y / H
    gd.line((0, y, W, y), fill=(int(8 + 14 * k), int(14 + 10 * k), int(36 + 34 * (1 - abs(k - .5) * 2))))
glow = Image.new("L", (W, H), 0)
ImageDraw.Draw(glow).ellipse((W / 2 - 520, H / 2 - 620, W / 2 + 520, H / 2 + 420), fill=70)
bg = Image.composite(Image.new("RGB", (W, H), (30, 60, 140)), bg, glow.filter(ImageFilter.GaussianBlur(160)))

logo = Image.open("logo.png").convert("RGBA")
small = logo.resize((250, int(logo.height * 250 / logo.width)), Image.LANCZOS)
f_chunk = font("Black", 92)
f_tag = font("Medium", 40)
f_out = font("Black", 54)
f_out2 = font("Medium", 40)
rng = random.Random(int(hashlib.md5(ID.encode()).hexdigest(), 16) % 9999)
parts = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.5, 4.5), rng.uniform(15, 60)) for _ in range(70)]


def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3


def wrap(text, f, maxw, d):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(fa(t), font=f, **KW) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur: lines.append(cur)
    return lines


def draw_chunk(img, text, p):
    """text block centered, slide-up + fade in; hot words in red/gold."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lines = wrap(text, f_chunk, W - 160, d)
    lh = 128
    y0 = H / 2 - len(lines) * lh / 2 - 40 + (1 - ease(p)) * 70
    for i, ln in enumerate(lines):
        y = y0 + i * lh
        x = W / 2 + d.textlength(fa(ln), font=f_chunk, **KW) / 2   # right edge of centered line
        for w in ln.split():                                     # draw word by word, right to left
            ww = d.textlength(fa(w), font=f_chunk, **KW)
            hot = bool(HOT.search(w))
            if hot:
                d.rounded_rectangle((x - ww - 14, y + 8, x + 14, y + 118), 18, fill=RED + (230,))
            d.text((x - ww, y), fa(w), font=f_chunk, fill=WHITE, **KW)
            x -= ww + d.textlength(" ", font=f_chunk)
    a = int(255 * ease(p * 1.4))
    layer.putalpha(Image.eval(layer.getchannel("A"), lambda v: v * a // 255))
    img.alpha_composite(layer)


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

cover = None
for fi in range(NF):
    t = fi / FPS
    img = bg.copy().convert("RGBA")
    d = ImageDraw.Draw(img)
    # moving light streaks
    for k in range(3):
        off = (t * (90 + 40 * k) + k * 700) % (W + 1400) - 700
        st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(st).polygon([(off, 0), (off + 120, 0), (off - 500, H), (off - 620, H)], fill=(80, 140, 255, 16))
        img.alpha_composite(st)
    # particles
    for (px, py, r, sp) in parts:
        y = (py - t * sp) % H
        d.ellipse((px - r, y - r, px + r, y + r), fill=(140, 180, 255, 90))
    if t < outro_t:
        # top brand
        img.alpha_composite(small, ((W - small.width) // 2, 90))
        d.rectangle((W / 2 - 160, 300, W / 2 + 160, 306), fill=RED)
        tag = fa("مجله واردات خودرو")
        tw = d.textlength(tag, font=f_tag, **KW)
        d.rounded_rectangle((W / 2 - tw / 2 - 30, 330, W / 2 + tw / 2 + 30, 400), 35, fill=(26, 52, 120, 255))
        d.text((W / 2 - tw / 2, 336), tag, font=f_tag, fill=WHITE, **KW)
        cur = None
        for (ts, txt) in timeline:
            if t >= ts: cur = (ts, txt)
        if cur:
            draw_chunk(img, cur[1], (t - cur[0]) / 0.35)
        # progress bar
        d.rectangle((0, H - 14, W * min(1, t / outro_t), H), fill=RED)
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
