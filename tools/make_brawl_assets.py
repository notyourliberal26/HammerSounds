"""Draws the brawl-mode dust cloud textures and synthesizes its built-in sounds.

Everything here is original, generated from scratch.
usage: python tools/make_brawl_assets.py <addon_dir> [preview.png]
Needs Pillow, numpy, and ffmpeg on PATH.
"""
import math, os, random, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

addon = sys.argv[1]
TEX = os.path.join(addon, "Textures")
SND = os.path.join(addon, "Sounds")
os.makedirs(TEX, exist_ok=True)
SS = 4  # supersampling
INK = (52, 40, 30, 255)


def canvas(w, h):
    return Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))


def finish(img, w, h, name):
    """Downsample and save as 32-bit uncompressed TGA (power-of-two, WoW friendly)."""
    a = np.asarray(img).astype(np.float64)
    a[..., :3] *= a[..., 3:4] / 255.0                      # premultiply so edges don't halo
    a = a.reshape(h, SS, w, SS, 4).mean(axis=(1, 3))
    alpha = a[..., 3:4]
    a[..., :3] = np.where(alpha > 0, a[..., :3] * 255.0 / np.maximum(alpha, 1e-6), 0)
    out = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), "RGBA")
    out.save(os.path.join(TEX, name + ".tga"))
    return out


def circles(d, pts, grow, fill):
    for x, y, r in pts:
        d.ellipse([(x - r - grow) * SS, (y - r - grow) * SS, (x + r + grow) * SS, (y + r + grow) * SS], fill=fill)


def cloud(seed, name):
    """A lumpy rolling dust cloud: ink outline, tan body, pale highlights, curl marks."""
    rnd = random.Random(seed)
    w, h = 256, 256
    cx, cy = 128, 130
    n = 13
    off = rnd.random() * 6.28
    rim = []
    for i in range(n):
        a = off + i * 2 * math.pi / n
        rim.append((cx + math.cos(a) * rnd.uniform(66, 76), cy + math.sin(a) * rnd.uniform(58, 68), rnd.uniform(25, 35)))
    core = [(cx, cy, 72)]
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    circles(d, rim + core, 4, INK)
    circles(d, rim + core, 0, (196, 170, 130, 255))
    circles(d, [(x - 3, y - 5, r * 0.86) for x, y, r in rim] + [(cx - 3, cy - 5, 66)], 0, (221, 200, 163, 255))
    inner = []
    for i in range(7):
        a = off * 1.7 + i * 2 * math.pi / 7
        inner.append((cx + math.cos(a) * rnd.uniform(26, 44), cy + math.sin(a) * rnd.uniform(22, 40), rnd.uniform(15, 25)))
    circles(d, inner, 0, (238, 223, 193, 255))
    for x, y, r in inner[:5]:   # comic curl strokes
        s = rnd.randint(0, 359)
        d.arc([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], s, s + rnd.randint(140, 210), fill=INK, width=3 * SS)
    return finish(img, w, h, name)


def star(name, fill, points=8, inner=0.48, label=False):
    w = h = 128
    img = canvas(w, h)
    d = ImageDraw.Draw(img)

    def poly(R, jitter_seed):
        rnd = random.Random(jitter_seed)
        pts = []
        for i in range(points * 2):
            a = -math.pi / 2 + i * math.pi / points
            r = (R * rnd.uniform(0.9, 1.0)) if i % 2 == 0 else R * inner
            pts.append(((64 + math.cos(a) * r) * SS, (64 + math.sin(a) * r) * SS))
        return pts
    d.polygon(poly(60, 3), fill=INK)
    d.polygon(poly(52, 3), fill=fill)
    d.polygon(poly(27, 3), fill=(255, 255, 240, 255))
    return finish(img, w, h, name)


def fist(name):
    """A cartoon gloved fist on a short arm, pointing right."""
    w = h = 128
    img = canvas(w, h)
    d = ImageDraw.Draw(img)

    def rr(x0, y0, x1, y1, r, fill):
        d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], r * SS, fill=fill)
    sleeve, glove, shade = (150, 62, 52, 255), (250, 246, 236, 255), (222, 212, 194, 255)
    rr(4, 48, 62, 84, 10, INK); rr(8, 52, 60, 80, 7, sleeve)
    rr(46, 40, 64, 92, 9, INK); rr(50, 44, 60, 88, 6, glove)
    rr(58, 30, 116, 100, 24, INK); rr(62, 34, 112, 96, 21, glove)
    rr(66, 78, 108, 94, 9, shade)
    for y in (48, 64, 80):
        d.line([92 * SS, y * SS, 110 * SS, y * SS], fill=INK, width=3 * SS)
    rr(62, 52, 94, 74, 11, INK); rr(65, 55, 91, 71, 8, glove)
    return finish(img, w, h, name)


