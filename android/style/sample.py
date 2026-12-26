"""
sample.py: a moving style sample for the Android game, in the spirit of the
16-bit console RPGs. All art is original and drawn by this script: a composed
forest scene with height and layers, a slime and ants with poses, and a fight
that happens right there on the map with a blue menu window.

    python3 sample.py OUTDIR [SPRITES]   # needs Pillow, numpy and ffmpeg

SPRITES is the folder made by sprites.py from the paintings; with it the
creatures and companions are the painted ones and a second scene is added.
"""
import math
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 512, 288            # the whole place
VW, VH = 384, 216          # what the camera shows
FPS = 30
SCALE = 4
rnd = random.Random(7)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# colour ramps, dark to light; shadows lean blue, lights lean yellow
GRASS = [rgb(c) for c in ("1d3b3a", "25513c", "2f6b3d", "43863f", "64a244", "93bd52")]
LEAF = [rgb(c) for c in ("0e2230", "153a37", "1f5539", "2f713a", "4c8f3c", "7fb04a", "bfd468")]
DIRT = [rgb(c) for c in ("4a3430", "6e4c38", "94693f", "b98d55", "d6b473", "ebd59a")]
ROCK = [rgb(c) for c in ("1c1c30", "34324a", "504a60", "716878", "968c90", "bdb4a8")]
WATER = [rgb(c) for c in ("123458", "1b5078", "277098", "3b93b4", "77c4d4", "d8f4f0")]
BARK = [rgb(c) for c in ("241722", "3f2830", "62403a", "875d45", "ab8156")]


