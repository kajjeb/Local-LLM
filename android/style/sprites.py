"""
sprites.py: game sprites from the paintings. The paintings and everything made
from them stay out of this repository (public repo, rights not confirmed).

    python3 sprites.py cut ART CUT       # cut the figures out (needs rembg[cpu])
    python3 sprites.py make CUT OUT      # map sprites, portraits, map figures

Creatures, Pip, Elle and their Living Armor come straight from their paintings.
The other people are painted sitting or from the chest up, so they get a
pixel portrait from the painting and a small drawn figure in the same colours.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from scipy import ndimage

# how tall each one stands on the map, in game pixels (Halon is 18)
HEIGHT = {
    "giant-ant": 34, "swamp-slug": 26, "explosive-rabbit": 34, "ambush-ocelot": 36, "grey-wolf": 44,
    "copper-fang-wolf": 46, "goblin-scout": 42, "elite-kobold": 46, "kroak-warrior": 54, "weaver-spider": 48,
    "glass-beetle": 36, "shard-crawler": 46, "dog-sized-chameleon": 44, "ironshell-litho-crab": 40,
    "cinder-toad": 46, "soot-heron": 58, "gale-falcon": 52, "prism-bat": 50, "root-watcher": 58,
    "brown-bear": 60, "shadow-serpent": 62, "ember-matriarch": 68, "glass-shell-queen": 72,
    "arboreal-guardian": 84, "sentinel-of-rot": 80, "corrupted-root-mutant": 72, "smouldering-king": 84,
    "corrupted-web-sovereign": 92, "crystal-eye-beast": 80, "winged-blue-slime": 40,
    "faceted-stalker": 50, "tide-skitterer": 36, "ruin-eel": 52, "thorn-hound": 44, "sap-mantis": 58,
    "snow-lurker": 46, "ice-moth": 50, "glacier-ram": 56, "spark-lizard": 34, "thunder-kite": 52,
    "coral-sentinel": 68, "briar-ogre": 72, "charged-colossus": 80,
    "the-hollow-geode": 88, "the-drowned-regent": 88, "the-rootbound-queen": 90, "the-white-wyrm": 92,
    "the-sky-tyrant": 92,
    "lisa": 50, "lisa-living-armor": 46, "pip": 46, "elle": 46, "pip-living-armor": 56, "elle-living-armor": 56,
}
FULL_BODY = ("lisa", "lisa-living-armor", "pip", "elle", "pip-living-armor", "elle-living-armor")
# the face in each painting: centre x, centre y, width, as parts of the picture's width/height
FACE = {
    "aeliana": (.45, .29, .52), "alice": (.55, .25, .52), "astraea": (.50, .24, .46), "brynn": (.55, .27, .52),
    "dylan": (.47, .30, .58), "elle": (.50, .25, .40), "hernesto-hogue": (.47, .28, .62),
    "halon": (.525, .44, .22), "lisa": (.30, .29, .36),
    "isabella": (.49, .25, .46), "pip": (.52, .23, .42), "skye": (.50, .30, .56), "yrneha": (.52, .22, .42),
}
# drawn map figures: hair, hair shade, clothes, clothes shade, eyes, hair length, extras
PEOPLE = {
    "aeliana": ("dfe6d8", "a9b8a4", "4f8a3e", "2f5a30", "5fae5a", "long", ("elf", "crown", "dress")),
    "alice": ("3a2450", "22142f", "2c2440", "1a1428", "c0407a", "bob", ("trousers",)),
    "astraea": ("4fc4ff", "2a80d8", "cfeaff", "7fb8ea", "2a80d8", "long", ("moon", "dress")),
    "brynn": ("3b2c52", "241a36", "231c30", "120e1c", "9a50c8", "long", ("dress",)),
    "dylan": ("4a2e2a", "2a181a", "8a6440", "59402c", "d0503c", "short", ("vest", "trousers")),
    "hernesto-hogue": ("6a5c50", "453a34", "4a4038", "2a2420", "3a302a", "short", ("trousers",)),
    "isabella": ("d8252c", "8e1220", "ece4d8", "bfae9c", "e09a30", "long", ("dress",)),
    "skye": ("d8d0f4", "a89ccc", "6fd0e0", "7a5ab8", "50b8d8", "long", ("trousers",)),
    "yrneha": ("ecd49a", "c0a064", "3f6a40", "27452c", "b08840", "long", ("elf", "crown", "staff", "dress")),
    "theodas": ("e8e8f0", "b8b8c8", "8a8f9a", "5a5f6a", "4a6a8a", "long", ("elf", "staff", "trousers")),
    "intervar": ("6a3a2a", "4a2418", "7a4a8a", "4e2e5a", "3a8a5a", "bob", ("dress",)),
    "edgar": ("8a8a90", "5c5c64", "b07a3a", "7a5228", "c08a30", "short", ("vest", "trousers")),
    "kora": ("d8862c", "9a5a18", "5a3a2a", "3a241a", "d0a030", "bob", ("vest", "trousers")),
    "garius": ("2a2a30", "16161c", "8a2a2a", "5a1616", "302830", "short", ("trousers",)),
    "warden": ("7a6a50", "4e4434", "4a6a4a", "2e442e", "3a2a20", "short", ("vest", "trousers")),
    "dan-and-sam": ("3a3a4a", "22222e", "46306a", "2a1c44", "70e0a0", "short", ("trousers",)),
}


# Painted in front of things the cut-out takes for part of them: the body is traced
# instead, as (x, y, half width) points along it in the painting's own pixels.
TRACE = {"ruin-eel": [(225, 405, 24), (275, 370, 58), (350, 330, 70), (440, 290, 80), (545, 300, 92), (605, 370, 86),
                      (585, 455, 80), (500, 525, 74), (370, 595, 70), (250, 660, 66), (200, 735, 62), (235, 800, 60),
                      (340, 835, 58), (450, 815, 52), (560, 745, 48), (665, 722, 44), (722, 775, 38), (675, 850, 32),
                      (545, 892, 26), (445, 930, 24), (420, 985, 18), (490, 1012, 14), (585, 975, 8)]}
SOLID = {"prism-bat": 60}          # how solid a pixel must be to stay, where not the usual


def trace(im, points):
    mask = Image.new("L", im.size)
    d = ImageDraw.Draw(mask)
    for (x0, y0, r0), (x1, y1, r1) in zip(points, points[1:]):
        for i in range(21):
            t = i / 20
            x, y, r = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0 + (r1 - r0) * t
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def outline(im):
    """A dark line round the shape, tinted by the colour next to it."""
    p = np.pad(np.asarray(im.convert("RGBA")), ((1, 1), (1, 1), (0, 0))).astype(float)
    solid = p[..., 3] > 0
    near = np.zeros(p.shape[:2])
    total = np.zeros(p.shape[:2] + (3,))
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        s = np.roll(solid, (dy, dx), (0, 1))
        total += np.roll(p[..., :3], (dy, dx), (0, 1)) * s[..., None]
        near += s
    edge = (near > 0) & ~solid
    p[edge, :3] = total[edge] / near[edge, None] * 0.25 + np.array([10, 4, 18])
    p[edge, 3] = 255
    return Image.fromarray(p.astype(np.uint8), "RGBA")


def cut(art, out):
    from rembg import new_session, remove
    general, anime = new_session("isnet-general-use"), new_session("isnet-anime")
    out.mkdir(parents=True, exist_ok=True)
    Image.open(art / "creatures" / "winged-blue-slime.webp").convert("RGBA").save(out / "halon-painting.png")
    for kind in ("creatures", "characters"):
        for p in sorted(f for f in (art / kind).iterdir() if f.suffix in (".webp", ".jpg")):
            im = Image.open(p).convert("RGB")
            photo = kind == "creatures" or p.stem.endswith("armor") or p.stem in ("hernesto-hogue", "lisa")
            if kind == "characters" and p.stem not in ("pip-living-armor", "elle-living-armor"):   # names sit low
                im = im.crop((0, 0, im.width, int(im.height * (0.72 if p.stem == "hernesto-hogue" else 0.80))))
            if p.stem in TRACE:
                trace(im, TRACE[p.stem]).save(out / f"{p.stem}.png")
            else:
                remove(im, session=general if photo else anime).save(out / f"{p.stem}.png")
            print(p.stem, flush=True)


def clean(im, thresh=140):
    """Drop the faint haze and the small things that came along (birds, bones)."""
    a = np.array(im.convert("RGBA"))
    solid = a[..., 3] > thresh
    labels, n = ndimage.label(ndimage.binary_dilation(solid, iterations=2))
    if n > 1:
        sizes = ndimage.sum(solid, labels, range(1, n + 1))
        solid &= np.isin(labels, [i + 1 for i, s in enumerate(sizes) if s > sizes.max() * 0.12])
    a[..., 3] = np.where(solid, 255, 0)
    out = Image.fromarray(a, "RGBA")
    return out.crop(out.getbbox())


def pixelate(im, height, colours=28):
    w = max(1, round(im.width * height / im.height))
    im = ImageEnhance.Color(im).enhance(1.2)
    small = im.convert("RGBa").resize((w, height), Image.LANCZOS).convert("RGBA")
    a = np.asarray(small)
    flat = Image.fromarray(a[..., :3], "RGB").filter(ImageFilter.UnsharpMask(1, 90, 1))
    flat = ImageEnhance.Brightness(ImageEnhance.Contrast(flat).enhance(1.1)).enhance(1.04)
    flat = flat.quantize(colours, method=Image.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    out = flat.convert("RGBA")
    out.putalpha(Image.fromarray(np.where(a[..., 3] > 110, 255, 0).astype(np.uint8)))
    return outline(out)


def portrait(path, name, size=56):
    im = Image.open(path).convert("RGBA")
    cx, cy, wide = FACE[name]
    side = im.width * wide
    box = [int(v) for v in (im.width * cx - side / 2, im.height * cy - side / 2,
                            im.width * cx + side / 2, im.height * cy + side / 2)]
    face = im.crop(box).convert("RGBa").resize((size, size), Image.LANCZOS).convert("RGBA")
    back = Image.new("RGBA", (size, size), (34, 40, 96, 255))
    back.alpha_composite(face)
    flat = back.convert("RGB").filter(ImageFilter.UnsharpMask(1, 50, 2))
    return flat.quantize(96, method=Image.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")


def person(name, step=0):
    """A small figure, 3 heads tall, facing the front. step: -1, 0, 1 for walking."""
    hair, hair2, cloth, cloth2, eye = (rgb(c) for c in PEOPLE[name][:5])
    length, extra = PEOPLE[name][5], PEOPLE[name][6]
    skin, skin2, boot = rgb("f4cfb0"), rgb("cf9a80"), rgb("3a2630")
    im = Image.new("RGBA", (30, 40))
    d = ImageDraw.Draw(im)
    if "moon" in extra:
        d.chord([16, 0, 29, 15], 300, 130, fill=rgb("eef4ff"))
    if length == "long":                                   # hair behind the body
        d.polygon([(8, 9), (21, 9), (24, 30), (19, 28), (10, 28), (5, 30)], fill=hair2)
    for side, x in ((-1, 11), (1, 16)):                    # legs
        lift = 2 if step == side else 0
        d.rectangle([x, 29, x + 2, 36 - lift], fill=cloth2 if "trousers" in extra else skin2)
        d.rectangle([x, 35 - lift, x + 2, 37 - lift], fill=boot)
    if "dress" in extra:
        d.polygon([(11, 20), (18, 20), (23, 33), (6, 33)], fill=cloth)
        d.polygon([(16, 20), (18, 20), (23, 33), (18, 33)], fill=cloth2)
        d.line([(11, 26), (18, 26)], fill=cloth2)
    else:
        d.rectangle([10, 20, 19, 29], fill=cloth)
        d.rectangle([17, 20, 19, 29], fill=cloth2)
    if "vest" in extra:
        d.polygon([(13, 20), (16, 20), (14, 25)], fill=rgb("f2ead8"))
    for x in (7, 20):                                      # arms
        d.rectangle([x, 21, x + 2, 26], fill=cloth if x == 7 else cloth2)
        d.rectangle([x, 27, x + 2, 28], fill=skin)
    d.ellipse([8, 6, 21, 20], fill=skin)
    d.line([(10, 19), (19, 19)], fill=skin2)
    d.pieslice([6, 3, 23, 20], 180, 360, fill=hair)        # fringe and top
    d.polygon([(7, 11), (22, 11), (20, 13), (17, 10), (14, 13), (11, 10), (9, 13)], fill=hair)
    side_len = {"short": 14, "bob": 19, "long": 27}[length]
    d.rectangle([6, 11, 8, side_len], fill=hair)
    d.rectangle([21, 11, 23, side_len], fill=hair2)
    d.line([(10, 5), (15, 4)], fill=tuple(min(255, c + 50) for c in hair))
    for x in (11, 17):                                     # eyes
        d.rectangle([x, 14, x + 1, 16], fill=eye)
        d.point((x, 14), fill=(255, 255, 255))
    if "elf" in extra:
        d.polygon([(6, 14), (2, 11), (7, 17)], fill=skin)
        d.polygon([(23, 14), (27, 11), (22, 17)], fill=skin)
    if "crown" in extra:
        for x in (10, 13, 16, 19):
            d.point((x, 5), fill=rgb("ffffff"))
            d.point((x, 6), fill=rgb("f2c14e"))
    if "staff" in extra:
        d.line([(3, 8), (3, 37)], fill=rgb("9a6c3c"), width=2)
        d.ellipse([1, 4, 6, 9], fill=rgb("8fe08a"))
    return outline(im)


def whiten(im):
    """Lisa is a white fox; her painting is lit by a sunset. Take most of the orange out."""
    a = np.array(im).astype(float)
    grey = a[..., :3] @ np.array([0.3, 0.55, 0.15])
    mixed = a[..., :3] * 0.3 + grey[..., None] * 0.7
    lit = np.clip((mixed - 30) * 1.45 + 40, 0, 255) * np.array([1.0, 0.99, 1.04])
    dark = grey < 60                                        # keep the outline
    a[..., :3] = np.where(dark[..., None], a[..., :3] * 0.7, np.clip(lit, 0, 255))
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def living_armor(fox):
    """Halon's armor over Lisa: the painting is too dark to cut out, so her own
    sprite is given the black scales and red glow it shows."""
    a = np.array(fox).astype(float)
    grey = a[..., :3] @ np.array([0.3, 0.55, 0.15]) / 255.0
    ramp = np.array([(10, 4, 18), (20, 12, 38), (34, 22, 60), (56, 36, 94), (200, 48, 92)], float)
    idx = np.clip((grey * 4.1).astype(int), 0, 4)
    out = ramp[idx]
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    out[((xx + yy) % 4 == 0) & (idx == 2)] *= 0.65          # scales
    a[..., :3] = out
    im = Image.fromarray(a.astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    h = im.height
    x, y = int(im.width * 0.22), int(h * 0.23)              # the burning eye
    d.rectangle([x, y, x + 1, y], fill=(255, 70, 80, 255))
    return im


def make(cuts, out):
    out.mkdir(parents=True, exist_ok=True)
    for name, height in HEIGHT.items():
        if name == "lisa-living-armor":
            continue
        pixelate(clean(Image.open(cuts / f"{name}.png"), SOLID.get(name, 140)), height).save(out / f"{name}.png")
    lisa = whiten(Image.open(out / "lisa.png").convert("RGBA"))
    lisa.save(out / "lisa.png")
    living_armor(lisa).save(out / "lisa-living-armor.png")
    for name in FACE.keys() - {"halon"}:
        portrait(cuts / f"{name}.png", name).save(out / f"face-{name}.png")
    for name in PEOPLE:
        person(name).save(out / f"{name}.png")
    portrait(cuts / "halon-painting.png", "halon").save(out / "face-halon.png")


if __name__ == "__main__":
    what, src, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    (cut if what == "cut" else make)(src, out)
