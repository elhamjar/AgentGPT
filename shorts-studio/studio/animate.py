"""2D cartoon drawing with Pillow: backgrounds, characters, hook, captions, end card.

frame(t, tl) returns one 1080x1920 RGB image. `tl` is the timeline built by render.py.
Layout and safe zones: docs/architecture.md.
"""
import math
import random
import re
import zlib
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
CX = 495            # text centre, left of the platforms' like/comment buttons
TEXT_W = 830
FEET = 1290         # where characters stand
CAPTION_Y = 1440
PAD = 60            # backgrounds are slightly larger than the frame and panned slowly
INK = (28, 22, 38)
WHITE, YELLOW = (255, 255, 255), (255, 222, 60)

FONT_PATHS = (
    "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
)


@lru_cache(None)
def font(size):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def seed_of(text):
    return zlib.crc32(text.encode())


# --- backgrounds ---------------------------------------------------------------

def _gradient(stops, w=W, h=H):
    """stops: [(y_fraction, (r,g,b)), ...] top to bottom."""
    ys = np.linspace(0, 1, h)
    cols = np.stack([np.interp(ys, [s[0] for s in stops], [s[1][i] for s in stops]) for i in range(3)], axis=1)
    return Image.fromarray(np.repeat(cols[:, None, :], w, axis=1).astype(np.uint8))


def _stars(d, rng, n, y_max, big=0):
    for _ in range(n):
        x, y, r = rng.randrange(W), rng.randrange(int(y_max)), rng.choice((1, 2, 2, 3))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 220))
    for _ in range(big):
        x, y, r = rng.randrange(W), rng.randrange(int(y_max)), rng.randrange(10, 22)
        d.polygon([(x, y - r), (x + r / 4, y - r / 4), (x + r, y), (x + r / 4, y + r / 4),
                   (x, y + r), (x - r / 4, y + r / 4), (x - r, y), (x - r / 4, y - r / 4)], fill=(255, 245, 190))


def _moon(d, x, y, r):
    for k, c in ((2.2, (60, 60, 110)), (1.6, (90, 90, 140))):
        d.ellipse((x - r * k, y - r * k, x + r * k, y + r * k), fill=None, outline=c, width=3)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 244, 200))
    for dx, dy, cr in ((-25, -20, 18), (30, 15, 12), (-5, 35, 10)):
        d.ellipse((x + dx - cr, y + dy - cr, x + dx + cr, y + dy + cr), fill=(236, 222, 170))


def _waves(d, y0, y1, color, rng, rows=7):
    for i in range(rows):
        y = y0 + (y1 - y0) * (i + 0.5) / rows
        for _ in range(6 + i * 2):
            x = rng.randrange(-50, W)
            w = rng.randrange(40, 120)
            d.arc((x, y - 12, x + w, y + 12), 200, 340, fill=color, width=4)


def _lighthouse(d, x, base, h, lit=True, beam=True):
    w0, w1 = h * 0.17, h * 0.11
    if beam and lit:
        d.polygon([(x, base - h * 0.95), (x - h * 1.6, base - h * 1.25), (x - h * 1.6, base - h * 0.75)], fill=(255, 240, 170))
        d.polygon([(x, base - h * 0.95), (x + h * 1.6, base - h * 1.25), (x + h * 1.6, base - h * 0.75)], fill=(255, 240, 170))
    d.polygon([(x - w0, base), (x + w0, base), (x + w1, base - h * 0.85), (x - w1, base - h * 0.85)], fill=WHITE, outline=INK, width=5)
    for k in range(3):  # red stripes
        ya, yb = base - h * (0.15 + 0.25 * k), base - h * (0.27 + 0.25 * k)
        wa, wb = w0 - (w0 - w1) * (0.15 + 0.25 * k) / 0.85, w0 - (w0 - w1) * (0.27 + 0.25 * k) / 0.85
        d.polygon([(x - wa, ya), (x + wa, ya), (x + wb, yb), (x - wb, yb)], fill=(214, 64, 69))
    lamp = (255, 230, 110) if lit else (70, 70, 90)
    d.rectangle((x - w1 * 0.9, base - h, x + w1 * 0.9, base - h * 0.85), fill=lamp, outline=INK, width=5)
    d.polygon([(x - w1 * 1.2, base - h), (x + w1 * 1.2, base - h), (x, base - h * 1.13)], fill=INK)


