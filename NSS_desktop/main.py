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
import themes
import vault as vt
from browser_link import CODE_SECONDS, BrowserLink, register, unregister
from eggs_tk import Eggs
from sauce_tk import SauceRise
from sitematch import registrable
from i18n import LANGUAGES, t

# --- LOOK: the colors of the chosen theme (themes.py). customtkinter wants pairs (light mode, dark mode): here both are the same.
# use_theme() changes these lists in place, so everything that is drawn afterwards has the new colors.
(COLOR_PRIMARY, COLOR_ON_PRIMARY, COLOR_PRIMARY_HOVER, COLOR_PRIMARY_TEXT, COLOR_BG, COLOR_SIDEBAR, COLOR_CARD, COLOR_TEXT,
 COLOR_TEXT_SECONDARY, COLOR_BORDER, COLOR_SHELF, BASIL, BASIL_DEEP) = ([None, None] for _ in range(13))
BASIL_TEXT = BASIL
JAR = {}                                                  # lid, lid2, paper, ink, glass: the jar drawing
_icons = {}                                               # settings icons, already in the text color
UI = {"nt": "Segoe UI"}.get(os.name, "Helvetica Neue" if sys.platform == "darwin" else "Inter")
TITLE = ("Sansita", 24, "bold")                           # a typeface drawn for the labels of artisan food

THEMES = list(themes.THEMES)                              # names come from i18n ("theme_" + key)
LEAVE = ("never", "now", "30")                               # lock when the window is minimized: never, at once, after 30 s
AUTOLOCK = {"1": 60, "5": 300, "10": 600, "15": 900, "30": 1800, "off": 0}   # key -> seconds of inactivity (off: never, after a warning)
CLIPBOARD_SECONDS = 30
COOK_MIN_SECONDS = 5.0            # the "cooking" screen stays at least this long, so it never just flashes
TIP_COUNT = 12
JARS_PER_ROW = 4
APP_VERSION = "2.0.0"
DISHES = ["sugo", "pesto", "carbonara", "amatriciana", "gricia", "ragu", "lasagne", "tiramisu", "panzerotto", "focaccia"]   # same as the phone app
RISE_SECONDS = 10                  # the sauce rises during the last 10 seconds before the auto-lock


