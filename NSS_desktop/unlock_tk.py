"""The party for a pasta format that was found, as on the phone (festa.js): the logo with a combination lock, the lid flies
off, the pasta comes out and dances. It starts again until the window is closed.
"""
import math
import time
from tkinter import Label, TclError

from PIL import Image, ImageDraw, ImageFont, ImageTk

import look
from look import asset

W, H, LOOP = 340, 190, 6.0                      # the size of the scene, and how long one run lasts
INK, GREEN = "#141414", "#73BC47"
HUES = ["#E04128", "#73BC47", "#3F8F3A", "#F26A4C", "#B8261A"]
GLOW = {"panzerotto": "#F09A2E", "stellina": "#EBC23C", "medaglione": "#EBC23C"}
CODES = {"panzerotto": "001", "stellina": "002", "medaglione": "003"}     # the first, second and third secret
START = (7, 4, 9)                                     # what the wheels show before they turn


def _curve(path):
    """The points of a path made of "M x y", "L x y", "Q …", "C …" and "Z"."""
    points, here = [], (0, 0)
    for part in path.split(";"):
        kind, *n = part.split()
        to = [(float(n[i]), float(n[i + 1])) for i in range(0, len(n), 2)]
        if kind == "M":
            points.append(to[0])
        elif kind != "Z":
            ctrl = [here, *to]
            for step in range(1, 25):
                p, now = ctrl, step / 24
                while len(p) > 1:
                    p = [(a[0] + (b[0] - a[0]) * now, a[1] + (b[1] - a[1]) * now) for a, b in zip(p, p[1:])]
                points.append(p[0])
        if to:
            here = to[-1]
    return points


BODY = _curve("M 46 97;Q 46 88 56 84;C 90 66 150 70 150 70;L 362 70;C 362 70 422 66 456 84;Q 466 88 466 97;L 466 235;"
              "C 466 345 400 420 262 487;Q 256 490 250 487;C 112 420 46 345 46 235;Z")
HALF = _curve("M 256 70;L 362 70;C 362 70 422 66 456 84;Q 466 88 466 97;L 466 235;C 466 345 400 420 262 487;Q 259 488.5 256 488.5;Z")
LEAVES = [_curve("M 152 66;C 190 52 234 62 256 96;C 216 114 168 100 152 66;Z"), _curve("M 148 136;C 158 104 202 90 256 96;C 238 142 188 150 148 136;Z")]


def _shield(s):
    """The logo without its keyhole; s = pixels for each unit of the drawing (x 0–512, y 20–510)."""
    up = s * 3
    im = Image.new("RGBA", (round(512 * up), round(490 * up)))
    d = ImageDraw.Draw(im)
    at = lambda pts: [(x * up, (y - 20) * up) for x, y in pts]

    def line(pts, color, width):
        pts, r = at(pts), width * up / 2
        d.line(pts, fill=color, width=max(1, round(2 * r)))
        for x, y in pts:                                   # round ends and corners
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    d.polygon(at(BODY), fill="#E04128")
    d.polygon(at(HALF), fill="#B8261A")
    line(BODY + BODY[:1], INK, 20)
    line(_curve("M 112 158;Q 122 198 108 254"), "#F26A4C", 26)
    line([(254, 96), (266, 44)], INK, 66)
    for leaf in LEAVES + [[(512 - x, y) for x, y in leaf] for leaf in LEAVES]:
        d.polygon(at(leaf), fill="#3F8F3A")
        line(leaf + leaf[:1], INK, 20)
    line([(254, 100), (266, 44)], "#3F8F3A", 28)
    return im.resize((round(512 * s), round(490 * s)), Image.LANCZOS)


def _ease(p):
    p = min(1.0, max(0.0, p))
    return 1 - (1 - p) ** 3


def _back(p):
    """Goes a little past the end and comes back."""
    p = min(1.0, max(0.0, p)) - 1
    return 1 + p * p * (2.7 * p + 1.7)


def _fade(im, a):
    if a >= 1:
        return im
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * max(0.0, a))))
    return out


