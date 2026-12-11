#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic.

A vertical (1080x1920) 44-second pilot for an 80s New Age space-magic fantasy
series.  Every pixel and every audio sample comes from this file: the nebula
fields, the star drifts, the glowing sigil mandalas, the chrome solids, the
hooded traveller and the synth-pad score are all computed here, from nothing
but arithmetic, numpy, Pillow and ffmpeg.

    python3 make_video.py preview   # the eight judged stills, as PNGs
    python3 make_video.py render    # frames -> score -> video.mp4 + keyframes.jpg
    python3 make_video.py sheet     # keyframes.jpg alone, from video.mp4
"""

import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS, DUR = 1080, 1920, 24, 44.0
NF = int(round(FPS * DUR))
HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.join(HERE, "video.mp4")
SCORE = os.path.join(HERE, "synthesised_score.wav")

DEEP = (7, 5, 26)
INDIGO = (32, 15, 82)
VIOLET = (104, 42, 178)
MAGENTA = (238, 62, 174)
CYAN = (62, 228, 255)
GOLD = (255, 210, 126)
WHITE = (248, 250, 255)
CLOTH = (10, 8, 26)

# ---------------------------------------------------------------- noise fields


def value_noise(h, w, grid, seed):
    small = np.random.default_rng(seed).random((grid, grid)).astype(np.float32)
    img = Image.fromarray((small * 255.0).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255.0


def fbm(h, w, base, octaves, seed):
    total = np.zeros((h, w), np.float32)
    norm = 0.0
    amp = 1.0
    for i in range(octaves):
        total += amp * value_noise(h, w, base * (2 ** i), seed + 17 * i)
        norm += amp
        amp *= 0.55
    return total / norm


def colorize(mask, stops):
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    out = np.zeros(mask.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(mask, pos, cols[:, c])
    return out


NEBULA_STOPS = [
    (0.00, (5, 3, 16)),
    (0.22, (18, 9, 50)),
    (0.40, (52, 20, 112)),
    (0.55, (128, 36, 164)),
    (0.68, (222, 68, 160)),
    (0.80, (86, 186, 238)),
    (0.90, (186, 230, 252)),
    (1.00, (252, 246, 255)),
]


def nebula(seed, stops=NEBULA_STOPS, cloud=1.0, deep=0.0):
    a = fbm(H, W, 3, 6, seed)
    b = fbm(H, W, 2, 5, seed + 91)
    c = fbm(H, W, 6, 4, seed + 220)
    m = np.clip(0.58 * a + 0.52 * b + 0.30 * c - 0.30 - deep, 0.0, 1.2)
    m = m ** (1.30 / max(cloud, 1e-3))
    return colorize(m, stops)


def starfield(seed, count, big=1.0):
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    r = random.Random(seed)
    for _ in range(count):
        x, y = r.random() * W, r.random() * H
        rad = (r.random() ** 3) * 2.6 * big + 0.6
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=int(130 + r.random() * 125))
    core = np.asarray(img, np.float32) / 255.0
    halo = np.asarray(img.filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255.0
    m = np.clip(core + halo * 0.5, 0, 1)
    out = np.zeros((H, W, 3), np.float32)
    for c, v in enumerate((240, 246, 255)):
        out[..., c] = m * v
    return out


def grid_plane(horizon, colour, strength, glow=1.0):
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    step, y = 3.0, horizon
    while y < H:
        d.line([(0, y), (W, y)], fill=255, width=max(1, int(1 + (y - horizon) / 260)))
        step *= 1.38
        y += step
    vx = W / 2.0
    for k in range(-18, 19):
        d.line([(vx + k * 30, horizon), (vx + k * 520, H)], fill=170, width=2)
    d.line([(0, horizon), (W, horizon)], fill=255, width=6)
    m = np.asarray(img, np.float32) / 255.0
    m = m * np.clip((np.arange(H)[:, None] - horizon) / (H - horizon) * 1.25 + 0.25, 0, 1)
    out = np.zeros((H, W, 3), np.float32)
    for c, v in enumerate(colour):
        out[..., c] = m * v * strength
    return out


# ------------------------------------------------------------------- sigils


_SIGIL_CACHE = {}


def sigil_mask(kind, size=640):
    key = (kind, size)
    if key in _SIGIL_CACHE:
        return _SIGIL_CACHE[key]
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    c = size / 2.0
    rnd = random.Random(abs(hash(kind)) % 100000)

    def ring(frac, width, fill=255):
        r = frac * size / 2.0
        d.ellipse([c - r, c - r, c + r, c + r], outline=fill, width=width)

    if kind == "ring":
        ring(0.96, 16)
        ring(0.78, 10, 235)
        ring(0.58, 8, 200)
    elif kind == "mandala":
        ring(0.97, 18)
        ring(0.82, 12, 240)
        ring(0.64, 9, 215)
        ring(0.46, 7, 190)
        for k in range(64):
            a = k * math.tau / 64
            r0, r1 = 0.97 * size / 2, (0.87 if k % 2 else 0.70) * size / 2
            d.line([c + math.cos(a) * r0, c + math.sin(a) * r0,
                    c + math.cos(a) * r1, c + math.sin(a) * r1], fill=250, width=7)
        for k in range(8):
            a = k * math.tau / 8 + 0.2
            r = 0.54 * size / 2
            d.line([c + math.cos(a) * r * 0.5, c + math.sin(a) * r * 0.5,
                    c + math.cos(a) * r * 1.55, c + math.sin(a) * r * 1.55], fill=255, width=10)
    elif kind == "runes":
        ring(0.92, 12, 235)
        ring(0.52, 8, 190)
        for k in range(22):
            a = k * math.tau / 22
            r = 0.71 * size / 2
            x, y = c + math.cos(a) * r, c + math.sin(a) * r
            if rnd.random() < 0.5:
                d.line([x - 16, y - 22, x + 14, y + 24], fill=255, width=9)
                d.line([x - 19, y + 6, x + 16, y - 8], fill=255, width=8)
            else:
                d.line([x, y - 24, x, y + 24], fill=255, width=9)
                d.line([x - 16, y - 13, x + 18, y - 3], fill=255, width=8)
    elif kind == "star":
        pts = []
        for k in range(10):
            a = k * math.pi / 5 - math.pi / 2
            rr = (0.95 if k % 2 == 0 else 0.36) * size / 2
            pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        d.polygon(pts, outline=255, width=14)
        ring(0.55, 8, 200)
    elif kind == "arc":
        d.arc([size * 0.05, size * 0.05, size * 0.95, size * 0.95], 198, 342, fill=255, width=26)
        d.arc([size * 0.17, size * 0.17, size * 0.83, size * 0.83], 208, 332, fill=225, width=18)
        d.arc([size * 0.29, size * 0.29, size * 0.71, size * 0.71], 218, 322, fill=200, width=12)
    _SIGIL_CACHE[key] = img
    return img


# ------------------------------------------------------------------ compositing


class Canvas:
    """One frame: a base plate, painterly solids and an additive light pass."""

    def __init__(self, base):
        self.base = base.copy()
        self.rgb = np.zeros((H, W, 3), np.float32)
        self.alpha = np.zeros((H, W), np.float32)
        self.light = np.zeros((H, W, 3), np.float32)

    def solid(self, rgb, alpha, x, y):
        x0, y0 = int(x - rgb.shape[1] / 2), int(y - rgb.shape[0] / 2)
        xa, ya = max(0, x0), max(0, y0)
        xb, yb = min(W, x0 + rgb.shape[1]), min(H, y0 + rgb.shape[0])
        if xa >= xb or ya >= yb:
            return
        sx, sy = xa - x0, ya - y0
        a = alpha[sy:sy + (yb - ya), sx:sx + (xb - xa)][..., None]
        col = rgb[sy:sy + (yb - ya), sx:sx + (xb - xa)]
        dst_rgb = self.rgb[ya:yb, xa:xb]
        dst_a = self.alpha[ya:yb, xa:xb][..., None]
        out_a = a + dst_a * (1.0 - a)
        safe = np.maximum(out_a, 1e-6)
        self.rgb[ya:yb, xa:xb] = (col * a + dst_rgb * dst_a * (1.0 - a)) / safe
        self.alpha[ya:yb, xa:xb] = out_a[..., 0]

    def add_light(self, rgb, alpha, x, y):
        x0, y0 = int(x - rgb.shape[1] / 2), int(y - rgb.shape[0] / 2)
        xa, ya = max(0, x0), max(0, y0)
        xb, yb = min(W, x0 + rgb.shape[1]), min(H, y0 + rgb.shape[0])
        if xa >= xb or ya >= yb:
            return
        sx, sy = xa - x0, ya - y0
        a = alpha[sy:sy + (yb - ya), sx:sx + (xb - xa)][..., None]
        self.light[ya:yb, xa:xb] += rgb[sy:sy + (yb - ya), sx:sx + (xb - xa)] * a

    def stamp(self, mask_img, colour, alpha=1.0, tint=None):
        m = np.asarray(mask_img, np.float32) / 255.0 * alpha
        rgb = np.zeros((H, W, 3), np.float32)
        rgb[...] = np.array(colour, np.float32)
        self.solid(rgb, m, W / 2.0, H / 2.0)
        if tint is not None:
            self.add_light(rgb, m * tint, W / 2.0, H / 2.0)

    def sigil(self, kind, diameter, angle, colour, centre=(W / 2, H / 2), crisp=0.85, glow=1.0):
        d = max(8, int(diameter))
        m = sigil_mask(kind).rotate(angle, resample=Image.BICUBIC, expand=False)
        m = m.resize((d, d), Image.BICUBIC)
        a = np.asarray(m, np.float32) / 255.0
        rgb = np.zeros(a.shape + (3,), np.float32)
        rgb[...] = np.array(colour, np.float32)
        if crisp:
            self.solid(rgb, a * crisp, centre[0], centre[1])
        self.add_light(rgb, a * glow, centre[0], centre[1])

    def chrome(self, pts, shift, alpha=1.0, rim=None):
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        m = np.asarray(mask, np.float32) / 255.0 * alpha
        ys = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        xs = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
        bands = 0.5 + 0.5 * np.cos((ys * 11.0 + xs * 0.5 + shift) * math.tau)
        streak = np.exp(-((ys - (0.34 + 0.12 * math.sin(shift * 4.0))) ** 2) / 0.0012)
        base = 34.0 + 168.0 * bands + 150.0 * streak
        tex = np.stack([base * 0.88 + 12.0, base * 0.97 + 10.0, base * 1.12 + 30.0], -1)
        self.solid(np.clip(tex, 0, 255), m, W / 2.0, H / 2.0)
        if rim is not None:
            edge = Image.new("L", (W, H), 0)
            ed = ImageDraw.Draw(edge)
            ed.line(list(pts) + [pts[0]], fill=255, width=7)
            self.stamp(edge, rim, 0.85, tint=0.5)

    def finish(self, gains=(1.0, 1.0, 1.0), vignette=0.55, grain=4.0, bloom=1.0, seed=0):
        base = self.base
        for c in range(3):
            base[..., c] *= gains[c]
        glow = np.clip(self.light * 0.8, 0, 255)
        small = Image.fromarray(glow.astype(np.uint8)).resize((W // 3, H // 3), Image.BILINEAR)
        warm = small.filter(ImageFilter.GaussianBlur(2.6))
        wide = small.filter(ImageFilter.GaussianBlur(13))
        back = (W, H)
        warm = np.asarray(warm.resize(back, Image.BILINEAR), np.float32)
        wide = np.asarray(wide.resize(back, Image.BILINEAR), np.float32)
        arr = base + bloom * (warm * 0.95 + wide * 0.75)
        a = self.alpha[..., None]
        arr = arr * (1.0 - a) + self.rgb * a
        if grain:
            arr = arr + np.random.default_rng(seed).integers(-6, 7, (H, W, 1)).astype(np.float32) * (grain / 6.0)
        if vignette:
            yy = np.linspace(-1.0, 1.0, H, dtype=np.float32)[:, None]
            xx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
            r = np.sqrt(xx * xx + yy * yy) / 1.35
            arr *= np.clip(1.0 - vignette * r ** 2.4, 0.10, 1.0)[..., None]
        return np.clip(arr, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------- figures


def octa(centre, size):
    """An octahedron seen edge-on: an 80s chrome solid."""
    cx, cy = centre
    return [(cx, cy - size), (cx + size * 0.60, cy), (cx, cy + size), (cx - size * 0.60, cy)]


def traveller(canvas, x, y, s, rim, facing=1.0, lamp=None, cloth=CLOTH):
    """The hooded traveller: robe, cowl, outstretched arm, staff and its sigil.

    `y` is the hem line, `s` the hem-to-crown height, `facing` +1 looking right.
    A backlight halo is placed behind the figure so its black shape reads.
    """
    hx = x + facing * 0.02 * s
    hy = y - 0.84 * s
    hr = 0.135 * s

    halo = Image.new("L", (W, H), 0)
    ImageDraw.Draw(halo).ellipse([hx - 0.40 * s, y - 1.18 * s, hx + 0.40 * s, y + 0.03 * s], fill=255)
    hm = np.asarray(halo.filter(ImageFilter.GaussianBlur(0.09 * s)), np.float32) / 255.0
    tint = np.zeros((H, W, 3), np.float32)
    tint[...] = np.array(rim, np.float32)
    canvas.add_light(tint, hm * 0.85, W / 2, H / 2)

    pool = Image.new("L", (W, H), 0)
    ImageDraw.Draw(pool).ellipse([hx - 0.35 * s, y - 1.10 * s, hx + 0.35 * s, y + 0.02 * s], fill=255)
    canvas.stamp(pool.filter(ImageFilter.GaussianBlur(0.05 * s)), (12, 9, 30), 0.30)

    clothm = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(clothm)
    d.polygon([(x - 0.26 * s, y - 0.60 * s), (x + 0.26 * s, y - 0.60 * s),
               (x + 0.22 * s, y - 0.36 * s), (x + 0.30 * s, y),
               (x + 0.13 * s, y - 0.06 * s), (x - 0.13 * s, y - 0.06 * s),
               (x - 0.30 * s, y), (x - 0.22 * s, y - 0.36 * s)], fill=255)
    d.polygon([(x - 0.06 * s, y - 0.70 * s), (x + 0.06 * s, y - 0.70 * s),
               (x + 0.05 * s, y - 0.55 * s), (x - 0.05 * s, y - 0.55 * s)], fill=255)
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=255)
    d.polygon([(hx - hr * 0.95, hy + hr * 0.25), (hx - hr * 0.80, hy - hr * 1.15),
               (hx, hy - hr * 1.75), (hx + hr * 0.90, hy - hr * 1.05),
               (hx + hr * 0.95, hy + hr * 0.35)], fill=255)
    d.polygon([(x + facing * 0.24 * s, y - 0.55 * s), (x + facing * 0.50 * s, y - 0.60 * s),
               (x + facing * 0.52 * s, y - 0.52 * s), (x + facing * 0.24 * s, y - 0.43 * s)],
              fill=255)
    if lamp:
        d.line([(x + facing * 0.52 * s, y - 1.30 * s), (x + facing * 0.60 * s, y + 0.04 * s)],
               fill=255, width=max(3, int(0.030 * s)))

    sashm = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sashm).polygon(
        [(x - 0.23 * s, y - 0.44 * s), (x + 0.23 * s, y - 0.44 * s),
         (x + 0.22 * s, y - 0.35 * s), (x - 0.22 * s, y - 0.35 * s)], fill=255)

    facem = Image.new("L", (W, H), 0)
    ImageDraw.Draw(facem).ellipse(
        [hx + facing * 0.06 * s - 0.07 * s, hy - 0.075 * s,
         hx + facing * 0.06 * s + 0.07 * s, hy + 0.085 * s], fill=255)

    rimm = Image.new("L", (W, H), 0)
    rd = ImageDraw.Draw(rimm)
    w = max(3, int(0.034 * s))
    rd.line([(hx + facing * hr * 1.25, hy + hr * 0.3), (hx + facing * hr * 1.15, hy - hr * 1.0),
             (hx + facing * hr * 0.1, hy - hr * 1.75)], fill=255, width=w)
    rd.line([(x + facing * 0.26 * s, y - 0.58 * s), (x + facing * 0.30 * s, y)],
            fill=255, width=w)
    rd.line([(x + facing * 0.24 * s, y - 0.55 * s), (x + facing * 0.52 * s, y - 0.60 * s)],
            fill=255, width=int(w * 0.8))
    rd.line([(x + facing * 0.60 * s, y + 0.02 * s), (x + facing * 0.52 * s, y - 1.30 * s)],
            fill=255, width=int(w * 0.6))

    canvas.stamp(clothm, cloth, 1.0)
    canvas.stamp(sashm, (54, 70, 124), 0.5)
    canvas.stamp(facem, (6, 30, 38), 0.9)
    if lamp:
        canvas.sigil("star", 0.30 * s, 0.0, lamp,
                     centre=(x + facing * 0.52 * s, y - 1.38 * s), crisp=0.9, glow=1.6)
        glowm = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glowm).ellipse(
            [hx + facing * 0.06 * s - 0.06 * s, hy - 0.06 * s,
             hx + facing * 0.06 * s + 0.06 * s, hy + 0.07 * s], fill=255)
        glowing = np.asarray(glowm.filter(ImageFilter.GaussianBlur(0.02 * s)), np.float32) / 255.0
        faces = np.zeros((H, W, 3), np.float32)
        faces[..., 0] = 150 * glowing
        faces[..., 1] = 235 * glowing
        faces[..., 2] = 255 * glowing
        canvas.add_light(faces, glowing * 1.1, W / 2, H / 2)
    canvas.stamp(rimm, rim, 0.95, tint=0.8)


# ---------------------------------------------------------------------- scenes


class Plates:
    """Base plates, built once, drifted per frame."""

    def __init__(self):
        self.plates = {
            "a": np.clip(nebula(11, cloud=1.05) * 0.80 + starfield(21, 560) * 0.95
                         + grid_plane(int(H * 0.60), CYAN, 0.85)
                         + grid_plane(int(H * 0.60), MAGENTA, 0.45), 0, 255),
            "b": np.clip(nebula(43, cloud=1.15, deep=0.10) * 0.92 + starfield(53, 760), 0, 255),
            "c": np.clip(nebula(71, cloud=0.85, deep=0.22) * 0.78 + starfield(83, 460)
                         + grid_plane(int(H * 0.74), VIOLET, 0.50), 0, 255),
            "d": np.clip(nebula(97, cloud=1.0, deep=0.06) * 0.86 + starfield(107, 660)
                         + grid_plane(int(H * 0.56), MAGENTA, 0.95), 0, 255),
            "e": np.clip(nebula(131, cloud=1.25) * 1.00 + starfield(149, 1000), 0, 255),
            "f": np.clip(nebula(167, cloud=1.1, deep=0.04) * 0.88 + starfield(173, 860)
                         + grid_plane(int(H * 0.80), CYAN, 0.70), 0, 255),
        }

    def get(self, key):
        return self.plates[key]


PLATES = Plates()
SCENES = [(0.0, 7.0, "a"), (7.0, 15.0, "b"), (15.0, 24.0, "c"),
          (24.0, 32.0, "d"), (32.0, 40.0, "e"), (40.0, 44.0, "f")]


def scene_of(t):
    for i, (s0, s1, key) in enumerate(SCENES):
        if t < s1 or i == len(SCENES) - 1:
            return i, (s0, s1, key)
    return 0, SCENES[0]


def frame(idx):
    t = idx / FPS
    si, (s0, s1, key) = scene_of(t)
    u = (t - s0) / (s1 - s0)
    base = np.roll(PLATES.get(key), (int(9 * math.sin(t * 0.25)), int(14 * t)), axis=(0, 1))
    if key == "e":
        gains = (1.0 + 0.30 * math.sin(u * math.pi), 1.0 - 0.12 * math.sin(u * math.pi),
                 1.0 + 0.26 * math.cos(u * math.pi * 1.2))
    else:
        gains = (1.0, 1.0, 1.04)
    c = Canvas(base)

    if key == "a":
        push = 0.72 + 0.5 * u
        c.sigil("runes", W * 0.95 * push, 10.0 * u, CYAN, centre=(W * 0.5, H * 0.38),
                crisp=0.0, glow=0.75)
        c.sigil("ring", W * 0.52 * push, -14.0 * u, GOLD, centre=(W * 0.5, H * 0.38),
                crisp=0.55, glow=0.85)
        c.sigil("star", W * 0.30 * push, 26.0 * u, WHITE, centre=(W * 0.5, H * 0.38),
                crisp=0.8, glow=1.0)
        for k in range(3):
            ang = t * (0.5 + 0.2 * k) + k * 2.1
            rr = W * (0.32 + 0.05 * k)
            c.sigil("ring", W * 0.115, k * 33.0, GOLD if k % 2 else CYAN,
                    centre=(W * 0.5 + math.cos(ang) * rr, H * 0.38 + math.sin(ang) * rr * 0.6),
                    crisp=0.8, glow=1.1)
        traveller(c, W * 0.5, H * 0.94, 760 * (0.74 + 0.20 * u), GOLD, 1.0, lamp=CYAN)
    elif key == "b":
        drift = max(0.0, u - 0.45) / 0.55
        cx = W * (0.5 + 0.10 * drift)
        cy = H * (0.45 - 0.07 * drift)
        grow = 1.05 + 0.35 * u
        c.sigil("mandala", W * 1.30 * grow, 16.0 * u, CYAN, centre=(cx, cy),
                crisp=0.85 * (1.0 - 0.35 * drift), glow=0.9)
        c.sigil("runes", W * 0.86 * (1.0 + 0.2 * drift), -24.0 * u, MAGENTA, centre=(cx, cy),
                crisp=0.75, glow=0.9)
        c.sigil("star", W * 0.40 * (1.0 - 0.3 * drift), 40.0 * u, GOLD, centre=(cx, cy),
                crisp=0.9 * (1.0 - 0.5 * drift), glow=1.2)
        for k in range(4):
            ang = -t * 0.6 + k * math.tau / 4
            c.sigil("ring", W * 0.19, k * 25.0, CYAN if k % 2 else GOLD,
                    centre=(cx + math.cos(ang) * W * (0.42 + 0.10 * drift),
                            cy + math.sin(ang) * H * 0.21), crisp=0.8, glow=1.1)
        if drift > 0.0:
            beam = Image.new("L", (W, H), 0)
            ImageDraw.Draw(beam).polygon(
                [(cx - 30, 0), (cx + 30, 0), (cx + 90, H), (cx - 90, H)], fill=200)
            bm = np.asarray(beam.filter(ImageFilter.GaussianBlur(30)), np.float32) / 255.0 * drift
            tintb = np.zeros((H, W, 3), np.float32)
            tintb[..., 0] = 150 * bm
            tintb[..., 1] = 220 * bm
            tintb[..., 2] = 255 * bm
            c.add_light(tintb, bm * 0.5, W / 2, H / 2)
            for k in range(2):
                c.sigil("ring", W * (0.6 + 0.4 * drift), 20.0 * u + k * 90.0, GOLD,
                        centre=(W * (0.22 + 0.3 * k), H * (0.20 + 0.5 * k)),
                        crisp=0.55 * drift, glow=0.5 + 0.7 * drift)
    elif key == "c":
        for k, (bx, by, bs) in enumerate([(0.30, 0.30, 0.26), (0.70, 0.47, 0.34), (0.44, 0.72, 0.21)]):
            yy = H * (by + 0.035 * math.sin(t * 0.7 + k * 1.7))
            xx = W * (bx + 0.03 * math.cos(t * 0.5 + k))
            size = W * bs * (1.0 + 0.05 * math.sin(t * 0.9 + k))
            pts = octa((xx, yy), size)
            c.chrome(pts, shift=t * 0.35 + k * 0.8, alpha=1.0, rim=MAGENTA if k != 1 else CYAN)
            inner = [(xx + (px - xx) * 0.5, yy + (py - yy) * 0.5) for px, py in pts]
            c.chrome(inner, shift=t * 0.35 + k * 0.8 + 0.5, alpha=0.95)
        traveller(c, W * 0.5, H * 0.96, 700 * (0.80 + 0.16 * u), MAGENTA, 1.0, lamp=CYAN)
        for k in range(3):
            ang = t * 0.4 + k * 1.9
            c.sigil("ring", W * 0.22, k * 60.0, GOLD if k % 2 else CYAN,
                    centre=(W * 0.5 + math.cos(ang) * W * 0.32, H * (0.13 + 0.05 * k)),
                    crisp=0.7, glow=0.9)
    elif key == "d":
        c.sigil("arc", W * (1.1 + 0.8 * u), 0.0, CYAN, centre=(W * 0.5, H * 0.52), crisp=0.75, glow=1.2)
        c.sigil("arc", W * (0.78 + 0.55 * u), 180.0, GOLD, centre=(W * 0.5, H * 0.52), crisp=0.6, glow=1.0)
        c.sigil("mandala", W * 0.52, 28.0 * u, MAGENTA, centre=(W * 0.5, H * 0.52), crisp=0.7, glow=1.0)
        bob = 10 * math.sin(t * 3.2)
        traveller(c, W * (0.5 + 0.05 * math.sin(t * 0.8)), H * (0.92 - 0.16 * u) + bob,
                  560 * (0.78 + 0.42 * u), CYAN, 1.0, lamp=GOLD)
        for k in range(7):
            yy = H * 0.60 + (k * 0.05 * H + (t * 120) % (0.05 * H))
            if yy < H:
                rr = 60 + 300 * (yy - H * 0.60) / (H * 0.40)
                c.sigil("ring", rr, 0.0, MAGENTA, centre=(W * 0.5, yy), crisp=0.30, glow=0.35)
    elif key == "e":
        r = random.Random(7)
        streak = Image.new("L", (W, H), 0)
        sd = ImageDraw.Draw(streak)
        for k in range(170):
            x = r.random() * W
            ln = 160 + r.random() * 620
            y = ((r.random() * H + t * (700 + 900 * r.random())) % (H + ln)) - ln
            sd.line([(x, y), (x, y + ln)], fill=170 + (k % 4) * 22, width=2 + k % 4)
        tint = np.zeros((H, W, 3), np.float32)
        m = np.asarray(streak, np.float32) / 255.0
        tint[..., 0] = 236 * m
        tint[..., 1] = 142 * m
        tint[..., 2] = 255 * m
        c.add_light(tint, m * 0.45, W / 2, H / 2)
        c.sigil("mandala", W * 1.35, 60.0 * u, WHITE, centre=(W * 0.5, H * 0.5), crisp=0.45, glow=0.8)
        c.sigil("star", W * 0.55, -90.0 * u, GOLD, centre=(W * 0.5, H * 0.5), crisp=0.7, glow=1.2)
        traveller(c, W * 0.5, H * 0.95, 720 * (0.86 + 0.10 * u), GOLD, 1.0, lamp=CYAN)
    elif key == "f":
        zoom = 0.74 + 0.5 * u
        c.sigil("mandala", W * 1.25 * zoom, -20.0 * u, GOLD, centre=(W * 0.5, H * 0.40),
                crisp=0.75, glow=1.0)
        c.sigil("runes", W * 0.92 * zoom, 12.0 * u, CYAN, centre=(W * 0.5, H * 0.40),
                crisp=0.8, glow=1.0)
        traveller(c, W * 0.5, H * 0.93, 740 * (0.80 + 0.22 * u), CYAN, 1.0, lamp=GOLD)

    if u > 0.90 and si + 1 < len(SCENES):
        nkey = SCENES[si + 1][2]
        fade = (u - 0.90) / 0.10
        c.base = c.base * (1.0 - fade * 0.55) + PLATES.get(nkey) * (fade * 0.55)

    alpha = 1.0
    if key == "a":
        alpha = min(1.0, idx / (FPS * 0.9))
    if key == "f":
        alpha = min(1.0, (DUR - t) / 1.4)
    arr = c.finish(gains=gains, vignette=0.52 if key != "e" else 0.38, grain=4.0,
                   bloom=1.0 if key != "e" else 1.25, seed=idx)
    if alpha < 1.0:
        arr = (arr.astype(np.float32) * alpha).astype(np.uint8)
    return arr


# --------------------------------------------------------------------- score


def synth_score(path):
    sr = 44100
    n = int(sr * DUR)
    t = np.arange(n, dtype=np.float64) / sr
    left = np.zeros(n, np.float64)
    right = np.zeros(n, np.float64)

    chords = [
        [110.00, 164.81, 207.65, 246.94, 277.18, 329.63],
        [92.50, 138.59, 185.00, 220.00, 277.18, 329.63],
        [73.42, 110.00, 146.83, 185.00, 246.94, 329.63],
        [82.41, 123.47, 164.81, 220.00, 246.94, 329.63],
    ]
    seg = DUR / len(chords)
    for i, chord in enumerate(chords):
        a = i * seg
        b = min(DUR, a + seg + 2.2)
        m = (t >= a) & (t < b)
        tt = t[m] - a
        env = np.clip(np.minimum(tt / 2.4, 1.0), 0, 1) * np.clip((b - a - tt) / 2.4, 0, 1)
        swell = 0.80 + 0.20 * np.sin(tt * 0.45)
        acc_l = np.zeros(tt.size)
        acc_r = np.zeros(tt.size)
        for j, f in enumerate(chord):
            for det in (-0.0016, 0.0, 0.0017):
                ph = np.sin(tt * f * (1.0 + det) * math.tau + j * 0.7)
                ph = ph + 0.30 * np.sin(tt * f * 2.0 * (1.0 + det) * math.tau)
                ph = ph + 0.12 * np.sin(tt * f * 3.0 * (1.0 + det) * math.tau + 1.1)
                vib = 1.0 + 0.0009 * np.sin(tt * 4.4 + j)
                pan = 0.5 + 0.32 * math.sin(j * 1.3 + i)
                acc_l = acc_l + ph * vib * (1.0 - pan) * 0.5
                acc_r = acc_r + ph * vib * pan * 0.5
        gain = 0.085 / math.sqrt(len(chord))
        left[m] += acc_l * env * swell * gain
        right[m] += acc_r * env * swell * gain

    drone = np.sin(t * 55.0 * math.tau) * 0.055 + np.sin(t * 82.5 * math.tau) * 0.030
    drone = drone * (0.75 + 0.25 * np.sin(t * 0.20))
    left += drone
    right += drone * 0.96

    bells = [1.6, 3.1, 5.4, 8.7, 11.2, 13.9, 16.4, 18.1, 20.6, 23.2,
             25.7, 27.3, 29.8, 32.5, 34.1, 36.6, 38.4, 40.2, 42.0]
    scale = [659.26, 739.99, 880.00, 987.77, 1108.73, 1318.51, 1479.98]
    rnd = random.Random(11)
    for k, at in enumerate(bells):
        f = scale[k % len(scale)] * (2.0 if k % 5 == 0 else 1.0)
        m = t >= at
        tt = t[m] - at
        envb = np.exp(-tt * 2.4) * np.clip(tt / 0.012, 0, 1)
        voice = (np.sin(tt * f * math.tau) + 0.35 * np.sin(tt * f * 2.01 * math.tau)
                 + 0.16 * np.sin(tt * f * 3.03 * math.tau)) * envb * 0.11
        pan = 0.5 + 0.45 * math.sin(k * 2.1 + rnd.random())
        left[m] += voice * (1.0 - pan)
        right[m] += voice * pan

    nz = np.random.default_rng(3).normal(0, 1, n)
    wash = np.convolve(nz, np.ones(140) / 140.0, mode="same")
    wash = wash - np.convolve(nz, np.ones(9) / 9.0, mode="same")
    wash = wash * (0.05 + 0.03 * np.sin(t * 0.13))
    left += wash * 0.9
    right += wash * 1.05
    for at in (7.0, 15.0, 24.0, 32.0, 40.0):
        m = (t >= at - 0.45) & (t < at + 0.75)
        tt = t[m] - (at - 0.45)
        env = np.exp(-((tt - 0.45) ** 2) / 0.09)
        burst = np.random.default_rng(int(at * 10)).normal(0, 1, tt.size)
        burst = np.convolve(burst, np.ones(24) / 24.0, mode="same")
        left[m] += burst * env * 0.16 * (1.0 - tt / 1.2 * 0.7)
        right[m] += burst * env * 0.16 * (tt / 1.2 * 0.7 + 0.2)

    fade = np.clip(t / 1.6, 0, 1) * np.clip((DUR - t) / 2.2, 0, 1)
    left *= fade
    right *= fade
    peak = max(np.abs(left).max(), np.abs(right).max(), 1e-9)
    gain = 0.90 / peak
    stereo = np.stack([left * gain, right * gain], -1)
    data = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())
    return path


# ------------------------------------------------------------------- driving


def write_sheet():
    """keyframes.jpg exactly as RULES.txt prescribes: 8 stills, 4 across, 2 down."""
    cmd = (
        'D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4); '
        'for i in 0 1 2 3 4 5 6 7; do '
        'T=$(awk -v i=$i -v d="$D" \'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }\'); '
        'ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 '
        '-vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" '
        'still-$i.png; done; '
        'ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" '
        '-frames:v 1 -q:v 3 keyframes.jpg'
    )
    subprocess.run(["bash", "-c", cmd], cwd=HERE, check=True)
    for i in range(8):
        p = os.path.join(HERE, "still-%d.png" % i)
        if os.path.exists(p):
            os.remove(p)


def render():
    synth_score(SCORE)
    ff = [
        "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
        "-i", SCORE, "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
        "-movflags", "+faststart", VIDEO,
    ]
    proc = subprocess.Popen(ff, stdin=subprocess.PIPE)
    for i in range(NF):
        proc.stdin.write(frame(i).tobytes())
        if i % 96 == 0:
            print("frame %d/%d" % (i, NF), flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit("ffmpeg failed")
    write_sheet()
    print("wrote", VIDEO)


def preview():
    for i in range(8):
        t = (i + 0.5) * DUR / 8
        arr = frame(int(round(t * FPS)))
        Image.fromarray(arr).resize((248, 441)).save(os.path.join(HERE, "preview-%d.png" % i))
        print("preview %d at %.2fs" % (i, t))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "render"
    if what == "preview":
        preview()
    elif what == "sheet":
        write_sheet()
    else:
        render()
