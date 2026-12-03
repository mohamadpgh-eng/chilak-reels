"""Original background tracks for Chilak reels, synthesized from scratch (no samples, no copyright).
Writes music/track{1..3}.m4a (12 s, 44.1 kHz stereo)."""
import numpy as np, subprocess, os
from scipy.signal import butter, sosfilt

SR = 44100
os.makedirs("music", exist_ok=True)
rng = np.random.default_rng(7)


def note(m):  # midi -> Hz
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a=0.01, d=0.3, s=0.6, r=0.2):
    t = np.arange(n) / SR
    e = np.ones(n) * s
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    e[:na] = np.linspace(0, 1, na)
    e[na:na + nd] = np.linspace(1, s, min(nd, max(0, n - na)))[: len(e[na:na + nd])]
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e


def lp(x, f, order=2):
    return sosfilt(butter(order, f, "low", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, "high", fs=SR, output="sos"), x)


def saw(f, n, detune=0.0):
    t = np.arange(n) / SR
    out = 0
    for d in (-detune, 0, detune):
        ph = (t * f * (1 + d)) % 1.0
        out = out + (2 * ph - 1)
    return out / 3


def kick(n=int(0.35 * SR)):
    t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def snare(n=int(0.25 * SR)):
    t = np.arange(n) / SR
    noise = hp(rng.standard_normal(n), 1500) * np.exp(-t * 18)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 25)
    return 0.6 * noise + 0.4 * tone


def hat(n=int(0.06 * SR)):
    t = np.arange(n) / SR
    return hp(rng.standard_normal(n), 7000) * np.exp(-t * 70)


def put(buf, x, start):
    s = int(start * SR)
    e = min(len(buf), s + len(x))
    if s < len(buf): buf[s:e] += x[: e - s]


def track(bpm, root, prog, style, length=12.0):
    n = int(length * SR)
    L = np.zeros(n); R = np.zeros(n)
    beat = 60 / bpm
    bar = 4 * beat
    nb = int(np.ceil(length / bar))
    for b in range(nb):
        chord = prog[b % len(prog)]
        t0 = b * bar
        # pad: detuned saws, low-passed, stereo spread
        for i, iv in enumerate(chord):
            f = note(root + iv)
            nn = int(bar * SR)
            p = lp(saw(f, nn, 0.004), 1800 if style != "calm" else 1100) * env(nn, 0.25, 0.5, 0.7, 0.3) * 0.07
            put(L, p * (0.6 + 0.4 * (i % 2)), t0); put(R, p * (1.0 - 0.4 * (i % 2)), t0)
        # bass
        for k in range(4 if style != "calm" else 2):
            dur = beat if style != "calm" else 2 * beat
            nn = int(dur * SR * 0.9)
            f = note(root + chord[0] - 12)
            tt = np.arange(nn) / SR
            bs = lp(saw(f, nn), 400) * 0.5 + np.sin(2 * np.pi * f * tt) * 0.5
            bs *= env(nn, 0.005, 0.2, 0.5, 0.05) * 0.22
            put(L, bs, t0 + k * dur); put(R, bs, t0 + k * dur)
        # pluck arpeggio (8ths)
        for k in range(8):
            iv = chord[[0, 1, 2, 1, 0, 2, 1, 2][k]] + 12 + (12 if k in (3, 7) and style == "drive" else 0)
            nn = int(beat / 2 * SR)
            tt = np.arange(nn) / SR
            f = note(root + iv)
            pl = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 9) * 0.06
            d = t0 + k * beat / 2
            put(L, pl * (0.8 if k % 2 else 0.5), d); put(R, pl * (0.5 if k % 2 else 0.8), d)
            # echo
            put(L, pl * 0.25, d + beat * 0.75); put(R, pl * 0.25, d + beat * 0.5)
        # drums
        if style != "calm":
            for k in range(4):
                put(L, kick() * 0.55, t0 + k * beat); put(R, kick() * 0.55, t0 + k * beat)
            for k in (1, 3):
                s = snare() * 0.22
                put(L, s, t0 + k * beat); put(R, s, t0 + k * beat)
            for k in range(8 if style == "pop" else 16):
                step = beat / 2 if style == "pop" else beat / 4
                h = hat() * (0.10 if k % 2 == 0 else 0.06)
                put(L, h * 0.8, t0 + k * step); put(R, h, t0 + k * step)
        else:
            for k in (0, 2):
                put(L, kick() * 0.35, t0 + k * beat); put(R, kick() * 0.35, t0 + k * beat)
    mix = np.stack([L, R], 1)
    # soft clip + normalize + fades
    mix = np.tanh(mix * 1.6) / np.tanh(1.6)
    mix /= np.max(np.abs(mix)) + 1e-9
    mix *= 0.8
    fi, fo = int(0.3 * SR), int(1.5 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return mix


TRACKS = [
    (100, 57, [[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]], "pop"),     # A minor: Am F C G — warm pop
    (118, 50, [[0, 4, 7], [7, 11, 14], [9, 12, 16], [5, 9, 12]], "drive"),  # D major: D A Bm G — upbeat
    (84, 52, [[0, 3, 7, 10], [-4, 0, 3, 7], [-7, -3, 0, 5], [-5, -2, 2, 5]], "calm"),  # E minor — calm news
]

for i, (bpm, root, prog, style) in enumerate(TRACKS, 1):
    m = track(bpm, root, prog, style)
    pcm = (m * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "aac", "-b:a", "128k", f"music/track{i}.m4a"], input=pcm, check=True)
    print("music/track%d.m4a" % i, style, bpm)