def _bottles(d, rng, n, y0, y1):
    for _ in range(n):
        x, y = rng.randrange(0, W), rng.randrange(int(y0), int(y1))
        s = rng.uniform(0.6, 1.3) * (0.6 + 0.6 * (y - y0) / max(1, y1 - y0))
        c = rng.choice(((90, 200, 160), (120, 170, 230), (200, 230, 140), (160, 120, 220)))
        d.rounded_rectangle((x, y, x + 34 * s, y + 70 * s), 10 * s, fill=c, outline=INK, width=3)
        d.rectangle((x + 11 * s, y - 22 * s, x + 23 * s, y + 2), fill=c, outline=INK, width=3)
        d.line((x + 8 * s, y + 12 * s, x + 8 * s, y + 50 * s), fill=WHITE, width=max(2, int(4 * s)))


def _bg_strand_nacht(img, d, rng):
    _stars(d, rng, 170, 950, big=6)
    _moon(d, 830, 360, 85)
    d.polygon([(0, 1040), (0, 760), (120, 720), (330, 790), (420, 1040)], fill=(40, 36, 62), outline=INK)
    _lighthouse(d, 190, 790, 330)
    d.rectangle((0, 1000, W, 1220), fill=(24, 44, 92))
    _waves(d, 1010, 1210, (70, 110, 170), rng, rows=5)
    d.polygon([(0, 1200), (W, 1170), (W, H), (0, H)], fill=(150, 128, 104))
    for _ in range(40):
        x, y = rng.randrange(W), rng.randrange(1260, H)
        d.ellipse((x, y, x + 10, y + 6), fill=(128, 108, 88))
    d.line((560, 1310, 760, 1290), fill=(110, 80, 60), width=16)  # driftwood


def _bg_meer_nacht(img, d, rng):
    _stars(d, rng, 200, 900, big=8)
    _moon(d, 300, 330, 110)
    d.polygon([(700, 900), (780, 850), (920, 860), (1000, 900)], fill=(30, 30, 55))
    _lighthouse(d, 860, 870, 120, beam=False)
    d.rectangle((0, 900, W, H), fill=(18, 38, 84))
    for i, c in enumerate(((30, 60, 120), (40, 80, 150), (60, 110, 180))):
        _waves(d, 920 + i * 300, 1220 + i * 300, c, rng, rows=5)
    d.ellipse((150, 1000, 450, 1040), fill=(150, 150, 120))  # moon reflection
    d.ellipse((230, 1100, 370, 1120), fill=(120, 120, 110))


