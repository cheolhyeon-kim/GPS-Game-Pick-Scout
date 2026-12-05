"""Character sheet (8 columns x 3 rows) -> 24 characters (transparent background) + animated WebP (idle and gesture).

Usage: python tools/cut_sheet.py <sheet.png> <output folder>
"""
import math
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SHEET, OUT = Path(sys.argv[1]), Path(sys.argv[2])
STILL_ONLY = "--still" in sys.argv
OUT.mkdir(parents=True, exist_ok=True)
KEYS = ["charger", "explorer", "adventurer", "strategist", "builder", "chiller", "racer", "guildmaster"]
CENTERS = [185, 360, 534, 702, 873, 1042, 1222, 1402]  # column (character line) centres x
ROWS = [(190, 425), (428, 680), (683, 975)]  # row (class) y ranges
BG = 254
CUT_OVERRIDE = {(683, 1): [(800, 498), (10**6, 463)], (683, 2): [(870, 652), (10**6, 605)]}  # 2nd-class row: the wizard's staff and the knight's sword reach into the next cell
W, H = 320, 400  # output canvas (4:5)
CHAR_H = 315  # character height (px)

im = np.asarray(Image.open(SHEET).convert("RGB")).astype(np.int16)
dist = np.abs(im - BG).max(axis=2)  # distance from the white background
sat = im.max(axis=2) - im.min(axis=2)  # saturation
bounds = [110] + [(CENTERS[i] + CENTERS[i + 1]) // 2 for i in range(7)] + [1530]


from scipy import ndimage

def row_owner(y0, y1):
    """Find blobs (connected components) across a row band and assign each to the nearest column."""
    fg = dist[y0:y1] > 20
    fg[:, :110] = False  # ignore the row labels on the left
    prof = ndimage.uniform_filter1d(fg.sum(0).astype(float), 9)
    cuts = np.array([b - 70 + int(np.argmin(prof[b - 70:b + 70])) for b in bounds[1:-1]])  # valleys between characters
    # per-cell boundary lines (bent by hand where characters overlap)
    h, w = fg.shape
    line = np.repeat(cuts[None, :], h, axis=0).astype(float)
    for (ya, i), segs in CUT_OVERRIDE.items():
        if ya == y0:
            for y in range(h):
                line[y, i] = next(x for ylim, x in segs if y0 + y < ylim)
    xs_all = np.arange(w)
    colmap = (xs_all[None, :, None] > line[:, None, :]).sum(axis=2)
    grown = ndimage.binary_dilation(fg, iterations=4)
    lab, n = ndimage.label(grown)
    owner = np.full(lab.shape, -1, np.int8)
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        part = lab[sl] == i
        if part.sum() < 30:
            continue
        ys, xs = np.nonzero(part)
        gx = sl[1].start + xs
        inside = [c for c in CENTERS if gx.min() <= c <= gx.max()]
        if len(inside) >= 2:  # two characters touching: split pixel by pixel along the boundary
            sub = owner[sl]
            sub[ys, xs] = colmap[sl][ys, xs]
        else:
            col = int(np.searchsorted(cuts, gx.mean()))
            owner[sl][part] = col
    return owner


def cut_cell(col, y0, y1, owner):
    """Keep only the blobs assigned to this column; make the background and floor shadow transparent."""
    mine = owner == col
    ys, xs = np.nonzero(mine)
    x0, x1 = xs.min(), xs.max() + 1
    yy0, yy1 = ys.min(), ys.max() + 1
    d = dist[y0 + yy0:y0 + yy1, x0:x1]
    s = sat[y0 + yy0:y0 + yy1, x0:x1]
    m = mine[yy0:yy1, x0:x1]
    h, w = d.shape
    fy = np.nonzero((d > 20) & m)[0]
    top, bottom = fy.min(), fy.max()
    shadow_zone = np.zeros_like(d, bool)
    shadow_zone[bottom - int((bottom - top) * 0.16):, :] = True
    passable = (d < 14) | (shadow_zone & (d < 60) & (s < 14)) | ~m
    bgmask = np.zeros_like(d, bool)
    q = deque([(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for x in range(w) for y in (0, h - 1)])
    while q:
        y, x = q.popleft()
        if 0 <= y < h and 0 <= x < w and not bgmask[y, x] and passable[y, x]:
            bgmask[y, x] = True
            q.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))
    bgmask |= ~m
    alpha = np.where(bgmask, 0, 255).astype(np.uint8)
    rgba = np.dstack([im[y0 + yy0:y0 + yy1, x0:x1].astype(np.uint8), alpha])
    img = Image.fromarray(rgba, "RGBA")
    img.putalpha(img.getchannel("A").filter(ImageFilter.GaussianBlur(0.8)))
    box = img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    return img.crop(box)


def fit(img):
    """Scale the character to CHAR_H and place it bottom-centre on the canvas."""
    scale = CHAR_H / img.height
    if img.width * scale > W - 20:
        scale = (W - 20) / img.width
    big = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    return big


_SH = {}
def shadow(w_scale=1.0, alpha=60):
    k = round(w_scale, 2)
    if k in _SH:
        return _SH[k]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rx, ry = 76 * w_scale, 11 * w_scale
    ImageDraw.Draw(layer).ellipse((W / 2 - rx, H - 28 - ry, W / 2 + rx, H - 28 + ry), fill=(40, 30, 50, alpha))
    _SH[k] = layer.filter(ImageFilter.GaussianBlur(5))
    return _SH[k]


