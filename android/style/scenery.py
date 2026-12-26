"""
scenery.py: the app's own art (ground, trees, rocks, water, the slime) drawn by
code into android/gfx/, using the painters in sample.py. All original.

    python3 scenery.py ../gfx
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import sample as S

W, H = 1248, 768         # a whole map in art pixels (52 x 32 tiles of 24, see terrain.gd)


def ground():
    n = S.noise(W, H, 28, 1) * 0.65 + S.noise(W, H, 7, 2) * 0.35
    every = np.ones((H, W), bool)
    grass = S.shade(np.clip((n - 0.5) * 1.1 + 0.52, 0, 1), S.GRASS[1:5], every)
    d = ImageDraw.Draw(grass)
    for _ in range(10500):
        x, y = S.rnd.randrange(W), S.rnd.randrange(H)
        c = S.GRASS[5 if n[y, x] > 0.5 and S.rnd.random() < .5 else 4]
        d.line([(x, y), (x - 1, y - 2)], fill=c)
        d.line([(x + 2, y), (x + 3, y - 2)], fill=c)
        d.line([(x, y + 1), (x + 2, y + 1)], fill=S.GRASS[1])
    v = S.noise(W, H, 16, 4) * 0.6 + S.noise(W, H, 4, 5) * 0.4
    dirt = S.shade(np.clip(v * 0.9 + 0.1, 0, 1), S.DIRT[2:5], every)
    d = ImageDraw.Draw(dirt)
    for _ in range(2900):
        x, y = S.rnd.randrange(W), S.rnd.randrange(H)
        d.point((x, y), fill=S.DIRT[5])
        d.point((x, y + 1), fill=S.DIRT[1])
    return grass, dirt


def ledge():
    """The rock bank along the top of a place, and the steps that climb it."""
    base = Image.new("RGBA", (S.W, S.H))
    full = S.ledge(base)
    steps = full.crop((244, 54, 301, 105))
    strip = Image.new("RGBA", (W, 58))
    x = 0
    for a, b in ((0, 240), (302, 512), (0, 222), (302, 512), (0, 222), (302, 494)):
        strip.paste(full.crop((a, 42, b, 100)), (x, 0))
        x += b - a
    return strip, steps


def pond(t):
    m = Image.new("L", (S.W, S.H))
    ImageDraw.Draw(m).ellipse([20, 130, 138, 200], fill=255)
    mask = np.asarray(m) / 255.0 + (S.noise(S.W, S.H, 8, 12) - 0.5) * 0.6 > 0.55
    water = S.water_frame(mask, t).crop((14, 124, 144, 206))
    return S.outline(water, S.DIRT[1])


def flowers(seed, colour):
    r = np.random.default_rng(seed)
    im = Image.new("RGBA", (22, 16))
    d = ImageDraw.Draw(im)
    for _ in range(5):
        x, y = int(r.integers(2, 19)), int(r.integers(2, 12))
        d.line([(x, y + 1), (x, y + 2)], fill=S.GRASS[1])
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            d.point((x + dx, y + dy), fill=S.rgb(colour))
        d.point((x, y), fill=S.rgb("f29e3a"))
    return im


def main(out):
    out.mkdir(parents=True, exist_ok=True)

    def save(im, name):
        im.save(out / f"{name}.png")

    grass, dirt = ground()
    save(grass, "grass")
    save(dirt, "dirt")
    strip, steps = ledge()
    save(strip, "ledge")
    save(steps, "steps")
    for i, size in enumerate((0.95, 0.8, 0.7)):
        save(S.tree(100 + i, size), f"tree{i}")
    for i in range(3):
        save(S.blob(30 + i * 4, 22 + i % 2 * 4, S.LEAF, 400 + i, 24, 3), f"bush{i}")
    for i, (w, h) in enumerate(((26, 18), (20, 14), (30, 20))):
        save(S.rock(w, h, 300 + i * 3), f"rock{i}")
    for i, colour in enumerate(("f4e6ff", "ffd35a", "9fe3ff")):
        save(flowers(i, colour), f"flowers{i}")
    save(S.mushroom(), "mushroom")
    for i in range(6):
        save(pond(i * 0.21), f"pond{i}")
    slimes = {"idle0": (1, 1, "calm"), "idle1": (1.05, 0.94, "calm"), "hop0": (1.18, 0.82, "calm"),
              "hop1": (0.94, 1.09, "calm"), "fierce0": (1, 1, "fierce"), "fierce1": (1.05, 0.94, "fierce"),
              "leap": (0.85, 1.25, "fierce"), "splat": (1.45, 0.62, "fierce"), "hurt": (1.1, 0.9, "hurt"),
              "happy": (1.05, 0.96, "happy"), "swell": (1.35, 1.3, "happy"),
              "rage0": (1, 1, "rage"), "rage1": (1.06, 0.93, "rage"), "rage-leap": (0.85, 1.25, "rage"),
              "rage-splat": (1.45, 0.62, "rage")}
    for name, (sx, sy, mood) in slimes.items():
        save(S.slime(sx, sy, mood), f"slime-{name}")
    for i in range(4):
        save(S.ant(i * 1.57), f"ant{i}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
