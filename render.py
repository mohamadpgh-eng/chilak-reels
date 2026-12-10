"""Chilak Parvaz reel renderer: photo + Persian headline -> 1080x1920 MP4 (10s, slow zoom) + cover JPG.
Runs on GitHub Actions (free). Input via env: ID, TITLE, PHOTO.
"""
import os, io, subprocess, textwrap, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

W, H = 1080, 1920
BLUE, RED, WHITE = (18, 52, 140), (200, 30, 45), (255, 255, 255)
ID, TITLE, PHOTO = os.environ["ID"], os.environ["TITLE"].strip(), os.environ.get("PHOTO", "")
OUT = "docs/r"
os.makedirs(OUT, exist_ok=True)
FONT_B = "fonts/Vazirmatn-Black.ttf"
FONT_R = "fonts/Vazirmatn-Medium.ttf"
RAQM = features.check("raqm")


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC)


def fa(s):
    if RAQM:
        return s
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(s))


def text_rtl(draw, xy_right, y, s, f, fill):
    s2 = fa(s)
    kw = {"direction": "rtl", "language": "fa"} if RAQM else {}
    w = draw.textlength(s2, font=f, **kw)
    draw.text((xy_right - w, y), s2, font=f, fill=fill, **kw)


def load_photo():
    try:
        if os.path.exists(PHOTO):
            return Image.open(PHOTO).convert("RGB")
        req = urllib.request.Request(PHOTO, headers={"User-Agent": "Mozilla/5.0 ChilakReels"})
        return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")
    except Exception as e:
        print("photo failed:", e)
        img = Image.new("RGB", (W, H), BLUE)
        return img


def cover(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


photo = load_photo()
# background layer (slow zoom by ffmpeg): blurred, darkened full-screen version of the photo
bg = cover(photo, W, H).filter(ImageFilter.GaussianBlur(30))
bg = Image.blend(bg, Image.new("RGB", (W, H), (10, 16, 40)), 0.35)
bg.save(f"{OUT}/{ID}_bg.jpg", quality=92)

# whole photo, never cropped: fit inside the free area between the top bar and the headline
BOX_W, BOX_H, BOX_TOP = W - 40, 960, 332
r = min(BOX_W / photo.width, BOX_H / photo.height)
ph = photo.resize((int(photo.width * r), int(photo.height * r)), Image.LANCZOS)
px, py = (W - ph.width) // 2, BOX_TOP + (BOX_H - ph.height) // 2

# overlay layer (static): brand bars + headline
ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(ov)
d.rectangle((px - 4, py - 4, px + ph.width + 3, py + ph.height + 3), fill=(255, 255, 255, 230))
ov.paste(ph, (px, py))
d.rectangle((0, 0, W, 300), fill=BLUE + (235,))
d.rectangle((0, 300, W, 312), fill=RED + (255,))
text_rtl(d, W - 60, 70, "مجله واردات خودرو", font(FONT_B, 72), WHITE)
d.text((60, 190), "CHILAK PARVAZ", font=font(FONT_B, 44), fill=WHITE)
# bottom gradient
for i in range(700):
    a = int(235 * (i / 700))
    d.line((0, H - 700 + i, W, H - 700 + i), fill=(8, 14, 40, a))
# headline (wrapped, max 4 lines)
tf = font(FONT_B, 66)
words, lines, cur = TITLE.split(), [], ""
for w_ in words:
    t = (cur + " " + w_).strip()
    if d.textlength(fa(t), font=tf) > W - 140 and cur:
        lines.append(cur); cur = w_
    else:
        cur = t
if cur: lines.append(cur)
lines = lines[:4]
y = H - 230 - len(lines) * 92
d.rectangle((W - 70, y - 10, W - 58, y + len(lines) * 92 - 10), fill=RED + (255,))
for ln in lines:
    text_rtl(d, W - 90, y, ln, tf, WHITE); y += 92
d.rectangle((0, H - 120, W, H), fill=BLUE + (235,))
text_rtl(d, W - 60, H - 95, "اخبار و قیمت روز | لینک در بیو", font(FONT_R, 42), WHITE)
d.text((60, H - 92), "@chilak_parvaz", font=font(FONT_R, 40), fill=WHITE)
ov.save(f"{OUT}/{ID}_ov.png")

# cover image (also usable as 4:5 / 9:16 thumbnail)
Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB").save(f"{OUT}/{ID}.jpg", quality=90)

# optional voice-over (ElevenLabs). No key / error -> silent music-only reel as before
import hashlib, glob, json, wave
VOICE_TEXT = os.environ.get("VOICE_TEXT", "").strip()
VOICE_ID = os.environ.get("VOICE_ID", "").strip() or "zfBanOXcD2coG8ktbXsn"  # chosen Persian voice
voice = None
if os.environ.get("VOICE_FILE"):
    voice = os.environ["VOICE_FILE"]
elif VOICE_TEXT:
    from free_tts import say
    for model in (("eleven_v3", "eleven_multilingual_v2") if os.environ.get("ELEVEN_KEY") else ()):
        try:
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128",
                data=json.dumps({"text": VOICE_TEXT.replace("چیلک پرواز", "چیلَک، پرواز").replace("چیلک", "چیلَک"), "model_id": model}).encode(),
                headers={"xi-api-key": os.environ["ELEVEN_KEY"], "Content-Type": "application/json", "Accept": "audio/mpeg"})
            open(f"{OUT}/{ID}_voice.mp3", "wb").write(urllib.request.urlopen(req, timeout=120).read())
            voice = f"{OUT}/{ID}_voice.mp3"; print("voice ok:", model, VOICE_ID); break
        except Exception as e:
            print("voice failed", model, e)
    if not voice and say(VOICE_TEXT, f"{OUT}/{ID}_voice.mp3") is not None: voice = f"{OUT}/{ID}_voice.mp3"