class Scene(Label):
    def __init__(self, master, pasta, background, scaling=1.0, moving=True, words=lambda shown: None):
        self.k = scaling
        bg = master._apply_appearance_mode(background)
        super().__init__(master, bd=0, highlightthickness=0, bg=bg)
        self.bg, self.pasta, self.moving = bg, pasta, moving
        self.words, self.shown = words, None
        self.s = 146 / 512 * scaling                           # pixels for each unit of the logo
        shield = _shield(self.s)
        cut = round(shield.height * .28)
        self.lid, self.base = shield.copy(), shield.copy()
        self.lid.paste((0, 0, 0, 0), (0, cut, shield.width, shield.height))
        self.base.paste((0, 0, 0, 0), (0, 0, shield.width, cut))
        self.art = look.pasta_image(pasta, GLOW[pasta], round(150 * scaling))
        size = round(200 * scaling)
        ramp = Image.radial_gradient("L").resize((size, size)).point(lambda v: int(max(0, 255 - v * 1.45) * .45))
        self.glow = Image.new("RGBA", (size, size), GLOW[pasta])
        self.glow.putalpha(ramp)
        self.font = ImageFont.truetype(str(asset("fonts/Onest-Bold.ttf")), max(8, round(80 * self.s)))
        self.started = time.perf_counter()
        self.tick()

    def tick(self):
        t = time.perf_counter() - self.started
        shown = not self.moving or t % LOOP >= 1.9           # nothing is written while the lock is closed
        if shown != self.shown:
            self.shown = shown
            self.words(shown)
        try:
            self.photo = ImageTk.PhotoImage(self.frame(t % LOOP if self.moving else 3.6), master=self)
            self.configure(image=self.photo)
            if self.moving:
                self.after(30, self.tick)
        except TclError:                                       # the window was closed
            pass

    def frame(self, t):
        k, s = self.k, self.s
        im = Image.new("RGBA", (round(W * k), round(H * k)), self.bg)
        # the lock is lower, in the middle of the window, until the words arrive
        drop = 30 * k * (1 - _ease((t - 1.4) / .5)) if self.moving else 0
        cx, cy = im.width / 2, 95 * k + drop

        def put(layer, x, y):
            im.alpha_composite(layer, (round(x - layer.width / 2), round(y - layer.height / 2)))

        if t > 1.4:
            put(_fade(self.glow, _ease((t - 1.4) / .8)), cx, cy)
        left, top = cx - 256 * s, 25 * k + drop
        if t < 1.95:                                           # the lid flies off
            p = _ease((t - 1.35) / .6)
            lid = self.lid.rotate(-55 * p, Image.BICUBIC, center=(self.lid.width * .9, self.lid.height * .25))
            put(_fade(lid, 1 - max(0.0, p - .6) / .4), left + lid.width / 2 + 45 * k * p, top + lid.height / 2 - 85 * k * p)
        if t < 2.05:                                           # the rest goes down
            p = min(1.0, max(0.0, (t - 1.55) / .5))
            base = self.base if not p else self.base.resize((round(self.base.width * (1 - .2 * p)), round(self.base.height * (1 - .2 * p))), Image.BILINEAR)
            put(_fade(base, 1 - p), cx, top + self.base.height / 2 + 60 * k * p)
        if t < 1.48:
            wheels = self.wheels(t)
            put(_fade(wheels, 1 - (t - 1.3) / .18), cx, top + (270 - 20) * s)
        if t > 1.45:                                           # the pasta comes out, then dances
            p = (t - 1.45) / .7
            grow, turn, lift = .15 + .85 * _back(p), 160 * (1 - _ease(p)), 0
            d = t - 2.15
            if 0 <= d < 2.4:
                wave = math.sin(2 * math.pi * d / 1.2)
                turn, lift = 9 * wave, -14 * k * abs(wave)
            side = max(1, round(self.art.width * grow))
            art = self.art.resize((side, side), Image.BILINEAR).rotate(turn, Image.BICUBIC, expand=True)
            put(_fade(art, p * 2.5), cx, cy + lift)
        d = ImageDraw.Draw(im)
        for i in range(28):                                    # confetti
            p = (t - 1.45 - i % 4 * .05) / 1.3
            if not 0 <= p < 1:
                continue
            a, r, e = i / 28 * 6.283, (80 + i % 4 * 22) * k, _ease(p)
            x, y = cx + math.cos(a) * r * e, cy + (math.sin(a) * r + 45 * k) * e
            turn, w, h = p * 6, 4.5 * k, (6 if i % 3 else 4.5) * k
            if i % 3:
                d.polygon([(x + dx * math.cos(turn) - dy * math.sin(turn), y + dx * math.sin(turn) + dy * math.cos(turn))
                           for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))], fill=HUES[i % 5])
            else:
                d.ellipse((x - w, y - w, x + w, y + w), fill=HUES[i % 5])
        return im.convert("RGB")

    def wheels(self, t):
        """Three number wheels: each one stops a moment after the one before, and turns green."""
        s = self.s
        box = Image.new("RGBA", (round(314 * s), round(154 * s)))
        d = ImageDraw.Draw(box)
        d.rounded_rectangle((0, 0, box.width - 1, box.height - 1), radius=33 * s, fill="#2A2826", outline=INK, width=max(1, round(14 * s)))
        for i, x in enumerate((124, 214, 304)):
            end = int(CODES[self.pasta][i])
            p = min(1.0, max(0.0, (t - .2) / (.55 + .25 * i)))
            turned = 10 * _ease(p)                             # how many digits have gone by
            wheel = Image.new("RGBA", (round(84 * s), round(108 * s)))
            w = ImageDraw.Draw(wheel)
            w.rounded_rectangle((0, 0, wheel.width - 1, wheel.height - 1), radius=12 * s, fill="#F4F0EC")
            for k in (int(turned), int(turned) + 1):
                w.text((wheel.width / 2, wheel.height / 2 + (turned - k) * wheel.height), str(START[i] if k == 0 else (end + k) % 10), font=self.font, fill=INK, anchor="mm")
            if p >= 1:
                w.rounded_rectangle((0, 0, wheel.width - 1, wheel.height - 1), radius=12 * s, outline=GREEN, width=max(1, round(12 * s)))
            box.alpha_composite(wheel, (round((x - 99) * s), round(23 * s)))
        return box