def _bg_leuchtturm_innen(img, d, rng):
    for row in range(0, 1250, 70):
        off = 0 if (row // 70) % 2 else 60
        for x in range(-off, W, 120):
            c = shade((112, 96, 104), rng.uniform(0.85, 1.1))
            d.rounded_rectangle((x + 3, row + 3, x + 117, row + 67), 8, fill=c, outline=(70, 58, 70), width=3)
    d.ellipse((380, 170, 700, 490), fill=(22, 30, 70), outline=INK, width=14)  # round window
    _moon(d, 600, 270, 40)
    d.line((540, 170, 540, 490), fill=INK, width=10)
    d.line((380, 330, 700, 330), fill=INK, width=10)
    for k in range(9):  # spiral stair steps
        y = 1180 - k * 120
        d.polygon([(0, y), (230 - k * 8, y - 40), (230 - k * 8, y - 10), (0, y + 30)], fill=(90, 70, 60), outline=INK)
    d.rectangle((830, 560, 1080, 1250), fill=(110, 80, 60), outline=INK, width=8)  # frozen door
    for _ in range(30):
        x, y = rng.randrange(830, 1080), rng.randrange(560, 1250)
        d.line((x - 18, y, x + 18, y), fill=(200, 235, 255), width=4)
        d.line((x, y - 18, x, y + 18), fill=(200, 235, 255), width=4)
    d.rectangle((0, 1250, W, H), fill=(120, 84, 56))
    for y in range(1270, H, 80):
        d.line((0, y, W, y), fill=(92, 62, 40), width=6)


def _bg_turmspitze(img, d, rng):
    _stars(d, rng, 160, 1200, big=10)
    for x in range(0, W + 1, 270):
        d.rectangle((x - 14, 0, x + 14, 1250), fill=(40, 40, 58))
    for k, c in ((300, (90, 80, 40)), (240, (150, 130, 60)), (180, (230, 200, 90)), (120, (255, 240, 170))):
        d.ellipse((540 - k, 520 - k, 540 + k, 520 + k), fill=c)
    d.ellipse((380, 360, 700, 680), outline=(210, 240, 255), width=10)  # the glass sphere
    d.arc((420, 400, 560, 540), 200, 260, fill=WHITE, width=10)
    d.rectangle((0, 1150, W, 1175), fill=(60, 60, 80))
    for x in range(20, W, 90):
        d.rectangle((x, 1150, x + 14, 1260), fill=(60, 60, 80))
    d.rectangle((0, 1250, W, H), fill=(58, 62, 78))
    for x in range(0, W, 60):
        d.line((x, 1250, x, H), fill=(44, 46, 60), width=3)


def _bg_hoehle(img, d, rng):
    for k in range(14):  # stalactites
        x = rng.randrange(-40, W)
        w, h = rng.randrange(60, 150), rng.randrange(150, 420)
        d.polygon([(x, 0), (x + w, 0), (x + w / 2, h)], fill=(30, 52, 60), outline=INK)
    d.polygon([(0, 0), (160, 300), (110, 900), (200, 1250), (0, 1250)], fill=(26, 40, 48))
    d.polygon([(W, 0), (920, 400), (990, 900), (900, 1250), (W, 1250)], fill=(26, 40, 48))
    _bottles(d, rng, 26, 820, 1200)
    d.rectangle((0, 1240, W, H), fill=(38, 58, 66))
    _bottles(d, rng, 14, 1260, 1700)
    d.rectangle((0, 1720, W, H), fill=(30, 80, 110))
    _waves(d, 1730, 1900, (80, 150, 190), rng, rows=2)


def _bg_tunnel(img, d, rng):
    steps = 12
    for k in range(steps):
        f = k / steps
        c = tuple(int(a + (b - a) * f) for a, b in zip((40, 28, 24), (250, 200, 120)))
        mx, my = 540 * f * 0.9, 700 * f * 0.9
        d.rounded_rectangle((mx, my, W - mx, 1300 - my * 0.35), 200 * (1 - f) + 30, fill=c)
    for _ in range(120):
        x, y = rng.randrange(W), rng.randrange(1250)
        d.ellipse((x, y, x + 12, y + 8), fill=(60, 44, 36))
    d.rectangle((0, 1250, W, H), fill=(70, 52, 44))
    for _ in range(50):
        x, y = rng.randrange(W), rng.randrange(1260, H)
        d.ellipse((x, y, x + 26, y + 14), fill=(56, 40, 34))


def _bg_sternenhimmel(img, d, rng):
    _stars(d, rng, 320, 1250, big=24)
    for _ in range(60):  # "star family" glints
        x, y = rng.randrange(W), rng.randrange(900)
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, 230, 120))
    d.chord((-300, 1100, 1380, 1800), 180, 360, fill=(30, 40, 60))
    _lighthouse(d, 820, 1230, 300)
    d.rectangle((0, 1250, W, H), fill=(30, 40, 60))


def _bg_morgen(img, d, rng):
    d.ellipse((380, 720, 700, 1040), fill=(255, 226, 120))
    d.rectangle((0, 900, W, 1250), fill=(70, 140, 200))
    _waves(d, 910, 1240, (180, 220, 250), rng, rows=5)
    for _ in range(5):  # gulls
        x, y = rng.randrange(80, 900), rng.randrange(250, 650)
        d.arc((x, y, x + 50, y + 30), 200, 340, fill=INK, width=5)
        d.arc((x + 46, y, x + 96, y + 30), 200, 340, fill=INK, width=5)
    _lighthouse(d, 880, 1250, 360, beam=False, lit=False)
    d.rectangle((0, 1250, W, H), fill=(110, 176, 90))
    d.polygon([(0, 1250), (W, 1230), (W, 1290), (0, 1310)], fill=(220, 200, 150))
    for _ in range(60):
        x, y = rng.randrange(W), rng.randrange(1320, H)
        d.line((x, y, x + 6, y - 22), fill=(80, 140, 64), width=5)


