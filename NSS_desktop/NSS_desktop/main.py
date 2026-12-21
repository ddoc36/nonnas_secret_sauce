"""NSS (Nonna's Secret Sauce) - desktop password manager with two-factor login (TOTP).

This file is the whole user interface (CustomTkinter). The encryption lives in vault.py,
the texts in i18n.py.
"""
import base64
import io
import json
import math
import os
import random
import shutil
import sys
import threading
import time
from pathlib import Path
from tkinter import TclError, filedialog, messagebox

import customtkinter as ctk
import qrcode
from PIL import Image, ImageDraw, ImageFont

import i18n
import settings
import vault as vt
from eggs_tk import Eggs
from sauce_tk import SauceRise
from i18n import LANGUAGES, t

# --- COLORS (light mode, dark mode) ---
COLOR_PRIMARY = "#D32F2F"
COLOR_BG = ("#F2F2F2", "#0A0A0A")
COLOR_SIDEBAR = ("#EBEBEB", "#141414")
COLOR_CARD = ("#FFFFFF", "#1F1F1F")
COLOR_TEXT = ("#1A1A1A", "#F2F2F2")
COLOR_TEXT_SECONDARY = ("#555555", "#A0A0A0")
COLOR_BORDER = ("#CCCCCC", "#2D2D2D")

THEMES = ["system", "light", "dark"]                      # appearance modes; labels come from i18n
LEAVE = ("never", "now", "30")                               # lock when the window is minimized: never, at once, after 30 s
AUTOLOCK = {"1": 60, "5": 300, "10": 600, "15": 900, "30": 1800}   # key -> seconds of inactivity (30 minutes at most)
CLIPBOARD_SECONDS = 30
COOK_MIN_SECONDS = 5.0            # the "cooking" screen stays at least this long, so it never just flashes
TIP_COUNT = 12
JARS_PER_ROW = 4
APP_VERSION = "1.1.0"
DISHES = ["sugo", "pesto", "carbonara", "amatriciana", "gricia", "ragu", "lasagne", "tiramisu", "panzerotto", "focaccia"]   # same as the phone app
RISE_SECONDS = 10                  # the sauce rises during the last 10 seconds before the auto-lock
BASIL = "#73BC47"


def asset(name):
    """Path of a file in assets/, also inside the PyInstaller executable."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "assets" / name


def initial(site):
    """First letter or digit of the site name, shown on the jar label."""
    return next((c.upper() for c in site if c.isalnum()), "?")


def _font(size):
    """A bold font that exists on Windows, macOS or Linux; Pillow's own font as the last resort."""
    for name in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


_dish_cache = {}


def dish_image(dish):
    """The dish picture (shared with the phone app, rendered from the same drawing), or None."""
    if dish not in DISHES:
        return None
    if dish not in _dish_cache:
        try:
            _dish_cache[dish] = Image.open(asset(f"dishes/{dish}.png")).convert("RGBA")
        except OSError:
            _dish_cache[dish] = None
    return _dish_cache[dish]