DUR = 10.0
if voice:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", voice, "-ac", "1", "-ar", "16000", f"{OUT}/{ID}_v.wav"], check=True)
    with wave.open(f"{OUT}/{ID}_v.wav") as w:
        DUR = min(60.0, max(8.0, w.getnframes() / w.getframerate() + 1.5))
    os.remove(f"{OUT}/{ID}_v.wav")
FR = int(DUR * 30)

# video: slow zoom on blurred background, static overlay (photo + text), voice + original music underneath
tracks = sorted(glob.glob("music/*.m4a"))
audio = ["-i", tracks[int(hashlib.md5(ID.encode()).hexdigest(), 16) % len(tracks)]] if tracks else \
    ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
if voice:
    audio += ["-i", voice]
    amix = "[2:a]volume=0.18,afade=t=in:d=0.5[m];[3:a]adelay=400|400,volume=1.6[vo];[m][vo]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=%.2f:d=1.2,aresample=44100[a]" % (DUR - 1.2)
else:
    amix = "[2:a]afade=t=out:st=%.2f:d=1.5,aresample=44100[a]" % (DUR - 1.5)
subprocess.run([
    "ffmpeg", "-y", "-loop", "1", "-i", f"{OUT}/{ID}_bg.jpg", "-i", f"{OUT}/{ID}_ov.png", "-stream_loop", "-1", *audio,
    "-filter_complex",
    f"[0]scale=2160:3840,zoompan=z='min(zoom+{0.18 / FR:.6f},1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={FR}:s=1080x1920:fps=30[v];"
    "[v][1]overlay=0:0,format=yuv420p[out];" + amix,
    "-map", "[out]", "-map", "[a]", "-t", f"{DUR:.2f}", "-r", "30",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high", "-movflags", "+faststart",
    "-c:a", "aac", "-b:a", "128k", "-ar", "44100", f"{OUT}/{ID}.mp4"], check=True)
for f in (f"{OUT}/{ID}_bg.jpg", f"{OUT}/{ID}_ov.png", f"{OUT}/{ID}_voice.mp3"):
    if os.path.exists(f): os.remove(f)
print("done", ID, "raqm" if RAQM else "basic")