def asset(name):
    """Path of a file in assets/, also inside the PyInstaller executable."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "assets" / name


ctk.FontManager.load_font(str(asset("fonts/Sansita-Bold.ttf")))


def use_theme(name):
    """Sets the colors of a theme. The screens that are already open must be drawn again (App.change_theme does it)."""
    c = themes.THEMES[name]
    for pair, key in ((COLOR_PRIMARY, "primary"), (COLOR_ON_PRIMARY, "on"), (COLOR_PRIMARY_HOVER, "hover"), (COLOR_PRIMARY_TEXT, "primary_text"),
                      (COLOR_BG, "bg"), (COLOR_SIDEBAR, "sidebar"), (COLOR_CARD, "card"), (COLOR_TEXT, "text"), (COLOR_TEXT_SECONDARY, "text2"),
                      (COLOR_BORDER, "line"), (COLOR_SHELF, "shelf"), (BASIL, "basil"), (BASIL_DEEP, "ok")):
        pair[:] = [c[key]] * 2
    JAR.update({k: c[k] for k in ("lid", "lid2", "paper", "ink", "glass")})
    _icons.clear()
    soft, theme = [c["soft"]] * 2, ctk.ThemeManager.theme      # what customtkinter uses when a widget is given no color
    theme["CTkScrollbar"].update(button_color=COLOR_BORDER, button_hover_color=COLOR_TEXT_SECONDARY)
    theme["CTkButton"].update(hover_color=soft)
    theme["CTkCheckBox"].update(hover_color=COLOR_PRIMARY_HOVER, checkmark_color=COLOR_ON_PRIMARY, border_color=COLOR_TEXT_SECONDARY)
    theme["CTkRadioButton"].update(border_color=COLOR_TEXT_SECONDARY)
    theme["CTkSwitch"].update(fg_color=COLOR_BORDER)
    theme["CTkEntry"].update(fg_color=COLOR_CARD, border_color=COLOR_BORDER, text_color=COLOR_TEXT, placeholder_text_color=COLOR_TEXT_SECONDARY)
    theme["DropdownMenu"].update(fg_color=COLOR_CARD, hover_color=soft, text_color=COLOR_TEXT)
    ctk.set_appearance_mode("dark" if c["dark"] else "light")


use_theme(themes.DEFAULT)


def swatch(name):
    """The small preview in the list of themes: background, shelf and main color of a theme."""
    c, im = themes.THEMES[name], Image.new("RGBA", (216, 84), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, 213, 81), 24, fill=c["bg"], outline=COLOR_TEXT_SECONDARY[0], width=3)
    for x, key in ((44, "card"), (108, "shelf"), (172, "primary")):
        d.ellipse((x - 21, 21, x + 21, 63), fill=c[key])
    return ctk.CTkImage(im, size=(72, 28))

EXTENSION_DIR = asset("").parent / "browser_extension"      # what "Load unpacked" wants in the browser


def initial(site):
    """First letter or digit of the site name, shown on the jar label."""
    return next((c.upper() for c in site if c.isalnum()), "?")


def _font(size):
    """The label font; a bold font of Windows, macOS or Linux, or Pillow's own, if it cannot be read."""
    for name in (str(asset("fonts/Sansita-Bold.ttf")), "arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"):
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
    """Draws one sauce jar in the colors of the theme: lid, glass full of the chosen dish, paper label with the initial (or logo)."""
    S, W, H = 3, 120, 150                                   # drawn 3x bigger, then shrunk for smooth edges
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    line, lid = JAR["glass"], JAR["lid"]
    d.rounded_rectangle((74, 14, 286, 72), 16, fill=lid, outline=line, width=4)                     # lid
    for x in range(98, 270, 14):
        d.line((x, 26, x, 62), fill=JAR["lid2"], width=3)
    d.rectangle((90, 72, 270, 92), fill=(255, 255, 255, 60), outline=line, width=4)                 # neck
    glass = (28, 88, 332, 438)
    d.rounded_rectangle(glass, 58, fill=(255, 255, 255, 34), outline=line, width=4)
    food = dish_image(dish if dish in DISHES else "sugo")  # an account without a dish shows the tomato pasta
    if food is not None:                                    # the dish fills the whole glass
        inner = (36, 96, 324, 430)
        size = (inner[2] - inner[0], inner[3] - inner[1])
        k = max(size[0] / food.width, size[1] / food.height)
        f = food.resize((round(food.width * k), round(food.height * k)), Image.LANCZOS)
        f = f.crop(((f.width - size[0]) // 2, (f.height - size[1]) // 2, (f.width - size[0]) // 2 + size[0], (f.height - size[1]) // 2 + size[1]))
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), 50, fill=255)
        im.paste(f, inner[:2], mask)
    shine = Image.new("RGBA", im.size, (0, 0, 0, 0))                                                # light on the glass
    ImageDraw.Draw(shine).rounded_rectangle((52, 128, 64, 300), 6, fill=(255, 255, 255, 105))
    im.alpha_composite(shine)
    logo = None
    if logo_b64 and isinstance(logo_b64, str) and len(logo_b64) <= 400_000:     # icons are stored small (100x100 PNG)
        try:
            src = Image.open(io.BytesIO(base64.b64decode(logo_b64, validate=True)))
            if src.width * src.height > 1_000_000:          # a crafted "image bomb" from an imported vault: ignored
                raise ValueError("image too large")
            logo = src.convert("RGBA")
        except Exception:                                   # anything that is not a small, valid image: no icon
            logo = None
    if logo:                                                # the icon IS the jar's content: no label
        k = 200 / max(logo.size)                              # stored icons are small: scale up to fill the jar
        logo = logo.resize((max(1, round(logo.width * k)), max(1, round(logo.height * k))), Image.LANCZOS)
        im.alpha_composite(logo, (180 - logo.width // 2, 270 - logo.height // 2))
    elif site.strip():                                       # a paper label low on the jar, so the dish shows
        d.rounded_rectangle((112, 286, 248, 402), 10, fill=JAR["paper"], outline=JAR["ink"], width=3)
        d.rounded_rectangle((122, 296, 238, 392), 5, outline=lid, width=3)
        ch = initial(site)
        font = _font(72)
        box = d.textbbox((0, 0), ch, font=font)
        d.text((180 - (box[0] + box[2]) / 2, 344 - (box[1] + box[3]) / 2), ch, font=font, fill=JAR["ink"])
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


def settings_icon(name):
    """Line icon of a settings row (the same drawings as the phone app), in the text color of the theme."""
    if name not in _icons:
        try:
            shape = Image.open(asset(f"icons/{name}.png")).convert("RGBA").getchannel("A")
            _icons[name] = []
            for color in COLOR_TEXT:
                im = Image.new("RGBA", shape.size, color)
                im.putalpha(shape)
                _icons[name].append(im)
        except OSError:
            _icons[name] = None
    return ctk.CTkImage(*_icons[name], size=(24, 24)) if _icons[name] else None


class CookingScreen(ctk.CTkFrame):
    """Full-window overlay shown while the vault unlocks: a pot, a ladle stirring the sauce, and a security tip.

    It has the colors of the theme, like the sauce-pot screen of the phone app.
    """
    VIEW_W, VIEW_H, TOP = 200, 204, -24            # the pot is drawn in this small coordinate space, then scaled up

    def __init__(self, app):
        super().__init__(app, fg_color=COLOR_BG, corner_radius=0)
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.k = 1.55
        self.start = time.time()
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.place(relx=0.5, rely=0.5, anchor="center")
        self.canvas = ctk.CTkCanvas(box, width=int(self.VIEW_W * self.k), height=int(self.VIEW_H * self.k),
                                    bg=COLOR_BG[0], highlightthickness=0)
        self.canvas.pack()
        ctk.CTkLabel(box, text=t("cook_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(10, 14))
        ctk.CTkLabel(box, text=t("tip_label"), font=(UI, 12, "bold"), text_color=BASIL_TEXT).pack()
        ctk.CTkLabel(box, text=t("tip_%d" % random.randint(1, TIP_COUNT)), font=(UI, 14), text_color=COLOR_TEXT_SECONDARY,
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
            shade = themes.mix(COLOR_BG[0], COLOR_TEXT_SECONDARY[0], .8 * (1 - ph) * min(1, ph * 6))
            pts = []
            for j in range(7):
                yy = 58 - ph * 22 - j * 5
                pts += self._p(x0 + math.sin(now * 2 + j * .9 + n) * 4, yy)
            c.create_line(pts, smooth=True, fill=shade, width=3 * k / 1.5, capstyle="round")
        # handles, body, band, shine
        for x1, x2 in ((8, 26), (174, 192)):
            self._rrect(x1, 90, x2, 106, 6, fill="#3A3A3A", outline="#0A0A0A", width=2)
        self._rrect(28, 80, 172, 160, 22, fill="#2B2B2B", outline="#0A0A0A", width=3)
        c.create_line(*self._p(30, 120), *self._p(170, 120), fill="#B71C1C", width=7 * k / 1.5)
        c.create_line(*self._p(40, 100), *self._p(40, 134), fill="#5A5A5A", width=4 * k / 1.5, capstyle="round")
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
            e = ctk.CTkEntry(self, width=46, height=56, justify="center", font=(UI, 22, "bold"),
                             text_color=COLOR_TEXT, fg_color=COLOR_CARD, border_color=COLOR_BORDER, border_width=1, corner_radius=8)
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
        self.theme = themes.normalize(settings.get("theme"))
        use_theme(self.theme)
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
        self.eggs = Eggs(self, jar_image, DISHES, dict(card=COLOR_CARD, text=COLOR_TEXT, text2=COLOR_TEXT_SECONDARY, primary=COLOR_PRIMARY, ui=UI))
        for ev in ("<Motion>", "<Key>", "<Button>"):
            self.bind_all(ev, self._touch, add="+")
        self.after(1000, self._check_idle)
        self.link = BrowserLink(lambda: self.vault, lambda: self.vault.save(), self._browser_show, self._browser_event)
        self._browser_win = None
        self._for_browser = False                          # True: this login was asked for by the browser, go back to it after
        if settings.get("browser") is True:
            self.browser_on(quiet=True)
        self._browser_poll()
        self.source = None                                 # the backup being restored (a copy, see vault.stage_backup), or None
        self.source_name = ""
        self._help_win = None
        vt.drop_stage()                                    # left behind if NSS was closed during a restore
        self.show_login() if vt.vault_path().exists() else self.show_setup()

    # ------------------------------------------------------------ browser extension
    def _browser_poll(self):
        self.link.poll()
        self.after(60, self._browser_poll)

    def _browser_show(self):
        """The extension asked to open NSS (to unlock it)."""
        self._for_browser = not self.vault
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)                  # Windows ignores a plain lift from the background
        self.after(300, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def _browser_event(self, kind, *a):
        self.last_activity = time.time()
        if kind == "filled":
            self.toast(t("br_filled", b=a[0], s=a[1]))
        elif kind == "saved":
            self.refresh()
            self.backup_now(t("br_saved", d=a[1]))
            if not self.backup_path():
                self.toast(t("br_saved", d=a[1]))
        elif kind == "add":
            self.after(50, self.browser_add, a[0])
        elif self._browser_win and self._browser_win.winfo_exists():
            self._browser_win.draw(connected=a[0] if a else None)

    def browser_on(self, quiet=False):
        try:
            register()
            self.link.start()
        except (OSError, UnicodeError) as e:
            self.link.stop()
            return None if quiet else messagebox.showerror(t("br_title"), t("br_fail", e=e))
        settings.save(browser=True)

    def browser_off(self):
        self.link.stop()
        unregister()
        settings.save(browser=False)

    def browser_add(self, host):
        """The browser asked to add an account for a website: a new one, or one that is already here without a website."""
        if not self.vault:
            return
        self._browser_show()
        name = registrable(host).split(".")[0].capitalize() or host
        free = [e for e in self.vault.entries if not e.get("url")]
        if not free:
            return self.entry_dialog(prefill={"site": name, "url": host})
        win = ctk.CTkToplevel(self)
        win.title(host)
        win.geometry("440x520")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        ctk.CTkLabel(win, text=host, font=TITLE, text_color=COLOR_TEXT).pack(anchor="w", padx=28, pady=(26, 14))
        ctk.CTkButton(win, text=t("br_new_account"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=42,
                      command=lambda: (win.destroy(), self.entry_dialog(prefill={"site": name, "url": host}))).pack(fill="x", padx=28)
        ctk.CTkLabel(win, text=t("br_link_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=384, justify="left").pack(anchor="w", padx=28, pady=(20, 6))
        box = ctk.CTkScrollableFrame(win, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        def link(e):
            e["url"] = host
            if self.persist(accounts=True):
                self.refresh()
                self.toast(t("br_linked", s=e["site"], d=host))
            win.destroy()
        win.links = []
        for e in free:
            b = ctk.CTkButton(box, text=f'{e["site"]}\n{e["user"]}', anchor="w", height=52, fg_color=COLOR_CARD, hover_color=COLOR_BORDER,
                              text_color=COLOR_TEXT, command=lambda e=e: link(e))
            b._text_label.configure(justify="left")
            b.pack(fill="x", pady=3, padx=4)
            win.links.append(b)
        self._add_win = win                                        # for tests

    def browser_setup(self):
        """The Settings window: turn the extension on or off, add it to a browser, connect and disconnect browsers."""
        win = ctk.CTkToplevel(self)
        win.title(t("br_title"))
        win.geometry("500x640")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        ctk.CTkLabel(win, text=t("br_title"), font=TITLE, text_color=COLOR_TEXT).pack(anchor="w", padx=30, pady=(24, 6))
        ctk.CTkLabel(win, text=t("br_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=440, justify="left").pack(anchor="w", padx=30)
        switch = ctk.CTkSwitch(win, text=t("br_switch"), text_color=COLOR_TEXT, progress_color=BASIL_DEEP, font=(UI, 14, "bold"))
        switch.pack(anchor="w", padx=30, pady=16)
        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=30, pady=(0, 20))
        state = {"job": None}

        def step(title, text):
            ctk.CTkLabel(body, text=title, text_color=COLOR_TEXT, font=(UI, 14, "bold")).pack(anchor="w", pady=(12, 0))
            ctk.CTkLabel(body, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=440, justify="left").pack(anchor="w", pady=(2, 6))

        def copy_btn(parent, label, text):
            b = ctk.CTkButton(parent, text=label, height=34, fg_color=COLOR_CARD, hover_color=COLOR_BORDER, text_color=COLOR_TEXT)
            b.configure(command=lambda: (self.to_clipboard(text, wipe=False), b.configure(text=t("copied"))))
            b.pack(side="left", padx=(0, 8))

        def draw(connected=None, adding=False):
            if state["job"]:
                win.after_cancel(state["job"])
                state["job"] = None
            for w in body.winfo_children():
                w.destroy()
            on, known = self.link.listener is not None, self.link.browsers()
            switch.select() if on else switch.deselect()
            if not on:
                return
            if connected:
                ctk.CTkLabel(body, text=t("br_connected", b=connected), text_color=BASIL_TEXT, font=(UI, 14, "bold"), wraplength=440,
                             justify="left").pack(anchor="w", pady=4)
            if known and not adding:
                self.link.cancel_code()
                for b in known:
                    r = ctk.CTkFrame(body, fg_color=COLOR_CARD, corner_radius=8)
                    r.pack(fill="x", pady=4)
                    ctk.CTkLabel(r, text=b["name"], text_color=COLOR_TEXT, font=(UI, 14)).pack(side="left", padx=14, pady=10)
                    ctk.CTkButton(r, text=t("br_disconnect"), width=100, height=30, fg_color="transparent", hover_color=COLOR_BORDER,
                                  text_color=COLOR_PRIMARY_TEXT, command=lambda i=b["id"]: disconnect(i)).pack(side="right", padx=10)
                ctk.CTkButton(body, text=t("br_connect"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, height=38,
                              command=lambda: draw(adding=True)).pack(anchor="w", pady=10)
                return
            step(t("br_step1"), t("br_step1_text"))
            r = ctk.CTkFrame(body, fg_color="transparent")
            r.pack(anchor="w")
            copy_btn(r, t("br_copy_page"), "chrome://extensions")
            copy_btn(r, t("br_copy_folder"), str(EXTENSION_DIR))
            step(t("br_step2"), t("br_step2_text"))
            code = self.link.new_code()
            ctk.CTkLabel(body, text=f"{code[:3]} {code[3:]}", font=("Consolas", 36, "bold"), text_color=COLOR_TEXT).pack(anchor="w", pady=4)
            state["job"] = win.after(CODE_SECONDS * 1000, lambda: draw(adding=adding))        # a fresh code when this one expires

        def disconnect(browser_id):
            try:
                self.link.disconnect(browser_id)
            except OSError as e:
                messagebox.showerror(t("error"), t("save_failed", e=e), parent=win)
            draw()

        def flip():
            self.browser_on() if switch.get() else self.browser_off()
            draw()
        switch.configure(command=flip)

        def closed(ev):
            if ev.widget is win:
                self.link.cancel_code()                        # the code works only while this window shows it
                self._redraw_menu()
        win.bind("<Destroy>", closed, add="+")
        win.draw, win.flip, win.switch = draw, flip, switch
        self._browser_win = win
        draw()
        return win

    def destroy(self):
        self.link.stop()
        super().destroy()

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
        """The big logo, floating slowly up and down. Returns the label or None."""
        try:
            base = Image.open(asset("logo.png")).convert("RGBA")
        except OSError:
            return None
        base.thumbnail((size, size))
        pad = 8
        full = size + 2 * pad
        def render(k):
            im = Image.new("RGBA", (full, full), (0, 0, 0, 0))
            im.alpha_composite(base, ((full - base.width) // 2, (full - base.height) // 2 - round(3 * math.sin(2 * math.pi * k / 16))))
            return ctk.CTkImage(im, size=im.size)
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
        ctk.CTkLabel(f, text="NSS", font=("Sansita", 46, "bold"), text_color=COLOR_TEXT).pack(pady=(0, 0) if logo else (0, 4))
        ctk.CTkLabel(f, text="Nonna's Secret Sauce", font=("Sansita", 16, "bold"),
                     text_color=COLOR_PRIMARY_TEXT).pack(pady=(0, 16) if logo else (0, 20))
        if lang:
            self.language_menu(self).place(relx=1.0, x=-20, y=20, anchor="ne")
        return f

    def language_menu(self, parent):
        menu = ctk.CTkOptionMenu(parent, values=list(LANGUAGES.values()), width=130, fg_color=COLOR_CARD,
                                 text_color=COLOR_TEXT, button_color=COLOR_CARD, button_hover_color=COLOR_BORDER,
                                 dropdown_fg_color=COLOR_CARD, dropdown_text_color=COLOR_TEXT, command=self.change_language)
        menu.set(LANGUAGES[i18n.get_lang()])
        return menu

    def change_language(self, name):
        i18n.set_lang(next(code for code, label in LANGUAGES.items() if label == name))
        if self.rerender:
            self.rerender()

    @staticmethod
    def field(parent, placeholder, secret=False, width=320):
        """A text box. With secret=True it hides the text and has a SHOW / HIDE switch inside it."""
        if not secret:
            e = ctk.CTkEntry(parent, width=width, height=42, placeholder_text=placeholder, text_color=COLOR_TEXT, fg_color=COLOR_CARD,
                             border_color=COLOR_BORDER, border_width=1, corner_radius=8)
            e.pack(pady=8)
            return e
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(pady=8)
        e = ctk.CTkEntry(wrap, width=width, height=42, placeholder_text=placeholder, text_color=COLOR_TEXT, fg_color=COLOR_CARD,
                         border_color=COLOR_BORDER, border_width=1, corner_radius=8, show="*")
        e.pack()

        state = {"hidden": True}                       # we keep our own flag: CTkEntry swaps "show" while its placeholder is visible

        def toggle():
            state["hidden"] = not state["hidden"]
            e.configure(show="*" if state["hidden"] else "")
            eye.configure(text=t("show_pw") if state["hidden"] else t("hide_pw"))
        eye = ctk.CTkButton(wrap, text=t("show_pw"), width=64, height=28, fg_color=COLOR_CARD, hover=False,
                            text_color=COLOR_PRIMARY_TEXT, font=(UI, 11, "bold"), command=toggle)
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
        ctk.CTkLabel(win, text=t("backup_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(22, 8))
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
        ctk.CTkButton(win, text=t("backup_change") if on else t("backup_choose"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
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
        ctk.CTkLabel(row, text="✓", width=28, height=28, corner_radius=14, fg_color=BASIL_DEEP,
                     text_color="#FFFFFF", font=(UI, 14, "bold")).pack(side="left")
        col = ctk.CTkFrame(row, fg_color="transparent")
        col.pack(side="left", padx=10)
        ctk.CTkLabel(col, text=title, font=(UI, 14, "bold"), text_color=COLOR_TEXT, anchor="w").pack(anchor="w")
        sub = bar = None
        if countdown:
            sub = ctk.CTkLabel(col, text="", font=(UI, 12), text_color=COLOR_TEXT_SECONDARY, anchor="w")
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
            self._rise = SauceRise(self, progress, on_full=lambda: self.vault and self.lock(),
                                   on_gone=self._rise_gone, bg=COLOR_BG[0])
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
        self.link.cancel_code()
        self.close_help()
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
    def show_login(self):
        self.rerender = self.show_login
        f = self.center()
        self.help_button()
        ctk.CTkLabel(f, text=t("login_hint"), text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 14))
        go = lambda *_: self.login()
        self.p_ent = self.field(f, t("master_pw"), secret=True)
        self.p_ent.bind("<Return>", go)
        self.c_ent = CodeBoxes(f, on_enter=go)
        self.c_ent.pack(pady=8)
        self.main_button(f, t("login"), go).pack(pady=(20, 8))

    def _check_credentials(self, password, code, recovery):
        """Runs in a background thread (Argon2 takes a moment) and never touches the interface.
        Returns ("ok", vault, recovery_codes_left), ("bad", None, None) or ("error", message_code, None)."""
        try:
            v = vt.Vault.open(self.source or vt.vault_path(), password)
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
        if ok and v.v < 4:                                        # a vault of NSS 1.0 or 1.1: only now, after both checks
            v.upgrade(password)
        return ("ok", v, left) if ok else ("bad", None, None)     # same answer for a wrong password or a wrong code

    def login(self, recovery=False, fields=None):
        """fields: the password and code boxes of the Help window; without them, the ones of the login screen."""
        if self._busy:
            return
        wait = self.locked_until - time.time()
        if wait > 0:
            return messagebox.showwarning(t("wait_title"), t("wait_msg", s=int(wait) + 1))
        password, code = (x.get() for x in fields or (self.p_ent, self.c_ent))
        self._busy = True
        if fields:
            self._help_win.grab_release()
            self._help_win.withdraw()                   # it comes back, with what was typed, if the login fails
        cooking = CookingScreen(self)
        started, box = time.time(), {}

        def work():
            try:
                box["out"] = self._check_credentials(password, code, recovery)
            except Exception as e:                      # never leave the cooking screen hanging
                box["out"] = ("crash", str(e), None)
        threading.Thread(target=work, daemon=True).start()

        def finish():
            if "out" not in box or time.time() - started < (0.5 if self._for_browser else COOK_MIN_SECONDS):
                return self.after(50, finish)
            cooking.close()
            self._busy = False
            kind, a, b = box["out"]
            if kind != "ok" and fields and self._help_win is not None:
                self._help_win.deiconify()
                self._help_win.grab_set()
            if kind == "crash":
                return messagebox.showerror(t("error"), a)
            if kind == "error":
                return messagebox.showerror(t("error"), t("err_" + a))
            if kind != "ok":
                self.fails += 1
                self.locked_until = time.time() + min(2 ** self.fails, 60)
                return messagebox.showerror(t("error"), t("invalid_creds"))
            self.fails = 0
            if not self._put_in_place(a):
                return
            self.close_help()
            self.vault = a
            self.last_activity = time.time()
            if recovery:
                messagebox.showinfo(t("recovery_title"), t("recovery_used", n=b))
            self.main_ui()
            if a.new_codes:                              # a vault of NSS 1.0 or 1.1 became the 1.2 format: new codes, shown once
                codes, a.new_codes = a.new_codes, None
                self.backup_now()                        # the backup file must not keep the old recovery codes
                self.show_codes(codes, t("codes_new_title"), t("migr_text"))
            elif self._for_browser:                      # unlocked for the browser: step aside, so the website is in front again
                self.toast(t("br_back"))
                self.after(900, self.lower)
            self._for_browser = False
        finish()

    # ------------------------------------------------------------ first run
    def show_setup(self):
        self.rerender = self.show_setup
        f = self.center()
        self.help_button()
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

        ctk.CTkButton(f, text=t("continue"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                      width=320, height=42, command=next_step).pack(pady=(20, 8))
        self.link_button(f, t("import_setup"), self.show_restore).pack()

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
            ctk.CTkLabel(box, text=t("link_title"), font=(UI, 18, "bold"),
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
            ctk.CTkButton(box, text=t("confirm"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                          height=40, command=confirm).pack(pady=14)

        def step_codes():
            self.clear(box)
            codes = vt.new_recovery_codes()
            ctk.CTkLabel(box, text=t("rc_title"), font=(UI, 18, "bold"),
                         text_color=COLOR_TEXT).pack(pady=(0, 6))
            ctk.CTkLabel(box, text=t("rc_text"), text_color=COLOR_TEXT_SECONDARY).pack()
            tb = ctk.CTkTextbox(box, width=400, height=200, font=("Consolas", 16),
                                fg_color=COLOR_CARD, text_color=COLOR_TEXT)
            tb.insert("1.0", "\n".join(codes))
            tb.configure(state="disabled")
            tb.pack(pady=12)

            def copy():
                self.to_clipboard("\n".join(codes))
                copy_btn.configure(text=t("copied"))
            copy_btn = ctk.CTkButton(box, text=t("copy"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, command=copy)
            copy_btn.pack()
            done = ctk.CTkButton(box, text=t("done"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=40,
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
        right.pack(fill="both", expand=True, padx=36, pady=(24, 24))
        head = ctk.CTkFrame(right, fg_color="transparent")
        head.pack(fill="x", pady=(0, 18))
        logo = self.logo(64)
        if logo:
            ctk.CTkLabel(head, image=logo, text="").pack(side="left", padx=(0, 14))
        greet = ctk.CTkFrame(head, fg_color="transparent")
        greet.pack(side="left")
        ctk.CTkLabel(greet, text=greeting(), font=("Sansita", 28, "bold"), text_color=COLOR_TEXT, height=34).pack(anchor="w")
        self.pantry = ctk.CTkLabel(greet, text="", font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, height=20)
        self.pantry.pack(anchor="w")

        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 6))
        self.search = ctk.CTkEntry(bar, height=44, placeholder_text=t("search_ph"), border_width=1, corner_radius=8,
                                   text_color=COLOR_TEXT, fg_color=COLOR_CARD, border_color=COLOR_BORDER)
        self.search.pack(side="left", fill="x", expand=True)
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        # the ⚙ settings button (Lock now is in there), then ADD
        self._menu_btn = ctk.CTkButton(bar, text="" if settings_icon("settings") else t("menu"), image=settings_icon("settings"), font=(UI, 22), fg_color=COLOR_CARD,
                                       text_color=COLOR_TEXT, hover_color=COLOR_BORDER, border_width=1,
                                       border_color=COLOR_BORDER, height=44, width=48, corner_radius=8, command=self.toggle_menu)
        self._menu_btn.pack(side="right", padx=(10, 0))
        ctk.CTkButton(bar, text=t("add_account"), font=(UI, 13, "bold"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                      height=44, command=self.entry_dialog).pack(side="right", padx=(10, 0))
        info = ctk.CTkFrame(right, fg_color="transparent")
        info.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(info, text=t("jar_hint"), font=(UI, 12), text_color=COLOR_TEXT_SECONDARY).pack(side="left")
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
        ctk.CTkButton(head, text="←", width=44, height=44, corner_radius=22, font=(UI, 22), fg_color="transparent",
                      hover_color=COLOR_BORDER, text_color=COLOR_TEXT, command=self.close_menu).pack(side="left", padx=(10, 4), pady=10)
        ctk.CTkLabel(head, text=t("settings"), font=TITLE, text_color=COLOR_TEXT).pack(side="left")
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
            ctk.CTkLabel(body, text=title, font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, anchor="w").pack(fill="x", padx=(24, 10), pady=(20, 2))

        def row(icon, title, sub, command):
            r = ctk.CTkFrame(body, fg_color="transparent", corner_radius=0, height=66, cursor="hand2")
            r.pack(fill="x")
            img = settings_icon(icon)
            parts = [ctk.CTkLabel(r, image=img, text="", width=40) if img else ctk.CTkLabel(r, text="", width=40)]
            parts[0].pack(side="left", padx=(20, 14), pady=12)
            text = ctk.CTkFrame(r, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True)
            parts += [ctk.CTkLabel(text, text=title, font=(UI, 15, "bold"), text_color=COLOR_TEXT, anchor="w", height=22),
                      ctk.CTkLabel(text, text=sub, font=(UI, 12), text_color=COLOR_TEXT_SECONDARY, anchor="w", height=18)]
            parts[1].pack(fill="x")
            parts[2].pack(fill="x")
            chev = ctk.CTkLabel(r, text="›", font=(UI, 24), text_color=COLOR_TEXT_SECONDARY, width=24)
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
        n = len(self.link.browsers())
        row("autofill", t("br_title"), t("br_off") if not self.link.listener else t("br_on_1") if n == 1 else t("br_on_n", n=n),
            self.browser_setup)
        row("authenticator", t("st_auth"), t("st_auth_sub"), lambda: (self.close_menu(), self.security()))
        section(t("sec_look"))
        row("language", t("st_lang"), LANGUAGES[i18n.get_lang()], redraw(lambda: self._choose(
            t("st_lang"), list(LANGUAGES.items()), i18n.get_lang(), self.set_language)))
        row("theme", t("st_theme"), t("theme_" + self.theme), redraw(lambda: self._choose(
            t("st_theme"), [(m, t("theme_" + m)) for m in THEMES], self.theme, self.change_theme, swatch)))
        section(t("sec_data"))
        bp = self.backup_path()
        row("backup", t("st_backup"), t("st_backup_on", f=bp.name) if bp else t("st_backup_off"), self.backup_setup)
        row("export", t("st_export"), t("st_export_sub"), self.export_vault)
        row("import", t("st_import"), t("st_import_sub"), self.show_restore)
        section(t("sec_reset"))
        row("reset", t("st_reset_set"), t("st_reset_set_sub"), self.reset_settings)
        row("wipe", t("st_wipe"), t("st_wipe_sub"), self.wipe_all)
        foot = ctk.CTkFrame(body, fg_color="transparent")
        foot.pack(pady=26)
        logo = self.logo(48)
        if logo:
            ctk.CTkLabel(foot, image=logo, text="").pack()
        ctk.CTkLabel(foot, text=f"NSS · Nonna's Secret Sauce · {APP_VERSION}", font=(UI, 11),
                     text_color=COLOR_TEXT_SECONDARY).pack(pady=(6, 0))

    def _choose(self, title, options, current, apply, picture=None):
        """Android-style list of choices with radio buttons (a small modal window). picture(value) draws a preview next to a choice."""
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry(f"{400 if picture else 340}x{110 + (46 if picture else 48) * len(options)}")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        ctk.CTkLabel(win, text=title, font=TITLE, text_color=COLOR_TEXT).pack(pady=(18, 8))
        choice = ctk.StringVar(value=current)

        def pick(value):
            win.destroy()
            if value != current:
                apply(value)
        for value, label in options:
            line = ctk.CTkFrame(win, fg_color="transparent")
            line.pack(fill="x", padx=34, pady=9)
            ctk.CTkRadioButton(line, text=label, value=value, variable=choice, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY,
                               text_color=COLOR_TEXT, font=(UI, 14), command=lambda v=value: pick(v)).pack(side="left")
            if picture:
                p = ctk.CTkLabel(line, image=picture(value), text="", height=24, cursor="hand2")
                p.pack(side="right")
                p.bind("<Button-1>", lambda ev, v=value: pick(v))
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

    # ------------------------------------------------------------ export (same as the phone app)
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

    def change_theme(self, name):
        """One of the THEMES. The screen is drawn again in the new colors; the settings panel stays open."""
        self.theme = themes.normalize(name)
        settings.save(theme=self.theme)
        panel = self._menu is not None
        self._apply_theme()
        if self.rerender:
            self.rerender()
        if panel:
            self.toggle_menu()

    def _apply_theme(self):
        use_theme(self.theme)
        self.configure(fg_color=COLOR_BG)

    def change_autolock(self, key):
        if key == "off" and self.autolock != "off" and not messagebox.askyesno(t("al_off_title"), t("al_off_text"), icon="warning", default="no"):
            return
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
                shelf = ctk.CTkFrame(self.scroll, height=6, corner_radius=2, fg_color=COLOR_SHELF)
                shelf.grid(row=top + row * 2 + 1, column=0, columnspan=JARS_PER_ROW, sticky="ew", padx=2, pady=(0, 18))

    def empty_state(self):
        box = ctk.CTkFrame(self.scroll, fg_color="transparent")
        box.pack(pady=110)
        logo = self.logo(96)
        if logo:
            ctk.CTkLabel(box, image=logo, text="").pack()
        ctk.CTkLabel(box, text=t("empty_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(10, 4))
        ctk.CTkLabel(box, text=t("empty_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=340).pack()
        ctk.CTkButton(box, text=t("add_first"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=48,
                      font=(UI, 14, "bold"), command=self.entry_dialog).pack(pady=20)

    def jar(self, i, e):
        """One account as a jar on the shelf. Clicking it opens the actions sheet."""
        name = e["site"] if len(e["site"]) <= 16 else e["site"][:15] + "…"
        img = jar_image(e["site"], e.get("logo"), e.get("dish"))
        button = ctk.CTkButton(self.scroll, image=ctk.CTkImage(img, size=img.size), text=name, compound="top",
                               width=150, height=190, fg_color="transparent", hover_color=COLOR_CARD,
                               text_color=COLOR_TEXT, font=(UI, 13, "bold"),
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
        ctk.CTkLabel(win, text=e["site"], font=TITLE, text_color=COLOR_TEXT).pack()
        ctk.CTkLabel(win, text=e["user"], font=(UI, 12), text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 2 if e.get("url") else 14))
        if e.get("url"):
            ctk.CTkLabel(win, text=e["url"], font=(UI, 11), text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 12))

        def then(action):
            def run():
                win.destroy()
                action()
            return run
        ctk.CTkButton(win, text=t("sheet_pw"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=42, width=260,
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

    def entry_dialog(self, edit_index=None, prefill=None):
        win = ctk.CTkToplevel(self)
        win.title(t("dlg_title"))
        win.geometry("580x700")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        outer, win = win, ctk.CTkScrollableFrame(win, fg_color="transparent")
        win.pack(fill="both", expand=True)

        ctk.CTkLabel(win, text=t("enter_details" if edit_index is None else "edit_details"), font=TITLE, text_color=COLOR_TEXT).pack(anchor="w", padx=34, pady=(16, 10))
        s_e = self.field(win, t("site_name"), width=480)
        w_e = self.field(win, t("site_web"), width=480)
        u_e = self.field(win, t("user_email"), width=480)
        p_e = self.field(win, t("password"), width=480)
        ctk.CTkButton(win, text=t("generate"), fg_color="transparent", hover_color=COLOR_BORDER, text_color=COLOR_PRIMARY_TEXT, height=32,
                      command=lambda: (p_e.delete(0, "end"), p_e.insert(0, vt.generate_password()))).pack(anchor="e", padx=34)
        logo = {"b64": None}
        dish = {"id": "sugo"}
        old = self.vault.entries[edit_index] if edit_index is not None else {}
        if old.get("dish") in DISHES:
            dish["id"] = old["dish"]
        # what's in the jar: same choices as the phone app
        ctk.CTkLabel(win, text=t("dish_title"), font=(UI, 13), text_color=COLOR_TEXT_SECONDARY).pack(pady=(8, 4))
        grid = ctk.CTkFrame(win, fg_color="transparent")
        grid.pack()
        opts = {}

        def mark():
            for key, b in opts.items():
                b.configure(border_color=BASIL if key == dish["id"] else COLOR_BORDER, border_width=2 if key == dish["id"] else 1)
        for n, key in enumerate(DISHES):
            mini = jar_image("", None, key)
            b = ctk.CTkButton(grid, text=t("dish_" + key), image=ctk.CTkImage(mini, size=(40, 50)), compound="top",
                              width=92, height=86, fg_color=COLOR_CARD, hover_color=COLOR_BORDER, text_color=COLOR_TEXT,
                              border_width=1, border_color=COLOR_BORDER, font=(UI, 11),
                              command=lambda k=key: (dish.update(id=k), mark()))
            b.grid(row=n // 5, column=n % 5, padx=3, pady=3)
            opts[key] = b
        mark()
        self._dish_buttons = opts                                # for tests
        icon_row = ctk.CTkFrame(win, fg_color="transparent")
        icon_row.pack(fill="x", padx=34, pady=(12, 0))
        status = ctk.CTkLabel(icon_row, text=t("no_logo"), text_color=COLOR_TEXT_SECONDARY)
        status.pack(side="left")

        if edit_index is not None:
            d = self.vault.entries[edit_index]
            s_e.insert(0, d["site"])
            if d.get("url"):
                w_e.insert(0, d["url"])
            u_e.insert(0, d["user"])
            p_e.insert(0, d["pass"])
            logo["b64"] = d.get("logo")
            if logo["b64"]:
                status.configure(text=t("logo_ok"), text_color=BASIL)

        elif prefill:
            s_e.insert(0, prefill["site"])
            w_e.insert(0, prefill["url"])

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
            status.configure(text=t("logo_ok"), text_color=BASIL)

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

        ctk.CTkButton(icon_row, text=t("load_icon"), fg_color=COLOR_BORDER, hover_color=COLOR_CARD, text_color=COLOR_TEXT, command=load_img).pack(side="right")
        ctk.CTkButton(win, text=t("save"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=44, width=480, command=save).pack(pady=(18, 12))

    # ------------------------------------------------------ Help: lost Authenticator, lost password, restore from a backup
    def main_button(self, parent, text, command):
        return ctk.CTkButton(parent, text=text, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                             width=320, height=42, command=command)

    def link_button(self, parent, text, command):
        return ctk.CTkButton(parent, text=text, fg_color="transparent", hover=False, height=24, text_color=COLOR_TEXT_SECONDARY,
                             command=command)

    def help_button(self):
        """Top left of the first screens. Without a vault there is only one thing to help with: the backup."""
        ctk.CTkButton(self, text=t("help"), image=settings_icon("help"), width=104, height=36, fg_color=COLOR_CARD, text_color=COLOR_TEXT,
                      command=self.show_help if vt.vault_path().exists() else self.show_restore).place(x=20, y=20)

    def _help_page(self, title, text=""):
        """An empty page of the Help window, which opens if it is not there yet. Fill it, then call _help_fit()."""
        if self._help_win is None or not self._help_win.winfo_exists():
            win = self._help_win = ctk.CTkToplevel(self)
            win.title(t("help"))
            win.configure(fg_color=COLOR_BG)
            win.resizable(False, False)
            win.transient(self)
            win.after(100, lambda: win.winfo_exists() and win.grab_set())
            win.protocol("WM_DELETE_WINDOW", self.close_help)
        self.clear(self._help_win)
        f = self._help_body = ctk.CTkFrame(self._help_win, fg_color="transparent")
        f.pack(padx=30, pady=24)
        ctk.CTkLabel(f, text=title, font=TITLE, text_color=COLOR_TEXT, wraplength=400).pack(pady=(0, 8))
        if self.source and title != t("restore_title"):
            ctk.CTkLabel(f, text=t("restore_file", f=self.source_name), text_color=COLOR_TEXT, wraplength=400).pack(pady=(0, 6))
        if text:
            ctk.CTkLabel(f, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=400).pack(pady=(0, 10))
        return f

    def _help_fit(self):
        """The window takes the size of its page, in the middle of NSS."""
        win = self._help_win
        win.update_idletasks()
        k = win._get_window_scaling()
        w, h = self._help_body.winfo_reqwidth() + 60 * k, self._help_body.winfo_reqheight() + 48 * k
        x, y = self.winfo_rootx() + int(self.winfo_width() - w) // 2, self.winfo_rooty() + int(self.winfo_height() - h) // 2
        win.geometry(f"{math.ceil(w / k)}x{math.ceil(h / k)}+{max(x, 0)}+{max(y, 0)}")

    def close_help(self, keep=False):
        """keep=True: the backup being restored is still needed (the new password comes next)."""
        win, self._help_win = self._help_win, None
        if win is not None and win.winfo_exists():
            win.destroy()
        if not keep and self.source:
            self.source = None
            vt.drop_stage()

    def show_help(self):
        f = self._help_page(t("help_title"))
        for icon, title, need, command in (("password", "forgot_pw", "forgot_need", self.show_forgot),
                                           ("authenticator", "lost_auth", "auth_need", self.show_lost_auth),
                                           ("backup", "restore_title", "restore_need", self.show_restore)):
            b = ctk.CTkButton(f, text=t(title) + "\n" + t("need", x=t(need)), image=settings_icon(icon), anchor="w", width=400, height=68,
                              fg_color=COLOR_CARD, text_color=COLOR_TEXT, border_width=1, corner_radius=8, font=(UI, 13),
                              border_color=COLOR_PRIMARY_TEXT if icon == "backup" else COLOR_BORDER, command=command)
            b._text_label.configure(justify="left", wraplength=int(320 * self._get_window_scaling()))
            b.title = t(title)                                    # for tests
            b.pack(pady=5)
        self.link_button(f, t("close"), self.close_help).pack(pady=(10, 0))
        self._help_fit()

    def _help_back(self, f):
        """Back: from a page about the backup to the restore page, otherwise to the list."""
        self.link_button(f, t("back"), self.show_restore if self.source else self.show_help).pack(pady=(4, 0))
        self._help_fit()

    def show_lost_auth(self):
        f = self._help_page(t("lost_auth"), t("auth_text"))
        self.hp_ent = self.field(f, t("master_pw"), secret=True)
        self.hc_ent = self.field(f, t("recovery_ph"))
        go = lambda *_: self.login(True, (self.hp_ent, self.hc_ent))
        self.hp_ent.bind("<Return>", go)
        self.hc_ent.bind("<Return>", go)
        self.main_button(f, t("continue"), go).pack(pady=(12, 8))
        self._help_back(f)

    def show_restore(self):
        """Like a new installation that starts from a backup. Nothing is replaced until the backup has really been opened."""
        f = self._help_page(t("restore_title"), t("restore_text"))
        ctk.CTkLabel(f, text=t("need", x=t("restore_need")), text_color=COLOR_TEXT, wraplength=400).pack(pady=(0, 6))
        ctk.CTkButton(f, text=t("restore_file", f=self.source_name) if self.source else t("restore_pick"), fg_color=COLOR_CARD, text_color=COLOR_TEXT,
                      border_width=1, border_color=COLOR_PRIMARY_TEXT, width=320, height=42, command=self.pick_backup).pack(pady=8)
        if self.source:
            self.hp_ent = self.field(f, t("restore_pw"), secret=True)
            self.hc_ent = CodeBoxes(f, on_enter=lambda: go())
            self.hc_ent.pack(pady=8)
            go = lambda *_: self.login(False, (self.hp_ent, self.hc_ent))
            self.hp_ent.bind("<Return>", go)
            self.main_button(f, t("restore_go"), go).pack(pady=(12, 8))
            self.link_button(f, t("restore_forgot"), self.show_forgot).pack()
            self.link_button(f, t("restore_lost"), self.show_lost_auth).pack()
        if vt.vault_path().exists() and not self.vault:
            self.link_button(f, t("back"), lambda: (self.close_help(), self.show_help())).pack(pady=(4, 0))
        else:
            self.link_button(f, t("close"), self.close_help).pack(pady=(4, 0))
        self._help_fit()

    def pick_backup(self):
        path = filedialog.askopenfilename(parent=self._help_win, title=t("restore_pick"), filetypes=[("NSS backup", "*.json"), ("*", "*.*")])
        if not path:
            return
        try:
            self.source = vt.stage_backup(Path(path).read_text("utf-8"))
        except vt.VaultError as e:
            return messagebox.showerror(t("error"), t("err_" + str(e)))
        except (OSError, UnicodeDecodeError):
            return messagebox.showerror(t("error"), t("file_read_err"))
        self.source_name = Path(path).name
        self.show_restore()

    def _put_in_place(self, v):
        """The backup was opened: now it becomes the vault. True if there is nothing to do or it worked."""
        if not self.source:
            return True
        try:
            v.put_in_place()
        except OSError as e:
            self.close_help()
            messagebox.showerror(t("error"), t("save_failed", e=e))
            return False
        self.source = None
        self.close_menu()
        text = t("restore_done")
        if self.backup_path():                                    # that file can be newer than the restored one: never write over it
            settings.save(backup_path="")
            text += "\n\n" + t("restore_backup_off")
        messagebox.showinfo(t("restore_title"), text)
        return True

    def show_forgot(self):
        f = self._help_page(t("forgot_title"))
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
            self._help_fit()
        ctk.CTkCheckBox(f, text=t("forgot_both"), variable=both, text_color=COLOR_TEXT, fg_color=COLOR_PRIMARY,
                        command=toggle).pack(pady=8)
        self.main_button(f, t("continue"), self.forgot_go).pack(pady=(12, 8))
        self._help_back(f)

    def forgot_go(self):
        wait = self.locked_until - time.time()
        if wait > 0:
            return messagebox.showwarning(t("wait_title"), t("wait_msg", s=int(wait) + 1))
        try:
            try:
                v = vt.Vault.open_with_code(self.source or vt.vault_path(), self.r1_ent.get())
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
        two = self.f_both.get()
        self.close_help(keep=True)
        self.show_new_password(v, two)

    def show_new_password(self, v, two):
        self.rerender = None
        self.close_menu()
        f = self.center(lang=False)
        ctk.CTkLabel(f, text=t("newpw_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(0, 6))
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
            if not self._put_in_place(v):
                return self.show_login() if vt.vault_path().exists() else self.show_setup()
            self.vault, self.last_activity = v, time.time()
            codes, v.new_codes = v.new_codes, None
            if not codes:
                messagebox.showinfo(t("newpw_title"), t("newpw_done2" if two else "newpw_done", n=left))
            self.main_ui()
            if codes:                                    # a vault of NSS 1.1: every old code was replaced
                self.backup_now()                        # the backup file must not keep the old recovery codes
                self.show_codes(codes, t("codes_new_title"), t("migr_text"))
        ctk.CTkButton(f, text=t("save"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, width=320, height=42,
                      command=save).pack(pady=(16, 8))

    # ------------------------------------------------------ codes, password, reset
    def show_codes(self, codes, title, text):
        """Shows recovery codes once, with a copy button and an "I've saved them" check."""
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry("520x640")
        win.configure(fg_color=COLOR_BG)
        win.transient(self)
        win.after(100, win.grab_set)
        win.protocol("WM_DELETE_WINDOW", lambda: None)            # they cannot be skipped
        ctk.CTkLabel(win, text=title, font=TITLE, text_color=COLOR_TEXT).pack(pady=(20, 6))
        ctk.CTkLabel(win, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=420, justify="center").pack(padx=20)
        tb = ctk.CTkTextbox(win, width=400, height=200, font=("Consolas", 16), fg_color=COLOR_CARD, text_color=COLOR_TEXT)
        tb.insert("1.0", "\n".join(codes))
        tb.configure(state="disabled")
        tb.pack(pady=12)
        copy_btn = ctk.CTkButton(win, text=t("copy"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT,
                                 command=lambda: (self.to_clipboard("\n".join(codes)), copy_btn.configure(text=t("copied"))))
        copy_btn.pack()
        done = ctk.CTkButton(win, text=t("done"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=40, state="disabled",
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
        ctk.CTkLabel(win, text=title, font=TITLE, text_color=COLOR_TEXT).pack(pady=(20, 6))
        if text:
            ctk.CTkLabel(win, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=380).pack(padx=20)
        cur = self.field(win, t("cur_pw"), secret=True)
        fields = [self.field(win, label, secret=True) for label in extra]
        err = ctk.CTkLabel(win, text="", text_color=COLOR_PRIMARY_TEXT)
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
        ctk.CTkButton(win, text=action or t("confirm"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=40, width=300,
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

    RESET_KEYS = ("lang", "theme", "autolock", "leave_lock", "backup_path", "browser")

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
        self.browser_off()
        i18n.init()
        self.theme, self.autolock, self.leave_lock = themes.DEFAULT, "5", "never"
        self._apply_theme()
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
            self.browser_off()
            path = vt.vault_path()
            for f in (path, path.with_suffix(".bak"), path.with_suffix(".tmp"), *vt.copies_put_aside(), path.with_name("settings.json")):
                try:
                    f.unlink()
                except FileNotFoundError:
                    pass
                except OSError as e:
                    return messagebox.showerror(t("error"), str(e))
            self.vault = None
            i18n.init()
            self.theme, self.autolock, self.leave_lock = themes.DEFAULT, "5", "never"
            self._apply_theme()
            self.close_menu()
            messagebox.showinfo(t("st_wipe"), t("wipe_done"))
            self.show_setup()
        btn = ctk.CTkButton(win, text=t("wipe_go"), fg_color="#8E1B1B", hover_color="#D32F2F", text_color="#FFFFFF", state="disabled", width=260, command=go)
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
