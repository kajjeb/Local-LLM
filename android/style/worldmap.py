"""
worldmap.py: the painted world map of the app's Map page, drawn by code. All original.

    python3 worldmap.py ../gfx

The novel has no map, so the geography is ours, arranged from what it says: the start meadow and
forest in the west, the Kroak swamp beyond the Meeting Clearing, Thalendor in giant trees in the
great Mythlorien Forest, the Beetle Tree inside that forest, the root dungeons on its east edge,
the magic rift north of Thalendor, the human city of Aethelgard past the Bazaar, cliffs past the
bears, and the volcanic lands far off. Where each place sits matches SPOTS in world_map.gd.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

W, H = 960, 640
rnd = random.Random(7)


def noise(scale, seed):
    g = np.random.default_rng(seed).random((H // scale + 2, W // scale + 2))
    big = Image.fromarray((g * 255).astype(np.uint8)).resize(((W // scale + 2) * scale, (H // scale + 2) * scale), Image.BICUBIC)
    return np.asarray(big.crop((0, 0, W, H)), dtype=np.float32) / 255.0


N1, N2 = noise(36, 1), noise(7, 2)


def blob(cx, cy, rx, ry, wobble=0.45):
    """A region with a ragged edge."""
    y, x = np.mgrid[0:H, 0:W]
    d = np.hypot((x - cx) / rx, (y - cy) / ry)
    return d + (N1 - 0.5) * wobble * 2 + (N2 - 0.5) * 0.25 < 1.0


def fill(img, mask, colours, field):
    """Paint mask in bands of the given colours, chosen by field (0..1)."""
    a = np.array(img)
    pick = np.clip((field * len(colours)).astype(int), 0, len(colours) - 1)
    a[mask] = np.array(colours, dtype=np.uint8)[pick][mask]
    return Image.fromarray(a)


def scatter(mask, step, chance=1.0):
    """Jittered points over a region, top to bottom so that nearer things overlap farther ones."""
    out = []
    for gy in range(0, H, step):
        for gx in range(0, W, step):
            x, y = gx + rnd.randrange(step), gy + rnd.randrange(step)
            if x < W and y < H and mask[y, x] and rnd.random() < chance:
                out.append((x, y))
    return sorted(out, key=lambda p: p[1])


def tree(d, x, y, s, leaf, light, dark):
    d.ellipse([x - s, y - s * 0.2, x + s + 2, y + s * 0.8], fill=(30, 62, 40))     # shadow
    d.rectangle([x - 1, y, x + 1, y + s * 0.6], fill=(92, 62, 40))
    d.ellipse([x - s, y - s * 1.4, x + s, y + s * 0.2], fill=leaf, outline=dark)
    d.ellipse([x - s * 0.6, y - s * 1.2, x + s * 0.2, y - s * 0.55], fill=light)


def peak(d, x, y, s, snow=True):
    d.polygon([(x - s, y), (x, y - s * 1.3), (x + s * 1.1, y)], fill=(128, 118, 112), outline=(62, 54, 58))
    d.polygon([(x, y - s * 1.3), (x + s * 1.1, y), (x + s * 0.15, y)], fill=(94, 85, 90))
    if snow:
        d.polygon([(x - s * 0.3, y - s * 0.9), (x, y - s * 1.3), (x + s * 0.33, y - s * 0.9), (x + s * 0.05, y - s * 0.8)],
                  fill=(236, 240, 248))


def wavy(a, b, amp, seed, n=60):
    r = random.Random(seed)
    f1, f2 = r.uniform(1.5, 3), r.uniform(4, 7)
    nx, ny = -(b[1] - a[1]), b[0] - a[0]
    ln = math.hypot(nx, ny) or 1
    for i in range(n + 1):
        t = i / n
        w = (math.sin(t * f1 * math.pi) + 0.4 * math.sin(t * f2 * math.pi)) * amp
        yield (a[0] + (b[0] - a[0]) * t + nx / ln * w, a[1] + (b[1] - a[1]) * t + ny / ln * w)


def world():
    every = np.ones((H, W), bool)
    img = Image.new("RGB", (W, H))
    img = fill(img, every, [(92, 146, 72), (104, 160, 76), (116, 172, 82), (130, 184, 88)], N1 * 0.7 + N2 * 0.3)

    # the plains of the human lands, and their fields
    img = fill(img, blob(520, 600, 330, 120), [(158, 170, 84), (176, 182, 90), (192, 190, 98)], N2)
    # the great forest's floor
    forest = blob(640, 280, 320, 230) | blob(380, 390, 220, 130) | blob(160, 380, 150, 120)
    img = fill(img, forest, [(58, 112, 62), (68, 124, 66), (78, 136, 70)], N2)
    # swamp
    swamp = blob(325, 185, 145, 100)
    img = fill(img, swamp, [(84, 104, 62), (98, 114, 66), (112, 122, 70)], N2)
    pools = swamp & (noise(13, 9) > 0.58)
    img = fill(img, pools, [(66, 96, 92), (78, 110, 100)], N2)
    # volcanic lands, far to the south-west
    ash = blob(60, 620, 200, 140)
    img = fill(img, ash, [(74, 62, 66), (88, 72, 72), (102, 82, 78)], N2)
    # shadow cliffs past the bears
    cliffs = blob(215, 540, 100, 52)
    img = fill(img, cliffs, [(112, 108, 112), (128, 122, 122)], N2)
    d = ImageDraw.Draw(img)

    # the river, from the northern mountains through the swamp and south past the city
    course = [(230, -10), (330, 90), (350, 200), (455, 260), (440, 380), (455, 500), (420, 650)]
    for width, colour in ((11, (206, 196, 140)), (7, (62, 122, 184))):
        for i in range(len(course) - 1):
            d.line(list(wavy(course[i], course[i + 1], 9, i)), fill=colour, width=width, joint="curve")
    for i in range(len(course) - 1):
        for p in list(wavy(course[i], course[i + 1], 9, i))[5::13]:
            d.line([(p[0] - 2, p[1]), (p[0] + 1, p[1])], fill=(150, 196, 232))

    # reeds
    for x, y in scatter(swamp & ~pools, 13, 0.55):
        d.line([(x, y), (x - 1, y - 6)], fill=(150, 160, 80))
        d.line([(x + 3, y), (x + 4, y - 5)], fill=(150, 160, 80))
    # clover meadows with the rabbits' blast craters
    meadow = blob(562, 216, 56, 34)
    img2 = fill(img, meadow, [(122, 184, 86), (140, 196, 92)], N2)
    img.paste(img2)
    d = ImageDraw.Draw(img)
    for x, y in scatter(meadow, 8, 0.6):
        d.point((x, y), fill=(236, 240, 226))
    for x, y in scatter(meadow, 30, 0.5):
        d.ellipse([x - 4, y - 2, x + 4, y + 2], fill=(116, 92, 60), outline=(70, 56, 40))

    # the Serpent's Crevice: a black ravine
    crack = [(362, 468), (380, 482), (392, 478), (406, 495), (425, 498), (440, 514)]
    d.line(crack, fill=(96, 88, 76), width=14, joint="curve")
    d.line(crack, fill=(20, 16, 28), width=7, joint="curve")
    # the northern rift of Thalendor: a violet tear
    rift = [(430, 92), (446, 104), (442, 116), (462, 126), (470, 144)]
    d.line(rift, fill=(92, 52, 132), width=9, joint="curve")
    d.line(rift, fill=(208, 150, 255), width=3, joint="curve")

    # lava
    for a, b, s in (((40, 560), (120, 646), 3), ((-10, 604), (60, 650), 5)):
        d.line(list(wavy(a, b, 8, s)), fill=(214, 82, 40), width=5)
        d.line(list(wavy(a, b, 8, s)), fill=(255, 186, 60), width=2)

    # forests: trees everywhere in the great wood, thinner near the places
    clear = blob(505, 326, 62, 40, 0.3) | meadow | swamp
    for x, y in scatter(forest & ~clear, 15, 0.85):
        if abs(x - 450) < 16 and 250 < y < 510:
            continue                                                   # keep the river clear
        tint = rnd.choice([((52, 116, 58), (96, 164, 74)), ((62, 130, 60), (112, 178, 78)), ((44, 104, 60), (84, 148, 76))])
        tree(d, x, y, rnd.randint(5, 8), tint[0], tint[1], (26, 66, 40))
    for x, y in scatter(~forest & ~swamp & ~ash & ~cliffs, 34, 0.18):
        tree(d, x, y, rnd.randint(4, 6), (70, 136, 64), (118, 180, 80), (34, 80, 44))
    # the colossal trees of Thalendor, white towers between them
    for x, y in ((452, 296), (540, 292), (468, 352), (548, 348), (515, 280), (525, 330)):
        tree(d, x, y, 15, (70, 156, 108), (150, 214, 150), (32, 86, 70))
        d.rectangle([x + 9, y - 14, x + 12, y + 2], fill=(236, 238, 244), outline=(110, 120, 150))
        d.polygon([(x + 8, y - 14), (x + 10, y - 22), (x + 13, y - 14)], fill=(120, 200, 220))

    # mountains: a wall along the north and the far east, rocks past the bears, a volcano
    north = blob(300, -20, 360, 70, 0.35) | blob(820, -10, 260, 56, 0.35) | blob(970, 300, 48, 280, 0.3) | blob(-10, 110, 90, 190, 0.35)
    for x, y in scatter(north & ~(blob(790, 70, 46, 34, 0) | blob(890, 105, 40, 34, 0) | blob(590, 74, 36, 30, 0)), 24, 0.85):
        peak(d, x, y + 8, rnd.randint(11, 19))
    for x, y in scatter(cliffs, 17, 0.7):
        peak(d, x, y + 4, rnd.randint(6, 10), snow=False)
    for x, y in scatter(blob(600, 90, 70, 34), 26, 0.5):
        d.arc([x - 14, y - 8, x + 14, y + 14], 190, 350, fill=(86, 112, 62), width=3)   # Falcon Ridge's hills
    for x, y in scatter(blob(528, 138, 40, 24), 15, 0.7):
        d.ellipse([x - 5, y - 4, x + 5, y + 3], fill=(140, 140, 134), outline=(70, 70, 76))   # Ironshell boulders
    for x, y in scatter(ash, 40, 0.35):
        peak(d, x, y, rnd.randint(8, 13), snow=False)
    d.polygon([(42, 588), (78, 530), (94, 530), (132, 588)], fill=(84, 66, 70), outline=(40, 30, 36))
    d.ellipse([76, 524, 96, 535], fill=(255, 128, 48), outline=(120, 40, 30))
    for k in range(6):
        d.ellipse([84 + k * 6, 508 - k * 9, 98 + k * 8, 520 - k * 9], fill=(150 - k * 6, 140 - k * 6, 146 - k * 4))
    # fields round Aethelgard
    for x, y in ((420, 570), (556, 588), (578, 540), (470, 604), (380, 605), (640, 575)):
        d.rectangle([x, y, x + 36, y + 22], fill=(206, 178, 88), outline=(128, 108, 60))
        for k in range(3, 22, 4):
            d.line([(x + 1, y + k), (x + 35, y + k)], fill=(182, 150, 70))
    return img


def icons():
    """One small picture for each kind of place."""
    def canvas(size=32):
        im = Image.new("RGBA", (size, size))
        return im, ImageDraw.Draw(im)
    ink = (36, 28, 40)
    out = {}
    im, d = canvas()                                                    # a clearing
    d.ellipse([7, 13, 25, 26], fill=(214, 190, 132), outline=ink)
    d.ellipse([12, 17, 20, 22], fill=(236, 218, 164))
    out["clearing"] = im
    im, d = canvas()                                                    # the spawn pool
    d.ellipse([5, 12, 27, 27], fill=(150, 170, 110), outline=ink)
    d.ellipse([8, 15, 24, 24], fill=(80, 160, 224))
    d.line([(12, 18), (16, 18)], fill=(214, 240, 255))
    out["pool"] = im
    im, d = canvas()                                                    # a cave mouth
    d.pieslice([4, 8, 28, 40], 180, 360, fill=(138, 128, 122), outline=ink)
    d.pieslice([10, 15, 22, 35], 180, 360, fill=(22, 16, 30))
    out["cave"] = im
    im, d = canvas()                                                    # a village on stilts
    for x, y in ((3, 12), (17, 9), (10, 19)):
        d.line([(x + 2, y + 9), (x + 2, y + 12)], fill=ink)
        d.line([(x + 10, y + 9), (x + 10, y + 12)], fill=ink)
        d.rectangle([x + 1, y + 4, x + 11, y + 9], fill=(178, 134, 86), outline=ink)
        d.polygon([(x, y + 4), (x + 6, y - 2), (x + 12, y + 4)], fill=(196, 160, 72), outline=ink)
    out["village"] = im
    im, d = canvas(40)                                                  # the city gate
    d.rectangle([7, 14, 13, 36], fill=(236, 236, 244), outline=ink)
    d.rectangle([27, 14, 33, 36], fill=(236, 236, 244), outline=ink)
    d.arc([8, 4, 32, 30], 180, 360, fill=(236, 236, 244), width=5)
    for x in (10, 30):
        d.polygon([(x - 5, 14), (x, 3), (x + 5, 14)], fill=(96, 186, 214), outline=ink)
    out["gate"] = im
    im, d = canvas()                                                    # market tents
    for x, y, c in ((3, 14, (206, 80, 72)), (16, 12, (84, 128, 204)), (10, 20, (224, 180, 70))):
        d.rectangle([x + 2, y + 5, x + 11, y + 10], fill=(232, 214, 170), outline=ink)
        d.polygon([(x, y + 5), (x + 6, y - 2), (x + 13, y + 5)], fill=c, outline=ink)
    out["market"] = im
    im, d = canvas(40)                                                  # Yrneha's crystal tower
    d.polygon([(15, 37), (17, 12), (23, 12), (25, 37)], fill=(228, 232, 248), outline=ink)
    d.polygon([(13, 13), (20, 1), (27, 13), (20, 17)], fill=(150, 214, 255), outline=ink)
    d.line([(20, 4), (20, 14)], fill=(236, 250, 255))
    out["tower"] = im
    im, d = canvas(40)                                                  # a mansion, and a city's walls
    d.rectangle([6, 18, 34, 34], fill=(214, 198, 170), outline=ink)
    d.polygon([(4, 18), (20, 7), (36, 18)], fill=(150, 64, 66), outline=ink)
    d.rectangle([17, 26, 23, 34], fill=(70, 46, 40))
    for x in (10, 27):
        d.rectangle([x, 22, x + 4, 26], fill=(250, 214, 110), outline=ink)
    out["mansion"] = im
    im, d = canvas(40)
    d.rectangle([5, 20, 35, 35], fill=(170, 166, 168), outline=ink)
    for x in (3, 15, 29):
        d.rectangle([x, 11, x + 9, 35], fill=(190, 186, 188), outline=ink)
        d.polygon([(x - 1, 11), (x + 4, 3), (x + 10, 11)], fill=(70, 92, 160), outline=ink)
    d.pieslice([15, 26, 25, 44], 180, 360, fill=(58, 40, 36))
    out["city"] = im
    for name, leaf, light, trunk in (("beetletree", (196, 142, 54), (250, 204, 96), (120, 82, 44)),
                                     ("basetree", (228, 236, 232), (255, 255, 255), (206, 196, 178))):
        im, d = canvas(48)                                              # the fossil tree, and it healed as the base
        d.polygon([(17, 45), (21, 26), (28, 26), (32, 45)], fill=trunk, outline=ink)
        for box in ((4, 12, 26, 32), (22, 12, 44, 32), (11, 2, 37, 26)):
            d.ellipse(box, fill=leaf, outline=ink)
        for box in ((15, 6, 26, 14), (8, 16, 17, 22)):
            d.ellipse(box, fill=light)
        d.pieslice([20, 36, 29, 52], 180, 360, fill=(40, 24, 20))
        out[name] = im
    im, d = canvas()                                                    # a camp
    d.polygon([(3, 26), (13, 9), (23, 26)], fill=(150, 156, 168), outline=ink)
    d.polygon([(10, 26), (13, 17), (16, 26)], fill=(44, 36, 48))
    d.polygon([(23, 26), (27, 17), (30, 26)], fill=(250, 150, 50))
    out["camp"] = im
    im, d = canvas()                                                    # a sealed temple
    d.rectangle([6, 24, 26, 28], fill=(108, 100, 124), outline=ink)
    for x in (8, 14, 20):
        d.rectangle([x, 12, x + 3, 24], fill=(150, 142, 170), outline=ink)
    d.polygon([(4, 12), (16, 4), (28, 12)], fill=(120, 108, 150), outline=ink)
    d.ellipse([14, 15, 18, 20], fill=(212, 120, 255))
    out["temple"] = im
    im, d = canvas()                                                    # a web
    for a in range(0, 360, 45):
        d.line([(16, 16), (16 + 13 * math.cos(math.radians(a)), 16 + 13 * math.sin(math.radians(a)))], fill=(230, 232, 240))
    for r in (5, 9, 13):
        d.polygon([(16 + r * math.cos(math.radians(a)), 16 + r * math.sin(math.radians(a))) for a in range(0, 360, 45)],
                  outline=(230, 232, 240))
    d.ellipse([13, 13, 19, 19], fill=(60, 30, 70))
    out["web"] = im
    return out


if __name__ == "__main__":
    out = Path(sys.argv[1])
    world().save(out / "worldmap.png")
    for name, im in icons().items():
        im.save(out / f"map_{name}.png")
    print("world map and", len(icons()), "icons written to", out)
