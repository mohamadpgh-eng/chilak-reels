"""«چیلک» brand character: an original cartoon pilot-mechanic guy drawn in code (no external art).
char_frame(mouth 0..1, blink bool, wave 0..1) -> RGBA image ~ 520x760."""
import math
from PIL import Image, ImageDraw

SKIN, SKIN_D = (241, 194, 150), (214, 160, 118)
HAIR = (52, 36, 28)
JACKET, JACKET_D = (30, 86, 170), (20, 60, 125)
RED, YEL, WHITE, DARK = (214, 40, 52), (255, 206, 40), (255, 255, 255), (25, 20, 30)
S = 2  # supersample


def _e(d, box, **kw):
    d.ellipse([v * S for v in box], **kw)


def _r(d, box, r, **kw):
    d.rounded_rectangle([v * S for v in box], r * S, **kw)


def _p(d, pts, **kw):
    d.polygon([(x * S, y * S) for x, y in pts], **kw)


def char_frame(mouth=0.0, blink=False, wave=0.0, logo=None):
    Wc, Hc = 520, 760
    im = Image.new("RGBA", (Wc * S, Hc * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    o = dict(outline=DARK, width=5 * S)
    # body / jacket
    _r(d, (90, 470, 430, 800), 110, fill=JACKET, **o)
    _p(d, [(260, 480), (200, 470), (260, 600)], fill=WHITE, outline=DARK, width=4 * S)   # collar L
    _p(d, [(260, 480), (320, 470), (260, 600)], fill=WHITE, outline=DARK, width=4 * S)   # collar R
    _r(d, (247, 600, 273, 800), 6, fill=JACKET_D)                                          # zip
    # chest badge (logo)
    _e(d, (300, 610, 390, 700), fill=WHITE, **o)
    if logo is not None:
        lg = logo.resize((70 * S, int(logo.height * 70 * S / logo.width)))
        im.alpha_composite(lg, (310 * S, (655 - lg.height // S // 2) * S))
    # waving arm (right side of image), raised by `wave`
    ang = -20 - 70 * wave
    sx, sy = 400, 520
    ex, ey = sx + 95 * math.cos(math.radians(ang)), sy + 95 * math.sin(math.radians(ang))
    d.line([(sx * S, sy * S), (ex * S, ey * S)], fill=JACKET, width=62 * S)
    d.line([(sx * S, sy * S), (ex * S, ey * S)], fill=DARK, width=4 * S)
    _e(d, (ex - 34, ey - 34, ex + 34, ey + 34), fill=SKIN, **o)
    # neck + head
    _r(d, (225, 400, 295, 490), 20, fill=SKIN_D, **o)
    _e(d, (120, 120, 400, 440), fill=SKIN, **o)
    _e(d, (105, 260, 150, 330), fill=SKIN, **o)  # ears
    _e(d, (370, 260, 415, 330), fill=SKIN, **o)
    # hair
    d.chord([118 * S, 100 * S, 402 * S, 330 * S], 180, 360, fill=HAIR, outline=DARK, width=5 * S)
    _p(d, [(140, 200), (200, 150), (190, 230)], fill=HAIR)
    # aviator goggles on forehead
    d.line([(122 * S, 205 * S), (398 * S, 205 * S)], fill=(90, 60, 40), width=18 * S)
    for cx in (210, 310):
        _e(d, (cx - 48, 160, cx + 48, 250), fill=(120, 200, 235), outline=DARK, width=7 * S)
        _e(d, (cx - 28, 175, cx - 8, 195), fill=WHITE)
    # brows + eyes
    d.line([(178 * S, 268 * S), (232 * S, 262 * S)], fill=HAIR, width=10 * S)
    d.line([(288 * S, 262 * S), (342 * S, 268 * S)], fill=HAIR, width=10 * S)
    for cx in (205, 315):
        if blink:
            d.line([((cx - 20) * S, 300 * S), ((cx + 20) * S, 300 * S)], fill=DARK, width=7 * S)
        else:
            _e(d, (cx - 22, 280, cx + 22, 322), fill=WHITE, outline=DARK, width=4 * S)
            _e(d, (cx - 11, 291, cx + 11, 315), fill=DARK)
            _e(d, (cx - 4, 293, cx + 3, 300), fill=WHITE)
    # nose + cheeks + mustache
    d.arc([248 * S, 300 * S, 276 * S, 345 * S], 300, 90, fill=SKIN_D, width=6 * S)
    _e(d, (160, 330, 200, 360), fill=(245, 160, 140))
    _e(d, (320, 330, 360, 360), fill=(245, 160, 140))
    _p(d, [(220, 360), (260, 350), (300, 360), (290, 372), (260, 364), (230, 372)], fill=HAIR)
    # mouth (open amount = mouth)
    mh = 6 + 46 * max(0.0, min(1.0, mouth))
    _r(d, (225, 378, 295, 378 + mh), int(min(30, mh / 2)), fill=(120, 30, 40), outline=DARK, width=4 * S)
    if mh > 22:
        _r(d, (238, 380, 282, 392), 4, fill=WHITE)
        _e(d, (240, 378 + mh - 18, 280, 378 + mh + 4), fill=(235, 110, 120))
    return im.resize((Wc, Hc), Image.LANCZOS)


if __name__ == "__main__":
    lg = Image.open("logo.png").convert("RGBA")
    row = Image.new("RGBA", (520 * 3, 760), (8, 14, 36, 255))
    for i, (m, b, w) in enumerate([(0, False, 0), (1, False, 1), (0.4, True, 0.5)]):
        row.alpha_composite(char_frame(m, b, w, lg), (520 * i, 0))
    row.save("/tmp/char.png")
