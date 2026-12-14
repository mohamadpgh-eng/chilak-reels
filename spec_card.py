"""Chilak Parvaz «spec card» reel: clean branded template (logo, title, real car photo, animated spec cards).
usage: python spec_card.py data.json out.mp4"""
import sys, json, math, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
D = json.load(open(sys.argv[1])); OUT = sys.argv[2]
DUR = D.get("duration", 13)
BG1, BG2 = (240, 236, 231), (226, 219, 212)
INK, MUTED, RED, CARD = (24, 26, 32), (112, 106, 100), (196, 30, 42), (250, 248, 245)
BLUE = (46, 112, 176)
from PIL import features
RAQM = features.check("raqm")
KW = {"direction": "rtl", "language": "fa"} if RAQM else {}
L = ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC
FD = D.get("fontdir", "fonts")
def F(name, s): return ImageFont.truetype(f"{FD}/{name}", s, layout_engine=L)
TITR = lambda s: F(D.get("titr", "Vazirmatn-Black.ttf"), s)
VB = lambda s: F("Vazirmatn-Bold.ttf", s)
VM = lambda s: F("Vazirmatn-Medium.ttf", s)
EN = lambda s: ImageFont.truetype(f"{FD}/Vazirmatn-Bold.ttf", s)
def fa(t):
    if RAQM: return t
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(t))

def ease(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3
def prog(t, a, d=0.6): return ease((t - a) / d)

# ---------- static layers ----------
bg = Image.new("RGB", (W, H), BG1)
g = Image.new("L", (W, H)); gd = ImageDraw.Draw(g)
for r in range(1400, 0, -20):
    gd.ellipse((W / 2 - r, 700 - r * 0.8, W / 2 + r, 700 + r * 0.8), fill=int(255 * (1 - r / 1400)))
bg = Image.composite(bg, Image.new("RGB", (W, H), BG2), g.filter(ImageFilter.GaussianBlur(60)))

logo = Image.open(D.get("logo", "logo.png")).convert("RGBA")
logo = logo.resize((200, int(200 * logo.height / logo.width)), Image.LANCZOS)

def rounded_mask(size, rad):
    m = Image.new("L", size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), rad, fill=255); return m