def boot(name):
    w = h = 128
    img = canvas(w, h)
    d = ImageDraw.Draw(img)

    def rr(x0, y0, x1, y1, r, fill):
        d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], r * SS, fill=fill)
    leather, sole, sock = (118, 76, 42, 255), (70, 48, 32, 255), (90, 112, 150, 255)
    rr(26, 6, 66, 44, 8, INK); rr(30, 10, 62, 40, 6, sock)
    rr(22, 32, 70, 100, 12, INK); rr(50, 58, 118, 104, 22, INK)
    rr(26, 36, 66, 98, 9, leather); rr(50, 62, 114, 100, 19, leather)
    rr(20, 94, 118, 114, 8, INK); rr(24, 98, 114, 110, 5, sole)
    rr(22, 32, 70, 48, 7, INK); rr(26, 36, 66, 44, 4, (150, 102, 60, 255))
    d.arc([76 * SS, 68 * SS, 106 * SS, 90 * SS], 200, 320, fill=(168, 122, 78, 255), width=4 * SS)
    return finish(img, w, h, name)


def swirl(name):
    w = h = 64
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    for width, col in ((9, INK), (4, (255, 236, 150, 255))):
        pts = []
        for i in range(140):
            t = i / 139 * 2.6 * 2 * math.pi
            r = 3 + t * 1.5
            pts.append(((32 + math.cos(t) * r) * SS, (32 + math.sin(t) * r) * SS))
        for x, y in pts:
            k = width * SS / 2
            d.ellipse([x - k, y - k, x + k, y + k], fill=col)
    return finish(img, w, h, name)


# --- sounds ---------------------------------------------------------------
SR = 44100
rng = np.random.default_rng(29)


def tt(sec): return np.arange(int(SR * sec)) / SR


def noise(sec, lo, hi):
    n = int(SR * sec)
    f = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    f *= 1 / (1 + (lo / np.maximum(fr, 1)) ** 4) / (1 + (fr / hi) ** 4)
    s = np.fft.irfft(f, n)
    return s / np.max(np.abs(s))


def sweep(f0, f1, sec, tau):
    x = tt(sec)
    f = f1 + (f0 - f1) * np.exp(-x / tau)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def save(name, s, peak=0.7):
    s = s - np.mean(s)
    s[:60] *= np.linspace(0, 1, 60); s[-600:] *= np.linspace(1, 0, 600)
    s = s / np.max(np.abs(s)) * peak
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "a.wav")
        with wave.open(p, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((s * 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", p, "-c:a", "libvorbis",
                        "-q:a", "5", os.path.join(SND, name + ".ogg")], check=True)


def make_sounds():
    x = tt(0.32)   # smack: meaty comic punch
    save("br_smack", noise(0.32, 500, 5000) * np.exp(-x / 0.03) + 0.9 * sweep(260, 60, 0.32, 0.04) * np.exp(-x / 0.08))
    x = tt(0.4)    # pow: punch with a swoop in front
    s = np.concatenate([noise(0.12, 900, 4000) * np.linspace(0, 0.5, int(SR * 0.12)),
                        noise(0.4, 200, 3000) * np.exp(-x / 0.05) + sweep(400, 70, 0.4, 0.05) * np.exp(-x / 0.1)])
    save("br_pow", s)
    s = np.zeros(int(SR * 1.5))   # scuffle: a tumble of thuds and cloth rustle
    s += noise(1.5, 700, 2600) * (0.12 + 0.1 * np.abs(np.sin(2 * np.pi * 5.5 * tt(1.5))))
    for k, at in enumerate(np.arange(0.02, 1.2, 0.15)):
        at = at + rng.uniform(-0.03, 0.04); i = max(0, int(at * SR)); y = tt(0.22)
        hit = noise(0.22, 120, 900 + 300 * (k % 3)) * np.exp(-y / 0.04) * rng.uniform(0.5, 1)
        s[i:i + len(hit)] += hit
    save("br_scuffle", s)
    s = np.zeros(int(SR * 1.4))   # tin crash: buckets and trays hitting the floor
    for at in (0, .07, .16, .22, .34, .43, .6, .74):
        y = tt(0.5); base = rng.uniform(420, 1300); h = np.zeros_like(y)
        for r in (1, 1.58, 2.32, 3.41, 4.77): h += np.sin(2 * np.pi * base * r * y + rng.uniform(0, 6)) * np.exp(-y / (0.14 / r)) / r
        h += 0.5 * noise(0.5, 1500, 9000) * np.exp(-y / 0.02)
        i = int(at * SR); s[i:i + len(h)] += h * (1 - at * 0.7)
    save("br_tincrash", s)
    x = tt(0.9)    # dizzy: wobbling two-tone tweet
    f = 2100 + 350 * np.sign(np.sin(2 * np.pi * 7 * x)) + 160 * np.sin(2 * np.pi * 28 * x)
    save("br_dizzy", np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 3.5 * x))), 0.4)
    x = tt(0.5)    # zip: quick whizz past
    save("br_whizz", noise(0.5, 600, 6000) * np.sin(np.pi * x / 0.5) ** 3 * 0.6 + 0.5 * sweep(1800, 300, 0.5, 0.18) * np.sin(np.pi * x / 0.5) ** 2)


