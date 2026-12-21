"""Small surprises of the desktop app (the same ones as the phone app). Decoration only: no network, nothing about the vault.

The only thing written is a counter of unlocks in settings.json (it stops at 100).
"""
import math
import random
import time
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import i18n
import settings
from i18n import t

NONNA_SAYS = {
    "it": ["Hai mangiato?", "Mangia, che sei magro!", "Hai messo il cappotto?", "Chiama ogni tanto, eh!"],
    "en": ["Have you eaten?", "Eat, you look thin!", "Did you wear a coat?", "Call once in a while, will you!"],
}
RECIPES = {
    "it": {
        "sugo": "Soffritto lento, pomodoro, basilico a fine cottura.", "pesto": "Basilico, pinoli, parmigiano e olio, sempre a freddo.",
        "carbonara": "Guanciale, uova, pecorino e pepe. Panna mai.", "amatriciana": "Guanciale, pomodoro, pecorino e un po' di peperoncino.",
        "gricia": "Guanciale e pecorino: la carbonara senza uova.", "ragu": "Carne, soffritto e ore di fuoco dolce, la domenica.",
        "lasagne": "Sfoglia, ragù, besciamella e parmigiano, a strati pazienti.", "tiramisu": "Savoiardi, caffè, mascarpone e cacao, una notte in frigo.",
    },
    "en": {
        "sugo": "Slow soffritto, tomatoes, basil at the very end.", "pesto": "Basil, pine nuts, parmesan and oil, always cold.",
        "carbonara": "Guanciale, eggs, pecorino and pepper. Never cream.", "amatriciana": "Guanciale, tomato, pecorino and a little chilli.",
        "gricia": "Guanciale and pecorino: carbonara without the eggs.", "ragu": "Meat, soffritto and hours of gentle heat, on Sunday.",
        "lasagne": "Pasta sheets, ragù, béchamel and parmesan, in patient layers.", "tiramisu": "Ladyfingers, coffee, mascarpone and cocoa, a night in the fridge.",
    },
}
PROVERBS = {
    "it": ["A tavola non s'invecchia.", "L'appetito vien mangiando.", "Chi va piano va sano e va lontano.", "Chi ben comincia è a metà dell'opera."],
    "en": ["At the table one never grows old.", "Appetite comes with eating.", "Slow and steady wins the race.", "Well begun is half done."],
}
THANKS = {
    "it": ("Buon appetito!", "Hai cucinato 100 volte! Grazie di tenere i tuoi segreti in pentola con NSS."),
    "en": ("Bon appétit!", "You've cooked 100 times! Thanks for keeping your secrets in the pot with NSS."),
}
GOLD = (232, 185, 35)


def _bez(p0, p1, p2, n=12):
    return [((1 - s) ** 2 * p0[0] + 2 * (1 - s) * s * p1[0] + s * s * p2[0],
             (1 - s) ** 2 * p0[1] + 2 * (1 - s) * s * p1[1] + s * s * p2[1]) for s in (k / n for k in range(n + 1))]