def jar_image(site, logo_b64=None, dish=None):
    """Draws one sauce jar: red lid, glass full of sauce (or of the chosen dish), cream label with the initial (or logo)."""
    S, W, H = 3, 120, 150                                   # drawn 3x bigger, then shrunk for smooth edges
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((64, 10, 296, 74), 20, fill="#B71C1C", outline="#000000", width=6)         # lid
    d.rectangle((64, 54, 296, 70), fill="#8E1313")
    d.rectangle((84, 74, 276, 96), fill=(255, 255, 255, 40), outline="#000000", width=6)            # neck
    d.rounded_rectangle((26, 90, 334, 436), 56, fill=(255, 255, 255, 34), outline="#000000", width=7)   # glass
    food = dish_image(dish if dish in DISHES else "sugo")  # an account without a dish shows the tomato pasta
    if food is not None:                                    # the dish fills the whole glass
        inner = (33, 97, 327, 429)
        size = (inner[2] - inner[0], inner[3] - inner[1])
        k = max(size[0] / food.width, size[1] / food.height)
        f = food.resize((round(food.width * k), round(food.height * k)), Image.LANCZOS)
        f = f.crop(((f.width - size[0]) // 2, (f.height - size[1]) // 2, (f.width - size[0]) // 2 + size[0], (f.height - size[1]) // 2 + size[1]))
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), 50, fill=255)
        im.paste(f, inner[:2], mask)
        d.rounded_rectangle((26, 90, 334, 436), 56, outline="#000000", width=7)
    else:
        d.rounded_rectangle((38, 150, 322, 424), 46, fill=(150, 24, 18, 235))                       # sauce
    d.rounded_rectangle((44, 112, 70, 330), 12, fill=(255, 255, 255, 70))                           # glass reflection
    logo = None
    if logo_b64 and isinstance(logo_b64, str) and len(logo_b64) <= 400_000:     # icons are stored small (100x100 PNG)
        try:
            src = Image.open(io.BytesIO(base64.b64decode(logo_b64, validate=True)))
            if src.width * src.height > 1_000_000:          # a crafted "image bomb" from an imported vault: ignored
                raise ValueError("image too large")
            logo = src.convert("RGBA")
        except Exception:                                   # anything that is not a small, valid image: no icon
            logo = None
    if logo:                                                # the icon IS the jar's content: no label, no red band
        k = 200 / max(logo.size)                              # stored icons are small: scale up to fill the jar
        logo = logo.resize((max(1, round(logo.width * k)), max(1, round(logo.height * k))), Image.LANCZOS)
        im.alpha_composite(logo, (180 - logo.width // 2, 270 - logo.height // 2))
    elif food is not None:                                  # with a dish: a small label low on the jar, so the dish shows
        d.rectangle((120, 300, 240, 400), fill="#F7EBD3", outline="#000000", width=5)
        d.rectangle((120, 300, 240, 318), fill="#D32F2F", outline="#000000", width=5)
        ch = initial(site)
        font = _font(64)
        box = d.textbbox((0, 0), ch, font=font)
        d.text((180 - (box[0] + box[2]) / 2, 361 - (box[1] + box[3]) / 2), ch, font=font, fill="#7A1411")
    else:                                                   # cream label with a red band and the site's initial
        d.rectangle((74, 186, 286, 352), fill="#F7EBD3", outline="#000000", width=5)
        d.rectangle((74, 186, 286, 220), fill="#D32F2F", outline="#000000", width=5)
        ch = initial(site)
        font = _font(104)
        box = d.textbbox((0, 0), ch, font=font)
        d.text((180 - (box[0] + box[2]) / 2, 286 - (box[1] + box[3]) / 2), ch, font=font, fill="#7A1411")
    return im.resize((W, H), Image.LANCZOS)


def _win_private_copy(text):
    """Windows only: puts text on the clipboard with the flags that keep it out of Clipboard history, cloud sync and
    clipboard monitors (the same flags password managers such as KeePass use). Returns False if anything fails."""
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u32.OpenClipboard.argtypes, u32.OpenClipboard.restype = [wintypes.HWND], wintypes.BOOL
        u32.SetClipboardData.argtypes, u32.SetClipboardData.restype = [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE
        u32.RegisterClipboardFormatW.argtypes, u32.RegisterClipboardFormatW.restype = [wintypes.LPCWSTR], wintypes.UINT
        k32.GlobalAlloc.argtypes, k32.GlobalAlloc.restype = [wintypes.UINT, ctypes.c_size_t], wintypes.HGLOBAL
        k32.GlobalLock.argtypes, k32.GlobalLock.restype = [wintypes.HGLOBAL], wintypes.LPVOID
        k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]

        def put(fmt, data):
            h = k32.GlobalAlloc(0x0002, len(data))              # GMEM_MOVEABLE; the clipboard owns it afterwards
            if not h:
                raise OSError("GlobalAlloc")
            p = k32.GlobalLock(h)
            ctypes.memmove(p, data, len(data))
            k32.GlobalUnlock(h)
            if not u32.SetClipboardData(fmt, h):
                raise OSError("SetClipboardData")

        if not u32.OpenClipboard(None):
            return False
        try:
            u32.EmptyClipboard()
            put(13, (text + "\0").encode("utf-16-le"))         # CF_UNICODETEXT
            zero = (0).to_bytes(4, "little")
            for name, value in (("ExcludeClipboardContentFromMonitorProcessing", b"\0"),
                                ("CanIncludeInClipboardHistory", zero), ("CanUploadToCloudClipboard", zero)):
                put(u32.RegisterClipboardFormatW(name), value)
        finally:
            u32.CloseClipboard()
        return True
    except Exception:
        return False


def greeting():
    h = time.localtime().tm_hour
    return t("greet_night" if h < 5 else "greet_morning" if h < 12 else "greet_afternoon" if h < 18 else "greet_evening")


_icons = {}


def settings_icon(name):
    """Red line icon of a settings row (the same drawings as the phone app)."""
    if name not in _icons:
        try:
            _icons[name] = Image.open(asset(f"icons/{name}.png")).convert("RGBA")
        except OSError:
            _icons[name] = None
    return ctk.CTkImage(_icons[name], size=(28, 28)) if _icons[name] else None


class CookingScreen(ctk.CTkFrame):
    """Full-window overlay shown while the vault unlocks: a pot, a ladle stirring the sauce, and a security tip.

    It is always dark, whatever the theme, like the sauce-pot screen of the phone app.
    """
    VIEW_W, VIEW_H, TOP = 200, 204, -24            # the pot is drawn in this small coordinate space, then scaled up

    def __init__(self, app):
        super().__init__(app, fg_color="#0A0A0A", corner_radius=0)
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.k = 1.55
        self.start = time.time()
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.place(relx=0.5, rely=0.5, anchor="center")
        self.canvas = ctk.CTkCanvas(box, width=int(self.VIEW_W * self.k), height=int(self.VIEW_H * self.k),
                                    bg="#0A0A0A", highlightthickness=0)
        self.canvas.pack()
        ctk.CTkLabel(box, text=t("cook_title"), font=("Inter", 22, "bold"), text_color="#F2F2F2").pack(pady=(10, 14))
        ctk.CTkLabel(box, text=t("tip_label").upper(), font=("Inter", 11, "bold"), text_color="#D32F2F").pack()
        ctk.CTkLabel(box, text=t("tip_%d" % random.randint(1, TIP_COUNT)), font=("Inter", 14), text_color="#C8C8C8",
                     wraplength=420, justify="center").pack(pady=(4, 0))
        self._job = None
        self._tick()

    # -- drawing helpers: x, y are in the small pot coordinates
    def _p(self, x, y):
        return x * self.k, (y - self.TOP) * self.k

    def _rrect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        flat = [c for i in range(0, len(pts), 2) for c in self._p(pts[i], pts[i + 1])]
        return self.canvas.create_polygon(flat, smooth=True, **kw)

    def _oval(self, cx, cy, rx, ry, **kw):
        x1, y1 = self._p(cx - rx, cy - ry)
        x2, y2 = self._p(cx + rx, cy + ry)
        return self.canvas.create_oval(x1, y1, x2, y2, **kw)

    def _tick(self):
        c, k = self.canvas, self.k
        now = time.time() - self.start
        c.delete("all")
        # steam: three wisps that rise and fade
        for n, x0 in enumerate((70, 100, 130)):
            ph = (now * .55 + n * .33) % 1
            shade = int(150 * (1 - ph) * min(1, ph * 6)) + 10
            pts = []
            for j in range(7):
                yy = 58 - ph * 22 - j * 5
                pts += self._p(x0 + math.sin(now * 2 + j * .9 + n) * 4, yy)
            c.create_line(pts, smooth=True, fill="#%02x%02x%02x" % (shade, shade, shade), width=3 * k / 1.5, capstyle="round")
        # handles, body, band, shine
        for x1, x2 in ((8, 26), (174, 192)):
            self._rrect(x1, 90, x2, 106, 6, fill="#1A1A1A", outline="#000000", width=2)
        self._rrect(28, 80, 172, 160, 22, fill="#161616", outline="#000000", width=3)
        c.create_line(*self._p(30, 120), *self._p(170, 120), fill="#B71C1C", width=7 * k / 1.5)
        c.create_line(*self._p(40, 100), *self._p(40, 134), fill="#3C3C3C", width=4 * k / 1.5, capstyle="round")
        # rim, inside, sauce
        self._oval(100, 84, 72, 14, fill="#9AA0A6", outline="#000000", width=3)
        self._oval(100, 85, 66, 11, fill="#0E0E0E", outline="#000000", width=1)
        self._oval(100, 86, 62, 10, fill="#B71C1C", outline="#7A1010", width=1)
        a0 = now * 360 / 1.6
        x1, y1 = self._p(60, 80)
        x2, y2 = self._p(140, 92)
        c.create_arc(x1, y1, x2, y2, start=a0 % 360, extent=200, style="arc", outline="#E57373", width=1.5)
        # bubbles
        for n, (bx, by, br) in enumerate(((78, 85, 4), (118, 87, 3), (98, 83, 2.5))):
            ph = (now * .9 + n * .37) % 1
            r = br * (0.4 + 0.9 * ph)
            if ph < .92:
                self._oval(bx, by, r * 1.3, r * .6, outline="#F3A5A5", width=1)
        # ladle: its tip travels in a small circle inside the sauce, the handle follows
        a = (now / 1.6) * 2 * math.pi
        tx, ty = 176 + 7 * math.cos(a), -2 + 2.5 * math.sin(a)
        ex, ey = 100 + 28 * math.cos(a), 87 + 5 * math.sin(a)
        self._oval(ex, ey, 12, 4, outline="#E8B0B0", width=1)                                       # wake in the sauce
        c.create_line(*self._p(tx, ty), *self._p(ex, ey), fill="#B0BEC5", width=4.5 * k, capstyle="round")
        self._oval(tx, ty, 3.6, 3.6, outline="#B0BEC5", width=2)
        self._oval(ex, ey, 6.5, 2.2, fill="#B71C1C", outline="#7A1010")
        self._job = self.after(33, self._tick)

    def close(self):
        if self._job:
            try:
                self.after_cancel(self._job)
            except TclError:
                pass
            self._job = None
        self.destroy()


class CodeBoxes(ctk.CTkFrame):
    """Six single-digit boxes for the Authenticator code: auto-advance, backspace, paste."""

    def __init__(self, parent, on_enter=None, n=6):
        super().__init__(parent, fg_color="transparent")
        self.on_enter = on_enter
        self.boxes = []
        for i in range(n):
            e = ctk.CTkEntry(self, width=46, height=56, justify="center", font=("Inter", 22, "bold"),
                             text_color=COLOR_TEXT, fg_color=COLOR_CARD, border_color=COLOR_BORDER, border_width=1)
            e.grid(row=0, column=i, padx=4)
            e.bind("<KeyRelease>", lambda ev, i=i: self._typed(ev, i))
            e.bind("<<Paste>>", lambda ev, i=i: self._paste(i))
            e.bind("<Return>", lambda ev: self.on_enter and self.on_enter())
            e.bind("<FocusIn>", lambda ev, e=e: e.configure(border_color=COLOR_PRIMARY, border_width=2))
            e.bind("<FocusOut>", lambda ev, e=e: e.configure(border_color=COLOR_BORDER, border_width=1))
            self.boxes.append(e)

    def _typed(self, ev, i):
        box = self.boxes[i]
        digits = "".join(c for c in box.get() if c.isdigit())
        if ev.keysym == "BackSpace" and not digits and i > 0:
            self.boxes[i - 1].delete(0, "end")
            self.boxes[i - 1].focus_set()
            return
        box.delete(0, "end")
        if digits:
            box.insert(0, digits[-1])
            if i + 1 < len(self.boxes) and ev.keysym not in ("BackSpace", "Tab", "ISO_Left_Tab"):
                self.boxes[i + 1].focus_set()

    def _paste(self, start):
        try:
            self.fill(self.clipboard_get(), start if len(self.boxes) - start > 0 else 0)
        except TclError:
            pass
        return "break"

    def fill(self, text, start=0):
        digits = "".join(c for c in text if c.isdigit())
        if len(digits) >= len(self.boxes):
            start = 0
        for box, d in zip(self.boxes[start:], digits):
            box.delete(0, "end")
            box.insert(0, d)
        self.boxes[min(start + len(digits), len(self.boxes) - 1)].focus_set()

    # a few Entry-like methods so the rest of the code (and the tests) can treat it as one field
    def get(self):
        return "".join(b.get() for b in self.boxes)

    def insert(self, _index, text):
        self.fill(text)

    def delete(self, *_):
        for b in self.boxes:
            b.delete(0, "end")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        i18n.init()
        self.title("NSS - Nonna's Secret Sauce")
        self.geometry("1100x700")
        self.theme = settings.get("theme") if settings.get("theme") in THEMES else "dark"
        ctk.set_appearance_mode(self.theme)                # "system" follows the Windows theme
        self.configure(fg_color=COLOR_BG)
        if os.name == "nt":                                # customtkinter resets the icon right after startup
            self.after(250, lambda: self.iconbitmap(asset("icon.ico")))

        self.vault = None
        self.rerender = None                               # redraws the current screen after a language change
        self.fails = 0                                     # failed login attempts
        self._busy = False                                 # True while the vault is unlocking (cooking screen)
        self._menu = self._menu_btn = None                 # the drop-down menu (a frame) while it is open
        self.bind_all("<Button-1>", self._menu_click, add="+")
        self.locked_until = 0.0
        self.autolock = settings.get("autolock") if settings.get("autolock") in AUTOLOCK else "5"
        self.leave_lock = settings.get("leave_lock") if settings.get("leave_lock") in LEAVE else "never"
        self._away_at, self._away_job = 0.0, None
        self.bind("<Unmap>", self._on_unmap, add="+")             # "Lock when I minimize NSS"
        self.bind("<Map>", self._on_map, add="+")
        self.last_activity = time.time()
        self._toast = self._toast_job = None
        self._last_copied = None
        self._rise = None                                  # the rising sauce while it is on screen
        self._logo_lbl = None                              # the big logo of the login screen (the pot that can boil)
        self.eggs = Eggs(self, jar_image, DISHES, dict(card=COLOR_CARD, text=COLOR_TEXT, text2=COLOR_TEXT_SECONDARY, primary=COLOR_PRIMARY))
        for ev in ("<Motion>", "<Key>", "<Button>"):
            self.bind_all(ev, self._touch, add="+")
        self.after(1000, self._check_idle)
        self.show_login() if vt.vault_path().exists() else self.show_setup()

    # ------------------------------------------------------------------ helpers
    def clear(self, widget=None):
        if widget is None:
            self._toast_close()
            self._menu = None
        keep = self._rise.canvas if getattr(self, "_rise", None) else None    # the sauce stays while the screen changes under it
        for w in (widget or self).winfo_children():
            if w is not keep:
                w.destroy()

    def logo(self, size):
        try:
            img = Image.open(asset("logo.png")).convert("RGBA")
            img.thumbnail((size, size))
            return ctk.CTkImage(img, size=img.size)
        except OSError:
            return None

    def glowing_logo(self, parent, size):
        """The big logo with a soft halo that slowly breathes (tomato red), like the phone app. Returns the label or None."""
        try:
            base = Image.open(asset("logo.png")).convert("RGBA")
        except OSError:
            return None
        base.thumbnail((size, size))
        pad = size // 5
        full = size + 2 * pad
        def render(k):
            amount = 0.5 + 0.5 * math.sin(2 * math.pi * k / 16)          # 0..1..0
            halo = Image.new("RGBA", (full, full), (0, 0, 0, 0))
            d = ImageDraw.Draw(halo)
            for ring in range(pad, 0, -2):                               # a radial glow made of soft rings
                a = int((1 - ring / pad) * (40 + 60 * amount))
                r = size // 2 + ring
                d.ellipse((full // 2 - r, full // 2 - r, full // 2 + r, full // 2 + r), fill=(224, 65, 40, a))
            lift = round(3 * amount)                                     # the logo floats up a little
            halo.alpha_composite(base, ((full - base.width) // 2, (full - base.height) // 2 - lift))
            return ctk.CTkImage(halo, size=halo.size)
        frames = [render(k) for k in range(16)]
        lbl = ctk.CTkLabel(parent, image=frames[0], text="")
        lbl.frames = frames

        def tick(i=0):
            try:
                if not lbl.winfo_exists():
                    return
                lbl.configure(image=frames[i % len(frames)])
                lbl.after(110, tick, i + 1)
            except TclError:                                     # the window is closing
                return
        lbl.after(110, tick)
        return lbl

    def center(self, lang=True):
        """Clears the window and returns a centered frame with the logo, title and language menu."""
        self.clear()
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.place(relx=0.5, rely=0.5, anchor="center")
        logo = self.glowing_logo(f, 170) if lang else None
        self._logo_lbl = logo
        if logo:
            logo.pack(pady=(0, 0))
        ctk.CTkLabel(f, text="NSS", font=("Inter", 40, "bold"), text_color=COLOR_PRIMARY).pack(pady=(0, 0) if logo else (0, 4))
        ctk.CTkLabel(f, text="Nonna's Secret Sauce", font=("Inter", 14, "italic"),
                     text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 16) if logo else (0, 20))
        if lang:
            self.language_menu(self).place(relx=1.0, x=-20, y=20, anchor="ne")
        return f

    def language_menu(self, parent):
        menu = ctk.CTkOptionMenu(parent, values=list(LANGUAGES.values()), width=130, fg_color=COLOR_CARD,
                                 text_color=COLOR_TEXT, button_color=COLOR_PRIMARY, command=self.change_language)
        menu.set(LANGUAGES[i18n.get_lang()])
        return menu

    def change_language(self, name):
        i18n.set_lang(next(code for code, label in LANGUAGES.items() if label == name))
        if self.rerender:
            self.rerender()

    @staticmethod
    def field(parent, placeholder, secret=False):
        """A text box. With secret=True it hides the text and has a SHOW / HIDE switch inside it."""
        if not secret:
            e = ctk.CTkEntry(parent, width=300, height=40, placeholder_text=placeholder, text_color=COLOR_TEXT)
            e.pack(pady=8)
            return e
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(pady=8)
        e = ctk.CTkEntry(wrap, width=300, height=40, placeholder_text=placeholder, text_color=COLOR_TEXT, show="*")
        e.pack()

        state = {"hidden": True}                       # we keep our own flag: CTkEntry swaps "show" while its placeholder is visible

        def toggle():
            state["hidden"] = not state["hidden"]
            e.configure(show="*" if state["hidden"] else "")
            eye.configure(text=t("show_pw") if state["hidden"] else t("hide_pw"))
        eye = ctk.CTkButton(wrap, text=t("show_pw"), width=64, height=28, fg_color=("#F9F9FA", "#343638"), hover=False,
                            text_color=COLOR_PRIMARY, font=("Inter", 11, "bold"), command=toggle)
        eye.place(relx=1.0, x=-6, rely=0.5, anchor="e")
        e.eye, e.state = eye, state                    # handy for the tests
        return e

    def to_clipboard(self, text, wipe=True):
        """Copies to the clipboard; if wipe, clears it after 30 s (only if unchanged).

        On Windows a password is also kept out of Clipboard history (Win+V) and cloud clipboard sync; elsewhere,
        or if that fails, the normal clipboard is used."""
        if not (wipe and os.name == "nt" and _win_private_copy(text)):
            self.clipboard_clear()
            self.clipboard_append(text)
        self._last_copied = text

        def clean():
            try:
                if self.clipboard_get() == text:
                    self.clipboard_clear()
            except TclError:
                pass
        if wipe:
            self.after(CLIPBOARD_SECONDS * 1000, clean)

    def persist(self, accounts=False):
        try:
            self.vault.save()
        except OSError as e:
            messagebox.showerror(t("error"), t("save_failed", e=e))
            return False
        if accounts:                                       # an account was added, changed or deleted
            self.backup_now()
        return True

    # ------------------------------------------------------------ automatic backup
    @staticmethod
    def backup_path():
        p = settings.get("backup_path")
        return Path(p) if isinstance(p, str) and p else None

    def backup_now(self, message=None):
        """Writes the encrypted vault.json to the file chosen for the automatic backup (if any) and says so."""
        path = self.backup_path()
        if not path or not self.vault:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(self.vault.to_text(), "utf-8")
            os.replace(tmp, path)
        except OSError as e:
            return messagebox.showerror(t("backup_title"), t("backup_fail", e=e))
        self.toast(message or t("backup_toast"))

    def backup_choose(self):
        start = self.backup_path()
        path = filedialog.asksaveasfilename(
            title=t("backup_title"), defaultextension=".json", filetypes=[("JSON", "*.json")],
            initialdir=str(start.parent) if start else str(Path.home() / "Documents" if (Path.home() / "Documents").is_dir() else Path.home()),
            initialfile=start.name if start else "NSS-backup.json")
        if not path:
            return False
        if Path(path).resolve() == vt.vault_path().resolve():   # the backup must be another file
            return False
        settings.save(backup_path=str(Path(path)))
        self.backup_now(t("backup_set", f=Path(path).name))       # the first copy is written right away
        return True

    def backup_setup(self, first_run=False):
        """The setup step and the Settings row: explains the backup and lets the person choose the file."""
        win = ctk.CTkToplevel(self)
        win.title(t("backup_title"))
        win.geometry("480x400")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        on = self.backup_path()
        ctk.CTkLabel(win, text=t("backup_title"), font=("Inter", 20, "bold"), text_color=COLOR_TEXT).pack(pady=(22, 8))
        ctk.CTkLabel(win, text=t("backup_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=420, justify="center").pack(padx=24)
        if on:
            ctk.CTkLabel(win, text=t("st_backup_on", f=str(on)), text_color=COLOR_TEXT, wraplength=420).pack(pady=(10, 0))

        def choose():
            win.destroy()
            self.backup_choose()
            self._redraw_menu()

        def off():
            settings.save(backup_path="")
            win.destroy()
            self.toast(t("backup_off_toast"))
            self._redraw_menu()
        ctk.CTkButton(win, text=t("backup_change") if on else t("backup_choose"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF",
                      height=42, width=320, command=choose).pack(pady=(18, 6))
        if on:
            ctk.CTkButton(win, text=t("backup_off"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, height=38, width=320,
                          command=off).pack(pady=4)
        ctk.CTkButton(win, text=t("backup_later") if first_run else t("cancel"), fg_color="transparent", hover=False,
                      text_color=COLOR_TEXT_SECONDARY, command=win.destroy).pack(pady=6)
        self._backup_win = win                                   # for tests
        return win

    def _redraw_menu(self):
        body = getattr(self, "_menu_body", None)
        if self._menu is not None and body is not None and body.winfo_exists():
            self._fill_settings(body)

    # ------------------------------------------------------------------ toasts
    def toast(self, title, countdown=0):
        """Small notice at the bottom right. With countdown (seconds) it shows the clipboard timer."""
        self._toast_close()
        box = ctk.CTkFrame(self, width=320, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER,
                           corner_radius=12)
        box.place(relx=1.0, rely=1.0, x=-30, y=-30, anchor="se")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 6 if countdown else 12))
        ctk.CTkLabel(row, text="✓", width=28, height=28, corner_radius=14, fg_color="#2E7D32",
                     text_color="#FFFFFF", font=("Inter", 14, "bold")).pack(side="left")
        col = ctk.CTkFrame(row, fg_color="transparent")
        col.pack(side="left", padx=10)
        ctk.CTkLabel(col, text=title, font=("Inter", 14, "bold"), text_color=COLOR_TEXT, anchor="w").pack(anchor="w")
        sub = bar = None
        if countdown:
            sub = ctk.CTkLabel(col, text="", font=("Inter", 12), text_color=COLOR_TEXT_SECONDARY, anchor="w")
            sub.pack(anchor="w")
            bar = ctk.CTkProgressBar(box, height=3, progress_color=COLOR_PRIMARY, fg_color=COLOR_BORDER)
            bar.pack(fill="x", padx=14, pady=(0, 14))
        self._toast = box
        end = time.time() + (countdown or 2.5)

        def tick():
            left = end - time.time()
            try:
                if left <= 0:
                    return self._toast_close()
                if countdown:
                    sub.configure(text=t("toast_clip", s=math.ceil(left)))
                    bar.set(left / countdown)
                self._toast_job = self.after(250, tick)
            except TclError:
                pass
        tick()
        box.lift()

    def _toast_close(self):
        if self._toast_job:
            try:
                self.after_cancel(self._toast_job)
            except TclError:
                pass
        self._toast_job = None
        if self._toast is not None:
            try:
                self._toast.destroy()
            except TclError:
                pass
        self._toast = None

    # ------------------------------------------------------------ auto-lock
    def _touch(self, *_):
        self.last_activity = time.time()

    def _check_idle(self):
        """Auto-lock. During the last 10 seconds the sauce rises; any movement makes it drain; at the top the app locks."""
        limit = AUTOLOCK[self.autolock]
        idle = time.time() - self.last_activity
        if self.vault and limit and idle > limit + 2:      # the computer was asleep, or the animation could not run: lock now
            self.lock()
        if self.vault and limit and idle > limit - RISE_SECONDS and self._rise is None and not self._busy:
            def progress():
                if not self.vault:
                    return 1.0
                left = limit - (time.time() - self.last_activity)
                return -1.0 if left > RISE_SECONDS + 0.25 else 1 - left / RISE_SECONDS
            dark = ctk.get_appearance_mode() == "Dark"
            self._rise = SauceRise(self, progress, on_full=lambda: self.vault and self.lock(),
                                   on_gone=self._rise_gone, bg="#0A0A0A" if dark else "#F2F2F2")
        self.after(250, self._check_idle)

    def _on_unmap(self, e):
        if e.widget is not self or self._away_at or self.state() != "iconic":
            return
        self._away_at = time.time()
        if not self.vault or self.leave_lock == "never":
            return
        if self.leave_lock == "now":
            self.lock()
        else:
            self._away_job = self.after(30000, lambda: self._away_at and self.lock())

    def _on_map(self, e):
        if e.widget is not self or not self._away_at:
            return
        was, self._away_at = self._away_at, 0.0
        if self._away_job:
            self.after_cancel(self._away_job)
            self._away_job = None
        if self.vault and (self.leave_lock == "now" or (self.leave_lock == "30" and time.time() - was >= 30)):
            self.lock()

    def change_leave_lock(self, key):
        self.leave_lock = key
        settings.save(leave_lock=key)

    def _rise_gone(self):
        self._rise = None

    def lock(self):
        """Closes the vault in memory and goes back to the login screen."""
        if not self.vault:
            return
        for w in self.winfo_children():
            if isinstance(w, ctk.CTkToplevel):
                w.destroy()
        self.vault = None
        try:
            if self._last_copied and self.clipboard_get() == self._last_copied:
                self.clipboard_clear()
        except TclError:
            pass
        self._last_copied = None
        self.show_login()

    # ------------------------------------------------------------------ login
    def show_login(self, recovery=False):
        self.rerender = lambda: self.show_login(recovery)
        f = self.center()
        ctk.CTkLabel(f, text=t("login_hint_rec") if recovery else t("login_hint"),
                     text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 14))
        go = lambda *_: self.login(recovery)
        self.p_ent = self.field(f, t("master_pw"), secret=True)
        self.p_ent.bind("<Return>", go)
        if recovery:
            self.c_ent = self.field(f, t("recovery_ph"))
            self.c_ent.bind("<Return>", go)
        else:
            self.c_ent = CodeBoxes(f, on_enter=go)
            self.c_ent.pack(pady=8)
        ctk.CTkButton(f, text=t("login"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF",
                      width=300, height=40, command=go).pack(pady=(20, 8))
        ctk.CTkButton(f, text=t("use_auth") if recovery else t("lost_auth"),
                      fg_color="transparent", hover=False, height=24, text_color=COLOR_TEXT_SECONDARY,
                      command=lambda: self.show_login(not recovery)).pack()
        ctk.CTkButton(f, text=t("forgot_pw"), fg_color="transparent", hover=False, height=24,
                      text_color=COLOR_TEXT_SECONDARY, command=self.show_forgot).pack()

    def _check_credentials(self, password, code, recovery):
        """Runs in a background thread (Argon2 takes a moment) and never touches the interface.
        Returns ("ok", vault, recovery_codes_left), ("bad", None, None) or ("error", message_code, None)."""
        try:
            v = vt.Vault.open(vt.vault_path(), password)
        except vt.BadCredentials:
            v = None
        except vt.VaultError as e:
            return "error", str(e), None
        ok, left = False, None
        if v and recovery:
            left = v.use_recovery(code)
            ok = left is not None
        elif v:
            ok = v.check_totp(code)
        return ("ok", v, left) if ok else ("bad", None, None)     # same answer for a wrong password or a wrong code

    def login(self, recovery):
        if self._busy:
            return
        wait = self.locked_until - time.time()
        if wait > 0:
            return messagebox.showwarning(t("wait_title"), t("wait_msg", s=int(wait) + 1))
        password, code = self.p_ent.get(), self.c_ent.get()
        self._busy = True
        cooking = CookingScreen(self)
        started, box = time.time(), {}

        def work():
            try:
                box["out"] = self._check_credentials(password, code, recovery)
            except Exception as e:                      # never leave the cooking screen hanging
                box["out"] = ("crash", str(e), None)
        threading.Thread(target=work, daemon=True).start()

        def finish():
            if "out" not in box or time.time() - started < COOK_MIN_SECONDS:
                return self.after(50, finish)
            cooking.close()
            self._busy = False
            kind, a, b = box["out"]
            if kind == "crash":
                return messagebox.showerror(t("error"), a)
            if kind == "error":
                return messagebox.showerror(t("error"), t("err_" + a))
            if kind != "ok":
                self.fails += 1
                self.locked_until = time.time() + min(2 ** self.fails, 60)
                return messagebox.showerror(t("error"), t("invalid_creds"))
            self.fails, self.vault = 0, a
            self.last_activity = time.time()
            if recovery:
                messagebox.showinfo(t("recovery_title"), t("recovery_used", n=b))
            self.main_ui()
            if a.new_codes:                              # a vault of NSS 1.0 became the 1.1 format: new codes, shown once
                codes, a.new_codes = a.new_codes, None
                self.show_codes(codes, t("codes_new_title"), t("migr_text"))
        finish()

    # ------------------------------------------------------------ first run
    def show_setup(self):
        self.rerender = self.show_setup
        f = self.center()
        ctk.CTkLabel(f, text=t("setup_intro", n=vt.MIN_PASSWORD),
                     text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 10))
        p1 = self.field(f, t("master_pw"), secret=True)
        p2 = self.field(f, t("repeat_pw"), secret=True)

        def next_step():
            if len(p1.get()) < vt.MIN_PASSWORD:
                return messagebox.showwarning(t("password"), t("pw_short", n=vt.MIN_PASSWORD))
            if vt.password_weakness(p1.get()):
                return messagebox.showwarning(t("password"), t("pw_weak"))
            if p1.get() != p2.get():
                return messagebox.showwarning(t("password"), t("pw_mismatch"))
            pwd = p1.get()
            self.rerender = None               # no language menu during the Authenticator setup
            self.build_enroll(self.center(lang=False), lambda secret, codes: self.finish_setup(pwd, secret, codes))

        ctk.CTkButton(f, text=t("continue"), fg_color="#2E7D32", text_color="#FFFFFF",
                      width=300, height=40, command=next_step).pack(pady=20)

    def finish_setup(self, pwd, secret, codes):
        try:
            self.vault = vt.Vault.create(vt.vault_path(), pwd, secret, codes)
        except OSError as e:
            return messagebox.showerror(t("error"), t("create_failed", e=e))
        self.last_activity = time.time()
        self.main_ui()
        self.after(200, lambda: self.vault and self.backup_setup(first_run=True))

    def build_enroll(self, box, on_done):
        """Two steps inside 'box': QR code + code confirmation, then recovery codes.
        Calls on_done(secret, codes) only when the user is finished."""
        secret = vt.new_secret()

        def step_scan():
            self.clear(box)
            ctk.CTkLabel(box, text=t("link_title"), font=("Inter", 18, "bold"),
                         text_color=COLOR_TEXT).pack(pady=(0, 6))
            ctk.CTkLabel(box, text=t("link_text"), text_color=COLOR_TEXT_SECONDARY).pack()
            qr = qrcode.QRCode(box_size=5, border=2)       # always black on white, even in dark mode
            qr.add_data(vt.provisioning_uri(secret))
            img = qr.make_image(fill_color="black", back_color="white").get_image().convert("RGB")
            ctk.CTkLabel(box, image=ctk.CTkImage(img, size=img.size), text="").pack(pady=12)
            ctk.CTkLabel(box, text=t("manual_key"), text_color=COLOR_TEXT_SECONDARY).pack()
            key = ctk.CTkEntry(box, width=340, justify="center", text_color=COLOR_TEXT)
            key.insert(0, " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)))
            key.configure(state="readonly")
            key.pack(pady=6)
            ctk.CTkLabel(box, text=t("code6_hint"), text_color=COLOR_TEXT_SECONDARY).pack(pady=(6, 0))

            def confirm(*_):
                if vt.verify_code(secret, code.get()):
                    step_codes()
                else:
                    messagebox.showerror(t("wrong_code_title"), t("wrong_code_msg"))
            code = CodeBoxes(box, on_enter=confirm)
            code.pack(pady=8)
            ctk.CTkButton(box, text=t("confirm"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF",
                          height=40, command=confirm).pack(pady=14)

        def step_codes():
            self.clear(box)
            codes = vt.new_recovery_codes()
            ctk.CTkLabel(box, text=t("rc_title"), font=("Inter", 18, "bold"),
                         text_color=COLOR_TEXT).pack(pady=(0, 6))
            ctk.CTkLabel(box, text=t("rc_text"), text_color=COLOR_TEXT_SECONDARY).pack()
            tb = ctk.CTkTextbox(box, width=300, height=200, font=("Consolas", 16),
                                fg_color=COLOR_CARD, text_color=COLOR_TEXT)
            tb.insert("1.0", "\n".join(codes))
            tb.configure(state="disabled")
            tb.pack(pady=12)

            def copy():
                self.to_clipboard("\n".join(codes))
                copy_btn.configure(text=t("copied"))
            copy_btn = ctk.CTkButton(box, text=t("copy"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, command=copy)
            copy_btn.pack()
            done = ctk.CTkButton(box, text=t("done"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", height=40,
                                 state="disabled", command=lambda: on_done(secret, codes))
            saved = ctk.CTkCheckBox(box, text=t("saved_check"), text_color=COLOR_TEXT, fg_color=COLOR_PRIMARY,
                                    command=lambda: done.configure(state="normal" if saved.get() else "disabled"))
            saved.pack(pady=16)
            done.pack()

        step_scan()

    # --------------------------------------------------------------- main UI
    def main_ui(self):
        self.rerender = self.main_ui
        self.clear()
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.pack(fill="both", expand=True, padx=30, pady=(18, 24))
        head = ctk.CTkFrame(right, fg_color="transparent")
        head.pack(fill="x", pady=(0, 12))
        logo = self.logo(76)
        if logo:
            small = ctk.CTkLabel(head, image=logo, text="")
            small.pack(side="left")
        ctk.CTkLabel(head, text="NSS", font=("Inter", 30, "bold"), text_color=COLOR_PRIMARY).pack(side="left", padx=(12, 8))
        ctk.CTkLabel(head, text="Nonna's Secret Sauce", font=("Inter", 12, "italic"),
                     text_color=COLOR_TEXT_SECONDARY).pack(side="left", pady=(6, 0))
        greet = ctk.CTkFrame(head, fg_color="transparent")
        greet.pack(side="right")
        ctk.CTkLabel(greet, text=greeting(), font=("Inter", 17, "bold"), text_color=COLOR_TEXT).pack(anchor="e")
        self.pantry = ctk.CTkLabel(greet, text="", font=("Inter", 12), text_color=COLOR_TEXT_SECONDARY)
        self.pantry.pack(anchor="e")

        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 6))
        self.search = ctk.CTkEntry(bar, height=44, placeholder_text=t("search_ph"),
                                   text_color=COLOR_TEXT, fg_color=COLOR_CARD, border_color=COLOR_BORDER)
        self.search.pack(side="left", fill="x", expand=True)
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        # the ⚙ settings button (Lock now is in there), then ADD
        self._menu_btn = ctk.CTkButton(bar, text=t("menu"), font=("Inter", 22), fg_color=COLOR_CARD,
                                       text_color=COLOR_TEXT, hover_color=COLOR_BORDER, border_width=1,
                                       border_color=COLOR_BORDER, height=44, width=48, corner_radius=22, command=self.toggle_menu)
        self._menu_btn.pack(side="right", padx=(10, 0))
        ctk.CTkButton(bar, text=t("add_account"), font=("Inter", 13, "bold"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF",
                      height=44, command=self.entry_dialog).pack(side="right", padx=(10, 0))
        info = ctk.CTkFrame(right, fg_color="transparent")
        info.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(info, text=t("jar_hint"), font=("Inter", 12), text_color=COLOR_TEXT_SECONDARY).pack(side="left")
        self.count = ctk.CTkLabel(info, text="", text_color=COLOR_TEXT_SECONDARY)
        self.count.pack(side="right")
        self.scroll = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True)
        self.refresh()

    # ------------------------------------------------------------ settings (a panel like Android's Settings)
    def toggle_menu(self):
        """The ⚙ gear: opens the settings panel on the right of the window, or closes it."""
        if self._menu is not None:
            return self.close_menu()
        self._menu = panel = ctk.CTkFrame(self, width=440, corner_radius=0, fg_color=COLOR_BG, border_width=1,
                                          border_color=COLOR_BORDER)
        panel.pack_propagate(False)                            # keep the full 440 px width
        panel.place(relx=1.0, x=440, y=0, relheight=1.0, anchor="ne")
        head = ctk.CTkFrame(panel, fg_color=COLOR_SIDEBAR, corner_radius=0, height=64)
        head.pack(fill="x")
        ctk.CTkButton(head, text="←", width=44, height=44, corner_radius=22, font=("Inter", 22), fg_color="transparent",
                      hover_color=COLOR_BORDER, text_color=COLOR_TEXT, command=self.close_menu).pack(side="left", padx=(10, 4), pady=10)
        ctk.CTkLabel(head, text=t("settings"), font=("Inter", 22, "bold"), text_color=COLOR_PRIMARY).pack(side="left")
        body = ctk.CTkScrollableFrame(panel, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True)
        self._menu_body = body
        self._fill_settings(body)
        panel.lift()
        self._slide(panel, 440)

    def _slide(self, panel, x):
        """Slides the panel in from the right."""
        if not panel.winfo_exists():
            return
        x = max(0, int(x * 0.55) - 2)
        panel.place_configure(x=x)
        if x > 0:
            self.after(16, self._slide, panel, x)

    def _fill_settings(self, body):
        for w in body.winfo_children():
            w.destroy()

        def section(title):
            ctk.CTkLabel(body, text=title, font=("Inter", 13, "bold"), text_color=BASIL, anchor="w").pack(fill="x", padx=(70, 10), pady=(18, 4))

        def row(icon, title, sub, command):
            r = ctk.CTkFrame(body, fg_color="transparent", corner_radius=0, height=66, cursor="hand2")
            r.pack(fill="x")
            img = settings_icon(icon)
            parts = [ctk.CTkLabel(r, image=img, text="", width=40) if img else ctk.CTkLabel(r, text="", width=40)]
            parts[0].pack(side="left", padx=(20, 14), pady=12)
            text = ctk.CTkFrame(r, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True)
            parts += [ctk.CTkLabel(text, text=title, font=("Inter", 15, "bold"), text_color=COLOR_TEXT, anchor="w"),
                      ctk.CTkLabel(text, text=sub, font=("Inter", 12), text_color=COLOR_TEXT_SECONDARY, anchor="w")]
            parts[1].pack(fill="x")
            parts[2].pack(fill="x")
            chev = ctk.CTkLabel(r, text="›", font=("Inter", 24), text_color=COLOR_TEXT_SECONDARY, width=24)
            chev.pack(side="right", padx=(6, 18))
            for w in [r, text, chev] + parts:
                w.bind("<Button-1>", lambda ev: command())
                w.bind("<Enter>", lambda ev: r.configure(fg_color=COLOR_CARD))
                w.bind("<Leave>", lambda ev: r.configure(fg_color="transparent"))
            r.title = title                                   # for tests
            r.command = command
            return r

        def redraw(fn):
            def run():
                fn()
                if self._menu is not None and body.winfo_exists():
                    self._fill_settings(body)
            return run

        section(t("sec_security"))
        row("lock", t("lock_now"), t("lock_now_sub"), lambda: (self.close_menu(), self.lock()))
        row("autolock", t("autolock"), t("al_" + self.autolock), redraw(lambda: self._choose(
            t("autolock"), [(k, t("al_" + k)) for k in AUTOLOCK], self.autolock, self.change_autolock)))
        row("leave", t("leave_name"), t("leave_" + self.leave_lock), redraw(lambda: self._choose(
            t("leave_name"), [(k, t("leave_" + k)) for k in LEAVE], self.leave_lock, self.change_leave_lock)))
        row("password", t("st_pw"), t("st_pw_sub"), lambda: (self.close_menu(), self.change_password()))
        row("codes", t("st_codes"), t("st_codes_sub", n=self.vault.recovery_left if self.vault else 0),
            lambda: (self.close_menu(), self.renew_codes()))
        row("authenticator", t("st_auth"), t("st_auth_sub"), lambda: (self.close_menu(), self.security()))
        section(t("sec_look"))
        row("language", t("st_lang"), LANGUAGES[i18n.get_lang()], redraw(lambda: self._choose(
            t("st_lang"), list(LANGUAGES.items()), i18n.get_lang(), self.set_language)))
        row("theme", t("st_theme"), t("theme_" + self.theme), redraw(lambda: self._choose(
            t("st_theme"), [(m, t("theme_" + m)) for m in THEMES], self.theme, lambda v: self.change_theme(t("theme_" + v)))))
        section(t("sec_data"))
        bp = self.backup_path()
        row("backup", t("st_backup"), t("st_backup_on", f=bp.name) if bp else t("st_backup_off"), self.backup_setup)
        row("export", t("st_export"), t("st_export_sub"), self.export_vault)
        row("import", t("st_import"), t("st_import_sub"), self.import_vault)
        section(t("sec_reset"))
        row("reset", t("st_reset_set"), t("st_reset_set_sub"), self.reset_settings)
        row("wipe", t("st_wipe"), t("st_wipe_sub"), self.wipe_all)
        foot = ctk.CTkFrame(body, fg_color="transparent")
        foot.pack(pady=26)
        logo = self.logo(48)
        if logo:
            ctk.CTkLabel(foot, image=logo, text="").pack()
        ctk.CTkLabel(foot, text=f"NSS · Nonna's Secret Sauce · {APP_VERSION}", font=("Inter", 11),
                     text_color=COLOR_TEXT_SECONDARY).pack(pady=(6, 0))

    def _choose(self, title, options, current, apply):
        """Android-style list of choices with radio buttons (a small modal window)."""
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry(f"340x{110 + 48 * len(options)}")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        ctk.CTkLabel(win, text=title, font=("Inter", 18, "bold"), text_color=COLOR_TEXT).pack(pady=(18, 8))
        choice = ctk.StringVar(value=current)

        def pick(value):
            win.destroy()
            if value != current:
                apply(value)
        for value, label in options:
            ctk.CTkRadioButton(win, text=label, value=value, variable=choice, fg_color=BASIL, hover_color=BASIL,
                               text_color=COLOR_TEXT, font=("Inter", 14), command=lambda v=value: pick(v)).pack(anchor="w", padx=34, pady=9)
        ctk.CTkButton(win, text=t("cancel"), fg_color="transparent", hover=False, text_color=COLOR_TEXT_SECONDARY,
                      command=win.destroy).pack(pady=(8, 0))
        self._chooser = win
        self.wait_window(win) if not getattr(self, "_no_wait", False) else None

    def set_language(self, code):
        i18n.set_lang(code)
        if self.rerender:
            self.rerender()

    def close_menu(self):
        if self._menu is not None:
            try:
                self._menu.destroy()
            except TclError:
                pass
        self._menu = None

    def _menu_click(self, event):
        """A click outside the settings panel closes it (clicks inside it, on its button or in a dialog are left alone)."""
        if self._menu is None:
            return
        path = str(event.widget)
        if not path.startswith(str(self)) or ".!ctktoplevel" in path:
            return
        if path.startswith(str(self._menu)) or (self._menu_btn is not None and path.startswith(str(self._menu_btn))):
            return
        self.close_menu()

    # ------------------------------------------------------------ export / import (same as the phone app)
    def export_vault(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="vault.json",
                                            filetypes=[("vault.json", "*.json")])
        if not path:
            return
        try:
            shutil.copyfile(vt.vault_path(), path)
        except OSError as e:
            return messagebox.showerror(t("error"), t("save_failed", e=e))
        self.toast(t("toast_saved"))

    def import_vault(self):
        path = filedialog.askopenfilename(filetypes=[("vault.json", "*.json")])
        if not path:
            return
        try:
            text = Path(path).read_text("utf-8")
            vt.check_blob(text)
        except vt.VaultError as e:
            return messagebox.showerror(t("error"), t("err_" + str(e)))
        except (OSError, UnicodeDecodeError):
            return messagebox.showerror(t("error"), t("file_read_err"))
        if vt.vault_path().exists() and not messagebox.askyesno(t("import_title"), t("import_confirm")):
            return
        try:
            target = vt.vault_path()
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                shutil.copy2(target, target.with_name("vault.before-import.bak"))     # one last safety copy
            tmp = target.with_suffix(".tmp")
            tmp.write_text(text, "utf-8")
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
            os.replace(tmp, target)
        except OSError as e:
            return messagebox.showerror(t("error"), t("save_failed", e=e))
        self.close_menu()
        self.vault = None
        messagebox.showinfo(t("done_title"), t("import_ok"))
        self.show_login()

    def change_theme(self, label):
        self.theme = THEMES[[t("theme_" + m) for m in THEMES].index(label)]
        ctk.set_appearance_mode(self.theme)
        settings.save(theme=self.theme)

    def change_autolock(self, key):
        self.autolock = key
        settings.save(autolock=key)

    def refresh(self):
        """Redraws the jar shelf (after a search, an edit or a delete)."""
        self.clear(self.scroll)
        query = self.search.get().strip().lower()
        shown = [(i, e) for i, e in enumerate(self.vault.entries)
                 if query in e["site"].lower() or query in e["user"].lower() or query in e.get("url", "")]
        n_all = len(self.vault.entries)
        self.pantry.configure(text=t("pantry_1") if n_all == 1 else t("pantry_n", n=n_all))
        self.count.configure(text=t("count_1") if len(shown) == 1 else t("count_n", n=len(shown)))
        if not self.vault.entries:
            return self.empty_state()
        extra = self.eggs.recipe_card(self.scroll, query)
        if not shown and not extra:
            ctk.CTkLabel(self.scroll, text=t("no_results"), text_color=COLOR_TEXT_SECONDARY).pack(pady=60)
        for col in range(JARS_PER_ROW):
            self.scroll.grid_columnconfigure(col, weight=1)
        if extra:
            extra.grid(row=0, column=0, columnspan=JARS_PER_ROW, sticky="ew", padx=4, pady=(4, 10))
        top = 2 if extra else 0
        for n, (i, e) in enumerate(shown):
            row, col = divmod(n, JARS_PER_ROW)
            self.jar(i, e).grid(row=top + row * 2, column=col, padx=4, pady=(6, 0))
            last_in_row = col == JARS_PER_ROW - 1 or n == len(shown) - 1
            if last_in_row:                                      # the wooden shelf under each row of jars
                shelf = ctk.CTkFrame(self.scroll, height=10, corner_radius=5, fg_color="#7A1411",
                                     border_width=2, border_color="#000000")
                shelf.grid(row=top + row * 2 + 1, column=0, columnspan=JARS_PER_ROW, sticky="ew", padx=2, pady=(0, 12))

    def empty_state(self):
        box = ctk.CTkFrame(self.scroll, fg_color="transparent")
        box.pack(pady=110)
        logo = self.logo(96)
        if logo:
            ctk.CTkLabel(box, image=logo, text="").pack()
        ctk.CTkLabel(box, text=t("empty_title"), font=("Inter", 22, "bold"), text_color=COLOR_TEXT).pack(pady=(10, 4))
        ctk.CTkLabel(box, text=t("empty_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=340).pack()
        ctk.CTkButton(box, text=t("add_first"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", height=48,
                      font=("Inter", 14, "bold"), command=self.entry_dialog).pack(pady=20)

    def jar(self, i, e):
        """One account as a jar on the shelf. Clicking it opens the actions sheet."""
        name = e["site"] if len(e["site"]) <= 16 else e["site"][:15] + "…"
        img = jar_image(e["site"], e.get("logo"), e.get("dish"))
        button = ctk.CTkButton(self.scroll, image=ctk.CTkImage(img, size=img.size), text=name, compound="top",
                               width=150, height=190, fg_color="transparent", hover_color=COLOR_CARD,
                               text_color=COLOR_TEXT, font=("Inter", 13, "bold"),
                               command=lambda idx=i: self.jar_sheet(idx))
        return button

    def jar_sheet(self, i):
        """Small window with everything you can do with one account."""
        e = self.vault.entries[i]
        win = ctk.CTkToplevel(self)
        win.title(e["site"])
        win.geometry("360x430")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        img = jar_image(e["site"], e.get("logo"), e.get("dish"))
        ctk.CTkLabel(win, image=ctk.CTkImage(img, size=(72, 90)), text="").pack(pady=(18, 4))
        ctk.CTkLabel(win, text=e["site"], font=("Inter", 18, "bold"), text_color=COLOR_TEXT).pack()
        ctk.CTkLabel(win, text=e["user"], font=("Inter", 12), text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 2 if e.get("url") else 14))
        if e.get("url"):
            ctk.CTkLabel(win, text=e["url"], font=("Inter", 11), text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 12))

        def then(action):
            def run():
                win.destroy()
                action()
            return run
        ctk.CTkButton(win, text=t("sheet_pw"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", height=42, width=260,
                      command=then(lambda: self.copy(e["pass"], "toast_pw"))).pack(pady=4)
        ctk.CTkButton(win, text=t("sheet_user"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, height=38, width=260,
                      command=then(lambda: self.copy(e["user"], "toast_user", wipe=False))).pack(pady=4)
        ctk.CTkButton(win, text=t("edit_btn"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, height=38, width=260,
                      command=then(lambda: self.entry_dialog(i))).pack(pady=4)
        ctk.CTkButton(win, text=t("delete_btn"), fg_color="#401010", hover_color="#D32F2F", text_color="#FFFFFF",
                      height=38, width=260, command=then(lambda: self.delete_entry(i))).pack(pady=4)
        ctk.CTkButton(win, text=t("close_btn"), fg_color="transparent", hover=False, text_color=COLOR_TEXT_SECONDARY,
                      height=28, command=win.destroy).pack(pady=(6, 0))

    def copy(self, text, title_key, wipe=True):
        self.to_clipboard(text, wipe)
        self.toast(t(title_key), countdown=CLIPBOARD_SECONDS if wipe else 0)

    def delete_entry(self, index):
        if messagebox.askyesno(t("delete_title"), t("delete_msg")):
            self.vault.entries.pop(index)
            self.persist(accounts=True)
            self.refresh()

    def entry_dialog(self, edit_index=None):
        win = ctk.CTkToplevel(self)
        win.title(t("dlg_title"))
        win.geometry("460x660")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        outer, win = win, ctk.CTkScrollableFrame(win, fg_color="transparent")
        win.pack(fill="both", expand=True)

        ctk.CTkLabel(win, text=t("enter_details"), font=("Inter", 18, "bold"), text_color=COLOR_TEXT).pack(pady=20)
        s_e = self.field(win, t("site_name"))
        w_e = self.field(win, t("site_web"))
        u_e = self.field(win, t("user_email"))
        p_e = self.field(win, t("password"))
        logo = {"b64": None}
        dish = {"id": "sugo"}
        old = self.vault.entries[edit_index] if edit_index is not None else {}
        if old.get("dish") in DISHES:
            dish["id"] = old["dish"]
        # what's in the jar: same choices as the phone app
        ctk.CTkLabel(win, text=t("dish_title"), font=("Inter", 13), text_color=COLOR_TEXT_SECONDARY).pack(pady=(8, 4))
        grid = ctk.CTkFrame(win, fg_color="transparent")
        grid.pack()
        opts = {}

        def mark():
            for key, b in opts.items():
                b.configure(border_color=BASIL if key == dish["id"] else COLOR_BORDER, border_width=3 if key == dish["id"] else 2)
        for n, key in enumerate(DISHES):
            mini = jar_image("", None, key)
            b = ctk.CTkButton(grid, text=t("dish_" + key), image=ctk.CTkImage(mini, size=(40, 50)), compound="top",
                              width=120, height=86, fg_color=COLOR_CARD, hover_color=COLOR_BORDER, text_color=COLOR_TEXT,
                              border_width=2, border_color=COLOR_BORDER, font=("Inter", 11, "bold"),
                              command=lambda k=key: (dish.update(id=k), mark()))
            b.grid(row=n // 3, column=n % 3, padx=4, pady=4)
            opts[key] = b
        mark()
        self._dish_buttons = opts                                # for tests
        status = ctk.CTkLabel(win, text=t("no_logo"), text_color=COLOR_TEXT_SECONDARY)
        status.pack(pady=(10, 0))

        if edit_index is not None:
            d = self.vault.entries[edit_index]
            s_e.insert(0, d["site"])
            if d.get("url"):
                w_e.insert(0, d["url"])
            u_e.insert(0, d["user"])
            p_e.insert(0, d["pass"])
            logo["b64"] = d.get("logo")
            if logo["b64"]:
                status.configure(text=t("logo_ok"), text_color=COLOR_PRIMARY)

        def load_img():
            path = filedialog.askopenfilename(filetypes=[(t("images"), "*.png *.jpg *.jpeg *.ico")])
            if not path:
                return
            try:
                img = Image.open(path)
                if img.width * img.height > 40_000_000:      # refuse absurd images instead of filling the memory
                    raise ValueError("image too large")
                img = img.convert("RGBA")
            except Exception:
                return messagebox.showerror(t("error"), t("bad_image"), parent=outer)
            img.thumbnail((100, 100))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            logo["b64"] = base64.b64encode(buf.getvalue()).decode()
            status.configure(text=t("logo_ok"), text_color=COLOR_PRIMARY)

        def save():
            if not s_e.get().strip():
                return messagebox.showwarning(t("missing_title"), t("missing_msg"), parent=outer)
            # keep any field this window does not know about, so editing never loses data
            new = dict(self.vault.entries[edit_index]) if edit_index is not None else {}
            new.update({"site": s_e.get().strip(), "user": u_e.get(), "pass": p_e.get(), "logo": logo["b64"]})
            new["dish"] = dish["id"]
            host = vt.normalize_host(w_e.get())
            if host:
                new["url"] = host
            else:
                new.pop("url", None)
            if edit_index is None:
                self.vault.entries.append(new)
            else:
                self.vault.entries[edit_index] = new
            if self.persist(accounts=True):
                self.refresh()
                outer.destroy()

        ctk.CTkButton(win, text=t("load_icon"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, command=load_img).pack(pady=10)
        ctk.CTkButton(win, text=t("generate"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT,
                      command=lambda: (p_e.delete(0, "end"), p_e.insert(0, vt.generate_password()))).pack(pady=10)
        ctk.CTkButton(win, text=t("save"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", height=45, command=save).pack(pady=20)

    # ------------------------------------------------------ "I forgot my password"
    def show_forgot(self):
        self.rerender = self.show_forgot
        f = self.center()
        ctk.CTkLabel(f, text=t("forgot_title"), font=("Inter", 20, "bold"), text_color=COLOR_TEXT).pack(pady=(0, 6))
        text = ctk.CTkLabel(f, text=t("forgot_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=380)
        text.pack(pady=(0, 10))
        self.r1_ent = self.field(f, t("recovery_ph"))
        slot = ctk.CTkFrame(f, fg_color="transparent")
        slot.pack()
        self.r2_ent = self.field(slot, t("recovery_ph2"))           # shown only with "I lost the Authenticator too"
        self.r2_ent.pack_forget()
        self.f_code = CodeBoxes(slot, on_enter=lambda *_: self.forgot_go())
        self.f_code.pack(pady=8)
        both = ctk.BooleanVar(value=False)
        self.f_both = both

        def toggle():
            text.configure(text=t("forgot_text_both" if both.get() else "forgot_text"))
            for w in slot.winfo_children():
                w.pack_forget()
            (self.r2_ent if both.get() else self.f_code).pack(pady=8)
        ctk.CTkCheckBox(f, text=t("forgot_both"), variable=both, text_color=COLOR_TEXT, fg_color=COLOR_PRIMARY,
                        command=toggle).pack(pady=8)
        ctk.CTkButton(f, text=t("continue"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", width=300, height=40,
                      command=self.forgot_go).pack(pady=(12, 8))
        ctk.CTkButton(f, text=t("back_login"), fg_color="transparent", hover=False, height=24,
                      text_color=COLOR_TEXT_SECONDARY, command=self.show_login).pack()

    def forgot_go(self):
        wait = self.locked_until - time.time()
        if wait > 0:
            return messagebox.showwarning(t("wait_title"), t("wait_msg", s=int(wait) + 1))
        try:
            try:
                v = vt.Vault.open_with_code(vt.vault_path(), self.r1_ent.get())
            except vt.BadCredentials:
                v = None
            ok = bool(v) and (v.check_second_code(self.r2_ent.get()) if self.f_both.get() else v.check_totp(self.f_code.get()))
        except vt.VaultError as e:
            return messagebox.showerror(t("error"), t("err_" + str(e)))
        if not ok:                                         # same message whichever part is wrong
            self.fails += 1
            self.locked_until = time.time() + min(2 ** self.fails, 60)
            return messagebox.showerror(t("error"), t("invalid_creds"))
        self.fails = 0
        self.show_new_password(v, self.f_both.get())

    def show_new_password(self, v, two):
        self.rerender = None
        f = self.center(lang=False)
        ctk.CTkLabel(f, text=t("newpw_title"), font=("Inter", 20, "bold"), text_color=COLOR_TEXT).pack(pady=(0, 6))
        ctk.CTkLabel(f, text=t("newpw_text", n=vt.MIN_PASSWORD), text_color=COLOR_TEXT_SECONDARY, wraplength=380).pack(pady=(0, 10))
        p1 = self.field(f, t("master_pw"), secret=True)
        p2 = self.field(f, t("repeat_pw"), secret=True)
        self.np_ents = (p1, p2)

        def save():
            if len(p1.get()) < vt.MIN_PASSWORD:
                return messagebox.showwarning(t("password"), t("pw_short", n=vt.MIN_PASSWORD))
            if vt.password_weakness(p1.get()):
                return messagebox.showwarning(t("password"), t("pw_weak"))
            if p1.get() != p2.get():
                return messagebox.showwarning(t("password"), t("pw_mismatch"))
            try:
                left = v.finish_recovery(p1.get())
            except OSError as e:
                return messagebox.showerror(t("error"), t("save_failed", e=e))
            self.vault, self.last_activity = v, time.time()
            messagebox.showinfo(t("newpw_title"), t("newpw_done2" if two else "newpw_done", n=left))
            self.main_ui()
        ctk.CTkButton(f, text=t("save"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", width=300, height=40,
                      command=save).pack(pady=(16, 8))

    # ------------------------------------------------------ codes, password, reset
    def show_codes(self, codes, title, text):
        """Shows recovery codes once, with a copy button and an "I've saved them" check."""
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry("480x620")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        win.protocol("WM_DELETE_WINDOW", lambda: None)            # they cannot be skipped
        ctk.CTkLabel(win, text=title, font=("Inter", 18, "bold"), text_color=COLOR_TEXT).pack(pady=(20, 6))
        ctk.CTkLabel(win, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=420, justify="center").pack(padx=20)
        tb = ctk.CTkTextbox(win, width=300, height=200, font=("Consolas", 16), fg_color=COLOR_CARD, text_color=COLOR_TEXT)
        tb.insert("1.0", "\n".join(codes))
        tb.configure(state="disabled")
        tb.pack(pady=12)
        copy_btn = ctk.CTkButton(win, text=t("copy"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT,
                                 command=lambda: (self.to_clipboard("\n".join(codes)), copy_btn.configure(text=t("copied"))))
        copy_btn.pack()
        done = ctk.CTkButton(win, text=t("done"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", height=40, state="disabled",
                             command=win.destroy)
        saved = ctk.CTkCheckBox(win, text=t("saved_check"), text_color=COLOR_TEXT, fg_color=COLOR_PRIMARY,
                                command=lambda: done.configure(state="normal" if saved.get() else "disabled"))
        saved.pack(pady=14)
        done.pack()
        self._codes_win = win                                     # for tests
        return win

    def ask_password(self, title, text, extra=(), action=None, on_ok=None):
        """A small window that asks for the Master Password; on_ok(values of extra fields) runs once it is right."""
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry(f"440x{300 + 56 * len(extra)}")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        ctk.CTkLabel(win, text=title, font=("Inter", 18, "bold"), text_color=COLOR_TEXT).pack(pady=(20, 6))
        if text:
            ctk.CTkLabel(win, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=380).pack(padx=20)
        cur = self.field(win, t("cur_pw"), secret=True)
        fields = [self.field(win, label, secret=True) for label in extra]
        err = ctk.CTkLabel(win, text="", text_color=COLOR_PRIMARY)
        err.pack()

        def go(*_):
            try:
                vt.Vault.open(vt.vault_path(), cur.get())
            except vt.BadCredentials:
                return err.configure(text=t("wrong_pw"))
            except vt.VaultError as e:
                return err.configure(text=t("err_" + str(e)))
            if on_ok([x.get() for x in fields], win) is not False:
                win.destroy()
        cur.bind("<Return>", go)
        ctk.CTkButton(win, text=action or t("confirm"), fg_color=COLOR_PRIMARY, text_color="#FFFFFF", height=40, width=300,
                      command=go).pack(pady=12)
        self._pw_win = (win, cur, fields, go)                     # for tests
        return win

    def change_password(self):
        def ok(values, win):
            a, b = values
            if len(a) < vt.MIN_PASSWORD:
                messagebox.showwarning(t("password"), t("pw_short", n=vt.MIN_PASSWORD), parent=win)
                return False
            if vt.password_weakness(a):
                messagebox.showwarning(t("password"), t("pw_weak"), parent=win)
                return False
            if a != b:
                messagebox.showwarning(t("password"), t("pw_mismatch"), parent=win)
                return False
            try:
                self.vault.change_password(a)
            except (OSError, vt.VaultError):
                messagebox.showerror(t("error"), t("save_failed", e=""), parent=win)
                return False
            self.toast(t("pw_changed"))
        return self.ask_password(t("st_pw"), t("newpw_text", n=vt.MIN_PASSWORD), (t("master_pw"), t("repeat_pw")), t("save"), ok)

    def renew_codes(self):
        def ok(_values, win):
            try:
                codes = self.vault.renew_recovery_codes()
            except (OSError, vt.VaultError):
                messagebox.showerror(t("error"), t("save_failed", e=""), parent=win)
                return False
            self.after(150, lambda: self.show_codes(codes, t("codes_new_title"), t("rc_text")))
        return self.ask_password(t("st_codes"), t("codes_new_text"), (), t("make_codes"), ok)

    RESET_KEYS = ("lang", "theme", "autolock", "leave_lock", "backup_path")

    def reset_settings(self):
        """Puts the settings back as at the start. The vault and the passwords stay."""
        if not messagebox.askyesno(t("st_reset_set"), t("reset_set_confirm")):
            return
        data = settings.load()
        for k in self.RESET_KEYS:
            data.pop(k, None)
        try:
            settings._path().write_text(json.dumps(data), "utf-8")
        except OSError:
            pass
        i18n.init()
        self.theme, self.autolock, self.leave_lock = "dark", "5", "never"
        ctk.set_appearance_mode("dark")
        self.close_menu()
        self.main_ui()
        self.toast(t("reset_set_done"))

    def wipe_all(self):
        """Deletes the vault, its safety copies and the settings from this computer, after two confirmations."""
        if not messagebox.askyesno(t("st_wipe"), t("wipe_confirm"), icon="warning"):
            return
        word = t("wipe_word")
        win = ctk.CTkToplevel(self)
        win.title(t("st_wipe"))
        win.geometry("420x240")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        ctk.CTkLabel(win, text=t("wipe_type", w=word), text_color=COLOR_TEXT).pack(pady=(26, 10))
        typed = ctk.StringVar()
        box = ctk.CTkEntry(win, width=260, justify="center", textvariable=typed)
        box.pack()

        def go():
            if box.get().strip().upper() != word:
                return
            win.destroy()
            self.lock() if self.vault else None
            path = vt.vault_path()
            for f in (path, path.with_suffix(".bak"), path.with_suffix(".tmp"), path.with_name("vault.before-import.bak"),
                      path.with_name("settings.json")):
                try:
                    f.unlink()
                except FileNotFoundError:
                    pass
                except OSError as e:
                    return messagebox.showerror(t("error"), str(e))
            self.vault = None
            i18n.init()
            self.theme, self.autolock, self.leave_lock = "dark", "5", "never"
            ctk.set_appearance_mode("dark")
            self.close_menu()
            messagebox.showinfo(t("st_wipe"), t("wipe_done"))
            self.show_setup()
        btn = ctk.CTkButton(win, text=t("wipe_go"), fg_color="#8E1B1B", text_color="#FFFFFF", state="disabled", width=260, command=go)
        typed.trace_add("write", lambda *_: btn.configure(state="normal" if typed.get().strip().upper() == word else "disabled"))
        btn.pack(pady=16)
        ctk.CTkButton(win, text=t("cancel"), fg_color="transparent", hover=False, text_color=COLOR_TEXT_SECONDARY,
                      command=win.destroy).pack()
        self._wipe_win = (win, box, btn, go)                       # for tests
        return win

    def security(self):
        if not messagebox.askyesno(t("sec_title"), t("sec_confirm")):
            return
        win = ctk.CTkToplevel(self)
        win.title(t("new_auth_title"))
        win.geometry("460x780")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        box = ctk.CTkFrame(win, fg_color="transparent")
        box.pack(expand=True)

        def done(secret, codes):
            try:
                self.vault.reset_mfa(secret, codes)
            except OSError as e:
                return messagebox.showerror(t("error"), t("save_failed", e=e), parent=win)
            win.destroy()
            self.toast(t("new_auth_active"))
        self.build_enroll(box, done)


if __name__ == "__main__":
    App().mainloop()
