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
# background layer (zoomed by ffmpeg): blurred cover + sharp photo band in the middle
bg = cover(photo, W, H).filter(ImageFilter.GaussianBlur(28))
band = cover(photo, W, 1080)
bg.paste(band, (0, 330))
bg.save(f"{OUT}/{ID}_bg.jpg", quality=92)

# overlay layer (static): brand bars + headline
ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(ov)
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

# 10s video: slow zoom on background, static overlay, silent stereo AAC track
subprocess.run([
    "ffmpeg", "-y", "-loop", "1", "-i", f"{OUT}/{ID}_bg.jpg", "-i", f"{OUT}/{ID}_ov.png",
    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
    "-filter_complex",
    "[0]scale=2160:3840,zoompan=z='min(zoom+0.0007,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=300:s=1080x1920:fps=30[v];[v][1]overlay=0:0,format=yuv420p[out]",
    "-map", "[out]", "-map", "2:a", "-t", "10", "-r", "30",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high", "-movflags", "+faststart",
    "-c:a", "aac", "-b:a", "128k", "-shortest", f"{OUT}/{ID}.mp4"], check=True)
for f in (f"{OUT}/{ID}_bg.jpg", f"{OUT}/{ID}_ov.png"):
    os.remove(f)
print("done", ID, "raqm" if RAQM else "basic")