def frame(char, dx=0, dy=0, sx=1.0, sy=1.0, rot=0.0, flip=False, shadow_scale=1.0, extras=None):
    """One frame: stretch, squash and tilt around the feet."""
    c = char.transpose(Image.FLIP_LEFT_RIGHT) if flip else char
    c = c.resize((max(1, round(c.width * sx)), max(1, round(c.height * sy))), Image.BICUBIC)
    if rot:
        c = c.rotate(rot, resample=Image.BICUBIC, expand=True, center=(c.width / 2, c.height))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(shadow(shadow_scale))
    x = round(W / 2 - c.width / 2 + dx)
    y = round(H - 28 - c.height + dy)
    _paste_clip(canvas, c, x, y)
    for e in extras or []:
        e(canvas)
    return canvas


def _paste_clip(canvas, c, x, y):
    tmp = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    tmp.paste(c, (x, y), c)
    canvas.alpha_composite(tmp)
    return canvas


def star(cx, cy, r, color=(255, 214, 74, 255)):
    def draw(canvas):
        if r <= 0.5:
            return
        pts = []
        for k in range(8):
            ang = math.pi / 4 * k - math.pi / 2
            rr = r if k % 2 == 0 else r * 0.38
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        ImageDraw.Draw(canvas).polygon(pts, fill=color, outline=(255, 255, 255, 230))
    return draw


def heart(cx, cy, r, color=(255, 120, 150, 255)):
    def draw(canvas):
        if r <= 0.5:
            return
        dr = ImageDraw.Draw(canvas)
        dr.ellipse((cx - r, cy - r * 0.6, cx, cy + r * 0.3), fill=color)
        dr.ellipse((cx, cy - r * 0.6, cx + r, cy + r * 0.3), fill=color)
        dr.polygon([(cx - r * 0.95, cy), (cx + r * 0.95, cy), (cx, cy + r * 1.1)], fill=color)
    return draw


def idle_frames(char, n=16):
    """Idle: a gentle breathing bounce (feet stay planted, body stretches a little)."""
    out = []
    for i in range(n):
        t = i / n * 2 * math.pi
        s = math.sin(t)
        out.append(frame(char, dy=0, sx=1 - 0.018 * s, sy=1 + 0.028 * s, shadow_scale=1 - 0.03 * s))
    return out


def sparkles(t, n=5, seed=0, kind="star"):
    """Sparkles or hearts popping out during a gesture."""
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n):
        phase = (t + k / n) % 1.0
        ang = rng.uniform(-2.6, -0.5)
        dist_ = 120 + 90 * phase
        cx = W / 2 + math.cos(ang) * dist_ * rng.uniform(0.8, 1.2)
        cy = H * 0.55 + math.sin(ang) * dist_
        r = 14 * math.sin(math.pi * phase)
        out.append(heart(cx, cy, r) if kind == "heart" else star(cx, cy, r))
    return out


def gesture_frames(char, key, n=18):
    """Gesture on hover or tap, different for each character line."""
    out = []
    for i in range(n):
        p = i / n
        t = p * 2 * math.pi
        if key == "charger":  # dash forward with a shiver
            dx = 18 * math.sin(t) + (4 * math.sin(t * 8) if p < 0.5 else 0)
            f = frame(char, dx=dx, rot=-6 * math.sin(t), sx=1.04, sy=0.98, extras=sparkles(p, 4, 1))
        elif key == "explorer":  # spin (a horizontal flip reads as turning around)
            c = math.cos(t)
            f = frame(char, sx=max(0.06, abs(c)), flip=c < 0, dy=-14 * abs(math.sin(t)), extras=sparkles(p, 5, 2))
        elif key == "adventurer":  # big jump
            h = max(0.0, math.sin(t))
            land = max(0.0, -math.sin(t))
            f = frame(char, dy=-70 * h, sx=1 + 0.08 * land, sy=1 - 0.1 * land, shadow_scale=1 - 0.45 * h, extras=sparkles(p, 4, 3))
        elif key == "strategist":  # nod + shrug
            f = frame(char, rot=8 * math.sin(t), dy=-8 * abs(math.sin(t * 2)), extras=sparkles(p, 3, 4))
        elif key == "builder":  # two little hops
            h = abs(math.sin(t * 2))
            f = frame(char, dy=-34 * h, sy=1 + 0.05 * h, sx=1 - 0.03 * h, shadow_scale=1 - 0.3 * h, extras=sparkles(p, 3, 5))
        elif key == "chiller":  # sway side to side + hearts
            f = frame(char, rot=10 * math.sin(t), dx=10 * math.sin(t), extras=sparkles(p, 5, 6, "heart"))
        elif key == "racer":  # vroom left and right
            f = frame(char, dx=26 * math.sin(t), rot=-8 * math.cos(t), flip=math.cos(t) < 0, extras=sparkles(p, 4, 7))
        else:  # guildmaster: squishy jelly bounce
            s = math.sin(t * 2)
            f = frame(char, sx=1 + 0.12 * s, sy=1 - 0.12 * s, dy=-20 * max(0.0, -s), extras=sparkles(p, 5, 8))
        out.append(f)
    return out


def save_webp(frames, path, ms=60):
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0,
                   quality=62, method=4, alpha_quality=70, lossless=False, background=(0, 0, 0, 0))


OWNERS = [row_owner(y0, y1) for y0, y1 in ROWS]
for c, key in enumerate(KEYS):
    for tier, (y0, y1) in enumerate(ROWS):
        char = fit(cut_cell(c, y0, y1, OWNERS[tier]))
        still = frame(char)
        still.save(OUT / f"{key}_{tier}.png", optimize=True)  # still image (docs and fallback)
        if STILL_ONLY:
            print(key, tier, char.size); continue
        save_webp(idle_frames(char), OUT / f"{key}_{tier}.webp", ms=95)
        save_webp(gesture_frames(char, key), OUT / f"{key}_{tier}_hover.webp", ms=55)
        print(key, tier, char.size)