BACKGROUNDS = {
    "strand_nacht": ([(0, (12, 18, 50)), (0.5, (60, 40, 96)), (1, (60, 40, 96))], _bg_strand_nacht),
    "meer_nacht": ([(0, (8, 12, 40)), (0.45, (44, 40, 100)), (1, (44, 40, 100))], _bg_meer_nacht),
    "leuchtturm_innen": ([(0, (70, 60, 70)), (1, (40, 32, 40))], _bg_leuchtturm_innen),
    "turmspitze": ([(0, (10, 14, 46)), (0.6, (50, 40, 100)), (1, (50, 40, 100))], _bg_turmspitze),
    "hoehle": ([(0, (14, 26, 34)), (0.6, (34, 70, 80)), (1, (20, 34, 40))], _bg_hoehle),
    "tunnel": ([(0, (30, 22, 20)), (1, (30, 22, 20))], _bg_tunnel),
    "sternenhimmel": ([(0, (6, 6, 32)), (0.5, (40, 22, 90)), (1, (80, 40, 110))], _bg_sternenhimmel),
    "morgen": ([(0, (110, 170, 232)), (0.32, (255, 196, 150)), (0.47, (255, 150, 120)), (1, (255, 150, 120))], _bg_morgen),
}


@lru_cache(maxsize=16)
def background(name) -> Image.Image:
    """Static background, drawn once and enlarged by PAD on each side for panning."""
    rng = random.Random(seed_of(name))
    if name in BACKGROUNDS:
        stops, painter = BACKGROUNDS[name]
        img = _gradient(stops)
        painter(img, ImageDraw.Draw(img), rng)
    else:  # unknown keyword: colour gradient derived from the name
        base = (rng.randrange(40, 200), rng.randrange(40, 200), rng.randrange(40, 200))
        img = _gradient([(0, shade(base, 0.5)), (1, base)])
    return img.resize((W + 2 * PAD, H + 2 * PAD), Image.BICUBIC)


# --- characters ------------------------------------------------------------------

def _eyes(d, cx, cy, s, gap, blink, look, mood, color=INK, white=WHITE):
    for side in (-1, 1):
        x = cx + side * gap * s
        if blink:
            d.line((x - 24 * s, cy, x + 24 * s, cy), fill=color, width=max(4, int(7 * s)))
        else:
            d.ellipse((x - 26 * s, cy - 32 * s, x + 26 * s, cy + 32 * s), fill=white, outline=INK, width=max(3, int(5 * s)))
            px = x + look * 8 * s
            d.ellipse((px - 12 * s, cy - 8 * s, px + 12 * s, cy + 16 * s), fill=color)
            d.ellipse((px - 4 * s, cy - 4 * s, px + 2 * s, cy + 2 * s), fill=WHITE)
        tilt = {"tense": 10, "sad": 16, "epic": -10}.get(mood, 0) * s * side  # >0: inner ends raised (worried)
        d.line((x - 26 * s, cy - 48 * s - tilt, x + 26 * s, cy - 48 * s + tilt), fill=INK, width=max(4, int(8 * s)))


def _mouth(d, cx, cy, s, open_, mood, color=(120, 30, 40)):
    w = max(3, int(6 * s))
    if open_ > 0.08:
        h = (8 + 44 * open_) * s
        d.ellipse((cx - 26 * s, cy - h / 2, cx + 26 * s, cy + h / 2), fill=color, outline=INK, width=w)
        d.ellipse((cx - 14 * s, cy + h / 2 - 14 * s, cx + 14 * s, cy + h / 2 - 2 * s), fill=(230, 110, 120))
    elif mood == "sad":
        d.arc((cx - 28 * s, cy, cx + 28 * s, cy + 36 * s), 200, 340, fill=INK, width=w)
    elif mood in ("tense", "mysterious"):
        d.line((cx - 18 * s, cy + 6 * s, cx + 18 * s, cy + 2 * s), fill=INK, width=w)
    else:
        d.arc((cx - 32 * s, cy - 26 * s, cx + 32 * s, cy + 20 * s), 20, 160, fill=INK, width=w)