def pad(*parts):
    n = max(int(at * SR) + len(p) for at, p in parts)
    s = np.zeros(n)
    for at, p in parts:
        i = int(at * SR); s[i:i + len(p)] += p
    return s


def make_crits():
    x = tt(1.1)    # kaboom: cartoon explosion with a rumble tail
    boom = noise(1.1, 40, 700) * np.exp(-x / 0.28) * 1.4 + noise(1.1, 800, 6000) * np.exp(-x / 0.06) + sweep(150, 34, 1.1, 0.1) * np.exp(-x / 0.3)
    save("cr_kaboom", np.tanh(1.6 * boom), 0.8)
    w = tt(0.34); y = tt(0.6)   # haymaker: wind-up swoop, then a huge smack
    swoop = np.sin(2 * np.pi * np.cumsum(260 + 1500 * (w / 0.34) ** 2) / SR) * (w / 0.34) * 0.45
    smack = np.tanh(2 * (noise(0.6, 300, 4500) * np.exp(-y / 0.06) + sweep(320, 45, 0.6, 0.05) * np.exp(-y / 0.16)))
    save("cr_haymaker", pad((0, swoop), (0.36, smack * 1.2)), 0.8)
    w = tt(0.55); y = tt(0.9)   # anvil drop: falling whistle, then a clang
    f = 2300 - 1750 * (w / 0.55) + 25 * np.sin(2 * np.pi * 14 * w)
    fall = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.clip(w / 0.03, 0, 1) * 0.35
    clang = noise(0.9, 100, 1500) * np.exp(-y / 0.03)
    for r, a, d in ((1, 1, .4), (2.71, .7, .28), (4.1, .5, .18), (5.9, .4, .1)): clang = clang + a * np.sin(2 * np.pi * 410 * r * y) * np.exp(-y / d)
    save("cr_anvildrop", pad((0, fall), (0.57, clang * 0.6)), 0.75)
    x = tt(1.0)    # super boing: big twangy spring
    f = 95 + 60 * np.sin(2 * np.pi * 13 * x) * np.exp(-x / 0.4) + 110 * x
    ph = 2 * np.pi * np.cumsum(f) / SR
    save("cr_superboing", sum(np.sin(k * ph) / k ** 0.8 for k in range(1, 8)) * np.exp(-x / 0.35), 0.7)
    x = tt(1.5); s = noise(1.5, 200, 3000) * np.exp(-x / 0.02) * 0.6   # gong
    for r, a, d in ((1, 1, .7), (1.48, .7, .6), (2.13, .6, .45), (2.9, .45, .35), (4.3, .3, .2)):
        s = s + a * np.sin(2 * np.pi * 148 * r * x + 0.5 * np.sin(2 * np.pi * 5 * x)) * np.exp(-x / d)
    save("cr_gong", s, 0.75)


imgs = [cloud(s, "cloud%d" % i) for i, s in enumerate((11, 24, 37, 58), 1)]
imgs += [star("star1", (255, 206, 60, 255)), star("star2", (240, 96, 58, 255), 7, 0.42), fist("fist"), boot("boot"), swirl("swirl")]
make_sounds()
make_crits()
if len(sys.argv) > 2:
    sheet = Image.new("RGB", (1060, 560), (74, 104, 70))
    for i, im in enumerate(imgs[:4]): sheet.paste(im, (10 + i * 262, 10), im)
    for i, im in enumerate(imgs[4:]): sheet.paste(im, (10 + i * 150, 400), im)
    c = Image.new("RGBA", (256, 130), (0, 0, 0, 0))
    sheet.save(sys.argv[2])
for im in imgs: print(im.size, end=" ")
print("ok")