def noise(w, h, cell, seed):
    g = np.random.default_rng(seed).random((h // cell + 3, w // cell + 3))
    im = Image.fromarray((g * 255).astype(np.uint8)).resize(((w // cell + 3) * cell, (h // cell + 3) * cell), Image.BICUBIC)
    return np.asarray(im)[:h, :w] / 255.0


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0


def shade(value, ramp, mask):
    """value 0..1 -> RGBA image using the ramp, with ordered dithering."""
    h, w = value.shape
    d = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w] - 0.5
    idx = np.clip((value * (len(ramp) - 1) + d * 0.7 + 0.5).astype(int), 0, len(ramp) - 1)
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.array(ramp, np.uint8)[idx]
    out[..., 3] = np.where(mask, 255, 0)
    return Image.fromarray(out, "RGBA")


def outline(im, col):
    a = np.asarray(im)[..., 3] > 0
    p = np.pad(a, 1)
    edge = (p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]) & ~a
    out = np.array(im)
    out[edge] = (*col, 255)
    return Image.fromarray(out, "RGBA")


# ---------------------------------------------------------------- scenery

def ground():
    n = noise(W, H, 28, 1) * 0.65 + noise(W, H, 7, 2) * 0.35
    base = shade(np.clip((n - 0.5) * 1.1 + 0.52, 0, 1), GRASS[1:5], np.ones((H, W), bool))
    d = ImageDraw.Draw(base)
    for _ in range(1500):                                  # tufts
        x, y = rnd.randrange(W), rnd.randrange(H)
        lit = n[y, x] > 0.5
        c = GRASS[5 if lit and rnd.random() < .5 else 4]
        d.line([(x, y), (x - 1, y - 2)], fill=c)
        d.line([(x + 2, y), (x + 3, y - 2)], fill=c)
        d.line([(x, y + 1), (x + 2, y + 1)], fill=GRASS[1])
    # the path: a winding band from the lower left up to the steps in the ledge
    pts = [(-20, 250), (70, 236), (140, 200), (215, 196), (262, 160), (268, 118), (272, 80)]
    m = Image.new("L", (W, H))
    md = ImageDraw.Draw(m)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for i in range(30):
            x, y = x0 + (x1 - x0) * i / 30, y0 + (y1 - y0) * i / 30
            md.ellipse([x - 19, y - 14, x + 19, y + 14], fill=255)
    md.ellipse([232, 148, 342, 222], fill=255)             # the clearing where the fight is
    dist = np.asarray(m) / 255.0 + (noise(W, H, 6, 3) - 0.5) * 0.55
    mask = dist > 0.6
    v = noise(W, H, 16, 4) * 0.6 + noise(W, H, 4, 5) * 0.4
    dirt = shade(np.clip(v * 0.9 + 0.1, 0, 1), DIRT[2:5], mask)
    base.alpha_composite(dirt)
    lip = mask & ~np.roll(mask, 2, axis=0)                 # grass overhang casts a line
    a = np.array(base)
    a[lip] = (*DIRT[1], 255)
    base = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(base)
    for _ in range(420):                                   # pebbles
        x, y = rnd.randrange(W), rnd.randrange(H)
        if mask[y, x]:
            d.point((x, y), fill=DIRT[5])
            d.point((x, y + 1), fill=DIRT[1])
    for _ in range(46):                                    # flowers in little clumps
        cx, cy = rnd.randrange(20, W - 20), rnd.randrange(95, H - 10)
        col = rgb(rnd.choice(("f4e6ff", "ffd35a", "9fe3ff", "ff9db0")))
        for _ in range(rnd.randrange(2, 6)):
            x, y = cx + rnd.randrange(-8, 9), cy + rnd.randrange(-5, 6)
            if 0 <= x < W and 0 <= y < H and not mask[min(y, H - 1), x]:
                d.line([(x, y + 1), (x, y + 2)], fill=GRASS[1])
                for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
                    d.point((x + dx, y + dy), fill=col)
                d.point((x, y), fill=rgb("f29e3a"))
    return base


def ledge(img):
    """A raised bank along the top: grass above, a rock face, stone steps, a fall."""
    top = shade(np.clip(noise(W, 60, 14, 8) * 1.0, 0, 1), GRASS[0:4], np.ones((60, W), bool))
    img.alpha_composite(top, (0, 0))
    face_top = (58 + (noise(W, 1, 22, 9)[0] - 0.5) * 14).astype(int)
    a = np.array(img)
    col = noise(W, 40, 9, 10) * 0.55 + noise(W, 40, 3, 11) * 0.45
    for x in range(W):
        t = face_top[x]
        for y in range(t, t + 36):
            k = (y - t) / 36
            v = col[min(39, y - t), x] * 0.9 + 0.35 - k * 0.55
            if (x + (y // 11) * 7) % 23 < 2 or (y - t) % 12 == 11:
                v -= 0.28                                   # cracks between blocks
            a[y, x] = (*ROCK[max(0, min(5, int(v * 5)))], 255)
        a[t - 3:t, x] = (*GRASS[4], 255)
        a[t, x] = (*GRASS[1], 255)
        a[t + 36:t + 41, x, :3] = (a[t + 36:t + 41, x, :3] * 0.62).astype(np.uint8)
    img = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(img)
    for x in range(0, W, 3):                                # grass hanging over the edge
        t = face_top[x]
        d.line([(x, t - 1), (x + rnd.randrange(-1, 2), t + rnd.randrange(2, 8))], fill=GRASS[rnd.choice((2, 3, 4))])
    for i in range(7):                                      # steps
        y = 56 + i * 7
        d.rectangle([250 - i, y, 294 + i, y + 6], fill=ROCK[3])
        d.line([(250 - i, y), (294 + i, y)], fill=ROCK[5])
        d.line([(250 - i, y + 1), (294 + i, y + 1)], fill=ROCK[4])
        d.line([(250 - i, y + 6), (294 + i, y + 6)], fill=ROCK[1])
        for _ in range(6):
            x = rnd.randrange(252 - i, 292 + i)
            d.point((x, y + rnd.randrange(2, 6)), fill=ROCK[2])
    return img


def pond_mask():
    m = Image.new("L", (W, H))
    d = ImageDraw.Draw(m)
    d.rectangle([414, 40, 442, 110], fill=255)
    d.ellipse([384, 92, 484, 150], fill=255)
    d.polygon([(420, 135), (452, 140), (486, 200), (520, 230), (520, 262), (470, 222), (432, 168)], fill=255)
    wob = noise(W, H, 8, 12) - 0.5
    a = np.asarray(m) / 255.0 + wob * 0.8
    a[:100] = np.asarray(m)[:100] / 255.0
    return a > 0.55


WARP = noise(W, H, 11, 21)


def water_frame(mask, t):
    yy, xx = np.mgrid[0:H, 0:W]
    v = 0.42 + 0.09 * np.sin(yy / 2.6 - t * 5 + WARP * 9) + 0.07 * np.sin(xx / 5.0 + t * 2 + WARP * 14)
    fall = (yy < 100) & (xx >= 414) & (xx <= 442)
    stripes = np.sin(xx * 1.9) * 0.18 + np.sin((yy - t * 90) / 5.0 + (xx % 7)) * 0.2
    v = np.where(fall, 0.68 + stripes, v)
    foam = (((xx - 428) / 26.0) ** 2 + ((yy - 100) / 7.0) ** 2 + 0.35 * np.sin(xx * 1.3 + t * 11) * np.sin(yy + t * 7)) < 1
    v = np.where(foam, 0.95, v)
    edge = mask & ~(np.roll(mask, 3, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1))
    v = np.where(edge & ~fall, v - 0.3, v)
    return shade(np.clip(v, 0, 1), WATER, mask)


def blob(w, h, ramp, seed, clumps, leaf=4):
    """A mass of leaves: many small round clumps, each lit from the upper left."""
    r = random.Random(seed)
    val = np.zeros((h, w))
    mask = np.zeros((h, w), bool)
    yy, xx = np.mgrid[0:h, 0:w]
    spots = []
    for _ in range(clumps):
        ang, rad = r.random() * 6.283, math.sqrt(r.random())
        cr = r.uniform(leaf, leaf * 1.8)
        spots.append((w / 2 + math.cos(ang) * rad * (w / 2 - cr - 1), h / 2 + math.sin(ang) * rad * (h / 2 - cr - 1), cr))
    for cx, cy, cr in sorted(spots, key=lambda s: s[1]):
        dist = np.hypot(xx - cx, (yy - cy) * 1.15) + np.sin(np.arctan2(yy - cy, xx - cx) * 7) * 1.0
        inside = dist < cr
        glob = 1.0 - ((cx / w) * 0.45 + (cy / h) * 0.75)
        local = 0.55 - ((xx - cx) + (yy - cy) * 1.6) / (cr * 4.2)
        val = np.where(inside, np.clip(local * 0.62 + glob * 0.55, 0, 1), val)
        mask |= inside
    return outline(shade(val, ramp, mask), ramp[0])


def tree(seed, size=1.0):
    w, h = int(84 * size), int(104 * size)
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    cx = w // 2
    base = h - 5
    d.polygon([(cx - 8 * size, 50 * size), (cx + 8 * size, 50 * size), (cx + 10 * size, base - 8),
               (cx + 19 * size, base + 2), (cx + 5, base - 2), (cx, base + 4), (cx - 6, base - 2),
               (cx - 19 * size, base + 2), (cx - 9 * size, base - 9)], fill=BARK[2])
    for x in range(int(cx - 7 * size), int(cx + 8 * size), 3):
        col = BARK[3] if x < cx - 1 else BARK[1]
        d.line([(x, 56 * size), (x + rnd.randrange(-2, 3), base - 3)], fill=col)
    im = outline(im, BARK[0])
    crown = blob(w - 2, int(74 * size), LEAF, seed, int(95 * size), 5 * size)
    im.alpha_composite(crown, (1, 0))
    return im


def rock(w, h, seed):
    yy, xx = np.mgrid[0:h, 0:w]
    d = ((xx - w / 2) / (w / 2 - 1)) ** 2 + ((yy - h * 0.6) / (h * 0.6 - 1)) ** 2
    mask = d + (noise(w, h, 4, seed) - 0.5) * 0.4 < 0.95
    v = 0.85 - yy / h * 0.6 - xx / w * 0.25 + (noise(w, h, 3, seed + 1) - 0.5) * 0.25
    im = shade(np.clip(v, 0, 1), ROCK[1:], mask)
    moss = shade(np.clip(0.8 - yy / h, 0, 1), GRASS[2:], mask & (noise(w, h, 4, seed + 2) + 0.5 - yy / h * 1.6 > 0.7))
    im.alpha_composite(moss)
    return outline(im, ROCK[0])


def mushroom():
    im = Image.new("RGBA", (13, 14))
    d = ImageDraw.Draw(im)
    d.rectangle([5, 7, 7, 12], fill=rgb("e9dcc0"))
    d.line([(7, 7), (7, 12)], fill=rgb("b8a488"))
    d.pieslice([1, 1, 11, 13], 180, 360, fill=rgb("c8423a"))
    for p in ((4, 3), (8, 4), (6, 5), (3, 5)):
        d.point(p, fill=rgb("fbe9d8"))
    return outline(im, rgb("3a1620"))


def shadow(w, h, alpha=90):
    im = Image.new("RGBA", (w, h))
    ImageDraw.Draw(im).ellipse([0, 0, w - 1, h - 1], fill=(8, 14, 34, alpha))
    return im


def props():
    """(sprite, x of its foot, y of its foot), drawn back to front with the actors."""
    out = []
    for i, (x, y, s) in enumerate(((28, 50, .9), (88, 42, .75), (140, 48, .95), (196, 40, .7),
                                   (340, 46, .85), (384, 38, .7), (482, 48, 1.0))):
        out.append((tree(100 + i, s), x, y))
    for i, (x, y, s) in enumerate(((34, 178, 1.15), (96, 136, .9), (476, 132, .95), (372, 282, 1.0))):
        out.append((tree(200 + i, s), x, y))
    for i, (x, y, w, h) in enumerate(((180, 128, 26, 18), (198, 134, 14, 10), (370, 156, 20, 14),
                                      (60, 262, 30, 20), (444, 250, 18, 12), (392, 96, 16, 11), (466, 98, 22, 15))):
        out.append((rock(w, h, 300 + i * 3), x, y))
    for i, (x, y) in enumerate(((150, 128), (214, 122), (350, 140), (400, 212), (110, 196), (330, 116),
                                (306, 250), (164, 250), (20, 214), (490, 188))):
        out.append((blob(34 + i % 3 * 6, 22 + i % 2 * 5, LEAF, 400 + i, 24, 3), x, y))
    for x, y in ((122, 150), (130, 154), (358, 234), (88, 204)):
        out.append((mushroom(), x, y))
    return out


def canopy():
    """Branches nearest the camera: drifts a little faster than the ground."""
    im = Image.new("RGBA", (W + 60, H + 30))
    dark = [rgb(c) for c in ("050d18", "0a1a22", "10292a", "17382f", "214a33", "2f5f36", "417436")]
    for i, (x, y, w, h) in enumerate(((-30, -20, 130, 60), (50, -32, 90, 50), (440, -26, 140, 66),
                                      (-44, 40, 70, 90), (516, 50, 70, 110), (-30, 236, 90, 76), (480, 260, 110, 60))):
        im.alpha_composite(blob(w, h, dark, 500 + i, w * h // 60, 5), (max(0, x + 20), max(0, y + 12)))
    return im


# ---------------------------------------------------------------- the actors

SLIME = [rgb(c) for c in ("14206a", "1f3fb4", "2f68e0", "58a0f4", "a8dcff")]


DARK = [rgb(c) for c in ("12030f", "1e0a1c", "31102a", "4a1638", "ff3a6a")]


def slime(sx=1.0, sy=1.0, mood="calm", face=1):
    """Halon: squash and stretch, and a face that follows how he feels. Calm he
    is cute; in a fight he grins with sharp teeth; cornered he goes dark."""
    ramp = DARK if mood == "rage" else SLIME
    w, h = max(8, int(22 * sx)), max(7, int(18 * sy))
    yy, xx = np.mgrid[0:h, 0:w]
    u = (xx - (w - 1) / 2) / (w / 2)
    v = (yy - (h - 1)) / h            # -1 top .. 0 bottom
    dome = np.abs(u) ** 2.2 + np.abs((v + 0.34) / np.where(v < -0.34, 0.66, 0.36)) ** 2.0
    mask = dome < 1.0
    lit = np.clip(0.55 - u * 0.28 - (v + 0.5) * 0.75, 0, 1)
    lit = np.where(dome > 0.72, np.where((v > -0.3) & (u > -0.2), lit + 0.3, lit - 0.15), lit)
    im = shade(np.clip(lit, 0, 1), ramp[1:4], mask)
    d = ImageDraw.Draw(im)
    if mood == "rage":                                  # cracked obsidian with light showing
        for a, b, c in (((.12, .55), (.24, .34), (.2, .18)), ((.9, .6), (.82, .4), (.9, .26)),
                        ((.42, .04), (.5, .2), (.62, .12))):
            d.line([(a[0] * w, a[1] * h), (b[0] * w, b[1] * h), (c[0] * w, c[1] * h)], fill=ramp[4])
    else:
        d.ellipse([w * .2, h * .16, w * .36, h * .3], fill=SLIME[4])
        d.point((int(w * .2), int(h * .42)), fill=SLIME[4])
    cx, ey = int(w * .60), int(h * .48)
    white, red, glow = rgb("ffffff"), rgb("ff4d5e"), rgb("ffd0e0")
    if mood in ("fierce", "rage"):                      # slanted glowing eyes and a wide grin
        for side in (-1, 1):
            x = cx + side * 4
            d.polygon([(x + side * 3, ey - 3), (x - side * 2, ey), (x + side * 1, ey + 2), (x + side * 3, ey)],
                      fill=red)
            d.line([(x + side * 2, ey - 1), (x, ey)], fill=glow)
        gy = ey + 4
        d.chord([cx - 6, gy - 4, cx + 6, gy + 3], 15, 165, fill=glow if mood == "rage" else white)
        for k in range(-4, 6, 2):
            d.point((cx + k, gy + 2), fill=ramp[1])
            d.point((cx + k + 1, gy + 1), fill=ramp[1])
    else:
        for x in (cx - 3, cx + 3):
            if mood == "hurt":
                d.line([(x - 1, ey - 1), (x + 1, ey + 1)], fill=SLIME[0])
                d.line([(x - 1, ey + 1), (x + 1, ey - 1)], fill=SLIME[0])
            elif mood == "happy":                       # closed, smiling eyes
                d.line([(x - 2, ey + 1), (x, ey - 1), (x + 2, ey + 1)], fill=SLIME[0])
            else:                                       # big round friendly eyes
                d.ellipse([x - 2, ey - 2, x + 1, ey + 2], fill=SLIME[0])
                d.rectangle([x - 1, ey - 2, x, ey - 1], fill=white)
                d.point((x, ey + 1), fill=SLIME[3])
        if mood in ("calm", "happy"):                   # blush and a little mouth
            for x in (cx - 6, cx + 6):
                d.line([(x - 1, ey + 3), (x, ey + 3)], fill=rgb("ff8fc0"))
            d.line([(cx - 1, ey + 3), (cx, ey + 4), (cx + 1, ey + 3)], fill=SLIME[0])
        else:
            d.line([(cx - 1, ey + 5), (cx, ey + 4), (cx + 1, ey + 5)], fill=SLIME[0])
    im = outline(im, ramp[4] if mood == "rage" else SLIME[0])
    return im if face > 0 else im.transpose(Image.FLIP_LEFT_RIGHT)


ANT = [rgb(c) for c in ("170a14", "3a1a22", "67302a", "9a4a2e", "d2803c", "ffc46a")]


def painted_ant(img, step=0.0, rear=0.0):
    """The painted ant, alive: a scuttle when it walks, a rear-up to bite."""
    a = np.array(img)
    h = a.shape[0]
    k = int(round(math.sin(step)))
    a[h * 2 // 3:, :] = np.roll(a[h * 2 // 3:, :], k, axis=1)        # feet shift
    out = Image.fromarray(a, "RGBA")
    if rear:
        out = out.rotate(-20 * rear, Image.NEAREST, expand=True)
    return out


def ant(step=0.0, rear=0.0, face=-1):
    """A giant ant, side view: legs walk, the front rears up to bite."""
    im = Image.new("RGBA", (54, 40))
    d = ImageDraw.Draw(im)

    def leg(ax, ay, kx, ky, fx, fy, col):
        d.line([(ax, ay), (kx, ky)], fill=col, width=2)
        d.line([(kx, ky), (fx, fy)], fill=col, width=2)

    lift = int(rear * 9)
    for k, (ax, fx) in enumerate(((22, 12), (27, 27), (32, 42))):     # far legs
        s = math.sin(step + k * 2.1 + math.pi) * 2.5
        leg(ax, 24, fx + 4 + s, 17, fx + 6 + s * 1.4, 33, ANT[1])

    def ball(x0, y0, x1, y1):
        w, h = x1 - x0, y1 - y0
        yy, xx = np.mgrid[0:h, 0:w]
        u, v = (xx - (w - 1) / 2) / (w / 2), (yy - (h - 1) / 2) / (h / 2)
        m = u * u + v * v < 1
        part = outline(shade(np.clip(0.52 - u * 0.2 - v * 0.42, 0, 1), ANT[1:5], m), ANT[0])
        im.alpha_composite(part, (x0, y0))

    ball(2, 11, 24, 30)                                               # abdomen
    ball(20, 18 - lift // 2, 34, 29 - lift // 2)                      # thorax
    ball(31, 9 - lift, 48, 25 - lift)                                 # head
    d = ImageDraw.Draw(im)
    d.arc([6, 13, 14, 20], 180, 290, fill=ANT[5])
    d.rectangle([41, 14 - lift, 43, 17 - lift], fill=rgb("ffb03a"))
    d.point((41, 14 - lift), fill=rgb("fff3c4"))
    d.line([(38, 10 - lift), (40, 3 - lift // 2), (47, 1 if rear else 4)], fill=ANT[2])
    d.line([(35, 10 - lift), (33, 3), (38, 1)], fill=ANT[1])
    jaw = 2 + int(rear * 3)
    d.line([(46, 21 - lift), (51, 21 - lift - jaw), (52, 23 - lift - jaw)], fill=ANT[4], width=2)
    d.line([(45, 23 - lift), (50, 26 - lift + jaw // 2), (52, 25 - lift)], fill=ANT[3], width=2)
    for k, (ax, fx) in enumerate(((21, 9), (27, 25), (32, 40))):      # near legs
        s = math.sin(step + k * 2.1) * 2.5
        up = rear * 12 if k == 2 else 0
        leg(ax, 26, fx - 1 + s, 21 - up, fx + 1 + s * 1.5, 37 - up * 1.3, ANT[2])
    im = outline(im, ANT[0])
    return im if face > 0 else im.transpose(Image.FLIP_LEFT_RIGHT)


# ---------------------------------------------------------------- windows and text

FONT = ImageFont.load_default_imagefont()


def text(d, xy, s, col=(240, 240, 255)):
    d.text((xy[0] + 1, xy[1] + 1), s, font=FONT, fill=(10, 8, 30))
    d.text(xy, s, font=FONT, fill=col)


def window(img, box):
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(img)
    for y in range(y0, y1):
        k = (y - y0) / max(1, y1 - y0)
        d.line([(x0 + 1, y), (x1 - 1, y)], fill=(int(58 - 40 * k), int(72 - 50 * k), int(168 - 92 * k)))
    d.rounded_rectangle([x0, y0, x1, y1], 4, outline=(214, 218, 244))
    d.rounded_rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], 3, outline=(112, 118, 170))


def bar(d, x, y, w, k, col):
    d.rectangle([x, y, x + w, y + 4], fill=(12, 10, 36), outline=(190, 194, 224))
    if k > 0:
        d.rectangle([x + 1, y + 1, x + 1 + int((w - 2) * min(1, k)), y + 3], fill=col)


# ---------------------------------------------------------------- the little film

def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(k):
    k = clamp(k)
    return k * k * (3 - 2 * k)


def lerp(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)


WALK = [(96, 232), (148, 204), (214, 200), (252, 186)]
HOME = WALK[-1]
ANTS = [(322, 164), (318, 222)]
CAST = 7.0       # the second scene: companions and a bear
MEET = 3.0       # the ants notice you
FIRST = 4.6      # your first strike
BITE = 6.3
SECOND = 8.2
ABSORB = 10.0
END = 12.8


def hero_at(t):
    k = clamp(t / MEET) * (len(WALK) - 1)
    i = min(int(k), len(WALK) - 2)
    return lerp(WALK[i], WALK[i + 1], k - i)


def strike(t, start, frm, to):
    """(position, height, sx, sy) of a leaping slam that begins at `start`."""
    k = (t - start) / 0.9
    if k < 0 or k > 1:
        return None
    if k < 0.18:
        return frm, 0, 1.3, 0.7
    if k < 0.5:
        j = (k - 0.18) / 0.32
        return lerp(frm, to, ease(j)), math.sin(j * math.pi) * 34, 0.85, 1.25
    if k < 0.62:
        return to, 0, 1.45, 0.62
    j = (k - 0.62) / 0.38
    return lerp(to, frm, ease(j)), math.sin(j * math.pi) * 16, 1.0, 1.05


def scene_two(base_np, water, scenery, top, soft, art, t):
    """Pip and Elle join, then a bear: what the painted cast looks like in play."""
    u = t - END
    frame = Image.fromarray(base_np.copy(), "RGBA")
    frame.alpha_composite(water_frame(water, t))
    actors = [(p, x, y, 0) for p, x, y in scenery]

    def put(sp, x, y, up=0, sh=(22, 8)):
        actors.append((soft[sh], x, y + 2, 0))
        actors.append((sp, x, y + 0.1, up))

    k = ease(u / 1.8)
    breathe = math.sin(t * 5)
    put(slime(1 + breathe * 0.04, 1 - breathe * 0.05, "fierce" if u > 4 else "calm"), 250, 194)
    walking = u < 1.8
    step = abs(math.sin(t * 9)) * 3 if walking else 0
    put(art["pip"], lerp((120, 214), (218, 210), k)[0], lerp((120, 214), (218, 210), k)[1],
        step + 4 + math.sin(t * 3) * 2)                                  # she and Pip have wings
    put(art["elle"], lerp((110, 180), (212, 172), k)[0], lerp((110, 180), (212, 172), k)[1],
        step + 4 + math.sin(t * 3 + 2) * 2)
    if u > 3.6:
        b = ease((u - 3.6) / 1.4)
        x, y = lerp((470, 176), (336, 196), b)
        stomp = abs(math.sin(u * 8)) * 3 if b < 1 else 0
        bear = art["brown-bear"]
        if b >= 1:
            bear = bear.resize((bear.width, bear.height + int(breathe > 0.3)), Image.NEAREST)
        put(bear, x, y, stomp, (44, 12))
    for sp, x, y, up in sorted(actors, key=lambda a: a[2]):
        frame.alpha_composite(sp, (max(0, int(x - sp.width / 2)), max(0, int(y - sp.height + 3 - up))))
    cx, cy = 84, 62
    view = frame.crop((cx, cy, cx + VW, cy + VH))
    view.alpha_composite(top.crop((int(20 + cx * 1.12), int(12 + cy * 1.12), int(20 + cx * 1.12) + VW,
                                   int(12 + cy * 1.12) + VH)))

    def say(face, who, line):
        window(view, (4, VH - 68, VW - 4, VH - 4))
        view.alpha_composite(art[face], (10, VH - 64))
        d = ImageDraw.Draw(view)
        text(d, (76, VH - 58), who, (255, 224, 120))
        text(d, (76, VH - 38), line[:int(max(0, (u % 1.9) * 30))])

    if 1.9 <= u < 3.8:
        say("face-pip", "Pip", "Halon! Wait for us.")
    elif 5.1 <= u:
        say("face-elle", "Elle", "A bear! Stay close to me.")
    return view


def main(outdir, sprites=None):
    outdir = Path(outdir)
    art = None
    if sprites:
        art = {p.stem: Image.open(p).convert("RGBA") for p in Path(sprites).glob("*.png")}
    outdir.mkdir(parents=True, exist_ok=True)
    base = ledge(ground())
    water = pond_mask()
    base_np = np.array(base)
    scenery = props()
    top = canopy()
    soft = {s: shadow(*s) for s in ((22, 8), (44, 12))}
    motes = [(rnd.uniform(0, W), rnd.uniform(60, H), rnd.uniform(0, 6.3)) for _ in range(34)]
    leaves = [(rnd.uniform(0, W), rnd.uniform(-H, H), rnd.uniform(0, 6.3)) for _ in range(14)]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{VW * SCALE}x{VH * SCALE}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                           "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                           str(outdir / "style-sample.mp4")], stdin=subprocess.PIPE)
    light = Image.new("RGBA", (W, H))
    ld = ImageDraw.Draw(light)
    for x, wdt, a in ((150, 34, 26), (212, 14, 34), (300, 46, 22)):
        ld.polygon([(x, 0), (x + wdt, 0), (x + wdt - 90, H), (x - 90, H)], fill=(255, 238, 170, a))

    for n in range(int((END + (CAST if art else 0)) * FPS)):
        t = n / FPS
        frame = Image.fromarray(base_np.copy(), "RGBA")
        frame.alpha_composite(water_frame(water, t))
        actors = [(p, x, y, 0) for p, x, y in scenery]

        # ---- Halon
        pos, lift, sx, sy, mood = hero_at(t), 0, 1.0, 1.0, "calm"
        if t < MEET:
            hop = (t * 2.6) % 1.0
            lift = math.sin(hop * math.pi) * 6
            sx, sy = (1.18, 0.82) if hop < 0.14 or hop > 0.86 else (0.94, 1.08)
        else:
            mood = "fierce"
            breathe = math.sin(t * 5)
            sx, sy = 1 + breathe * 0.04, 1 - breathe * 0.05
        hits = ((FIRST, 0), (SECOND, 0))
        for start, who in hits:
            s = strike(t, start, HOME, (ANTS[who][0] - 26, ANTS[who][1]))
            if s:
                pos, lift, sx, sy = s
        bitten = BITE + 0.35 < t < BITE + 0.95
        if bitten:
            mood = "hurt"
            pos = (pos[0] - 9 * math.sin((t - BITE - 0.35) / 0.6 * math.pi), pos[1])
        hsprite = slime(sx, sy, mood)
        if ABSORB < t < ABSORB + 1.6:
            pos = lerp(HOME, (ANTS[0][0] - 8, ANTS[0][1]), ease((t - ABSORB) / 0.5) * (1 - ease((t - ABSORB - 1.1) / 0.5)))
            grow = math.sin(clamp((t - ABSORB - 0.4) / 0.8) * math.pi)
            hsprite = slime(1 + grow * 0.7, 1 + grow * 0.55, "calm")
        if bitten and int(t * 20) % 2:
            tint = Image.new("RGBA", hsprite.size, (255, 90, 90, 255))
            tint.putalpha(hsprite.getchannel("A"))
            hsprite = Image.blend(hsprite, tint, 0.55)
        actors.append((soft[(22, 8)], pos[0], pos[1] + 2, 0))
        actors.append((hsprite, pos[0], pos[1] + 0.1, lift))

        # ---- the ants
        for i, home in enumerate(ANTS):
            rear, step, ax, ay = 0.0, t * 3 + i * 2, home[0], home[1]
            if t < MEET:
                ax += 26 * (1 - clamp(t / MEET)) + math.sin(t * 1.3 + i) * 3
                step = t * 9 + i
            face = -1
            if i == 1:
                k = (t - BITE) / 1.0
                if 0 <= k <= 1:
                    rear = math.sin(clamp(k / 0.35) * math.pi / 2) if k < 0.35 else max(0, 1 - (k - 0.35) * 4)
                    reach = ease((k - 0.25) / 0.2) * (1 - ease((k - 0.55) / 0.4))
                    ax, ay = lerp((ax, ay), (HOME[0] + 30, HOME[1] + 3), reach)
                    step = t * 20
            sprite = painted_ant(art["giant-ant"], step, rear) if art else ant(step, rear, face)
            flinch = i == 0 and any(0.45 < t - s < 0.85 for s, _ in hits)
            if flinch:
                ax += 6
                if int(t * 24) % 2:
                    white = Image.new("RGBA", sprite.size, (255, 255, 255, 255))
                    white.putalpha(sprite.getchannel("A"))
                    sprite = white
            if i == 0 and t > SECOND + 0.85:                       # it falls, then is absorbed
                sprite = sprite.transpose(Image.FLIP_TOP_BOTTOM)
                fade = clamp((t - ABSORB - 0.3) / 1.0)
                if fade >= 1:
                    continue
                a = np.array(sprite)
                keep = np.tile(BAYER, (11, 14))[:a.shape[0], :a.shape[1]] >= fade
                a[..., 3] = np.where(keep, a[..., 3] * 0.9, 0)
                sprite = Image.fromarray(a, "RGBA")
            actors.append((soft[(44, 12)], ax, ay + 3, 0))
            actors.append((sprite, ax, ay + 0.1, 0))

        for sp, x, y, up in sorted(actors, key=lambda a: a[2]):
            frame.alpha_composite(sp, (max(0, int(x - sp.width / 2)), max(0, int(y - sp.height + 3 - up))))

        # ---- air: motes, leaves, light
        d = ImageDraw.Draw(frame)
        for x, y, p in motes:
            if math.sin(t * 2 + p * 3) > -0.2:
                px, py = int(x + math.sin(t * 0.7 + p) * 9), int(y + math.cos(t * 0.9 + p) * 6 - t * 2)
                d.point((px, py), fill=(255, 250, 190))
        for x, y, p in leaves:
            px, py = x + math.sin(t * 1.6 + p) * 14 - t * 5, (y + t * 17) % H
            d.line([(px, py), (px + 2 + math.sin(t * 6 + p), py + 1)], fill=LEAF[5 if p > 3 else 6], width=2)
        frame.alpha_composite(light)

        # ---- sparks and numbers
        d = ImageDraw.Draw(frame)
        for start, who in hits:
            k = (t - start - 0.45) / 0.35
            if 0 <= k <= 1:
                cx, cy = ANTS[who][0] - 10, ANTS[who][1] - 16
                for j in range(9):
                    a = j * 0.7 + start
                    r0, r1 = 4 + k * 18, 9 + k * 24
                    d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
                           fill=(255, 255, 255) if j % 2 else (255, 214, 90), width=2 if k < 0.5 else 1)
                if k < 0.3:
                    d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(255, 250, 220))
        if ABSORB + 0.2 < t < ABSORB + 1.4:
            for j in range(26):
                k = ((t - ABSORB) * 1.6 + j / 26) % 1.0
                a = j * 2.4 + k * 5
                c = lerp((ANTS[0][0] + math.cos(a) * 26, ANTS[0][1] - 12 + math.sin(a) * 16), (ANTS[0][0] - 8, ANTS[0][1] - 10), k)
                d.rectangle([c[0], c[1], c[0] + 1, c[1] + 1], fill=(150, 220, 255) if j % 3 else (230, 255, 255))

        # ---- camera, foreground, windows
        focus = hero_at(t) if t < MEET else lerp(HOME, (280, 180), ease((t - MEET) / 0.8))
        cx = int(clamp(focus[0] - VW / 2, 0, W - VW))
        cy = int(clamp(focus[1] - VH / 2 - 8 + 40 * ease((t - MEET) / 0.8), 0, H - VH))
        shake = 0
        for start, _ in hits:
            if 0.45 < t - start < 0.65:
                shake = 2 if int(t * 30) % 2 else -2
        view = frame.crop((cx + shake, cy, cx + shake + VW, cy + VH))
        view.alpha_composite(top.crop((int(20 + cx * 1.12) - 0, int(12 + cy * 1.12), int(20 + cx * 1.12) + VW, int(12 + cy * 1.12) + VH)))
        d = ImageDraw.Draw(view)

        def number(at, s, start, col):
            k = (t - start) / 0.8
            if 0 <= k <= 1:
                jump = abs(math.sin(clamp(k * 1.6) * math.pi * 1.5)) * (14 * (1 - k))
                small = Image.new("RGBA", (len(s) * 7 + 4, 14))
                text(ImageDraw.Draw(small), (1, 1), s, col)
                big = small.resize((small.width * 2, small.height * 2), Image.NEAREST) if len(s) < 3 else small
                view.alpha_composite(big, (max(0, int(at[0] - cx - big.width / 2)), int(at[1] - cy - 44 - jump)))

        number(ANTS[0], "3", FIRST + 0.5, (255, 255, 255))
        number(HOME, "2", BITE + 0.4, (255, 120, 110))
        number(ANTS[0], "4", SECOND + 0.5, (255, 255, 255))
        number((HOME[0] - 24, HOME[1]), "+4 Bio-Mass", ABSORB + 1.2, (150, 230, 255))

        def banner(s):
            wdt = len(s) * 6 + 24
            window(view, (VW // 2 - wdt // 2, 8, VW // 2 + wdt // 2, 26))
            text(ImageDraw.Draw(view), (VW // 2 - len(s) * 3, 12), s)

        if t < 2.2:
            banner("Mossy Path")
        elif MEET < t < MEET + 1.2:
            banner("Two Giant Ants!")
        elif FIRST < t < FIRST + 0.9 or SECOND < t < SECOND + 0.9:
            banner("Slam")
        elif BITE < t < BITE + 0.9:
            banner("Mandible bite")
        elif ABSORB < t < ABSORB + 1.4:
            banner("Absorb")
        elif t >= ABSORB + 1.4:
            banner("New trait: Ant Grip")

        if t > MEET + 0.2:
            up = int((1 - ease((t - MEET - 0.2) / 0.35)) * 60)
            y0 = VH - 54 + up
            window(view, (4, y0, 128, y0 + 50))
            window(view, (132, y0, VW - 4, y0 + 50))
            d = ImageDraw.Draw(view)
            ready = not (FIRST < t < FIRST + 2.2 or SECOND < t < SECOND + 1.6 or t > ABSORB)
            sel = "Absorb" if SECOND + 1.2 < t < ABSORB + 0.2 else "Attack"
            ready = ready or sel == "Absorb"
            for k, (name, mx, my) in enumerate((("Attack", 18, 9), ("Skill", 18, 27), ("Absorb", 76, 9), ("Run", 76, 27))):
                text(d, (4 + mx, y0 + my + 2), name, (240, 240, 255) if ready else (132, 136, 180))
                if ready and name == sel:
                    px, py = 4 + mx - 9 + int(math.sin(t * 9) * 1.5), y0 + my + 8
                    d.polygon([(px, py - 4), (px + 6, py), (px, py + 4)], fill=(255, 224, 120), outline=(40, 20, 20))
            hp = 8 if t > BITE + 0.45 else 10
            text(d, (142, y0 + 8), "Halon")
            text(d, (212, y0 + 8), f"HP {hp:>2}/10")
            bar(d, 272, y0 + 11, 90, hp / 10, (96, 214, 120))
            left = 5 if t < FIRST + 0.5 else 2 if t < SECOND + 0.5 else 0
            text(d, (142, y0 + 29), "Giant Ant", (240, 240, 255) if left else (132, 136, 180))
            bar(d, 272, y0 + 32, 86, left / 5, (232, 134, 60))
            text(d, (366, y0 + 29), "x2" if left else "x1")

        if art and t >= END:
            view = scene_two(base_np, water, scenery, top, soft, art, t)

        big = view.convert("RGB").resize((VW * SCALE, VH * SCALE), Image.NEAREST)
        ff.stdin.write(big.tobytes())
        for name, at in (("walk", 1.6), ("fight", 6.75), ("talk", END + 3.3), ("bear", END + 6.6)):
            if n == int(at * FPS):
                big.save(outdir / f"style-{name}.png")
    ff.stdin.close()
    ff.wait()


if __name__ == "__main__":
    main(*(sys.argv[1:3] if len(sys.argv) > 1 else ["out"]))