def _human(d, spec, cx, base, s, t, open_, mood, blink, talking):
    cloth, skin, hair = rgb(spec.get("color", "#4a7bd0")), rgb(spec.get("skin", "#f1c27d")), rgb(spec.get("hair", "#3b2a20"))
    ow = max(4, int(7 * s))
    for side in (-1, 1):  # legs + shoes
        d.rounded_rectangle((cx + side * 38 * s - 24 * s, base - 110 * s, cx + side * 38 * s + 24 * s, base - 10 * s), 10 * s, fill=(54, 60, 90), outline=INK, width=ow)
        d.ellipse((cx + side * 44 * s - 38 * s, base - 30 * s, cx + side * 44 * s + 38 * s, base + 6 * s), fill=INK)
    swing = math.sin(t * 7) * (28 if talking else 6)
    for side in (-1, 1):  # arms
        sx, sy = cx + side * 92 * s, base - 255 * s
        a = math.radians(70 + side * swing if side < 0 else 110 + side * swing)
        hx, hy = sx + side * abs(math.cos(a)) * 120 * s, sy + math.sin(a) * 120 * s
        d.line((sx, sy, hx, hy), fill=cloth, width=int(44 * s))
        d.ellipse((hx - 24 * s, hy - 24 * s, hx + 24 * s, hy + 24 * s), fill=skin, outline=INK, width=ow)
    d.rounded_rectangle((cx - 100 * s, base - 290 * s, cx + 100 * s, base - 90 * s), 40 * s, fill=cloth, outline=INK, width=ow)
    d.line((cx - 50 * s, base - 160 * s, cx + 50 * s, base - 160 * s), fill=shade(cloth, 0.7), width=ow)
    hy = base - 400 * s
    if not spec.get("beard"):  # ponytail behind the head
        d.ellipse((cx + 70 * s, hy - 40 * s, cx + 170 * s, hy + 90 * s), fill=hair, outline=INK, width=ow)
    d.ellipse((cx - 118 * s, hy - 118 * s, cx + 118 * s, hy + 118 * s), fill=skin, outline=INK, width=ow)
    d.chord((cx - 124 * s, hy - 132 * s, cx + 124 * s, hy + 60 * s), 180, 360, fill=hair, outline=INK, width=ow)
    if spec.get("beard"):
        d.chord((cx - 100 * s, hy - 10 * s, cx + 100 * s, hy + 150 * s), 0, 180, fill=hair, outline=INK, width=ow)
    _eyes(d, cx, hy - 5 * s, s, 44, blink, math.sin(t * 0.7), mood)
    if mood == "happy" and not spec.get("beard"):
        for side in (-1, 1):
            d.ellipse((cx + side * 72 * s - 18 * s, hy + 30 * s, cx + side * 72 * s + 18 * s, hy + 48 * s), fill=(244, 150, 140))
    _mouth(d, cx, hy + 58 * s, s, open_, mood, color=(110, 30, 40))


def _robot(d, spec, cx, base, s, t, open_, mood, blink, talking):
    body = rgb(spec.get("color", "#9ad0c8"))
    ow = max(4, int(7 * s))
    knee = 10 * s * math.sin(t * 5) if talking else 0
    for side in (-1, 1):
        x = cx + side * 60 * s
        d.line((x, base - 90 * s, x + side * 14 * s + knee, base - 45 * s, x, base - 10 * s), fill=(70, 80, 95), width=int(14 * s), joint="curve")
        d.rounded_rectangle((x - 34 * s, base - 22 * s, x + 34 * s, base + 4 * s), 10 * s, fill=INK)
    if mood == "happy" or talking:  # toast pops up while it talks
        pop = 20 * s + 25 * s * open_
        for side in (-1, 1):
            d.rounded_rectangle((cx + side * 55 * s - 38 * s, base - 380 * s - pop, cx + side * 55 * s + 38 * s, base - 320 * s), 18 * s, fill=(222, 170, 100), outline=INK, width=ow)
    d.rounded_rectangle((cx - 135 * s, base - 350 * s, cx + 135 * s, base - 80 * s), 55 * s, fill=body, outline=INK, width=ow)
    for side in (-1, 1):
        d.rounded_rectangle((cx + side * 55 * s - 44 * s, base - 350 * s, cx + side * 55 * s + 44 * s, base - 335 * s), 6 * s, fill=INK)
    d.rounded_rectangle((cx + 135 * s, base - 260 * s, cx + 165 * s, base - 230 * s), 6 * s, fill=(200, 70, 70), outline=INK, width=ow)
    wave = math.sin(t * 8) * (30 if talking else 5)
    for side in (-1, 1):
        sx, sy = cx + side * 135 * s, base - 190 * s
        hx, hy = sx + side * 70 * s, sy + 40 * s - wave * s * side
        d.line((sx, sy, hx, hy), fill=(70, 80, 95), width=int(12 * s))
        d.ellipse((hx - 18 * s, hy - 18 * s, hx + 18 * s, hy + 18 * s), fill=(70, 80, 95))
    d.rounded_rectangle((cx - 95 * s, base - 305 * s, cx + 95 * s, base - 140 * s), 30 * s, fill=(24, 34, 60), outline=INK, width=ow)
    glow = (110, 240, 230)
    for side in (-1, 1):
        x = cx + side * 42 * s
        eh = 4 * s if blink else 34 * s
        d.rounded_rectangle((x - 18 * s, base - 245 * s - eh / 2, x + 18 * s, base - 245 * s + eh / 2), 8 * s, fill=glow)
    mh = 6 * s + 40 * s * open_
    d.rounded_rectangle((cx - 40 * s, base - 185 * s - mh / 2, cx + 40 * s, base - 185 * s + mh / 2), 6 * s, fill=glow)


