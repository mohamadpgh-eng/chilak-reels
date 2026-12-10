"""Motion for still car cut-outs: depth-based 3D parallax + drive-in, suspension bounce, dust, speed lines.
All free and CPU-only (Depth-Anything-V2-Small via transformers; falls back to a synthetic depth map)."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

_DEPTH = None


def depth_of(rgba):
    """0..1 depth map (1 = nearest) for an RGBA cut-out."""
    global _DEPTH
    a = np.asarray(rgba.getchannel("A"), np.float32) / 255
    try:
        if _DEPTH is None:
            from transformers import pipeline
            _DEPTH = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
        d = _DEPTH(rgba.convert("RGB"))["depth"].resize(rgba.size)
        d = np.asarray(d, np.float32)
        d = (d - d[a > 0.5].min()) / (np.ptp(d[a > 0.5]) + 1e-6) if (a > 0.5).any() else d / 255
    except Exception as e:
        print("depth model failed, synthetic depth", e)
        h, w = a.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = 1 - np.sqrt(((xx - w / 2) / (w / 2)) ** 2 * 0.6 + ((yy - h * 0.6) / h) ** 2)
    d = np.clip(d, 0, 1) * a
    return np.asarray(Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), np.float32) / 255


class Car:
    """a cut-out with its depth map, rendered at a fixed width with parallax."""

    def __init__(self, rgba, width):
        h = int(rgba.height * width / rgba.width)
        self.im = rgba.resize((width, h), Image.LANCZOS)
        self.arr = np.asarray(self.im).copy()
        self.d = depth_of(self.im)
        yy, xx = np.mgrid[0:h, 0:width].astype(np.float32)
        self.xx, self.yy = xx, yy
        a = self.arr[..., 3]
        ys, xs = np.nonzero(a > 40)
        self.bottom = int(ys.max()) if len(ys) else h
        self.left, self.right = (int(xs.min()), int(xs.max())) if len(xs) else (0, width)

    def parallax(self, ox, oy):
        """shift near parts more than far parts (orbit-camera feel)."""
        import cv2
        mx = self.xx - ox * (self.d - 0.5)
        my = self.yy - oy * (self.d - 0.5)
        out = cv2.remap(self.arr, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        return Image.fromarray(out, "RGBA")


def ease(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3


def car_frame(canvas, car, lt, shot, cy, W):
    """draw one shot of `car` on `canvas` at local time lt (s since the shot started)."""
    d = ImageDraw.Draw(canvas, "RGBA")
    side = 1 if shot % 2 == 0 else -1          # alternate entry side
    arrive = 0.5
    p = ease(lt / arrive)
    x_off = int((1 - p) * side * W * 1.1)
    speed = (1 - p) if lt < arrive else 0
    # speed lines while driving in
    if speed > 0.05:
        rnd = random.Random(shot * 99 + int(lt * 30))
        for _ in range(10):
            y = cy + rnd.randint(-260, 200); x = rnd.randint(0, W); L = int(160 + 300 * speed)
            d.line([(x, y), (x + side * L, y)], fill=(255, 255, 255, int(170 * speed)), width=rnd.choice([4, 6, 8]))
    # suspension: damped bounce after the stop, plus a tiny tilt
    t2 = max(0.0, lt - arrive)
    bounce = 22 * math.exp(-5 * t2) * math.sin(16 * t2) if lt >= arrive else -10 * speed
    tilt = side * (-4 * speed + 3 * math.exp(-5 * t2) * math.sin(16 * t2 + 1) if lt >= arrive else -4 * speed)
    # slow orbit after arrival (depth parallax)
    orb = min(1.0, t2 / 2.0)
    ox = 26 * math.sin(orb * math.pi - math.pi / 2) * side
    oy = 8 * math.sin(lt * 2.0)
    im = car.parallax(ox, oy)
    if speed > 0.05:  # motion blur
        import cv2
        k = max(3, int(40 * speed)) | 1
        im = Image.fromarray(cv2.blur(np.asarray(im), (k, 1)), "RGBA")
    if abs(tilt) > 0.05:
        im = im.rotate(tilt, resample=Image.BICUBIC, center=(im.width / 2, car.bottom))
    x = (W - im.width) // 2 + x_off
    y = int(cy - im.height / 2 + bounce)
    # ground shadow
    sw = int((car.right - car.left) * 0.95)
    sh = Image.new("RGBA", (sw, 70), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((0, 0, sw, 70), fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    canvas.paste(sh, (x + car.left + (car.right - car.left - sw) // 2, int(cy - im.height / 2 + car.bottom - 30)), sh)
    canvas.paste(im, (x, y), im)
    # dust puffs when braking
    if arrive * 0.6 < lt < arrive + 0.9:
        k = (lt - arrive * 0.6) / 1.2
        rnd = random.Random(shot)
        gy = int(cy - im.height / 2 + car.bottom)
        for j in range(9):
            wx = x + (car.left if side > 0 else car.right) + rnd.randint(-40, 40) + int(side * k * rnd.randint(40, 160))
            r = int(18 + 70 * k * rnd.uniform(0.6, 1.2))
            al = int(130 * (1 - k))
            if al > 0:
                d.ellipse((wx - r, gy - r * 0.7 - rnd.randint(0, 30), wx + r, gy + r * 0.5), fill=(235, 225, 210, al))
    return canvas


def ensure_n(cars, n=4):
    """make sure there are at least n shots: add mirrored / re-cropped variants if needed."""
    out = list(cars)
    i = 0
    while out and len(out) < n:
        src = out[i % len(cars)]
        out.append(src.transpose(Image.FLIP_LEFT_RIGHT) if i % 2 == 0 else src)
        i += 1
    return out


def good_cutout(rgba):
    """reject broken generations: almost empty or almost full alpha."""
    a = np.asarray(rgba.getchannel("A")) > 40
    r = a.mean()
    return 0.08 < r < 0.85