def nonna_image(width=150):
    """An original grandma with a wooden spoon (the same drawing as the phone app), on a transparent background."""
    S = 3
    im = Image.new("RGBA", (160 * S, 190 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sc = lambda *v: [x * S for x in v]
    ell = lambda cx, cy, rx, ry, **kw: d.ellipse(sc(cx - rx, cy - ry, cx + rx, cy + ry), **kw)
    ell(80, 30, 17, 17, fill="#E6E6EE")
    ell(80, 58, 40, 34, fill="#E6E6EE")
    body = _bez((26, 190), (26, 118), (80, 110)) + _bez((80, 110), (134, 118), (134, 190))[1:]
    d.polygon([(x * S, y * S) for x, y in body], fill="#D32F2F")
    apron = [(54, 190), (59, 124)] + _bez((59, 124), (80, 134), (101, 124))[1:] + [(106, 190)]
    d.polygon([(x * S, y * S) for x, y in apron], fill="#FFF6E5")
    ell(80, 70, 31, 34, fill="#F4C9A6")
    for cx in (68, 92):
        ell(cx, 66, 10, 10, fill=(255, 255, 255, 90), outline="#3A3A3A", width=7)
        ell(cx, 67, 2.6, 2.6, fill="#2B2B2B")
    d.line(sc(78, 66, 82, 66), fill="#3A3A3A", width=7)
    for cx in (60, 100):
        ell(cx, 82, 5, 5, fill=(240, 144, 127, 140))
    d.arc(sc(68, 74, 92, 98), 20, 160, fill="#9C3B2E", width=9)
    d.line(sc(128, 170, 146, 112), fill="#A9743F", width=18)
    head = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(head).ellipse(sc(140, 92, 156, 116), fill="#B98350")
    im.alpha_composite(head.rotate(-16, center=(148 * S, 104 * S), resample=Image.BICUBIC))
    return im.resize((width, round(width * 190 / 160)), Image.LANCZOS)


def leaf_image(w=58):
    S = 4
    im = Image.new("RGBA", (40 * S, 24 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = _bez((2, 12), (10, 0), (20, 0), 10) + _bez((20, 0), (30, 0), (38, 12), 10)[1:]
    pts2 = _bez((38, 12), (30, 24), (20, 24), 10) + _bez((20, 24), (10, 24), (2, 12), 10)[1:]
    d.polygon([(x * S, y * S) for x, y in pts + pts2[1:]], fill="#73BC47", outline="#C8EC96", width=3)
    d.line((4 * S, 12 * S, 36 * S, 12 * S), fill="#E9F9CF", width=4)
    return im.resize((w, round(w * 24 / 40)), Image.LANCZOS)


def taste_frames(jar, n=15):
    """The jar with its lid lifting and a little steam coming out (jar = the 120x150 PIL image of the jar)."""
    box = (20, 2, 100, 25)                                     # the lid, in the 120x150 picture
    lid = jar.crop(box)
    base = jar.copy()
    base.paste((0, 0, 0, 0), box)
    frames = []
    for f in range(n):
        up = min(1.0, f / 3, (n - 1 - f) / 3)                 # 0 -> 1 -> 0
        layer = Image.new("RGBA", jar.size, (0, 0, 0, 0))
        layer.paste(lid, box[:2])
        layer = layer.rotate(20 * up, center=(box[0], box[3]), resample=Image.BICUBIC)
        im = base.copy()
        im.alpha_composite(layer)
        steam = Image.new("RGBA", jar.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(steam)
        for k in range(3):
            ph = (f / n * 1.6 + k / 3) % 1.0
            y = 24 - ph * 24
            a = int(200 * math.sin(math.pi * ph) * up)
            x = 40 + k * 20 + math.sin((f + k * 3) / 2.2) * 3
            sd.ellipse((x - 4, y - 8, x + 4, y + 8), fill=(255, 255, 255, a))
        im.alpha_composite(steam.filter(ImageFilter.GaussianBlur(2)))
        frames.append(im)
    return frames


def gold_image(jar):
    """The jar with a golden glow around it and a golden shine on the glass."""
    alpha = jar.getchannel("A")
    pad = 8
    big = Image.new("RGBA", (jar.width + 2 * pad, jar.height + 2 * pad), (0, 0, 0, 0))
    glow = Image.new("L", big.size, 0)
    glow.paste(alpha, (pad, pad))
    glow = glow.filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(255, v * 2))
    big.paste(Image.new("RGBA", big.size, GOLD + (255,)), (0, 0), glow)
    shine = Image.new("RGBA", jar.size, GOLD + (70,))
    tint = jar.copy()
    tint.alpha_composite(Image.composite(shine, Image.new("RGBA", jar.size, (0, 0, 0, 0)), alpha))
    big.alpha_composite(tint, (pad, pad))
    return big.crop((pad, pad, pad + jar.width, pad + jar.height))


class Eggs:
    def __init__(self, app, dish_image, dishes, colors):
        self.app, self.dish_image, self.dishes, self.c = app, dish_image, dishes, colors
        self.timing = {"tap_window": 4.0, "hold": 3.0, "idle_boil": 30.0, "settings_window": 5.0,
                       "leaf_first": (60.0, 180.0), "leaf_next": (120.0, 300.0), "leaf_stay": 15.0}
        self.taps, self.opened = [], []
        self.last_touch = time.time()
        self.boiling = False
        self._hold = None
        self._swallow = 0.0
        self.recipe = None
        self.next_leaf = 0.0
        self.leaf = None
        self._nonna = None

    @staticmethod
    def lang():
        return "it" if i18n.get_lang() == "it" else "en"

    # ---- 1. grandma looks at you (7 taps on the logo)
    def logo_tap(self, _e=None):
        now = time.time()
        self.taps = [x for x in self.taps if now - x < self.timing["tap_window"]] + [now]
        if len(self.taps) >= 7:
            self.taps = []
            self.show_nonna()

    def show_nonna(self):
        if self._nonna is not None:
            try:
                self._nonna.destroy()
            except tk.TclError:
                pass
        card = ctk.CTkFrame(self.app, fg_color=self.c["card"], border_width=2, border_color=self.c["primary"], corner_radius=20)
        ctk.CTkLabel(card, text=random.choice(NONNA_SAYS[self.lang()]), font=("Inter", 16, "bold"), text_color="#2B2B2B",
                     fg_color="#FFF6E5", corner_radius=14, padx=14, pady=8, wraplength=240).pack(padx=16, pady=(16, 6))
        img = nonna_image(150)
        ctk.CTkLabel(card, image=ctk.CTkImage(img, size=img.size), text="").pack(padx=24, pady=(0, 14))
        card.place(relx=0.5, rely=0.96, anchor="s")
        card.lift()
        self._nonna = card
        self.app.after(3300, lambda: card.winfo_exists() and card.destroy())

    # ---- 2. tasting the sauce (hold a jar for 3 seconds)
    def bind_jar(self, button, base_img):
        button.nss_base = base_img                             # PIL image, for the taste and gold effects
        for ev, fn in (("<ButtonPress-1>", self._hold_start), ("<ButtonRelease-1>", self._hold_end), ("<B1-Motion>", self._hold_move)):
            button.bind(ev, lambda e, b=button, f=fn: f(e, b), add="+")

    def _hold_start(self, e, button):
        self._hold_end()
        self._hold = (self.app.after(int(self.timing["hold"] * 1000), lambda: self._taste(button)), e.x_root, e.y_root)

    def _hold_move(self, e, _b):
        if self._hold and math.hypot(e.x_root - self._hold[1], e.y_root - self._hold[2]) > 12:
            self._hold_end()

    def _hold_end(self, *_):
        if self._hold:
            self.app.after_cancel(self._hold[0])
        self._hold = None

    def swallowed(self):
        """True once, right after a taste: the release of that press must not open the jar's window."""
        if self._swallow > time.time():
            self._swallow = 0.0
            return True
        return False

    def _taste(self, button):
        self._hold = None
        self._swallow = time.time() + 1.5
        if not button.winfo_exists():
            return
        base = button.nss_base
        old_text = button.cget("text")
        frames = [ctk.CTkImage(f, size=f.size) for f in taste_frames(base)]
        button.configure(text="mmm…", text_color=self.c["primary"])

        def play(i=0):
            if not button.winfo_exists():
                return
            if i >= len(frames):
                button.configure(image=ctk.CTkImage(base, size=base.size), text=old_text, text_color=self.c["text"])
                return
            button.configure(image=frames[i])
            self.app.after(130, play, i + 1)
        play()

    # ---- 3. the pot boils (30 seconds of nothing on the login screen)
    def touched(self):
        self.last_touch = time.time()
        if self.boiling:
            self._boil(False)

    def _boil(self, on):
        lbl = getattr(self.app, "_logo_lbl", None)
        self.boiling = on and lbl is not None
        if lbl is not None and lbl.winfo_exists() and hasattr(lbl, "set_boil"):
            lbl.set_boil(on)

    def tick(self):
        """Called by the app four times a second."""
        app, now = self.app, time.time()
        lbl = getattr(app, "_logo_lbl", None)
        login = app.vault is None and not app._busy and lbl is not None and lbl.winfo_exists()
        if login and not self.boiling and now - self.last_touch >= self.timing["idle_boil"]:
            self._boil(True)
        if not login and self.boiling:
            self.boiling = False
        scroll = getattr(app, "scroll", None)
        home = app.vault is not None and scroll is not None and scroll.winfo_exists() and app._menu is None
        if home and not any(isinstance(w, ctk.CTkToplevel) for w in app.winfo_children()):
            if not self.next_leaf:
                self.next_leaf = now + random.uniform(*self.timing["leaf_first"])
            elif now >= self.next_leaf:
                self.next_leaf = now + random.uniform(*self.timing["leaf_next"])
                self.show_leaf()
        elif app.vault is None:
            self.next_leaf = 0.0

    # ---- 4. secret recipe (search for "nonna")
    def recipe_card(self, parent, query):
        if query.strip().lower() != "nonna":
            self.recipe = None
            return None
        if self.recipe is None:
            self.recipe = (random.choice(self.dishes), random.randrange(4))
        dish, pv = self.recipe
        lang = self.lang()
        card = ctk.CTkFrame(parent, fg_color=self.c["card"], border_width=2, border_color=self.c["primary"], corner_radius=16)
        food = self.dish_image(dish)
        if food is not None:
            pic = food.resize((72, 72), Image.LANCZOS)
            mask = Image.new("L", (72, 72), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, 71, 71), 14, fill=255)
            pic.putalpha(ImageChops.multiply(pic.getchannel("A"), mask))
            ctk.CTkLabel(card, image=ctk.CTkImage(pic, size=(72, 72)), text="").pack(side="left", padx=14, pady=14)
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(side="left", fill="x", expand=True, padx=(0, 14), pady=12)
        ctk.CTkLabel(body, text=t("dish_" + dish), font=("Inter", 16, "bold"), text_color=self.c["primary"], anchor="w").pack(fill="x")
        ctk.CTkLabel(body, text=RECIPES[lang][dish], text_color=self.c["text"], anchor="w", justify="left", wraplength=560).pack(fill="x")
        ctk.CTkLabel(body, text=f"“{PROVERBS[lang][pv]}”", font=("Inter", 12, "italic"), text_color=self.c["text2"], anchor="w").pack(fill="x")
        return card

    # ---- 5. parmesan (open the settings three times in a row)
    def settings_opened(self):
        now = time.time()
        self.opened = [x for x in self.opened if now - x < self.timing["settings_window"]] + [now]
        if len(self.opened) >= 3:
            self.opened = []
            self.app.after(250, self._parmesan)

    def _parmesan(self):
        app = self.app
        w, h = max(300, app.winfo_width()), max(300, app.winfo_height())
        flakes = []
        for k in range(46):
            fw, fh = random.choice((8, 10, 12)), random.choice((5, 6))
            f = tk.Frame(app, width=fw, height=fh, bg="#F6E3A1", highlightthickness=1, highlightbackground="#E5C766")
            flakes.append([f, random.uniform(0, w - 12), -random.uniform(10, 120), random.uniform(5, 11), random.uniform(-1.2, 1.2)])
        t0 = time.time()

        def fall():
            if time.time() - t0 > 1.9:
                for f, *_ in flakes:
                    f.destroy()
                return
            for fl in flakes:
                fl[1] += fl[4]
                fl[2] += fl[3]
                if fl[2] > -8:
                    fl[0].place(x=int(fl[1]), y=int(fl[2]))
                    tk.Misc.lift(fl[0])
            app.after(33, fall)
        fall()

    # ---- 7. lucky basil (a leaf that stands still; tap it and the jars shine)
    def show_leaf(self):
        app = self.app
        if self.leaf is not None and self.leaf.winfo_exists():
            return
        app.update_idletasks()
        W, H = app.winfo_width(), app.winfo_height()
        rects = []
        for w in app.scroll.winfo_children():
            try:
                x, y = w.winfo_rootx() - app.winfo_rootx(), w.winfo_rooty() - app.winfo_rooty()
                rects.append((x - 10, y - 10, x + w.winfo_width() + 10, y + w.winfo_height() + 10))
            except tk.TclError:
                pass
        img = leaf_image(58)
        for _ in range(60):
            x, y = random.randint(40, max(41, W - 110)), random.randint(int(H * 0.55), max(int(H * 0.55) + 1, H - 80))
            box = (x, y, x + img.width, y + img.height)
            if not any(box[0] < r[2] and box[2] > r[0] and box[1] < r[3] and box[3] > r[1] for r in rects):
                break
        else:
            return                                                # no free spot this time
        bg = "#0A0A0A" if ctk.get_appearance_mode() == "Dark" else "#F2F2F2"
        leaf = ctk.CTkLabel(app, image=ctk.CTkImage(img, size=img.size), text="", fg_color=bg, cursor="hand2", width=img.width, height=img.height)
        leaf.place(x=x, y=y)
        tk.Misc.lift(leaf)
        leaf.bind("<Button-1>", lambda e: (leaf.destroy(), self.golden()))
        self.leaf = leaf
        app.after(int(self.timing["leaf_stay"] * 1000), lambda: leaf.winfo_exists() and leaf.destroy())

    def golden(self):
        shown = []
        for w in self.app.scroll.winfo_children():
            base = getattr(w, "nss_base", None)
            if base is not None and w.winfo_exists():
                g = gold_image(base)
                w.configure(image=ctk.CTkImage(g, size=g.size))
                shown.append(w)

        def back():
            for w in shown:
                if w.winfo_exists():
                    w.configure(image=ctk.CTkImage(w.nss_base, size=w.nss_base.size))
        self.app.after(2200, back)

    # ---- 8. a hundred times in the kitchen
    @staticmethod
    def _counter():
        c = settings.get("eggs")
        return c if isinstance(c, dict) else {}

    def unlocked(self):
        c = self._counter()
        n = c.get("n") if isinstance(c.get("n"), int) and not isinstance(c.get("n"), bool) else 0
        if n < 100:
            settings.save(eggs={"n": n + 1, "done": bool(c.get("done"))})

    def hundred_check(self):
        c = self._counter()
        if not (isinstance(c.get("n"), int) and c["n"] >= 100) or c.get("done"):
            return None
        settings.save(eggs={"n": c["n"], "done": True})
        return THANKS[self.lang()]