def _star_points(cx, cy, r_out, r_in, rot):
    return [(cx + (r_out if i % 2 == 0 else r_in) * math.sin(rot + i * math.pi / 5),
             cy - (r_out if i % 2 == 0 else r_in) * math.cos(rot + i * math.pi / 5)) for i in range(10)]


@lru_cache(maxsize=8)
def _glow(radius, color):
    yy, xx = np.mgrid[-radius:radius, -radius:radius]
    alpha = np.clip(1 - np.sqrt(xx ** 2 + yy ** 2) / radius, 0, 1) ** 2 * 170
    arr = np.zeros((2 * radius, 2 * radius, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def _star(d, spec, cx, base, s, t, open_, mood, blink, talking, img=None):
    color = rgb(spec.get("color", "#ffd93b"))
    cy = base - 300 * s + math.sin(t * 2.5) * 22 * s
    if img is not None:
        g = _glow(int(260 * s), color)
        img.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)
    rot = math.sin(t * 1.7) * 0.12
    d.polygon(_star_points(cx, cy, 160 * s, 72 * s, rot), fill=color, outline=INK, width=max(4, int(7 * s)))
    for k in range(4):  # orbiting sparkles
        a = t * 1.5 + k * math.pi / 2
        x, y = cx + math.cos(a) * 210 * s, cy + math.sin(a) * 120 * s
        d.polygon(_star_points(x, y, 18 * s, 7 * s, a), fill=(255, 250, 210))
    _eyes(d, cx, cy - 10 * s, s * 0.8, 40, blink, 0, mood)
    _mouth(d, cx, cy + 40 * s, s * 0.8, open_, mood)


def _ghost(d, spec, cx, base, s, t, open_, mood, blink, talking):
    color = rgb(spec.get("color", "#c3cde0"))
    top = base - 520 * s + math.sin(t * 1.8) * 16 * s
    pts = [(cx - 160 * s, top + 160 * s)]
    for i in range(13):  # wavy hem
        x = cx - 160 * s + i * 320 * s / 12
        pts.append((x, base - 70 * s + math.sin(t * 4 + i * 1.3) * 22 * s))
    pts.append((cx + 160 * s, top + 160 * s))
    ow = max(4, int(7 * s))
    for k in range(3):  # fog wisps
        x = cx + math.sin(t * 0.9 + k * 2) * 100 * s
        d.ellipse((x - 80 * s, base - 120 * s - k * 140 * s, x + 80 * s, base - 80 * s - k * 140 * s), fill=shade(color, 0.85))
    d.polygon(pts, fill=color, outline=INK, width=ow)
    d.pieslice((cx - 160 * s, top, cx + 160 * s, top + 320 * s), 180, 360, fill=color, outline=INK, width=ow)
    d.rectangle((cx - 156 * s, top + 155 * s, cx + 156 * s, top + 175 * s), fill=color)
    for side in (-1, 1):
        x, y = cx + side * 60 * s, top + 170 * s
        h = 6 * s if blink else 50 * s
        d.ellipse((x - 28 * s, y - h, x + 28 * s, y + h), fill=(40, 50, 80))
        d.ellipse((x - 9 * s, y - 9 * s, x + 9 * s, y + 9 * s), fill=(170, 230, 255))
    oh = (16 + 60 * open_) * s
    d.ellipse((cx - 30 * s, top + 270 * s - oh / 2, cx + 30 * s, top + 270 * s + oh / 2), fill=(40, 50, 80))


DRAW = {"human": _human, "robot": _robot, "star": _star, "ghost": _ghost}


def draw_cast(img, cast, chars, speaker, t, open_, mood):
    d = ImageDraw.Draw(img)
    n = len(cast)
    if not n:
        return
    s = 1.1 if n <= 2 else 0.88
    spacing = {1: 0, 2: 420, 3: 300}.get(n, 260)
    xs = [CX + (i - (n - 1) / 2) * spacing for i in range(n)]
    order = sorted(range(n), key=lambda i: cast[i] == speaker)  # speaker drawn last (in front)
    for i in order:
        cid = cast[i]
        spec = chars[cid]
        phase = seed_of(cid) % 100 / 37
        talking = cid == speaker
        bob = math.sin(t * 2.2 + phase) * 6 - (abs(math.sin(t * 9)) * 12 * open_ if talking else 0)
        blink = (t + phase) % 3.3 < 0.13
        scale = s * (1.07 if talking else 1.0)
        kw = {"img": img} if spec["kind"] == "star" else {}
        DRAW[spec["kind"]](d, spec, xs[i], FEET + bob, scale, t, open_ if talking else 0.0, mood, blink, talking, **kw)


# --- text ------------------------------------------------------------------------

def wrap(text, fnt, width):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and fnt.getlength(trial) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])