def shadow(size, rad, blur=28, alpha=60):
    pad = blur * 2; s = Image.new("RGBA", (size[0] + pad * 2, size[1] + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle((pad, pad + 14, pad + size[0], pad + size[1] + 14), rad, fill=(60, 40, 30, alpha))
    return s.filter(ImageFilter.GaussianBlur(blur)), pad

# car card
CX0, CY0, CW, CH = 60, 500, 960, 560
if D.get("photo"):
    car = Image.open(D["photo"]); car = car.convert("RGBA" if car.mode in ("RGBA", "LA", "P") and D["photo"].endswith(".png") else "RGB")
else:  # no verified photo of the exact car -> branded panel instead of an unrelated picture
    car = Image.new("RGB", (CW, CH), (14, 30, 66)); _cd = ImageDraw.Draw(car)
    for _y in range(CH):
        _k = _y / CH; _cd.line((0, _y, CW, _y), fill=(int(14 + 22 * _k), int(30 + 40 * _k), int(66 + 70 * _k)))
    _lg = Image.open(D.get("logo", "logo.png")).convert("RGBA"); _lg = _lg.resize((340, int(340 * _lg.height / _lg.width)), Image.LANCZOS)
    _wh = Image.new("RGBA", _lg.size, (255, 255, 255, 255)); _wh.putalpha(_lg.getchannel("A"))
    car.paste(_wh, ((CW - _lg.width) // 2, int(CH * 0.42 - _lg.height / 2)), _wh)
    _cd.text((CW / 2, CH * 0.80), fa(D.get("label") or "مجله واردات خودرو"), font=VB(44), fill=(255, 255, 255), anchor="mm", **KW)
for box in D.get("hide", []):  # cover AI-garbled plates etc.
    ImageDraw.Draw(car).rounded_rectangle(box, 8, fill=(30, 30, 32))
crop = D.get("crop")
if crop: car = car.crop(crop)
CUT = car.mode == "RGBA"  # background already removed -> car on a white card with a soft floor shadow
if CUT:
    _fl = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(_fl).ellipse((CW * 0.14, CH * 0.80, CW * 0.86, CH * 0.92), fill=110)
    FLOOR = _fl.filter(ImageFilter.GaussianBlur(22))
def car_frame(zoom):
    if CUT:
        base = Image.new("RGB", (CW, CH), (255, 255, 255))
        base.paste((205, 205, 210), (0, 0), FLOOR)
        s = min(CW * 0.86 / car.width, CH * 0.74 / car.height) * zoom
        im = car.resize((int(car.width * s), int(car.height * s)), Image.LANCZOS)
        base.paste(im, ((CW - im.width) // 2, int(CH * 0.86) - im.height), im)
        return base
    s = max(CW / car.width, CH / car.height) * zoom
    im = car.resize((int(car.width * s), int(car.height * s)), Image.LANCZOS)
    x = (im.width - CW) // 2; y = (im.height - CH) // 2
    return im.crop((x, y, x + CW, y + CH))
card_sh, card_pad = shadow((CW, CH), 44)
cmask = rounded_mask((CW, CH), 44)

# spec rows
ROWS = D["specs"]; RX, RW, RH, RY0, RGAP = 60, 960, 112, 1110, 16
row_imgs = []
for i, (lab, val) in enumerate(ROWS):
    im = Image.new("RGBA", (RW, RH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    hl = i == D.get("highlight", 0)
    d.rounded_rectangle((0, 0, RW - 1, RH - 1), 30, fill=CARD + (255,), outline=RED if hl else (225, 218, 210), width=4 if hl else 2)
    d.ellipse((RW - 58, RH / 2 - 9, RW - 40, RH / 2 + 9), fill=RED if hl else BLUE)
    fl = VB(38)
    while d.textlength(fa(lab), font=fl, **KW) > RW * 0.48 and fl.size > 24: fl = VB(fl.size - 2)
    lw_ = d.textlength(fa(lab), font=fl, **KW)
    fv = VM(34)
    while d.textlength(fa(val), font=fv, **KW) > RW - lw_ - 150 and fv.size > 22: fv = VM(fv.size - 2)
    d.text((RW - 76, RH / 2), fa(lab), font=fl, fill=INK, anchor="rm", **KW)
    d.text((36, RH / 2), fa(val), font=fv, fill=RED if hl else MUTED, anchor="lm", **KW)
    row_imgs.append(im)
row_sh, row_pad = shadow((RW, RH), 30, 18, 35)

def paste_a(base, im, xy, a):
    if a <= 0: return
    if a < 1:
        im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    base.alpha_composite(im, (int(xy[0]), int(xy[1])))

def text_img(txt, font, fill):
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    txt = fa(txt); b = d0.textbbox((0, 0), txt, font=font, **KW); w, h = b[2] - b[0] + 20, b[3] - b[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - b[0], 20 - b[1]), txt, font=font, fill=fill, **KW)
    return im

lab_im = text_img("— " + D["label"], VB(34), RED)
TS = 112  # shrink the headline until title + accent fit on one line
while True:
    t1 = text_img(D["title"], TITR(TS), INK)
    t2 = text_img(D["title_accent"], TITR(TS), RED) if D["title_accent"].strip() else Image.new("RGBA", (20, 1))
    if t1.width + t2.width + 6 <= W - 120 or TS <= 56: break
    TS -= 6
TY = 318 + (112 - TS) * 0.6
sub_im = text_img(D["subtitle"], VM(34), MUTED)
en_im = Image.new("RGBA", (CW, 70), (0, 0, 0, 0))
if D.get("en_tag"):
    _ed = ImageDraw.Draw(en_im); _tw = _ed.textlength(D["en_tag"], font=EN(30))
    _ed.rounded_rectangle((22, 22, 46 + _tw, 70), 22, fill=(255, 255, 255, 215)); _ed.text((34, 28), D["en_tag"], font=EN(30), fill=INK)
CTW = 820 if D.get("char") else 960
cta = Image.new("RGBA", (CTW, 120), (0, 0, 0, 0)); cd = ImageDraw.Draw(cta)
cd.rounded_rectangle((0, 0, CTW - 1, 119), 60, fill=INK)
cd.text((CTW / 2, 60), fa(D["cta"]), font=VB(34 if D.get("char") else 40), fill=(255, 255, 255), anchor="mm", **KW)
# hook: red pill on the photo card's bottom edge ("the last fact matters most") -> people watch to the end
HOOK = (D.get("hook") or "").strip()
hook_im = None
if HOOK:
    _d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1))); fh = VB(40)
    while _d0.textlength(fa(HOOK), font=fh, **KW) > 860 and fh.size > 26: fh = VB(fh.size - 2)
    _hw = int(_d0.textlength(fa(HOOK), font=fh, **KW)) + 96
    hook_im = Image.new("RGBA", (_hw, 96), (0, 0, 0, 0)); _hd = ImageDraw.Draw(hook_im)
    _hd.rounded_rectangle((0, 0, _hw - 1, 95), 48, fill=RED + (255,))
    _hd.text((_hw / 2, 48), fa(HOOK), font=fh, fill=(255, 255, 255), anchor="mm", **KW)
CHARS = []
for f in D.get("char", []):
    c = Image.open(f).convert("RGBA"); c = c.resize((int(190 * c.width / c.height), 190), Image.LANCZOS); CHARS.append(c)
foot = text_img("@chilak_parvaz  |  همیشه چیلک پرواز", VM(28), MUTED)

def frame(t):
    im = bg.convert("RGBA")
    # logo + line
    a = prog(t, 0.0, 0.5); paste_a(im, logo, (W / 2 - logo.width / 2, 60 - 30 * (1 - a)), a)
    lw = int(820 * prog(t, 0.2, 0.8))
    if lw > 2:
        ln = Image.new("RGBA", (lw, 4)); ld = ImageDraw.Draw(ln)
        for x in range(lw):
            k = x / max(1, lw - 1); ld.line((x, 0, x, 3), fill=tuple(int(BLUE[c] * (1 - k) + RED[c] * k) for c in range(3)) + (255,))
        im.alpha_composite(ln, (int(W / 2 - lw / 2), 255))
    # title block (right aligned)
    a = prog(t, 0.15); paste_a(im, lab_im, (W - 60 - lab_im.width + 40 * (1 - a), 282), a)
    a = prog(t, 0.25, 0.7); x = W - 60 - t1.width
    paste_a(im, t1, (x + 60 * (1 - a), TY), a)
    a2 = prog(t, 0.45, 0.7); paste_a(im, t2, (x - t2.width - 6 - 60 * (1 - a2), TY), a2)
    a = prog(t, 0.7); paste_a(im, sub_im, (W - 60 - sub_im.width, 445 + 20 * (1 - a)), a)
    # car card
    a = prog(t, 0.6, 0.9); dy = 80 * (1 - a)
    if a > 0:
        paste_a(im, card_sh, (CX0 - card_pad, CY0 - card_pad + dy), a)
        c = car_frame((0.96 + 0.06 * min(1, t / DUR)) if CUT else (1.10 - 0.08 * min(1, t / DUR))).convert("RGBA"); c.putalpha(cmask)
        paste_a(im, c, (CX0, CY0 + dy), a)
        paste_a(im, en_im, (CX0, CY0 + dy), prog(t, 1.2))
    # hook
    if hook_im is not None:
        a = prog(t, 0.9, 0.5)
        s = (1 + 0.03 * math.sin((t - 1.4) * 5)) if a >= 1 else 0.85 + 0.15 * a
        h2 = hook_im.resize((int(hook_im.width * s), int(hook_im.height * s)), Image.LANCZOS) if s != 1 else hook_im
        paste_a(im, h2, (W / 2 - h2.width / 2, CY0 + CH - h2.height / 2 - 6), a)
    # rows
    for i, r in enumerate(row_imgs):
        st = D.get("row_times", [1.6 + k * 0.45 for k in range(len(row_imgs))])[i]; a = prog(t, st, 0.55)
        y = RY0 + i * (RH + RGAP); x = RX + 120 * (1 - a)
        paste_a(im, row_sh, (x - row_pad, y - row_pad), a); paste_a(im, r, (x, y), a)
    # cta pulse
    st = D.get("cta_time", 1.6 + len(row_imgs) * 0.45 + 0.6); a = prog(t, st)
    s = 1 + 0.025 * math.sin(max(0, t - st) * 4) if a >= 1 else 1
    c2 = cta.resize((int(CTW * s), int(120 * s)), Image.LANCZOS) if s != 1 else cta
    cx = W - 60 - CTW / 2 if CHARS else W / 2
    paste_a(im, c2, (cx - c2.width / 2, 1680 - c2.height / 2 + 40 * (1 - a)), a)
    if CHARS:
        ca = prog(t, 1.0, 0.7); ch = CHARS[int(t * 0.7) % len(CHARS)] if t > 2 else CHARS[0]
        bob = 4 * math.sin(t * 3)
        paste_a(im, ch, (50 - 200 * (1 - ca), 1690 + bob), ca)
    paste_a(im, foot, (W / 2 - foot.width / 2, 1790), prog(t, st + 0.3))
    # fade out
    if t > DUR - 0.5:
        k = (t - (DUR - 0.5)) / 0.5; im = Image.blend(im, Image.new("RGBA", (W, H), BG1 + (255,)), k * 0.6)
    return im.convert("RGB")

if "--still" in sys.argv:
    frame(DUR - 1).save(OUT); sys.exit()
AUD = []
if D.get("voice"): AUD += ["-i", D["voice"]]
if D.get("music"): AUD += ["-i", D["music"]]
if len(AUD) == 4: AMAP = ["-filter_complex", "[1:a]volume=1.0[v];[2:a]volume=0.12[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
elif AUD: AMAP = ["-map", "0:v", "-map", "1:a"]
else: AMAP = []
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *AUD, *AMAP,
                      "-t", f"{DUR:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for n in range(int(DUR * FPS)):
    p.stdin.write(frame(n / FPS).tobytes())
p.stdin.close(); p.wait()
if D.get("cover"): frame(DUR - 1).save(D["cover"], quality=88)