def text_block(text, size, fill=WHITE, stroke=10, width=TEXT_W, box=None, pad=34):
    """RGBA sprite with centred, stroked text (and an optional rounded box behind it)."""
    fnt = font(size)
    lines = wrap(text, fnt, width - 2 * pad)
    lh = int(size * 1.18)
    w = int(max(fnt.getlength(line) for line in lines)) + 2 * pad + 2 * stroke
    h = lh * len(lines) + 2 * pad
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if box:
        d.rounded_rectangle((0, 0, w - 1, h - 1), 36, fill=box, outline=INK, width=8)
    for i, line in enumerate(lines):
        d.text((w / 2, pad + i * lh + lh / 2), line, font=fnt, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=INK)
    return img


def paste_center(img, sprite, cx, cy, scale=1.0):
    if scale != 1.0:
        sprite = sprite.resize((max(1, int(sprite.width * scale)), max(1, int(sprite.height * scale))), Image.BILINEAR)
    img.paste(sprite, (int(cx - sprite.width / 2), int(cy - sprite.height / 2)), sprite)


def caption_groups(words, fnt, width=TEXT_W, max_words=3):
    groups, cur = [], []
    for i, (w, _, _) in enumerate(words):
        trial = " ".join(words[j][0] for j in cur + [i])
        if cur and (len(cur) >= max_words or fnt.getlength(trial) > width):
            groups.append(cur)
            cur = []
        cur.append(i)
    return groups + ([cur] if cur else [])


def draw_caption(img, line, t, cache):
    words = line["words"]
    if not words:
        return
    fnt = font(86)
    key = ("groups", id(line))
    if key not in cache:
        cache[key] = caption_groups(words, fnt)
    current = max([i for i, (_, s, _) in enumerate(words) if s <= t] or [0])
    group = next(g for g in cache[key] if current in g)
    d = ImageDraw.Draw(img)
    texts = [words[i][0] for i in group]
    space = fnt.getlength(" ")
    total = sum(fnt.getlength(x) for x in texts) + space * (len(texts) - 1)
    x = CX - total / 2
    for i, text in zip(group, texts):
        d.text((x, CAPTION_Y), text, font=fnt, anchor="lm", fill=YELLOW if i == current else WHITE, stroke_width=10, stroke_fill=INK)
        x += fnt.getlength(text) + space


def draw_name_tag(img, name, color):
    d = ImageDraw.Draw(img)
    fnt = font(46)
    w = fnt.getlength(name) + 56
    d.rounded_rectangle((CX - w / 2, CAPTION_Y - 128, CX + w / 2, CAPTION_Y - 62), 30, fill=color, outline=INK, width=6)
    d.text((CX, CAPTION_Y - 95), name, font=fnt, anchor="mm", fill=WHITE, stroke_width=5, stroke_fill=INK)


def end_card(tl) -> Image.Image:
    """Static RGBA overlay: question + A/B boxes, or THE END card."""
    img = Image.new("RGBA", (W, H), (10, 8, 24, 150))
    ep = tl["ep"]
    if ep.get("ending"):
        paste_center(img, text_block("THE END", 150, fill=YELLOW, stroke=14), CX, 560)
        paste_center(img, text_block(ep["title"], 70), CX, 760)
        paste_center(img, text_block("Which ending would you have picked?", 58), CX, 930)
        return img
    paste_center(img, text_block("WHAT HAPPENS NEXT?", 66, fill=YELLOW, width=900), CX, 330)
    paste_center(img, text_block(ep["question"], 60, width=900), CX, 470)
    for k, (letter, color, y) in enumerate((("A", (45, 127, 249), 720), ("B", (255, 90, 95), 980))):
        label = ep["options"][letter]["label"]
        box = Image.new("RGBA", (850, 220), (0, 0, 0, 0))
        d = ImageDraw.Draw(box)
        d.rounded_rectangle((0, 0, 849, 219), 40, fill=color + (255,), outline=WHITE, width=8)
        d.ellipse((30, 40, 170, 180), fill=WHITE, outline=INK, width=6)
        d.text((100, 110), letter, font=font(96), anchor="mm", fill=color)
        fnt = font(58)
        lines = wrap(label, fnt, 620)
        for i, line in enumerate(lines):
            d.text((200, 110 + (i - (len(lines) - 1) / 2) * 68), line, font=fnt, anchor="lm", fill=WHITE, stroke_width=6, stroke_fill=INK)
        paste_center(img, box, CX, y)
    return img


# --- frame -----------------------------------------------------------------------

def frame(t, tl) -> Image.Image:
    cache = tl.setdefault("_cache", {})
    lines = tl["lines"]
    line = next((ln for ln in reversed(lines) if ln["start"] <= t), lines[0])
    chars = tl["story"]["characters"]
    if "plate" in tl:  # 3D style: Blender already rendered set and characters
        img = tl["plate"](t)
    else:
        bg = background(line["bg"])
        ox = PAD + int(PAD * 0.8 * math.sin(t * 0.21))
        oy = PAD + int(PAD * 0.6 * math.cos(t * 0.17))
        img = bg.crop((ox, oy, ox + W, oy + H))
        fi = min(int(t * FPS), len(tl["amp"]) - 1)
        draw_cast(img, line.get("cast", []), chars, line["speaker"], t, float(tl["amp"][fi]), line.get("mood", "mysterious"))
        if line["bg"] == "meer_nacht" and line.get("cast"):  # rowing boat in front of the characters
            d = ImageDraw.Draw(img)
            d.polygon([(60, FEET - 120), (930, FEET - 120), (820, FEET + 60), (170, FEET + 60)], fill=(120, 76, 46), outline=INK,
                      width=8)
            d.line((90, FEET - 70, 900, FEET - 70), fill=(90, 56, 34), width=8)

    if t >= tl["endcard_at"]:
        if "end" not in cache:
            cache["end"] = end_card(tl)
        img.paste(cache["end"], (0, 0), cache["end"])
        if not tl["ep"].get("ending"):
            cta = cache.setdefault("cta", text_block("Comment A or B!", 60, fill=YELLOW, width=900))
        else:
            cta = cache.setdefault("cta", text_block("Follow for more!", 60, fill=YELLOW, width=900))
        paste_center(img, cta, CX, 1200 + math.sin(t * 6) * 12)

    if line["kind"] == "hook":  # one sentence at a time, each with a zoom punch that settles
        i, start = _hook_sentence(line, t)
        hook = cache.setdefault(("hook", i), text_block(line["sentences"][i], 80, box=(214, 40, 60, 235), stroke=9))
        dt = t - start
        paste_center(img, hook, CX, 500, 1 + 0.45 * math.exp(-dt * 7) * math.cos(dt * 14))
    else:
        if line["speaker"] != tl["narrator"] and t < tl["endcard_at"]:
            spec = chars[line["speaker"]]
            draw_name_tag(img, spec["name"], rgb(spec.get("color", "#555555")))
        draw_caption(img, line, t, cache)

    if line["kind"] == "scene":
        part = cache.setdefault("part", text_block(tl["part"], 42, fill=INK, stroke=0, box=(255, 222, 60, 255), pad=18, width=500))
        img.paste(part, (70, 236), part)
    return img


def _hook_sentence(line, t):
    """Index and start time of the hook sentence being spoken at t."""
    if "sentences" not in line:
        line["sentences"] = [x for x in re.split(r"(?<=[.!?])\s+", line["text"].strip()) if x]
    words, starts, n = line["words"], [], 0
    for sentence in line["sentences"]:
        starts.append(words[min(n, len(words) - 1)][1] if words else line["start"])
        n += len(sentence.split())
    i = max([k for k, st in enumerate(starts) if t >= st] or [0])
    return i, starts[i]
