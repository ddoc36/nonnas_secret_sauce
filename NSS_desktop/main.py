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
import secrets
import shutil
import sys
import threading
import time
import webbrowser
from pathlib import Path
from tkinter import Label, TclError, Toplevel, filedialog, messagebox

import customtkinter as ctk
import qrcode
from PIL import Image, ImageTk, ImageDraw, ImageFont

import gdrive
import i18n
import look
import motion
import news
import printer
import settings
import support
import sync
import unlock_tk
import vault as vt
from browser_link import CODE_SECONDS, BrowserLink, browsers_here, open_browser, register, unregister
from drive_sync import DriveSync
from eggs_tk import Eggs
from i18n import LANGUAGES, t
from look import asset
from sauce_tk import SauceRise
from sitematch import registrable
from tiles_tk import Tiles

# --- LOOK: the colors come from look.py
COLOR_PRIMARY, COLOR_PRIMARY_HOVER, COLOR_ON_PRIMARY, COLOR_PRIMARY_TEXT = look.RED, look.RED_HOVER, "#FFFFFF", look.RED_TEXT
COLOR_BG, COLOR_SIDEBAR, COLOR_CARD, COLOR_INPUT, COLOR_BORDER = look.BG, look.BAR, look.CARD, look.INPUT, look.BORDER
COLOR_TEXT, COLOR_TEXT_SECONDARY, OK, OK_TEXT = look.TEXT, look.TEXT2, look.GREEN, look.GREEN_TEXT
UI = "Onest"
TITLE = (UI, 24, "bold")

LEAVE = ("never", "now", "30")                               # lock when the window is minimized: never, at once, after 30 s
AUTOLOCK = {"1": 60, "5": 300, "10": 600, "15": 900, "30": 1800, "off": 0}   # key -> seconds of inactivity (off: never, after a warning)
CLIPBOARD_SECONDS = 30
COOK_MIN_SECONDS = 1.2            # the "cooking" screen stays at least this long, so it never just flashes
REPO = "https://github.com/ddoc36/nonnas_secret_sauce"
APP_VERSION = "2.1.1"
DISHES = ["sugo", "pesto", "carbonara", "amatriciana", "gricia", "ragu", "lasagne", "tiramisu", "panzerotto", "focaccia"]   # the recipe card
MAREA_SECONDS = .7                 # after unlocking, the time the sauce takes to cover the window
RISE_SECONDS = 10                  # the sauce rises during the last 10 seconds before the auto-lock
PANEL_WIDTH = 320                  # the details of the chosen account, on the right
FORM_X = 34                        # the left and right margin of everything in the window of an account

for f in ("Onest-Regular", "Onest-Bold"):
    ctk.FontManager.load_font(str(asset(f"fonts/{f}.ttf")))
_theme = ctk.ThemeManager.theme                              # what customtkinter uses when a widget is given no color
_theme["CTkFont"]["family"] = UI


def paint(name):
    """The colors of the light or the dark theme. What is already on screen has to be drawn again."""
    global COLOR_BG, COLOR_SIDEBAR, COLOR_CARD, COLOR_INPUT, COLOR_BORDER, COLOR_TEXT, COLOR_TEXT_SECONDARY, OK_TEXT, COLOR_PRIMARY_TEXT
    look.set_theme(name)
    COLOR_BG, COLOR_SIDEBAR, COLOR_CARD, COLOR_INPUT, COLOR_BORDER = look.BG, look.BAR, look.CARD, look.INPUT, look.BORDER
    COLOR_TEXT, COLOR_TEXT_SECONDARY, OK_TEXT, COLOR_PRIMARY_TEXT = look.TEXT, look.TEXT2, look.GREEN_TEXT, look.RED_TEXT
    ctk.set_appearance_mode("light" if name == "light" else "dark")
    _theme["CTkScrollbar"].update(button_color=COLOR_BORDER, button_hover_color=COLOR_TEXT_SECONDARY)
    _theme["CTkButton"].update(hover_color=COLOR_BORDER, corner_radius=12)
    _theme["CTkCheckBox"].update(hover_color=COLOR_PRIMARY_HOVER, checkmark_color=COLOR_ON_PRIMARY, border_color=COLOR_TEXT_SECONDARY)
    _theme["CTkRadioButton"].update(border_color=COLOR_TEXT_SECONDARY)
    _theme["CTkSwitch"].update(fg_color=COLOR_BORDER)
    _theme["CTkEntry"].update(fg_color=COLOR_INPUT, border_color=COLOR_BORDER, text_color=COLOR_TEXT, placeholder_text_color=COLOR_TEXT_SECONDARY)
    _theme["DropdownMenu"].update(fg_color=COLOR_CARD, hover_color=COLOR_BORDER, text_color=COLOR_TEXT)


paint(settings.get("theme"))

EXTENSION_DIR = asset("").parent / "browser_extension"      # what "Load unpacked" wants in the browser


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


def settings_icon(name, size=24, color=None):
    """Line icon in the color of the text (the same drawings as the phone app); "settings" is the ruota."""
    try:
        shape = Image.open(asset(f"icons/{name}.png")).convert("RGBA").getchannel("A")
    except OSError:
        return None
    im = Image.new("RGBA", shape.size, color or COLOR_TEXT)
    im.putalpha(shape)
    return ctk.CTkImage(im, size=(size, size))


def dish_image(dish, size):
    """The picture of a dish, for the recipe card."""
    im = Image.open(asset(f"dishes/{dish}.png")).convert("RGBA")
    im.thumbnail((size * 2, size * 2), Image.LANCZOS)
    return ctk.CTkImage(im, size=(round(size * im.width / max(im.size)), round(size * im.height / max(im.size))))


def guide_url():
    """The guide on GitHub, in the language of NSS."""
    return REPO + ("/blob/main/README.it.md" if i18n.get_lang() == "it" else "#readme")


def set_window_icon(win):
    """The NSS logo in the title bar and in the taskbar, instead of the one of customtkinter or Tk."""
    try:
        if os.name == "nt":
            if isinstance(win, ctk.CTkToplevel):
                # The default set by the main window is already its icon. Loading it again for each window uses Windows resources
                # that are never given back: after a couple of hundred windows NSS closed by itself.
                win._iconbitmap_method_called = True       # or customtkinter puts its own after 200 ms
                return
            win.iconbitmap(default=asset("icon.ico"))      # for every window from its birth: no feather of Tk while it opens
            win.iconbitmap(asset("icon.ico"))
        else:
            win.nss_icon = ImageTk.PhotoImage(Image.open(asset("logo.png")).convert("RGBA").resize((128, 128), Image.LANCZOS), master=win)
            win.iconphoto(False, win.nss_icon)
    except (TclError, OSError):
        pass


def set_icon(button, icon, name):
    """A button that is only an icon; its name appears when the mouse stops on it."""
    button.configure(text="", image=settings_icon(icon, 20, COLOR_TEXT_SECONDARY))
    if not hasattr(button, "tip"):
        tip = {"win": None, "job": None}

        def hide(_ev=None):
            if tip["job"]:
                button.after_cancel(tip["job"])
            if tip["win"]:
                tip["win"].destroy()
            tip["win"] = tip["job"] = None

        def show():
            hide()
            w = tip["win"] = Toplevel(button)
            w.overrideredirect(True)
            w.attributes("-topmost", True)
            Label(w, text=button.tip, font=(UI, 10), bg=COLOR_BORDER, fg=COLOR_TEXT, padx=8, pady=4).pack()
            w.update_idletasks()
            w.geometry(f"+{button.winfo_rootx() + (button.winfo_width() - w.winfo_reqwidth()) // 2}+{button.winfo_rooty() + button.winfo_height() + 4}")

        def wait(_ev):
            hide()
            tip["job"] = button.after(500, show)
        button.bind("<Enter>", wait, add="+")
        for event in ("<Leave>", "<ButtonPress>", "<Destroy>"):
            button.bind(event, hide, add="+")
    button.tip = name


def work_area(win):
    """Left, top, right and bottom of the free part of the screen where this window is (on Windows without the taskbar)."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class Info(ctypes.Structure):
                _fields_ = [("size", wintypes.DWORD), ("screen", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
            u32, info = ctypes.WinDLL("user32"), Info(size=ctypes.sizeof(Info))
            u32.MonitorFromWindow.argtypes, u32.MonitorFromWindow.restype = [wintypes.HWND, wintypes.DWORD], wintypes.HMONITOR
            u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(Info)]
            if u32.GetMonitorInfoW(u32.MonitorFromWindow(win.winfo_id(), 2), ctypes.byref(info)):      # 2: the nearest screen
                return info.work.left, info.work.top, info.work.right, info.work.bottom
        except (OSError, AttributeError):
            pass
    return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight() - 48


class Window(ctk.CTkToplevel):
    """Every window that opens above NSS."""

    def __init__(self, app, title, size=None):
        super().__init__(app)
        set_window_icon(self)                              # at once: customtkinter puts its own icon after 200 ms if there is none
        self.title(title)
        if size:
            self._place(app, *map(int, size.split("x")))
        self.configure(fg_color=COLOR_BG)
        self.transient(app)
        self.after(100, self._grab)

    def _place(self, app, width, height):
        """In the middle of NSS, and always whole on the screen: the buttons at the bottom must be in reach."""
        k, title = self._get_window_scaling(), 40
        left, top, right, bottom = work_area(app)
        height = min(height, int((bottom - top) / k) - title)
        w, h = round(width * k), round((height + title) * k)
        x = app.winfo_rootx() + (app.winfo_width() - w) // 2
        y = app.winfo_rooty() + (app.winfo_height() - h) // 2
        self.geometry(f"{width}x{height}+{max(left, min(x, right - w))}+{max(top, min(y, bottom - h))}")

    def _grab(self):
        try:
            if self.winfo_exists():
                self.grab_set()
        except TclError:                                   # closed or hidden in the meantime
            pass


class CookingScreen(ctk.CTkFrame):
    """Full-window overlay shown while the vault unlocks: a pot and a ladle stirring the sauce.

    Like the sauce-pot screen of the phone app.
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
                                    bg=COLOR_BG, highlightthickness=0)
        self.canvas.pack()
        ctk.CTkLabel(box, text=t("cook_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(10, 0))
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
            shade = look.mix(COLOR_BG, COLOR_TEXT_SECONDARY, .8 * (1 - ph) * min(1, ph * 6))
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
                             text_color=COLOR_TEXT, fg_color=COLOR_INPUT, border_color=COLOR_BORDER, border_width=1, corner_radius=14)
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
        self.minsize(560, 520)
        self.configure(fg_color=COLOR_BG)
        if os.name == "nt" and not getattr(sys, "frozen", False):
            try:                                           # started with Python: its own button in the taskbar, not the one of Python
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("app.nss.vault")
            except (AttributeError, OSError):
                pass
        set_window_icon(self)
        self.after(250, lambda: set_window_icon(self))     # customtkinter puts its own right after startup

        self.vault = None
        self.rerender = None                               # redraws the current screen after a language change
        self.fails = 0                                     # failed login attempts
        self._busy = False                                 # True while the vault is unlocking (cooking screen)
        self._menu = None                                  # the settings page while it is open
        self.selected = None                               # id of the account whose details are shown
        self._sizes = None                                 # {id: size of its tile}: decided when the vault opens, so tiles do not move under the mouse
        self.locked_until = 0.0
        self.autolock = settings.get("autolock") if settings.get("autolock") in AUTOLOCK else "5"
        self.leave_lock = settings.get("leave_lock") if settings.get("leave_lock") in LEAVE else "never"
        self._away_at, self._away_job = 0.0, None
        self.bind("<Unmap>", self._on_unmap, add="+")             # "Lock when I minimize NSS"
        self.bind("<Map>", self._on_map, add="+")
        self.last_activity = time.time()
        self._toast = self._toast_job = None
        self._last_copied = None
        self._copied, self._copy_job = None, None          # (id, until when) of the password just copied: its button counts the seconds
        self._fresh, self._taps, self._tapped = False, 0, 0.0                  # just unlocked: the tiles come in one after the other; Nonna's tip of this time
        self._rise = None                                  # the rising sauce while it is on screen
        self._logo_lbl = None                              # the big logo of the login screen (the pot that can boil)
        self.eggs = Eggs(self, dish_image, DISHES, dict(card=COLOR_CARD, text=COLOR_TEXT, text2=COLOR_TEXT_SECONDARY, primary=COLOR_PRIMARY, ui=UI))
        for ev in ("<Motion>", "<Key>", "<Button>"):
            self.bind_all(ev, self._touch, add="+")
        self.after(1000, self._check_idle)
        self.link = BrowserLink(lambda: self.vault, lambda: self.vault.save(), self._browser_show, self._browser_event)
        self._browser_win = None
        self._for_browser = False                          # True: this login was asked for by the browser, go back to it after
        if settings.get("browser") is True:
            self.browser_on(quiet=True)
        self._browser_poll()
        self.drive = DriveSync(lambda: self.vault, self._drive_event, lambda: time.time() - self.last_activity,
                               lambda: settings.get("drive_auto") is not False)
        self._new_drive = None                             # a Google account just connected, waiting for the vault it restores
        self._drive_poll()
        self.source = None                                 # the backup being restored (a copy, see vault.stage_backup), or None
        self.source_name = ""
        self._help_win = None
        self._printing = False
        self._news_busy, self._news_hidden, self._news_box = False, False, None      # the notice of a new version
        self._pay_box, self._pay_open = None, False        # the weekly "Offer a pack of pasta"
        self._news_poll()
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
            self.after(20, self.used, a[2]["id"], True)    # after the answer has gone: the browser does not wait for the disk
        elif kind == "saved":
            self.refresh()
            self.drive.soon()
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
        win = Window(self, host, "440x520")
        ctk.CTkLabel(win, text=host, font=TITLE, text_color=COLOR_TEXT).pack(anchor="w", padx=28, pady=(26, 14))
        ctk.CTkButton(win, text=t("br_new_account"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=42,
                      command=lambda: (win.destroy(), self.entry_dialog(prefill={"site": name, "url": host}))).pack(fill="x", padx=28)
        ctk.CTkLabel(win, text=t("br_link_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=384, justify="left").pack(anchor="w", padx=28, pady=(20, 6))
        box = ctk.CTkScrollableFrame(win, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        def link(e):
            e["url"] = host
            if self.persist():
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
        win = Window(self, t("br_title"), "500x680")
        ctk.CTkLabel(win, text=t("br_title"), font=TITLE, text_color=COLOR_TEXT).pack(anchor="w", padx=30, pady=(24, 6))
        ctk.CTkLabel(win, text=t("br_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=440, justify="left").pack(anchor="w", padx=30)
        switch = ctk.CTkSwitch(win, text=t("br_switch"), text_color=COLOR_TEXT, progress_color=OK, font=(UI, 14, "bold"))
        switch.pack(anchor="w", padx=30, pady=16)
        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=30, pady=(0, 20))
        state = {"job": None}

        def heading(title, text):
            ctk.CTkLabel(body, text=title, text_color=COLOR_TEXT, font=(UI, 18, "bold"), wraplength=440, justify="left").pack(anchor="w", pady=(4, 0))
            ctk.CTkLabel(body, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=440, justify="left").pack(anchor="w", pady=(2, 10))

        def step(n, title, text, copy=None):
            r = ctk.CTkFrame(body, fg_color=COLOR_CARD, corner_radius=12)
            r.pack(fill="x", pady=(0, 8))
            ctk.CTkLabel(r, text=str(n), width=28, height=28, corner_radius=14, fg_color=COLOR_BORDER, text_color=COLOR_TEXT,
                         font=(UI, 14, "bold")).pack(side="left", anchor="n", padx=(12, 0), pady=12)
            if copy:
                c = ctk.CTkButton(r, text=t("copy"), width=84, height=34, fg_color=COLOR_BORDER, hover_color=COLOR_BG, text_color=COLOR_TEXT)
                c.configure(command=lambda: (self.to_clipboard(copy, wipe=False), c.configure(text=t("br_copied"))))
                c.pack(side="right", padx=12)
            x = ctk.CTkFrame(r, fg_color="transparent")
            x.pack(side="left", fill="x", expand=True, padx=12, pady=10)
            wide = 280 if copy else 370
            ctk.CTkLabel(x, text=title, text_color=COLOR_TEXT, font=(UI, 14, "bold"), wraplength=wide, justify="left").pack(anchor="w")
            ctk.CTkLabel(x, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=wide, justify="left").pack(anchor="w")

        def buttons(back, text=None, command=None):
            r = ctk.CTkFrame(body, fg_color="transparent")
            r.pack(fill="x", pady=(8, 0))
            if text:
                ctk.CTkButton(r, text=text, height=40, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                              command=command).pack(side="right")
            ctk.CTkButton(r, text=t("br_back_btn"), width=90, height=40, fg_color=COLOR_CARD, hover_color=COLOR_BORDER, text_color=COLOR_TEXT,
                          command=back).pack(side="right", padx=8)

        def aside(on):
            """While you work in the browser this window stays above it, in the corner away from the buttons to press."""
            win.attributes("-topmost", on)
            if on:
                w, h = win.winfo_width(), win.winfo_height()
                win.geometry(f"+{max(0, win.winfo_screenwidth() - w - 24)}+{max(0, win.winfo_screenheight() - h - 90)}")

        def clear():
            if state["job"]:
                win.after_cancel(state["job"])
                state["job"] = None
            for w in body.winfo_children():
                w.destroy()

        def choose():
            """1. which browser"""
            clear()
            aside(False)
            self.link.cancel_code()
            heading(t("br_which"), t("br_which_text"))
            for name, page, command in browsers_here():
                ctk.CTkButton(body, text=name if command is None else f'{name}   ·   {t("br_here")}', anchor="w", height=52, corner_radius=12, fg_color=COLOR_CARD,
                              hover_color=COLOR_BORDER, text_color=COLOR_TEXT, font=(UI, 14, "bold"),
                              command=lambda n=name, p=page, c=command: install(n, p, c)).pack(fill="x", pady=(0, 8))
            if self.link.browsers():
                buttons(draw)

        def install(name, page, command, start=True):
            """2. NSS opens the browser and says what to press there"""
            clear()
            if start:
                self.to_clipboard(page, wipe=False)
                if command:
                    open_browser(command)
                aside(True)
            heading(t("br_add_to", b=name), t("br_add_text" if command else "br_add_text_closed", b=name))
            step(1, t("br_s1"), t("br_s1_text", p=page), copy=page)
            step(2, t("br_s2"), t("br_s2_text"))
            step(3, t("br_s3"), t("br_s3_text"), copy=str(EXTENSION_DIR))
            buttons(choose, t("br_next"), lambda: pair(name, page, command))

        def pair(name, page, command):
            """3. the code; when the browser sends it, _browser_event draws the last page"""
            clear()
            heading(t("br_pair", b=name), t("br_pair_text"))
            code = self.link.new_code()
            ctk.CTkLabel(body, text=f"{code[:3]} {code[3:]}", font=("Consolas", 40, "bold"), text_color=COLOR_TEXT).pack(anchor="w", pady=(4, 8))
            ctk.CTkLabel(body, text=t("br_wait"), text_color=COLOR_TEXT_SECONDARY, wraplength=440, justify="left").pack(anchor="w")
            buttons(lambda: install(name, page, command, start=False))
            state["job"] = win.after(CODE_SECONDS * 1000, lambda: pair(name, page, command))        # a fresh code when this one expires

        def draw(connected=None):
            clear()
            aside(False)
            on, known = self.link.listener is not None, self.link.browsers()
            switch.select() if on else switch.deselect()
            if not on:
                return
            if connected:
                ctk.CTkLabel(body, text=t("br_connected", b=connected), text_color=OK_TEXT, font=(UI, 14, "bold"), wraplength=440,
                             justify="left").pack(anchor="w", pady=4)
            if not known:
                return choose()
            self.link.cancel_code()
            for b in known:
                r = ctk.CTkFrame(body, fg_color=COLOR_CARD, corner_radius=8)
                r.pack(fill="x", pady=4)
                ctk.CTkLabel(r, text=b["name"], text_color=COLOR_TEXT, font=(UI, 14)).pack(side="left", padx=14, pady=10)
                ctk.CTkButton(r, text=t("br_disconnect"), width=100, height=30, fg_color="transparent", hover_color=COLOR_BORDER,
                              text_color=COLOR_PRIMARY_TEXT, command=lambda i=b["id"]: disconnect(i)).pack(side="right", padx=10)
            ctk.CTkButton(body, text=t("br_connect"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, height=38, command=choose).pack(anchor="w", pady=10)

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

    # ------------------------------------------------------------ Google Drive
    def _drive_poll(self):
        self.drive.tick()
        self.after(500, self._drive_poll)

    def _drive_event(self, changed):
        """The sync has news: accounts that arrived from another device, or just another state."""
        if not self.vault or self._busy or self.rerender != self.main_ui:
            return
        if changed:
            self.refresh()
        self._sub_title()
        self._redraw_menu()

    def drive_text(self):
        """How the sync is going, in words."""
        s = self.drive.status
        if s != "ok":
            return t({"off": "gd_working", "other_vault": "gd_other"}.get(s, "gd_" + s))
        n = int((time.time() - self.drive.last_ok) / 60)
        return t("gd_ok_min", n=n) if n else t("gd_ok")

    def drive_sign_in(self, then):
        """Google's page opens in the browser; a small window waits, and then(info) runs with {"token", "account"}."""
        if not gdrive.client():
            return messagebox.showinfo(t("gd_title"), t("gd_err_setup"))
        win = Window(self, t("gd_title"), "440x250")
        ctk.CTkLabel(win, text=t("gd_wait_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(28, 8))
        ctk.CTkLabel(win, text=t("gd_wait_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=370).pack(padx=24)
        box, state = {}, {"stop": False}

        def cancel():
            state["stop"] = True
            win.destroy()
        ctk.CTkButton(win, text=t("cancel"), fg_color=COLOR_BORDER, text_color=COLOR_TEXT, height=42, width=200, command=cancel).pack(pady=22)
        win.protocol("WM_DELETE_WINDOW", cancel)
        page = t("gd_page")

        def work():
            try:
                token = gdrive.sign_in(page, lambda: state["stop"])
                box["out"] = {"token": token, "account": gdrive.Drive(token).account()}
            except gdrive.DriveError as e:
                box["error"] = e.kind
            except Exception:                                    # no browser, for example
                box["error"] = "server"
        threading.Thread(target=work, daemon=True).start()

        def wait():
            if state["stop"]:
                return
            if not win.winfo_exists():                           # NSS locked itself: the answer is not wanted any more
                state["stop"] = True
                return
            if not box:
                return self.after(150, wait)
            win.destroy()
            self.last_activity = time.time()
            self._browser_show()
            self._for_browser = False                            # it was us, not the extension: after the login NSS stays in front
            if "out" in box:
                then(box["out"])
            elif box["error"] != "cancelled":
                messagebox.showerror(t("gd_title"), t("gd_err_" + ("server" if box["error"] == "gone" else box["error"])))
        wait()
        self._gd_win = win                                       # for tests

    def drive_connect(self, after=None):
        """after(): what to show once it is connected (first run)."""
        def then(info):
            if not self.vault:
                return
            self.vault.data["drive"] = info
            self.drive.reset()
            if after:
                after()
            if self.persist():
                self.toast(t("gd_connected"))
            self._redraw_menu()
        self.drive_sign_in(then)

    def drive_disconnect(self):
        win = Window(self, t("gd_title"), "460x330")
        ctk.CTkLabel(win, text=t("gd_bye_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(26, 8))
        ctk.CTkLabel(win, text=t("gd_bye_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=390).pack(padx=24)

        def go(delete):
            win.destroy()
            try:
                thread, result = self.drive.disconnect(delete)
            except OSError as e:
                return messagebox.showerror(t("error"), t("save_failed", e=e))
            self._redraw_menu()
            self._sub_title()

            def done():
                if thread.is_alive():
                    return self.after(150, done)
                self.toast(t("gd_bye_done"))
                if delete and not result.get("ok"):
                    messagebox.showwarning(t("gd_title"), t("gd_bye_fail"))
            done()
        for text, delete, color in ((t("gd_disconnect"), False, COLOR_PRIMARY), (t("gd_bye_delete"), True, COLOR_BORDER)):
            ctk.CTkButton(win, text=text, height=42, width=320, fg_color=color, text_color=COLOR_TEXT,
                          command=lambda d=delete: go(d)).pack(pady=(16 if not delete else 8, 0))
        self.link_button(win, t("cancel"), win.destroy).pack(pady=10)
        self._bye_win = (win, go)                                # for tests

    def drive_join(self):
        """The file on Drive belongs to the vault of another device: its password and its Authenticator open it."""
        win = Window(self, t("gd_title"), "460x440")
        ctk.CTkLabel(win, text=t("gd_join_title"), font=TITLE, text_color=COLOR_TEXT, wraplength=400).pack(pady=(24, 8))
        ctk.CTkLabel(win, text=t("gd_join_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=390).pack(padx=24)
        pw = self.field(win, t("master_pw"), secret=True)
        code = CodeBoxes(win, on_enter=lambda: go())
        code.pack(pady=8)
        err = ctk.CTkLabel(win, text="", text_color=COLOR_PRIMARY_TEXT)
        err.pack()

        def go(*_):
            wait = self.locked_until - time.time()
            if wait > 0:
                return err.configure(text=t("wait_msg", s=int(wait) + 1))
            try:
                ok = self.drive.join(pw.get(), code.get())
            except vt.BadCredentials:
                ok = False
            except vt.VaultError as e:
                return err.configure(text=t("err_" + str(e)))
            except OSError as e:
                return err.configure(text=t("save_failed", e=e))
            if not ok:
                self.fails += 1
                self.locked_until = time.time() + min(2 ** self.fails, 60)
                return err.configure(text=t("invalid_creds"))
            self.fails, self._sizes = 0, None
            win.destroy()
            self.refresh()
            self._redraw_menu()
            self.toast(t("gd_joined"))
        pw.bind("<Return>", go)
        self.main_button(win, t("gd_open"), go).pack(pady=(4, 8))
        self._join_win = (win, pw, code, go)                     # for tests

    def restore_from_drive(self, first=False):
        """The restore page (first: the page of the first run), with the file taken from Google Drive. If it opens, this computer
        stays connected."""
        def failed(show, title, text):
            if first:
                self.setup_find()
            show(title, text)

        def then(info):
            box = {}
            if first:
                self._drop_source()
                self.heading(self.setup_page(1, 2), t("find_wait"))

            def work():
                try:
                    d = gdrive.Drive(info["token"])
                    f = d.find()
                    box["out"] = d.read(f["id"]) if f else ""
                except gdrive.DriveError as e:
                    box["error"] = e.kind
                except Exception:                                # never leave the page waiting
                    box["error"] = "server"
            threading.Thread(target=work, daemon=True).start()

            def wait():
                if not box:
                    return self.after(100, wait)
                if "error" in box:
                    return failed(messagebox.showerror, t("gd_title"), t("gd_err_" + {"offline": "offline", "auth": "auth"}.get(box["error"], "server")))
                if not box["out"] and first:
                    return self.setup_none()
                if not box["out"]:
                    return messagebox.showinfo(t("gd_title"), t("gd_none"))
                try:
                    self.source = vt.stage_backup(box["out"])
                except vt.VaultError as e:
                    return failed(messagebox.showerror, t("error"), t("err_" + str(e)))
                except OSError:
                    return failed(messagebox.showerror, t("error"), t("file_read_err"))
                self.source_name, self._new_drive = t("gd_title"), info
                self.setup_unlock() if first else self.show_restore()
            wait()
        self.drive_sign_in(then)

    # ------------------------------------------------------------------ helpers
    def clear(self, widget=None):
        if widget is None:
            self._toast_close()
            self._menu = None
        keep = [x.canvas for x in (getattr(self, "_rise", None), getattr(self, "_tide", None)) if x]    # the sauce stays while the screen changes under it
        for w in (widget or self).winfo_children():
            if w not in keep:
                w.destroy()

    def logo(self, size):
        try:
            img = Image.open(asset("logo.png")).convert("RGBA")
            img.thumbnail((size, size))
            return ctk.CTkImage(img, size=img.size)
        except OSError:
            return None

    def big_logo(self, parent, size):
        """The big logo of the first screens. It stands still. Returns the label or None."""
        img = self.logo(size)
        return ctk.CTkLabel(parent, image=img, text="", width=size + 16, height=size + 16) if img else None

    def center(self, lang=True):
        """Clears the window and returns a centered frame with the logo, title and language menu."""
        self.clear()
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.place(relx=0.5, rely=0.5, anchor="center")
        logo = self.big_logo(f, 170) if lang else None
        self._logo_lbl = logo
        if logo:
            logo.pack(pady=(0, 0))
        ctk.CTkLabel(f, text="NSS", font=(UI, 46, "bold"), text_color=COLOR_TEXT).pack(pady=(0, 0) if logo else (0, 4))
        ctk.CTkLabel(f, text="Nonna's Secret Sauce", font=(UI, 16),
                     text_color=COLOR_PRIMARY_TEXT).pack(pady=(0, 16) if logo else (0, 20))
        if lang:
            self.corner_buttons()
        return f

    def corner_buttons(self):
        """Language and theme in the top right corner: the same place on the unlock screen and in the home."""
        lang, theme = self.language_button(self), self.theme_button(self)
        lang.place(relx=1.0, x=-62, y=26, anchor="ne")
        theme.place(relx=1.0, x=-20, y=26, anchor="ne")
        return lang, theme

    def theme_button(self, parent):
        """The round sun and moon button: light or dark, remembered in settings.json. The browser extension follows it."""
        icon = "sun" if settings.get("theme") == "light" else "moon"
        k = 4                                              # drawn large and made small: a smooth, really round circle
        art = Image.new("RGBA", (34 * k, 34 * k), look.rgb(COLOR_PRIMARY) + (0,))
        ImageDraw.Draw(art).ellipse((0, 0, 34 * k - 1, 34 * k - 1), fill=COLOR_PRIMARY)
        shape = Image.open(asset(f"icons/{icon}.png")).convert("RGBA").getchannel("A").resize((19 * k, 19 * k), Image.LANCZOS)
        art.paste(Image.new("RGBA", shape.size, COLOR_ON_PRIMARY), (15 * k // 2, 15 * k // 2), shape)
        b = ctk.CTkLabel(parent, text="", image=ctk.CTkImage(art, size=(34, 34)), width=34, height=34, cursor="hand2")
        b.bind("<Button-1>", lambda ev: self.toggle_theme())
        b.title = "theme"                                  # for tests
        return b

    def toggle_theme(self):
        settings.save(theme="dark" if settings.get("theme") == "light" else "light")
        paint(settings.get("theme"))
        self.configure(fg_color=COLOR_BG)
        self.eggs.c.update(card=COLOR_CARD, text=COLOR_TEXT, text2=COLOR_TEXT_SECONDARY)
        self._redraw()

    def _typed(self):
        """The text boxes of the screen (not those of the windows above it), in the order they are drawn."""
        found, todo = [], list(self.winfo_children())
        while todo:
            w = todo.pop(0)
            if isinstance(w, ctk.CTkEntry):
                found.append(w)
            elif not isinstance(w, ctk.CTkToplevel):
                todo[:0] = w.winfo_children()
        return found

    def _redraw(self):
        """Draws the current screen again (theme, language) without losing what was typed on it."""
        menu = self._menu is not None
        kept = [] if self.rerender == self.main_ui else [w.get() for w in self._typed()]
        if self.rerender:
            self.rerender()
        for box, text in zip(self._typed(), kept):
            if text and not box.get():
                box.insert(0, text)
        if menu:
            self.open_menu()

    def language_button(self, parent):
        """The language: a filled circle as large as the sun and moon one. A click changes to the other language."""
        code, k = i18n.get_lang(), 4
        other = next(label for c, label in LANGUAGES.items() if c != code)
        art = Image.new("RGBA", (34 * k, 34 * k), look.rgb(COLOR_PRIMARY) + (0,))
        d = ImageDraw.Draw(art)
        d.ellipse((0, 0, 34 * k - 1, 34 * k - 1), fill=COLOR_PRIMARY)
        d.text((17 * k, 17 * k), code.upper(), anchor="mm", font=ImageFont.truetype(str(asset("fonts/Onest-Bold.ttf")), 13 * k),
               fill="#FFFFFF")
        b = ctk.CTkLabel(parent, text="", image=ctk.CTkImage(art, size=(34, 34)), width=34, height=34, cursor="hand2")
        b.bind("<Button-1>", lambda ev: self.change_language(other))
        b.title = "language"                               # for tests
        return b

    def change_language(self, name):
        i18n.set_lang(next(code for code, label in LANGUAGES.items() if label == name))
        self._redraw()

    @staticmethod
    def field(parent, placeholder, secret=False, width=320, label=None):
        """A text box. With secret=True it hides the text and has a SHOW / HIDE switch inside it. With a label, the name stays above the
        box also when it is full, and the box is as wide as the window."""
        wrap = parent
        if secret or label:
            wrap = ctk.CTkFrame(parent, fg_color="transparent")
            wrap.pack(**({"fill": "x", "padx": FORM_X, "pady": (0, 12)} if label else {"pady": 8}))
        if label:
            ctk.CTkLabel(wrap, text=label, font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, height=18, anchor="w").pack(fill="x", pady=(0, 4))
        box = ctk.CTkFrame(wrap, fg_color="transparent") if secret else wrap
        if secret:
            box.pack(fill="x")
        e = ctk.CTkEntry(box, width=width, height=42, placeholder_text=placeholder, text_color=COLOR_TEXT, fg_color=COLOR_INPUT,
                         border_color=COLOR_BORDER, border_width=1, corner_radius=14, **({"show": "•"} if secret else {}))
        e.pack(**({"fill": "x"} if label else {} if secret else {"pady": 8}))
        e.label = label or placeholder                 # handy for the tests
        if not secret:
            return e

        state = {"hidden": True}                       # we keep our own flag: CTkEntry swaps "show" while its placeholder is visible

        def toggle():
            state["hidden"] = not state["hidden"]
            e.configure(show="•" if state["hidden"] else "")
            set_icon(eye, *(("eye", t("show_pw")) if state["hidden"] else ("eye_off", t("hide_pw"))))
        eye = ctk.CTkButton(box, text="", width=36, height=30, fg_color=COLOR_INPUT, bg_color=COLOR_INPUT, hover=False,
                            text_color=COLOR_TEXT_SECONDARY, font=(UI, 13, "bold"), command=toggle)
        set_icon(eye, "eye", t("show_pw"))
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
        self._last_copied, self._copied = text, None

        def clean():
            try:
                if self.clipboard_get() == text:
                    self.clipboard_clear()
            except TclError:
                pass
        if wipe:
            self.after(CLIPBOARD_SECONDS * 1000, clean)

    def persist(self):
        try:
            self.vault.save()
        except OSError as e:
            messagebox.showerror(t("error"), t("save_failed", e=e))
            return False
        self.drive.soon()                                  # the other devices get it in a moment
        return True

    def _redraw_menu(self):
        body = getattr(self, "_menu_body", None)
        if self._menu is not None and body is not None and body.winfo_exists():
            top = body._parent_canvas.yview()[0]
            self._fill_settings(body)
            body.update_idletasks()
            body._parent_canvas.yview_moveto(top)

    # ------------------------------------------------------------------ toasts
    def toast(self, title, countdown=0):
        """Small notice at the bottom right. With countdown (seconds) it shows the clipboard timer."""
        self._toast_close()
        box = ctk.CTkFrame(self, width=320, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER,
                           corner_radius=12)
        box.place(relx=1.0, rely=1.0, x=-30, y=-30, anchor="se")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 6 if countdown else 12))
        ctk.CTkLabel(row, text="✓", width=28, height=28, corner_radius=14, fg_color=OK,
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
                                   on_gone=self._rise_gone, bg=COLOR_BG)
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
        self._last_copied = self._copied = None
        self.show_login()

    # ------------------------------------------------------------------ login
    def show_login(self):
        self.rerender = self.show_login
        self._news_hidden = self._pay_open = False         # "Later" lasts until NSS is opened again
        self.minsize(560, 520)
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
        """fields: the password and code boxes of the Help window or of the first run; without them, the ones of the login screen."""
        if self._busy:
            return
        wait = self.locked_until - time.time()
        if wait > 0:
            return messagebox.showwarning(t("wait_title"), t("wait_msg", s=int(wait) + 1))
        password, code = (x.get() for x in fields or (self.p_ent, self.c_ent))
        self._busy = True
        if self._help_win is not None and not self._help_win.winfo_exists():
            self._help_win = None                       # the screen under it changed and took it away
        if self._help_win is not None:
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
            self._busy = False
            kind, a, b = box["out"]
            if kind != "ok":
                cooking.close()
            if kind != "ok" and self._help_win is not None:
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
            first = self._first_run()
            if not self._put_in_place(a):
                return cooking.close()
            self.close_help()
            quiet = not (first or recovery or a.new_codes or self._for_browser)      # nothing to say first: straight into the app
            self.vault, self._sizes, self.selected = a, None, None
            self._fresh = not self._for_browser
            self.last_activity = time.time()
            if recovery:
                messagebox.showinfo(t("recovery_title"), t("recovery_used", n=b))
            if quiet and motion.allowed():
                self._marea()                            # drawn over the pot; the pantry is built under it at once
            cooking.close()
            if first and not a.new_codes:
                self.setup_news(t("first_done"))
            else:
                self.main_ui()
            if a.new_codes:                              # a vault of NSS 1.0 or 1.1 became the 1.2 format: new codes, shown once
                codes, a.new_codes = a.new_codes, None
                self.show_codes(codes, t("codes_new_title"), t("migr_text"))
            elif self._for_browser:                      # unlocked for the browser: step aside, so the website is in front again
                self.toast(t("br_back"))
                self.after(900, self.lower)
            self._for_browser = False
        finish()

    def _marea(self):
        """After unlocking, the tide: the sauce rises over the screen and goes down to show the pantry."""
        start = time.time()
        self._tide = SauceRise(self, progress=lambda: min(1.0, (time.time() - start) / MAREA_SECONDS), on_full=lambda: None,
                               on_gone=lambda: setattr(self, "_tide", None), bg=COLOR_BG)

    # ------------------------------------------------------------ first run: one thing at a time
    def show_setup(self):
        """The first question: a new vault, or the one that is already on another device?"""
        self.rerender = self.show_setup
        self._drop_source()
        f = self.setup_page(lang=True)
        logo = self._logo_lbl = self.big_logo(f, 130)
        if logo:
            logo.pack()
        self.heading(f, t("first_title"), t("first_ask"))
        self.tiles_row(f, ("pantry", t("first_new"), t("first_new_sub"), self.setup_password),
                       ("cloud", t("first_have"), t("first_have_sub"), self.setup_find))
        self.link_button(f, t("first_file"), lambda: self.pick_backup(first=True)).pack(pady=(18, 0))

    def _drop_source(self):
        """The backup that was about to be restored is not wanted any more."""
        self._new_drive = None
        if self.source:
            self.source = None
            vt.drop_stage()

    def setup_page(self, step=0, total=0, back=None, lang=False):
        """An empty page: Back at the top left, how far we are at the top right. Returns the frame in the middle."""
        self.clear()
        self.minsize(560, 660)                             # the page with the QR code needs it
        if not lang:
            self.rerender = None
        if back:
            ctk.CTkButton(self, text="‹  " + t("back"), width=90, height=36, fg_color="transparent", hover_color=COLOR_CARD,
                          text_color=COLOR_TEXT_SECONDARY, command=back).place(x=20, y=16)
        if lang:
            self.corner_buttons()
        if total:
            row = ctk.CTkFrame(self, fg_color="transparent")
            row.place(relx=1.0, x=-24, y=20, anchor="ne")
            for n in range(total):
                ctk.CTkFrame(row, width=26, height=5, corner_radius=3,
                             fg_color=COLOR_PRIMARY_TEXT if n < step else COLOR_BORDER).pack(side="left", padx=2)
            ctk.CTkLabel(row, text=t("step_of", n=step, m=total), text_color=COLOR_TEXT_SECONDARY).pack(side="left", padx=(8, 0))
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.place(relx=0.5, rely=0.53 if back or total else 0.5, anchor="center")
        return f

    @staticmethod
    def heading(parent, title, text="", wrap=430):
        ctk.CTkLabel(parent, text=title, font=TITLE, text_color=COLOR_TEXT, wraplength=wrap).pack(pady=(0, 6))
        if text:
            ctk.CTkLabel(parent, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=wrap).pack(pady=(0, 10))

    @staticmethod
    def tiles_row(parent, *tiles):
        """Big buttons side by side: (icon, title, what happens, command)."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(pady=(8, 0))
        for icon, title, sub, command in tiles:
            tile = ctk.CTkFrame(row, width=244, height=178, corner_radius=22, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER)
            tile.pack_propagate(False)
            tile.pack(side="left", padx=7)
            parts = (ctk.CTkLabel(tile, text="", image=settings_icon(icon, 46)),
                     ctk.CTkLabel(tile, text=title, font=(UI, 16, "bold"), text_color=COLOR_TEXT, wraplength=210),
                     ctk.CTkLabel(tile, text=sub, text_color=COLOR_TEXT_SECONDARY, wraplength=210))
            for w, pad in zip(parts, ((26, 10), (0, 2), (0, 0))):
                w.pack(pady=pad)
            for w in (tile, *parts):
                w.bind("<ButtonRelease-1>", lambda _ev, c=command: parent.after(10, c))
                w.bind("<Enter>", lambda _ev, x=tile: x.configure(border_color=COLOR_PRIMARY_TEXT))
                w.bind("<Leave>", lambda _ev, x=tile: x.configure(border_color=COLOR_BORDER))
            tile.configure(cursor="hand2")
            tile.title, tile.invoke = title, command               # for tests

    # -- the vault is already on another device
    def setup_find(self):
        self._drop_source()
        f = self.setup_page(1, 2, self.show_setup)
        self.heading(f, t("find_title"))
        self.tiles_row(f, ("cloud", t("gd_title"), t("find_drive_sub"), lambda: self.restore_from_drive(first=True)),
                       ("backup", t("find_file"), t("find_file_sub"), lambda: self.pick_backup(first=True)))

    def setup_none(self):
        """That Google account has no vault."""
        f = self.setup_page(1, 2, self.setup_find)
        self.heading(f, t("none_title"), t("none_text"))
        self.main_button(f, t("none_retry"), lambda: self.restore_from_drive(first=True)).pack(pady=(8, 8))
        self.main_button(f, t("none_file"), lambda: self.pick_backup(first=True)).pack(pady=(0, 8))
        f.winfo_children()[-1].configure(fg_color=COLOR_CARD, hover_color=COLOR_BORDER)
        self.link_button(f, t("none_new"), self.setup_password).pack()

    def setup_unlock(self):
        """The vault was found: its own password and its own Authenticator open it."""
        f = self.setup_page(2, 2, self.setup_find)
        self.heading(f, t("unlock_title"), t("unlock_drive" if self._new_drive else "unlock_file"))
        self.p_ent = self.field(f, t("unlock_pw"), secret=True)
        ctk.CTkLabel(f, text=t("unlock_code"), font=(UI, 14, "bold"), text_color=COLOR_TEXT).pack(pady=(8, 0))
        go = lambda *_: self.login(False, (self.p_ent, self.c_ent))
        self.c_ent = CodeBoxes(f, on_enter=go)
        self.c_ent.pack(pady=8)
        self.p_ent.bind("<Return>", go)
        ctk.CTkLabel(f, text=t("unlock_note"), text_color=COLOR_TEXT, fg_color=COLOR_CARD, corner_radius=14, wraplength=290, width=320,
                     height=56).pack(pady=8)
        self.main_button(f, t("unlock_go"), go).pack(pady=(8, 8))
        self.link_button(f, t("unlock_lost"), self.show_help).pack()

    # -- a new vault
    def setup_password(self, typed=""):
        self._drop_source()
        f = self.setup_page(1, 4, self.show_setup)
        self.heading(f, t("pw_title"), t("pw_text", n=vt.MIN_PASSWORD))
        p1 = self.field(f, t("master_pw"), secret=True)
        p2 = self.field(f, t("repeat_pw"), secret=True)
        if typed:
            p1.insert(0, typed)
            p2.insert(0, typed)

        def next_step(*_):
            pwd = p1.get()
            if len(pwd) < vt.MIN_PASSWORD:
                return messagebox.showwarning(t("password"), t("pw_short", n=vt.MIN_PASSWORD))
            if vt.password_weakness(pwd):
                return messagebox.showwarning(t("password"), t("pw_weak"))
            if pwd != p2.get():
                return messagebox.showwarning(t("password"), t("pw_mismatch"))
            self.build_enroll(lambda n, back: self.setup_page(n + 1, 4, back or (lambda: self.setup_password(pwd))),
                              lambda secret, codes: self.finish_setup(pwd, secret, codes), t("next"))
        p1.bind("<Return>", lambda _ev: p2.focus_set())
        p2.bind("<Return>", next_step)
        self.main_button(f, t("next"), next_step).pack(pady=(16, 8))

    def finish_setup(self, pwd, secret, codes):
        try:
            self.vault, self._sizes, self.selected = vt.Vault.create(vt.vault_path(), pwd, secret, codes), None, None
        except OSError as e:
            return messagebox.showerror(t("error"), t("create_failed", e=e))
        self.last_activity = time.time()
        f = self.setup_page(4, 4)                              # the vault exists: from here nothing can be lost
        ctk.CTkLabel(f, text="", image=settings_icon("cloud", 64)).pack(pady=(0, 10))
        self.heading(f, t("more_title"), t("more_text"))
        self.main_button(f, t("more_go"), lambda: self.drive_connect(self.setup_news)).pack(pady=(10, 8))
        self.link_button(f, t("later"), self.setup_news).pack()

    def setup_news(self, hello=""):
        """The last question, on the first device and on the others: a notice when a new version is out? hello: said in the pantry."""
        def go(on=None):
            if on is not None:
                settings.save(news=on)
            if support.on():
                return self.setup_end(hello)
            self.main_ui()
            if hello:
                self.toast(hello)
        if settings.get("news") is not None:
            return go()
        f = self.setup_page()
        ctk.CTkLabel(f, text="", image=settings_icon("bell", 64)).pack(pady=(0, 10))
        self.heading(f, t("news_title"), t("news_text"))
        ctk.CTkLabel(f, text=t("news_note"), text_color=COLOR_TEXT, fg_color=COLOR_CARD, corner_radius=14, wraplength=370, width=410,
                     height=76).pack(pady=(4, 12))
        self.main_button(f, t("news_yes"), lambda: go(True)).pack(pady=(0, 8))
        self.main_button(f, t("news_no"), lambda: go(False)).pack(pady=(0, 10))
        f.winfo_children()[-1].configure(fg_color=COLOR_CARD, hover_color=COLOR_BORDER)
        ctk.CTkLabel(f, text=t("news_change"), text_color=COLOR_TEXT_SECONDARY).pack()

    def setup_end(self, hello=""):
        """Everything is ready. The only page of the first run that mentions the donation."""
        f = self.setup_page()
        logo = self._logo_lbl = self.big_logo(f, 130)
        if logo:
            logo.pack(pady=(0, 10))
        self.heading(f, hello or t("end_title"), t("end_text"))
        self.main_button(f, t("end_go"), self.main_ui).pack(pady=(8, 26))
        ctk.CTkLabel(f, text=t("pay_free"), text_color=COLOR_TEXT_SECONDARY).pack(pady=(0, 8))
        self.pay_button(f).pack()

    # ------------------------------------------------------------ "Offer a pack of pasta" (support.py)
    def pay_button(self, parent, then=None):
        logo = ctk.CTkImage(Image.open(asset("icons/paypal.png")), size=(30, 30))
        return ctk.CTkButton(parent, text=t("pay_btn"), image=logo, height=44, corner_radius=14, font=(UI, 15, "bold"), fg_color=COLOR_PRIMARY,
                             hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                             command=lambda: (webbrowser.open(support.PAYPAL), then and then()))

    def _draw_support(self):
        """The notice above the accounts: once a week, until it is closed or NSS locks. Never together with the one of a new version."""
        if self._pay_box is not None and self._pay_box.winfo_exists():
            self._pay_box.destroy()
        self._pay_box = None
        if not support.on() or not self.vault or self.rerender != self.main_ui or self._news_box is not None:
            return
        if not self._pay_open:
            if not support.due():
                return
            self._pay_open = True
            settings.save(pay_at=int(time.time()))
        box = self._pay_box = ctk.CTkFrame(self._page, fg_color=COLOR_CARD, corner_radius=20, border_width=1, border_color=COLOR_BORDER)
        box.pack(fill="x", pady=(0, 14), before=self._body)

        def close():
            self._pay_open = False
            self._draw_support()
        words = ctk.CTkFrame(box, fg_color="transparent")
        words.pack(fill="x", padx=18, pady=(12, 8))
        ctk.CTkLabel(words, text=t("pay_title"), font=(UI, 16, "bold"), text_color=COLOR_TEXT, anchor="w", height=22).pack(fill="x")
        ctk.CTkLabel(words, text=t("pay_text"), font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, anchor="w", justify="left", wraplength=440).pack(fill="x")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 14))
        self.pay_button(row, close).pack(side="left")
        ctk.CTkButton(row, text=t("pay_no"), width=100, height=44, corner_radius=14, fg_color=COLOR_BORDER, hover_color=look.HOVER, text_color=COLOR_TEXT,
                      command=close).pack(side="left", padx=10)

    # ------------------------------------------------------------ is there a new version? (news.py)
    def _news_poll(self):
        """NSS can stay open for days."""
        self.news_check()
        self.after(3600 * 1000, self._news_poll)

    def news_check(self, by_hand=False):
        """Once a day, if the person said yes. by_hand: now, and with an answer in any case."""
        if self._news_busy or not (by_hand or (self.vault and settings.get("news") is True and news.due())):
            return
        self._news_busy, box = True, {}

        def work():
            try:
                box["tag"] = news.latest()
            except Exception:                                    # no network, GitHub that does not answer: it is not a problem
                box["tag"] = ""
        threading.Thread(target=work, daemon=True).start()

        def wait():
            if not box:
                return self.after(150, wait)
            self._news_busy = False
            if box["tag"]:
                settings.save(news_tag=box["tag"], news_at=int(time.time()))
                self._draw_news()
            if not by_hand or not self.vault:
                return
            new = news.newer(box["tag"], APP_VERSION)
            if new:
                if messagebox.askyesno(t("st_news"), t("news_ask", v=new)):
                    webbrowser.open(news.PAGE)
            elif box["tag"]:
                self.toast(t("news_none"))
            else:
                messagebox.showinfo(t("st_news"), t("news_fail"))
        wait()

    def _draw_news(self):
        self._draw_news_box()
        self._draw_support()

    def _draw_news_box(self):
        """The notice above the accounts. It comes back every time NSS is opened, until the new version is installed."""
        if self._news_box is not None and self._news_box.winfo_exists():
            self._news_box.destroy()
        self._news_box = None
        new = news.newer(settings.get("news_tag"), APP_VERSION)
        if not new or not self.vault or self._news_hidden or settings.get("news") is not True or self.rerender != self.main_ui:
            return
        box = self._news_box = ctk.CTkFrame(self._page, fg_color=COLOR_CARD, corner_radius=20, border_width=1, border_color=COLOR_PRIMARY_TEXT)
        box.pack(fill="x", pady=(0, 14), before=self._body)

        def later():
            self._news_hidden = True
            self._draw_news()
        ctk.CTkButton(box, text=t("later"), width=100, height=42, fg_color=COLOR_BORDER, hover_color=look.HOVER, text_color=COLOR_TEXT,
                      command=later).pack(side="right", padx=(0, 16), pady=14)
        ctk.CTkButton(box, text=t("news_see"), width=140, height=42, font=(UI, 14, "bold"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER,
                      text_color=COLOR_ON_PRIMARY, command=lambda: webbrowser.open(news.PAGE)).pack(side="right", padx=8, pady=14)
        words = ctk.CTkFrame(box, fg_color="transparent")
        words.pack(side="left", fill="x", expand=True, padx=(18, 4), pady=10)
        ctk.CTkLabel(words, text=t("news_out", v=new), font=(UI, 16, "bold"), text_color=COLOR_TEXT, anchor="w", height=22).pack(fill="x")
        ctk.CTkLabel(words, text=t("news_have", v=APP_VERSION), font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, anchor="w", justify="left",
                     wraplength=205).pack(fill="x")

    def change_news(self):
        settings.save(news=settings.get("news") is not True)
        self._news_hidden = False
        self._draw_news()
        self.news_check()

    def codes_box(self, parent, codes):
        """The recovery codes, with Copy and Print under them."""
        tb = ctk.CTkTextbox(parent, width=400, height=200, font=("Consolas", 16), fg_color=COLOR_CARD, text_color=COLOR_TEXT)
        tb.insert("1.0", "\n".join(codes), "middle")
        tb.tag_config("middle", justify="center")
        tb.configure(state="disabled")
        tb.pack(pady=(4, 10))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack()
        note = ctk.CTkLabel(parent, text="", text_color=COLOR_TEXT_SECONDARY, wraplength=400, height=1)

        def say(key):
            note.configure(text=t(key))
            note.pack(pady=(8, 0), after=row)

        def copy():
            self.to_clipboard("\n".join(codes))
            copy_btn.configure(text=t("copied"))
            say("copy_note")

        def paper():
            say("print_note")
            self.print_codes(codes, lambda: print_btn.winfo_exists() and print_btn.configure(text=t("printed")))
        copy_btn, print_btn = (ctk.CTkButton(row, text=t(key), image=settings_icon(key, 22), width=136, height=44, corner_radius=14, fg_color=COLOR_CARD,
                                             border_width=1, border_color=COLOR_BORDER, text_color=COLOR_TEXT, command=command)
                               for key, command in (("copy", copy), ("print", paper)))
        copy_btn.pack(side="left", padx=5)
        print_btn.pack(side="left", padx=5)

    def print_codes(self, codes, done):
        """Straight to the printer (see printer.py); done() once it has them."""
        if self._printing:
            return
        owner = 0
        try:
            if os.name == "nt":
                owner = int(self.wm_frame(), 16)
            elif not messagebox.askyesno(t("print"), t("print_ask", p=printer.default_name())):
                return
        except printer.NoPrinter:
            return messagebox.showinfo(t("print"), t("print_none"))
        self._printing, box = True, {}

        def work():
            try:
                box["out"] = printer.print_lines("NSS - " + t("rc_title"), codes, owner)
            except printer.NoPrinter:
                box["error"] = "print_none"
            except Exception:                                    # a printer that is off or broken, for example
                box["error"] = "print_fail"
        threading.Thread(target=work, daemon=True).start()

        def wait():
            self.last_activity = time.time()                     # the print window is open: do not lock under it
            if not box:
                return self.after(150, wait)
            self._printing = False
            if "error" in box:
                messagebox.showerror(t("print"), t(box["error"]))
            elif box["out"]:
                done()
        wait()

    def build_enroll(self, page, on_done, next_text=None):
        """Two steps: QR code + code confirmation, then recovery codes. page(n, back) gives the empty frame of step n; back is None
        for the first. Calls on_done(secret, codes) only when the user is finished."""
        secret, codes = vt.new_secret(), vt.new_recovery_codes()

        def step_scan():
            box = page(1, None)
            self.heading(box, t("link_title"), t("link_text"))
            qr = qrcode.QRCode(box_size=4, border=2)       # always black on white, even in dark mode
            qr.add_data(vt.provisioning_uri(secret))
            img = qr.make_image(fill_color="black", back_color="white").get_image().convert("RGB")
            ctk.CTkLabel(box, image=ctk.CTkImage(img, size=img.size), text="").pack(pady=(0, 8))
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
            self.main_button(box, next_text or t("confirm"), confirm).pack(pady=(8, 0))

        def step_codes():
            box = page(2, step_scan)
            self.heading(box, t("rc_save"), t("rc_short"))
            self.codes_box(box, codes)
            done = self.main_button(box, next_text or t("done"), lambda: on_done(secret, codes))
            done.configure(state="disabled")
            saved = ctk.CTkCheckBox(box, text=t("saved_check"), text_color=COLOR_TEXT, fg_color=COLOR_PRIMARY,
                                    command=lambda: done.configure(state="normal" if saved.get() else "disabled"))
            saved.pack(pady=14)
            done.pack()

        step_scan()

    # --------------------------------------------------------------- main UI
    def _left_search(self, event):
        find = getattr(self, "_find", None)
        if find and find.winfo_exists() and not str(event.widget).startswith(str(find)) and str(self.focus_get() or "").startswith(str(find)):
            self.focus_set()

    def _search_width(self, target, focus=False):
        find = self._find
        start, steps = find.cget("width"), 7

        def step(n):
            if self._find is not find or not find.winfo_exists():
                return
            done = 1 - (1 - n / steps) ** 2
            find.configure(width=start + (target - start) * done)
            if n < steps:
                self.after(16, step, n + 1)
            elif focus:
                self.search.focus_set()
        step(1)

    def open_search(self):
        head = self._find.master
        others = sum(w.winfo_reqwidth() for w in head.winfo_children() if w is not self._find)
        room = (head.winfo_width() - others) / self._get_window_scaling() - 106
        self._search_width(max(160, min(400, room)), focus=True)

    def close_search(self):
        if self._find.winfo_exists() and not self.search.get():
            self._search_width(35)

    def main_ui(self):
        """The logo and the search at the top, the pantry in the middle, three buttons at the bottom."""
        self.rerender = self.main_ui
        self.minsize(560, 520)
        self.clear()
        nav = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=0, height=76)
        nav.pack(side="bottom", fill="x")
        ctk.CTkFrame(nav, height=1, fg_color=COLOR_BORDER, corner_radius=0).pack(fill="x")
        row = ctk.CTkFrame(nav, fg_color="transparent")
        row.pack(pady=(7, 8))
        self._nav = {key: self.nav_button(row, *a) for key, *a in (
            ("home", "pantry", t("nav_pantry"), self.close_menu), ("add", "plus", t("nav_add"), self.entry_dialog),
            ("settings", "settings", t("settings"), self.open_menu))}
        page = self._page = ctk.CTkFrame(self, fg_color="transparent")
        page.pack(fill="both", expand=True, padx=26, pady=(2, 16))
        head = ctk.CTkFrame(page, fg_color="transparent")
        head.pack(fill="x", pady=(0, 16))
        logo = self.logo(54)
        if logo:
            ctk.CTkLabel(head, image=logo, text="").pack(side="left", padx=(0, 12))
        names = ctk.CTkFrame(head, fg_color="transparent")
        names.pack(side="left", pady=(0, 12))
        ctk.CTkLabel(names, text="NSS", font=(UI, 32, "bold"), text_color=COLOR_TEXT, height=36).pack(anchor="w")
        self.count = ctk.CTkLabel(names, text="", font=(UI, 14), text_color=COLOR_TEXT_SECONDARY, height=20)
        self.count.pack(anchor="w")
        # the search is only a lens until it is clicked: it grows into a field and closes again when left empty
        find = self._find = ctk.CTkFrame(head, fg_color=COLOR_INPUT, corner_radius=18, height=35, width=35)
        find.pack(side="right", padx=(16, 78))                  # room for the language and theme circles
        find.pack_propagate(False)
        lens = ctk.CTkLabel(find, image=settings_icon("search", 20), text="", width=20, height=20, cursor="hand2")
        lens.pack(side="left", padx=(8, 7))
        self.search = ctk.CTkEntry(find, placeholder_text=t("search_ph"), border_width=0, fg_color=COLOR_INPUT, text_color=COLOR_TEXT,
                                   font=(UI, 15), height=28, width=40)
        self.search.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self._corner = self.corner_buttons()
        for w in (find, lens):
            w.bind("<Button-1>", lambda e: self.open_search())
        self.search.bind("<FocusOut>", lambda e: self.close_search())
        if not getattr(self, "_search_clicks", False):    # a click anywhere else leaves the field
            self._search_clicks = True
            self.bind_all("<Button-1>", self._left_search, add="+")
        self.search.bind("<KeyRelease>", lambda e: self.refresh(200))
        self.search.bind("<Escape>", lambda e: (self.search.delete(0, "end"), self.refresh(200), self.focus_set(), self.close_search()))
        ctk.CTkButton(page, text=t("gh_home"), image=settings_icon("github", 16, COLOR_TEXT_SECONDARY), width=0, height=28, font=(UI, 13),
                      fg_color="transparent", hover_color=COLOR_INPUT, text_color=COLOR_TEXT_SECONDARY,
                      command=lambda: webbrowser.open(REPO)).pack(side="bottom", pady=(10, 0))
        body = ctk.CTkFrame(page, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.bind("<Configure>", lambda ev: ev.width != self._body_width and self._resized(ev.width))
        self._body, self._body_width = body, 0
        self.panel = ctk.CTkFrame(body, width=PANEL_WIDTH, corner_radius=26)
        self.panel.pack_propagate(False)
        self.pantry = ctk.CTkFrame(body, fg_color="transparent")
        self.pantry.pack(side="left", fill="both", expand=True)
        self.tiles = Tiles(self.pantry, self.select, UI)
        self.refresh()
        self._nav_mark()
        self._draw_news()
        self.news_check()

    def _resized(self, width):
        narrow, self._body_width = self._narrow(), width
        if self._narrow() != narrow:
            self.show_panel()

    def _narrow(self):
        """In a narrow window the details take the place of the pantry instead of standing next to it."""
        return self._body_width < 840 * self._get_window_scaling()

    def nav_button(self, parent, icon, text, command):
        b = ctk.CTkFrame(parent, fg_color="transparent", cursor="hand2")
        b.pack(side="left", padx=22)
        pill = ctk.CTkButton(b, text="", image=settings_icon(icon, 26, COLOR_ON_PRIMARY if icon == "plus" else None), width=68, height=36, corner_radius=18, command=command,
                             fg_color=COLOR_PRIMARY if icon == "plus" else "transparent", hover_color=COLOR_PRIMARY_HOVER if icon == "plus" else COLOR_BORDER)
        pill.pack()
        label = ctk.CTkLabel(b, text=text, font=(UI, 13), text_color=COLOR_TEXT, height=18, width=96)
        label.pack(pady=(2, 0))
        label.bind("<Button-1>", lambda ev: command())
        pill.title = text                                      # for tests
        return pill

    def _nav_mark(self):
        for key, on in (("home", self._menu is None), ("settings", self._menu is not None)):
            self._nav[key].configure(fg_color=COLOR_BORDER if on else "transparent")

    # ------------------------------------------------------------ settings (a page in place of the pantry)
    def open_menu(self):
        if self._menu is not None or not self.vault:
            return
        self._settings_sub = None
        self._menu = page = ctk.CTkFrame(self, fg_color=COLOR_BG, corner_radius=0)
        page.place(in_=self._page, x=0, y=0, relwidth=1, relheight=1)
        moving = ctk.CTkFrame(page, fg_color=COLOR_BG, corner_radius=0)          # the page covers the pantry at once; only what is in it moves
        moving.place(x=0, y=0, relwidth=1, relheight=1)
        head = ctk.CTkFrame(moving, fg_color="transparent")
        head.pack(fill="x", padx=6)
        ctk.CTkLabel(head, text=t("settings"), font=(UI, 32, "bold"), text_color=COLOR_TEXT, height=54).pack(side="left", pady=(10, 0))
        body = ctk.CTkScrollableFrame(moving, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True, pady=(8, 0))
        self._menu_body = body
        self._fill_settings(body)
        page.lift()
        for b in self._corner:
            b.lift()
        self._nav_mark()
        if motion.allowed():
            moving.place_configure(x=22)
            motion.run(moving, 180, lambda now: moving.place_configure(x=round(22 * (1 - motion.ease(now / 180)))))

    def toggle_menu(self):
        self.close_menu() if self._menu is not None else self.open_menu()

    @staticmethod
    def switch(parent, on, command):
        s = ctk.CTkSwitch(parent, text="", width=52, height=30, switch_width=52, switch_height=28, progress_color=COLOR_PRIMARY, fg_color=look.OFF,
                          button_color="#FFFFFF", button_hover_color="#FFFFFF", command=command)
        if on:
            s.select()
        return s

    def _drive_card(self, body):
        """Google Drive: connect, how the sync is going, disconnect."""
        card = self._gd_card = ctk.CTkFrame(body, fg_color=look.mix(look.BAR, look.GREEN, .45) if self.drive.info else COLOR_SIDEBAR, corner_radius=24)
        card.pack(fill="x")
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 6))
        ctk.CTkLabel(top, image=settings_icon("cloud", 30), text="").pack(side="left", padx=(0, 14))
        names = ctk.CTkFrame(top, fg_color="transparent")
        names.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(names, text=t("gd_title"), font=(UI, 18, "bold"), text_color=COLOR_TEXT, anchor="w", height=24).pack(fill="x")
        info = self.drive.info
        if info.get("account"):
            ctk.CTkLabel(names, text=info["account"], font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, anchor="w", height=18).pack(fill="x")
        self._gd_status = ctk.CTkLabel(card, text=self.drive_text() if info else t("gd_text"), font=(UI, 14), text_color=COLOR_TEXT, anchor="w", justify="left",
                                       wraplength=620)
        self._gd_status.pack(fill="x", padx=20, pady=(0, 12))
        buttons = ctk.CTkFrame(card, fg_color="transparent")

        def button(text, command, red=False):
            ctk.CTkButton(buttons, text=text, height=42, font=(UI, 14, "bold"), command=command, text_color=COLOR_ON_PRIMARY if red else COLOR_TEXT,
                          fg_color=COLOR_PRIMARY if red else COLOR_BORDER, hover_color=COLOR_PRIMARY_HOVER if red else look.HOVER).pack(side="left", padx=(0, 10))
        if not info:
            button(t("gd_connect"), self.drive_connect, True)
        else:
            auto = settings.get("drive_auto") is not False
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=(0, 10))
            text = ctk.CTkFrame(row, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(text, text=t("gd_auto"), font=(UI, 15, "bold"), text_color=COLOR_TEXT, anchor="w", height=22).pack(fill="x")
            ctk.CTkLabel(text, text=t("gd_auto_sub"), font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, anchor="w", height=18).pack(fill="x")
            self.switch(row, auto, lambda: (settings.save(drive_auto=not auto), self.drive.soon(), self._redraw_menu())).pack(side="right")
            if self.drive.status == "auth":
                button(t("gd_reconnect"), self.drive_connect, True)
            elif self.drive.status == "other_vault":
                button(t("gd_open"), self.drive_join, True)
            elif not auto:
                button(t("gd_now"), self.drive.sync_now, True)
            button(t("gd_disconnect"), self.drive_disconnect)
        buttons.pack(anchor="w", padx=20, pady=(0, 18))

    def _fill_settings(self, body):
        for w in body.winfo_children():
            w.destroy()

        box = {}

        def section(title=None):
            if title:
                ctk.CTkLabel(body, text=title, font=(UI, 15, "bold"), text_color=COLOR_TEXT, anchor="w").pack(fill="x", padx=(6, 10), pady=(22, 8))
            else:
                ctk.CTkFrame(body, height=22, fg_color="transparent").pack()
            box["now"] = ctk.CTkFrame(body, fg_color=COLOR_SIDEBAR, corner_radius=24)
            box["now"].pack(fill="x")
            ctk.CTkFrame(box["now"], height=8, fg_color="transparent").pack()

        def row(icon, title, sub, command, on=None, arrow=True, color=COLOR_TEXT):
            r = ctk.CTkFrame(box["now"], fg_color="transparent", corner_radius=16, height=66, cursor="hand2")
            r.pack(fill="x", padx=8, pady=(0, 8))
            img = settings_icon(icon, color=color)
            parts = [ctk.CTkLabel(r, image=img, text="", width=40) if img else ctk.CTkLabel(r, text="", width=40)]
            parts[0].pack(side="left", padx=(12, 12), pady=10)
            text = ctk.CTkFrame(r, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True)
            parts += [ctk.CTkLabel(text, text=title, font=(UI, 15, "bold"), text_color=color, anchor="w", height=22),
                      ctk.CTkLabel(text, text=sub, font=(UI, 12), text_color=COLOR_TEXT_SECONDARY, anchor="w", height=18)]
            parts[1].pack(fill="x")
            parts[2].pack(fill="x")
            if on is None:
                chev = ctk.CTkLabel(r, text="›" if arrow else "", font=(UI, 24), text_color=COLOR_TEXT_SECONDARY, width=24)
            else:
                chev = self.switch(r, on, command)
            chev.pack(side="right", padx=(6, 14))
            for w in [r, text] + parts + ([chev] if on is None else []):
                w.bind("<Button-1>", lambda ev: command())
                w.bind("<Enter>", lambda ev: r.configure(fg_color=COLOR_INPUT))
                w.bind("<Leave>", lambda ev: r.configure(fg_color="transparent"))
            r.title = title                                   # for tests
            r.command = command
            return r

        def redraw(fn):
            def run():
                fn()
                self._redraw_menu()
            return run

        def go(sub):                                          # one step inside Settings, and back: the first page stays short
            self._settings_sub = sub
            self._fill_settings(body)
            body._parent_canvas.yview_moveto(0)

        sub = getattr(self, "_settings_sub", None)
        if sub:
            back = ctk.CTkButton(body, text="‹ " + t("back"), width=90, height=36, font=(UI, 14, "bold"), fg_color="transparent",
                                 hover_color=COLOR_INPUT, text_color=COLOR_TEXT, anchor="w", command=lambda: go(None))
            back.pack(anchor="w")
            section(t({"data": "sec_data", "pick": "st_pick"}.get(sub, "sec_reset")))
            if sub == "pick":
                count = lambda on, every: t("n_of", n=len(on), m=len(every))
                row("shape", t("pasta_title"), count(self.shown_pasta(), self.own_pasta()), lambda: self.pick_window("pasta", redraw(lambda: None)))
                row("palette", t("color_title"), count(self.shown_colors(), range(len(sync.COLORS))), lambda: self.pick_window("color", redraw(lambda: None)))
            elif sub == "data":
                row("export", t("st_export"), t("st_export_sub"), self.export_vault)
                row("import", t("st_import"), t("st_import_sub"), self.show_restore)
            else:
                row("reset", t("st_reset_set"), t("st_reset_set_sub"), self.reset_settings)
                row("wipe", t("st_wipe"), t("st_wipe_sub"), self.wipe_all, color=COLOR_PRIMARY_TEXT)
            return
        self._drive_card(body)
        section(t("sec_security"))
        row("lock", t("lock_now"), t("lock_now_sub"), lambda: (self.close_menu(), self.lock()), arrow=False)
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
        row("grow", t("st_grow"), t("st_grow_sub"), redraw(self.change_grow), settings.get("grow") is not False)
        row("edit", t("st_pick"), t("st_pick_sub"), lambda: go("pick"))
        section(t("sec_news"))
        on = settings.get("news") is True
        row("bell", t("st_news"), t("st_news_on" if on else "st_news_off"), redraw(self.change_news), on)
        row("refresh", t("st_news_now"), t("st_news_have", v=APP_VERSION), lambda: self.news_check(by_hand=True))
        section()
        row("export", t("sec_data"), t("st_data_sub"), lambda: go("data"))
        row("reset", t("sec_reset"), t("st_reset_sub"), lambda: go("reset"))
        if support.on():
            section(t("pay_section"))
            card = ctk.CTkFrame(box["now"], fg_color="transparent")
            card.pack(fill="x", padx=20, pady=(4, 16))
            self.pay_button(card).pack(side="right", padx=(12, 0))
            ctk.CTkLabel(card, text=t("pay_free"), font=(UI, 14), text_color=COLOR_TEXT, anchor="w", justify="left", wraplength=230).pack(side="left", fill="x", expand=True)
            if support.CODE_KEY and settings.get("medaglione") is not True:
                ctk.CTkButton(box["now"], text=t("code_btn"), fg_color="transparent", hover=False, text_color=COLOR_TEXT_SECONDARY,
                              command=lambda: self.code_window(redraw(lambda: None))).pack(pady=(0, 12))
        foot = ctk.CTkFrame(body, fg_color="transparent")
        foot.pack(pady=26)
        logo = self.logo(48)
        if logo:
            ctk.CTkLabel(foot, image=logo, text="").pack()
        version = ctk.CTkLabel(foot, text=f"NSS · Nonna's Secret Sauce · {APP_VERSION}", font=(UI, 12), text_color=COLOR_TEXT_SECONDARY)
        version.pack(pady=(6, 0))
        version.bind("<Button-1>", lambda e: self.version_tap())

    # ------------------------------------------------------------ Personalization: which shapes and colors are offered
    def own_pasta(self):
        """All the shapes this computer has: the two hidden ones only once they are found."""
        return [p for p in sync.ALL_PASTA if p in sync.PASTA or settings.get(p) is True]

    @staticmethod
    def shown_of(every, key):
        off = settings.get(key)
        on = [x for x in every if x not in (off if isinstance(off, list) else [])]
        return on or list(every)

    def shown_pasta(self):
        return self.shown_of(self.own_pasta(), "hide_pasta")

    def shown_colors(self):
        return self.shown_of(range(len(sync.COLORS)), "hide_color")

    def pick_window(self, kind, changed):
        """The list of shapes or colors, each with its name and its switch. At least one stays on."""
        pasta = kind == "pasta"
        every = self.own_pasta() if pasta else list(range(len(sync.COLORS)))
        key = "hide_pasta" if pasta else "hide_color"
        title = t("pasta_title" if pasta else "color_title")
        win = Window(self, title, "420x640")
        win.grab_set()
        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(18, 6))
        ctk.CTkLabel(head, text=title, font=TITLE, text_color=COLOR_TEXT).pack(side="left")
        count = ctk.CTkLabel(head, text="", text_color=COLOR_TEXT_SECONDARY)
        count.pack(side="left", padx=12)
        switches = {}
        say = ctk.CTkLabel(win, text="", text_color=COLOR_TEXT, height=20)

        def show():
            on = self.shown_of(every, key)
            count.configure(text=t("n_of", n=len(on), m=len(every)))
            for x, s in switches.items():
                s.select() if x in on else s.deselect()

        def keep(off):
            settings.save(**{key: off})
            show()
            changed()

        def flip(x):
            on = self.shown_of(every, key)
            if on == [x]:
                say.configure(text=t("min_one"))
                return show()
            say.configure(text="")
            off = [y for y in every if y not in on]
            keep(off + [x] if x in on else [y for y in off if y != x])
        ctk.CTkButton(head, text=t("all"), width=60, fg_color="transparent", hover_color=COLOR_BORDER, text_color=COLOR_TEXT,
                      command=lambda: (say.configure(text=""), keep([]))).pack(side="right")
        ctk.CTkButton(win, text=t("done"), height=44, corner_radius=22, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER,
                      text_color=COLOR_ON_PRIMARY, command=win.destroy).pack(side="bottom", fill="x", padx=20, pady=(4, 16))
        say.pack(side="bottom")
        body = ctk.CTkScrollableFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8)
        for x in every:
            r = ctk.CTkFrame(body, fg_color="transparent", height=52)
            r.pack(fill="x", pady=2)
            if pasta:
                ctk.CTkLabel(r, image=ctk.CTkImage(look.pasta_image(x, sync.COLORS[0], 120), size=(44, 44)), text="", width=52).pack(side="left")
            else:
                ctk.CTkLabel(r, text="", width=30, height=30, corner_radius=15, fg_color=sync.COLORS[x]).pack(side="left", padx=11)
            name = sync.ALL_PASTA_NAMES[sync.ALL_PASTA.index(x)] if pasta else t(f"col_{x}")
            ctk.CTkLabel(r, text=name, font=(UI, 15, "bold"), text_color=COLOR_TEXT).pack(side="left", padx=12)
            switches[x] = self.switch(r, True, lambda x=x: flip(x))
            switches[x].pack(side="right", padx=8)
        show()
        self._pick_switches = switches                           # for tests

    # ------------------------------------------------------------ the two formats that have to be found
    def version_tap(self):
        """Five clicks in a row on the version: the panzerotto."""
        now = time.time()
        self._taps = self._taps + 1 if now - self._tapped < 1.5 else 1
        self._tapped = now
        if self._taps >= 5:
            self._taps = 0
            settings.save(panzerotto=True)
            self.party("panzerotto", t("egg_panz_title"), t("egg_panz_text"))

    def code_window(self, done):
        """The thank-you code of a donation: the medaglione."""
        win = Window(self, t("code_title"), "420x300")
        win.grab_set()
        ctk.CTkLabel(win, text=t("code_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(24, 8))
        ctk.CTkLabel(win, text=t("code_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=340).pack(pady=(0, 12))
        box = ctk.CTkEntry(win, placeholder_text="NSS-…", width=340, height=40)
        box.pack()
        say = ctk.CTkLabel(win, text="", text_color=COLOR_TEXT, wraplength=340)

        def check(*_):
            if not support.good_code(box.get()):
                return say.configure(text=t("code_bad"))
            settings.save(medaglione=True)
            win.grab_release()
            win.destroy()
            self.party("medaglione", t("egg_med_title"), t("egg_med_text"), done)
        ctk.CTkButton(win, text=t("redeem"), width=340, height=40, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER,
                      text_color=COLOR_ON_PRIMARY, command=check).pack(pady=(12, 0))
        say.pack(pady=8)
        box.bind("<Return>", check)
        self._code = (win, box, say, check)                    # for tests

    def party(self, pasta, title, text, then=None):
        """A format was found: the animation goes on until "Claim"."""
        win = Window(self, title, "380x390")

        def claim():
            win.grab_release()
            win.destroy()
            if then:
                then()
        win.protocol("WM_DELETE_WINDOW", claim)
        words = ctk.CTkFrame(win, fg_color="transparent")

        def show(open_):
            if open_:
                words.place(relx=.5, y=210, anchor="n")
            else:
                words.place_forget()
        unlock_tk.Scene(win, pasta, COLOR_BG, win._get_window_scaling(), motion.allowed(), show).pack(pady=(14, 0))
        ctk.CTkLabel(words, text=title, font=(UI, 20, "bold"), text_color=COLOR_TEXT, wraplength=340).pack(pady=(4, 4))
        ctk.CTkLabel(words, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=340).pack()
        ctk.CTkButton(words, text=t("redeem"), width=180, height=42, corner_radius=21, font=(UI, 15, "bold"), fg_color=COLOR_PRIMARY,
                      hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, command=claim).pack(pady=(18, 0))
        win.bind("<Escape>", lambda _e: claim())
        self._party = win                                      # for tests

    def star_window(self, parent, done):
        """A star on GitHub, then the user name to look for it. done() is called when it was found."""
        win = Window(self, t("star_title"), "420x400")
        win.grab_set()
        ctk.CTkLabel(win, text=t("star_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(24, 8))
        ctk.CTkLabel(win, text=t("star_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=340).pack(pady=(0, 12))
        ctk.CTkButton(win, text=t("star_open"), image=settings_icon("github", 18, "#FFFFFF"), width=300, height=40, corner_radius=20,
                      fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, command=lambda: webbrowser.open(REPO)).pack()
        user = ctk.CTkEntry(win, placeholder_text=t("star_user"), width=300, height=40)
        user.pack(pady=10)
        say = ctk.CTkLabel(win, text="", text_color=COLOR_TEXT, wraplength=340)
        answer = []

        def check(*_):
            name = user.get().strip()
            check_button.configure(state="disabled")
            say.configure(text="\u2026")
            answer.clear()

            def ask():
                try:
                    answer.append("yes" if news.starred(name) else "no")
                except (OSError, ValueError):
                    answer.append("offline")
            threading.Thread(target=ask, daemon=True).start()
            wait()

        def wait():
            if not win.winfo_exists():
                return
            if not answer:
                return win.after(100, wait)
            if answer[0] == "yes":
                settings.save(stellina=True)
                win.grab_release()
                win.destroy()
                def then():
                    if parent.winfo_exists():
                        parent.grab_set()
                        done()
                self.party("stellina", t("star_done"), t("star_ok"), then)
                return
            say.configure(text=t("star_no" if answer[0] == "no" else "star_offline"))
            check_button.configure(state="normal")
        check_button = ctk.CTkButton(win, text=t("star_check"), width=300, height=40, fg_color=COLOR_INPUT, hover_color=COLOR_BORDER,
                                     text_color=COLOR_TEXT, command=check)
        check_button.pack()
        say.pack(pady=8)
        user.bind("<Return>", check)

    def _choose(self, title, options, current, apply):
        """Android-style list of choices with radio buttons (a small modal window)."""
        win = Window(self, title, f"360x{124 + 48 * len(options)}")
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
        ctk.CTkButton(win, text=t("cancel"), fg_color="transparent", hover=False, text_color=COLOR_TEXT_SECONDARY,
                      command=win.destroy).pack(pady=(8, 0))
        self._chooser = win
        self.wait_window(win) if not getattr(self, "_no_wait", False) else None

    def set_language(self, code):
        i18n.set_lang(code)
        if self.rerender:
            self.rerender()

    def close_menu(self):
        was, self._menu = self._menu, None
        if was is not None:
            try:
                was.destroy()
            except TclError:
                pass
            if self.rerender == self.main_ui:
                self.tiles.slide(-22)
        if self.rerender == self.main_ui:
            self._nav_mark()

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

    def change_grow(self):
        settings.save(grow=settings.get("grow") is False)
        self._sizes = None
        self.refresh()

    def change_autolock(self, key):
        if key == "off" and self.autolock != "off" and not messagebox.askyesno(t("al_off_title"), t("al_off_text"), icon="warning", default="no"):
            return
        self.autolock = key
        settings.save(autolock=key)

    # ------------------------------------------------------------ the pantry
    def _ranked(self, entries):
        """[(entry, size)] from the most used down. The sizes are the ones decided when the vault was opened; new accounts start small."""
        if self._sizes is None or any(s for i, s in self._sizes.items() if i not in {e["id"] for e in self.vault.entries}):
            self._sizes = {self.vault.entries[i]["id"]: size for i, size in sync.ranking(self.vault.entries, settings.get("grow") is not False)}
        place = {i: n for n, i in enumerate(self._sizes)}
        return sorted(((e, self._sizes.get(e["id"], 0)) for e in entries), key=lambda x: place.get(x[0]["id"], len(place)))

    def _sub_title(self):
        n = len(self.vault.entries)
        text = t("count_1") if n == 1 else t("count_n", n=n)
        self.count.configure(text=t("sub_synced", a=text) if self.drive.info and self.drive.status == "ok" else text)

    def refresh(self, ms=0):
        """Draws the pantry again (after a search, an edit, a delete, or news from another device). ms: the tiles that change place glide there."""
        if not self.vault or self.rerender != self.main_ui:
            return
        was = self.tiles.places() if ms else None
        for w in self.pantry.winfo_children():
            if w is not self.tiles:
                w.destroy()
        self.tiles.pack_forget()
        query, entries = self.search.get().strip().lower(), self.vault.entries
        self.shown = [e for e in entries if query in e["site"].lower() or query in e["user"].lower() or query in e.get("url", "")]
        self._sub_title()
        extra = None
        if query:
            holder = ctk.CTkScrollableFrame(self.pantry, fg_color="transparent")
            extra = self.eggs.recipe_card(holder, query)
            if extra:
                extra.pack(fill="x")
                holder.pack(fill="both", expand=True)
            else:
                holder.destroy()
        if not entries and not extra:
            self.empty_state()
        elif self.shown and not extra:
            items = self._ranked(self.shown)
            self.tiles.pack(fill="both", expand=True)
            self.update_idletasks()
            self.tiles.show([(e, 0) for e, _ in items] if query else items, self.selected, was, ms, self._fresh)
        elif not extra:
            ctk.CTkLabel(self.pantry, text=t("no_results"), text_color=COLOR_TEXT_SECONDARY).pack(pady=60)
        self._fresh = False
        self.show_panel()

    def empty_state(self):
        box = ctk.CTkFrame(self.pantry, fg_color="transparent")
        box.place(relx=.5, rely=.45, anchor="center")
        ctk.CTkLabel(box, image=ctk.CTkImage(look.pasta_image("farfalle", sync.COLORS[3], 288), size=(140, 140)), text="").pack()
        ctk.CTkLabel(box, text=t("empty_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(10, 4))
        ctk.CTkLabel(box, text=t("empty_text"), text_color=COLOR_TEXT_SECONDARY, wraplength=340).pack()
        ctk.CTkButton(box, text=t("add_first"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=48,
                      font=(UI, 14, "bold"), command=self.entry_dialog).pack(pady=20)

    def entry(self, entry_id):
        return next((e for e in self.vault.entries if e["id"] == entry_id), None) if self.vault else None

    def select(self, entry_id):
        """A click on a tile: its details appear on the right; a second click closes them."""
        self.selected = None if entry_id == self.selected else entry_id
        was = self.tiles.places()
        self.show_panel()
        self.tiles.selected = self.selected
        self.update_idletasks()
        self.tiles.draw()
        self.tiles.glide(was, 280 if self.selected else 160)

    @staticmethod
    def use_line(e):
        n, by_nss = sync.uses(e), sync.fills(e)
        text = t("used_0") if not n else t("used_1") if n == 1 else t("used_n", n=n)
        return t("used_fill", a=text, n=by_nss) if by_nss else text

    def show_panel(self):
        """Everything you can do with the chosen account."""
        p, e = self.panel, self.entry(self.selected)
        for w in p.winfo_children():
            w.destroy()
        if e is None or e not in self.shown:
            p.pack_forget()
            if not self.pantry.winfo_manager():
                self.pantry.pack(side="left", fill="both", expand=True)
            return
        tint = look.tint(look.color_of(e))
        p.configure(fg_color=tint)
        p.pack_forget()
        if self._narrow():
            self.pantry.pack_forget()
            p.pack(fill="both", expand=True)
        else:
            p.pack(side="right", fill="y", padx=(14, 0))
            self.pantry.pack(side="left", fill="both", expand=True, after=p)
        ctk.CTkButton(p, text="✕", width=40, height=40, corner_radius=20, fg_color=tint, hover_color=look.tint(look.color_of(e), True), text_color=COLOR_TEXT,
                      font=(UI, 16), command=lambda: self.select(e["id"])).place(relx=1.0, x=-12, y=12, anchor="ne")
        foot = ctk.CTkFrame(p, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=24, pady=(0, 18))
        self._copy_btn = ctk.CTkButton(foot, height=52, corner_radius=18, font=(UI, 16, "bold"), text_color=COLOR_ON_PRIMARY, command=lambda: self.copy_password(e["id"]))
        self._copy_btn.pack(fill="x")
        self._copy_tick()
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x", pady=(10, 0))
        row.grid_columnconfigure((0, 1), weight=1, uniform="b")
        soft = look.mix(tint, look.TEXT, .12)
        ctk.CTkButton(row, text=t("edit_btn"), height=44, corner_radius=16, fg_color=soft, hover_color=look.mix(tint, look.TEXT, .2), text_color=COLOR_TEXT, font=(UI, 14, "bold"),
                      command=lambda: self.entry_dialog(e["id"])).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        ctk.CTkButton(row, text=t("delete_btn"), height=44, corner_radius=16, fg_color=tint, hover_color=soft, text_color=COLOR_PRIMARY_TEXT, font=(UI, 14, "bold"),
                      command=lambda: self.delete_entry(e["id"])).grid(row=0, column=1, sticky="ew", padx=(5, 0))
        body = ctk.CTkFrame(p, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(26, 6))
        pic = 150 if self._body.winfo_height() >= 540 * self._get_window_scaling() else 96            # in a low window the password line comes first
        picture = ctk.CTkLabel(body, image=ctk.CTkImage(look.picture(e, 288), size=(pic, pic)), text="")
        picture.pack(anchor="w")
        name = ctk.CTkLabel(body, text=e["site"] if len(e["site"]) <= 60 else e["site"][:59] + "…", font=(UI, 28, "bold"), text_color=COLOR_TEXT, wraplength=PANEL_WIDTH - 50, justify="left")
        name.pack(anchor="w", pady=(8, 2))
        used = ctk.CTkLabel(body, text=self.use_line(e), font=(UI, 14), text_color=COLOR_TEXT_SECONDARY, wraplength=PANEL_WIDTH - 50, justify="left")
        used.pack(anchor="w")
        labels = []

        def line(label, value, command, limit=26):                 # short enough to leave room for the small button beside it
            labels.append(ctk.CTkLabel(body, text=label, font=(UI, 13), text_color=COLOR_TEXT_SECONDARY, height=18))
            labels[-1].pack(anchor="w", pady=(14, 0))
            b = ctk.CTkButton(body, text=value if len(value) <= limit else value[:limit - 1] + "…", fg_color=tint, hover_color=soft, text_color=COLOR_TEXT, font=(UI, 16), anchor="w", height=32,
                              corner_radius=0, border_spacing=0, command=command)
            b.pack(fill="x", padx=(0, 0))
            return b

        def small(icon, name, beside, command=None):
            b = ctk.CTkButton(body, text="", width=36, height=32, corner_radius=10, fg_color=tint, hover_color=soft, command=command)
            set_icon(b, icon, name)
            b.place(in_=beside, relx=1.0, rely=.5, anchor="e")
            return b
        if e["user"]:
            copy_user = lambda: self.copy(e["user"], "toast_user", wipe=False)
            self._panel_copy = small("copy", t("copy"), line(t("username"), e["user"], copy_user), copy_user)
        def tighten():
            used.pack_forget()
            body.pack_configure(pady=(12, 0))
            for w in labels:
                w.pack_configure(pady=0)
            self._copy_btn.configure(height=40)
            row.pack_configure(pady=(6, 0))
            for b in row.winfo_children():
                b.configure(height=34)
            foot.pack_configure(pady=(0, 10))

        def fit():
            """Everything above the buttons: when it is too tall the picture gets smaller, then it goes, then the rest closes up."""
            for step in (lambda: picture.configure(image=ctk.CTkImage(look.picture(e, 288), size=(56, 56))),
                         picture.pack_forget, lambda: name.configure(font=(UI, 20, "bold")), tighten, None):
                self.update_idletasks()
                if step is None or body.winfo_reqheight() <= body.winfo_height():
                    return
                step()
        hidden = "•" * 12
        pw = line(t("password"), hidden, lambda: self.copy_password(e["id"]))
        eye = small("eye", t("show_pw"), pw)
        shown = []

        def toggle():
            show = not shown
            shown[:] = [True] if show else []
            text = e["pass"] if len(e["pass"]) <= 60 else e["pass"][:59] + "…"
            pw.configure(text=text if show else hidden)
            pw._text_label.configure(wraplength=int((PANEL_WIDTH - 130) * self._get_window_scaling()), justify="left") if pw._text_label else None
            set_icon(eye, *(("eye_off", t("hide_pw")) if show else ("eye", t("show_pw"))))
            fit()                                                # a long password takes more lines
        eye.configure(command=toggle)
        fit()
        self._panel_pw, self._panel_eye = pw, eye                 # for tests
        self._panel_body = body

    def copy(self, text, title_key, wipe=True):
        self.to_clipboard(text, wipe)
        self.toast(t(title_key), countdown=CLIPBOARD_SECONDS if wipe else 0)

    def copy_password(self, entry_id):
        e = self.entry(entry_id)
        if not e:
            return
        if entry_id == self.selected and self.rerender == self.main_ui:
            self.to_clipboard(e["pass"])
            self._copied = (entry_id, time.time() + CLIPBOARD_SECONDS)
        else:
            self.copy(e["pass"], "toast_pw")
        self.used(entry_id)                                  # draws the details again, with the button that answers

    def _copy_tick(self):
        """The button of the details: red "Copy password", or green with the seconds left before the clipboard is cleared."""
        if self._copy_job:
            self.after_cancel(self._copy_job)
            self._copy_job = None
        b = getattr(self, "_copy_btn", None)
        if b is None or not b.winfo_exists():
            return
        left = self._copied[1] - time.time() if self._copied and self._copied[0] == self.selected else 0
        if left <= 0:
            return b.configure(text=t("sheet_pw"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER)
        b.configure(text=t("copied_btn", s=math.ceil(left)), fg_color=OK, hover_color=OK)
        self._copy_job = self.after(250, self._copy_tick)

    def used(self, entry_id, by_browser=False):
        """Counts one use. Each computer or phone counts its own; the sizes of the tiles change at the next unlock."""
        e = self.entry(entry_id)
        if not e:
            return
        device = settings.get("device")
        if not (isinstance(device, str) and 8 <= len(device) <= 32):
            device = secrets.token_hex(8)
            settings.save(device=device)
        sync.count_use(e, device, by_browser)
        self.persist()
        if entry_id == self.selected and self.rerender == self.main_ui:
            self.show_panel()

    def delete_entry(self, entry_id):
        """Always asks first, with the same words as the phone. Only then the tile leaves and the others close the space."""
        e = self.entry(entry_id)
        if not e:
            return
        win = Window(self, t("delete_title"), "440x230")
        ctk.CTkLabel(win, text=t("delete_title"), font=TITLE, text_color=COLOR_TEXT).pack(pady=(26, 8))
        name = e["site"] if len(e["site"]) <= 60 else e["site"][:59] + "…"
        ctk.CTkLabel(win, text=t("delete_msg", s=name), text_color=COLOR_TEXT_SECONDARY, wraplength=380).pack(padx=24)
        row = ctk.CTkFrame(win, fg_color="transparent")
        row.pack(side="bottom", pady=(0, 24))

        def go():
            win.destroy()
            now = self.entry(entry_id)
            if now:
                self.vault.entries.remove(now)
                self.persist()
                self.tiles.leave(entry_id, lambda: self.refresh(220))
        ctk.CTkButton(row, text=t("cancel"), width=150, height=44, corner_radius=14, fg_color=COLOR_BORDER, text_color=COLOR_TEXT, command=win.destroy).pack(side="left", padx=6)
        ctk.CTkButton(row, text=t("delete_btn"), width=150, height=44, corner_radius=14, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                      command=go).pack(side="left", padx=6)
        win.bind("<Escape>", lambda _ev: win.destroy())
        self._del_win = win                                      # for tests

    def entry_dialog(self, edit_id=None, prefill=None):
        """A new account, or the one with this id."""
        outer = Window(self, t("dlg_title"), "600x740")
        old = self.entry(edit_id) or {}
        others = [e for e in self.vault.entries if e["id"] != edit_id]
        look_ = {"pasta": old.get("pasta") or sync.least_used([e["pasta"] for e in others], self.shown_pasta()),
                 "color": old.get("color", sync.least_used([e["color"] for e in others], self.shown_colors())), "logo": old.get("logo")}
        foot = ctk.CTkFrame(outer, fg_color=COLOR_SIDEBAR, corner_radius=0)
        foot.pack(side="bottom", fill="x")
        win = ctk.CTkScrollableFrame(outer, fg_color="transparent")
        win.pack(fill="both", expand=True)

        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", padx=FORM_X, pady=(14, 12))
        preview = ctk.CTkLabel(head, text="", width=76, height=76, corner_radius=22)
        preview.pack(side="left")
        ctk.CTkLabel(head, text=t("edit_details" if old else "enter_details"), font=TITLE, text_color=COLOR_TEXT).pack(side="left", padx=16)
        s_e = self.field(win, "", label=t("site_name"))
        w_e = self.field(win, t("site_web_ph"), label=t("site_web"))
        u_e = self.field(win, "", label=t("user_email"))
        p_e = self.field(win, "", secret=True, label=t("password"))
        die = ctk.CTkButton(p_e.master, text="", width=48, height=p_e.cget("height"), corner_radius=12, fg_color=COLOR_SIDEBAR, hover_color=COLOR_BORDER,
                            command=lambda: (p_e.delete(0, "end"), p_e.insert(0, vt.generate_password())))
        set_icon(die, "dice", t("generate"))
        die.pack(side="right", padx=(8, 0), before=p_e.master.pack_slaves()[0])
        p_e.eye.place_configure(in_=p_e)                  # the eye stays inside the box, not over the die
        p_e.eye.lift()
        self._die = die                                   # for tests
        if not old.get("pass"):
            p_e.eye.invoke()                                  # a password that is already there stays hidden; a new one is shown while it is typed
        for box, value in ((s_e, old.get("site")), (w_e, old.get("url")), (u_e, old.get("user")), (p_e, old.get("pass"))):
            if value:
                box.insert(0, value)
        if prefill:
            s_e.insert(0, prefill["site"])
            w_e.insert(0, prefill["url"])

        looks = ctk.CTkFrame(win, fg_color="transparent")       # pasta and color

        def title(text):
            ctk.CTkLabel(looks, text=text, font=(UI, 15, "bold"), text_color=COLOR_TEXT).pack(anchor="w", padx=FORM_X, pady=(16, 8))
        chosen = ctk.CTkLabel(looks, text="", font=(UI, 15, "bold"), text_color=COLOR_TEXT)      # only the name of the chosen shape
        chosen.pack(anchor="w", padx=FORM_X, pady=(16, 8))
        grid = ctk.CTkScrollableFrame(looks, orientation="horizontal", height=156, fg_color="transparent")    # two rows that scroll sideways
        grid.pack(fill="x", padx=FORM_X - 4)
        shapes, colors = {}, {}

        def roll(event):                                          # the wheel over the shapes moves them, not the whole window
            grid._parent_canvas.xview_scroll(-1 if event.delta > 0 else 1, "units")
            return "break"
        grid._parent_canvas.configure(xscrollincrement=36)
        grid._parent_canvas.bind("<MouseWheel>", roll)
        grid.bind("<MouseWheel>", roll)

        def mark():
            color = sync.COLORS[look_["color"]]
            for key, b in shapes.items():
                on = key == look_["pasta"]
                b.configure(image=ctk.CTkImage(look.pasta_image(key, color, 120), size=(58, 58)), fg_color=COLOR_BORDER if on else COLOR_SIDEBAR,
                            border_color=COLOR_TEXT if on else COLOR_SIDEBAR)
            for n, b in colors.items():
                b.configure(border_color=COLOR_TEXT if n == look_["color"] else COLOR_BG)
            preview.configure(fg_color=look.tint(color), image=ctk.CTkImage(look.picture(look_, 120), size=(58, 58)))
            chosen.configure(text=t("logo_ok") if look_["logo"] else sync.ALL_PASTA_NAMES[sync.ALL_PASTA.index(look_["pasta"])])

        def cell(n, key, command):
            b = ctk.CTkButton(grid, text="", width=72, height=70, corner_radius=14, hover_color=COLOR_BORDER, border_width=2, command=command)
            b.grid(row=n % 2, column=n // 2, padx=4, pady=4)
            b.bind("<MouseWheel>", roll)
            return b

        def add(n, key):
            shapes[key] = cell(n, key, lambda k=key: (look_.update(pasta=k), mark()))
        wanted = self.shown_pasta()
        offered = [p for p in sync.ALL_PASTA if p in wanted or p == look_["pasta"]]
        for n, key in enumerate(offered):
            add(n, key)
        if settings.get("stellina") is not True and look_["pasta"] != "stellina":      # it comes with a star on GitHub
            def got():
                locked.destroy()
                add(len(offered), "stellina")
                look_.update(pasta="stellina", logo=None)
                mark()
            locked = cell(len(offered), "stellina", lambda: self.star_window(outer, got))
            locked.configure(text="?", compound="left", font=(UI, 18, "bold"), fg_color=COLOR_SIDEBAR, border_color=COLOR_SIDEBAR, text_color=COLOR_TEXT_SECONDARY,
                             image=ctk.CTkImage(look.pasta_image("stellina", "#6E6E6E", 120), size=(58, 58)))
            self._locked_star = locked                           # for tests
        title(t("color_title"))
        line = ctk.CTkFrame(looks, fg_color="transparent")
        line.pack(anchor="w", padx=FORM_X - 4)
        hues = self.shown_colors()
        inks = [n for n in range(len(sync.COLORS)) if n in hues or n == look_["color"]]
        for at, n in enumerate(inks):
            c = sync.COLORS[n]
            b = ctk.CTkButton(line, text="", width=48, height=48, corner_radius=24, fg_color=c, hover_color=c, border_width=3,
                              command=lambda n=n: (look_.update(color=n), mark()))
            b.grid(row=at // 8, column=at % 8, padx=4, pady=4)
            colors[n] = b
        mark()
        at = offered.index(look_["pasta"]) // 2 if look_["pasta"] in offered else 0
        columns = (len(offered) + 2) // 2
        outer.after(120, lambda: grid.winfo_exists() and grid._parent_canvas.xview_moveto(max(0, at - 2) / columns))     # the chosen one is in sight
        self._shape_buttons, self._color_buttons = shapes, colors   # for tests
        self._looks = looks
        looks.pack(fill="x")

        icon_row = ctk.CTkFrame(win, fg_color="transparent")
        icon_row.pack(fill="x", padx=FORM_X, pady=(20, 16))
        status = ctk.CTkLabel(icon_row, text=t("logo_ok") if look_["logo"] else t("no_logo"), text_color=COLOR_TEXT_SECONDARY)
        status.pack(side="left")

        def load_img():
            path = filedialog.askopenfilename(parent=outer, filetypes=[(t("images"), "*.png *.jpg *.jpeg *.ico")])
            if not path:
                return
            try:
                img = Image.open(path, formats=("PNG", "JPEG", "ICO"))      # nothing else is ever read
                if img.width * img.height > 40_000_000:      # refuse absurd images instead of filling the memory
                    raise ValueError("image too large")
                img = img.convert("RGBA")
            except Exception:
                return messagebox.showerror(t("error"), t("bad_image"), parent=outer)
            img.thumbnail((100, 100))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            set_logo(base64.b64encode(buf.getvalue()).decode())

        def set_logo(b64):
            look_["logo"] = b64
            status.configure(text=t("logo_ok") if b64 else t("no_logo"))
            drop.pack(side="right", padx=(0, 8)) if b64 else drop.pack_forget()
            mark()

        def save():
            if not s_e.get().strip():
                return messagebox.showwarning(t("missing_title"), t("missing_msg"), parent=outer)
            now = self.entry(edit_id)
            if edit_id and now is None:                       # deleted on another device while this window was open: it is a new account
                now = {}
            # keep any field this window does not know about, so editing never loses data
            new = dict(now or {})
            new.update({"site": s_e.get().strip(), "user": u_e.get(), "pass": p_e.get(), **look_})
            host = vt.normalize_host(w_e.get())
            if host:
                new["url"] = host
            else:
                new.pop("url", None)
            if now:
                self.vault.entries[self.vault.entries.index(now)] = new
            else:
                self.vault.entries.append(new)
            if self.persist():
                self.selected = new["id"]
                self.refresh()
                outer.destroy()

        ctk.CTkButton(icon_row, text=t("load_icon"), fg_color=COLOR_BORDER, hover_color=look.HOVER, text_color=COLOR_TEXT, command=load_img).pack(side="right")
        drop = ctk.CTkButton(icon_row, text=t("logo_drop"), width=90, fg_color="transparent", text_color=COLOR_TEXT_SECONDARY, command=lambda: set_logo(None))
        if look_["logo"]:
            drop.pack(side="right", padx=(0, 8))
        foot.grid_columnconfigure(0, weight=2, uniform="f")
        foot.grid_columnconfigure(1, weight=3, uniform="f")
        ctk.CTkButton(foot, text=t("cancel"), fg_color=COLOR_BORDER, hover_color=look.HOVER, text_color=COLOR_TEXT, height=48, corner_radius=16,
                      font=(UI, 15, "bold"), command=outer.destroy).grid(row=0, column=0, sticky="ew", padx=(FORM_X + 6, 6), pady=14)
        ctk.CTkButton(foot, text=t("save"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, height=48, corner_radius=16,
                      font=(UI, 15, "bold"), command=save).grid(row=0, column=1, sticky="ew", padx=(6, FORM_X + 22), pady=14)

    # ------------------------------------------------------ Help: lost Authenticator, lost password, restore from a backup
    def main_button(self, parent, text, command):
        return ctk.CTkButton(parent, text=text, fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                             width=320, height=46, font=(UI, 15, "bold"), corner_radius=14, command=command)

    def link_button(self, parent, text, command):
        return ctk.CTkButton(parent, text=text, fg_color="transparent", hover=False, height=24, text_color=COLOR_TEXT_SECONDARY,
                             command=command)

    def help_button(self):
        """Top left of the login screen."""
        b = ctk.CTkButton(self, text=t("help"), image=settings_icon("help", 18, OK_TEXT), width=88, height=34, corner_radius=17,
                      font=(UI, 13, "bold"), fg_color=COLOR_CARD, border_width=2, border_color=OK_TEXT, text_color=OK_TEXT,
                      command=self.show_help)
        b.place(x=20, y=26)
        b._text_label.grid_configure(pady=(0, 3))                 # Tk puts the word a little low in the pill

    def _help_page(self, title, text=""):
        """An empty page of the Help window, which opens if it is not there yet. Fill it, then call _help_fit()."""
        if self._help_win is None or not self._help_win.winfo_exists():
            win = self._help_win = Window(self, t("help"))
            win.resizable(False, False)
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
        """keep=True: the backup being restored is still needed (the new password comes next). So it is during the first run, where
        the page under this window works on it."""
        keep = keep or self._first_run()
        win, self._help_win = self._help_win, None
        if win is not None and win.winfo_exists():
            win.destroy()
        if not keep:
            self._new_drive = None
        if not keep and self.source:
            self.source = None
            vt.drop_stage()

    def _first_run(self):
        """There is no vault on this computer yet."""
        return not self.vault and not vt.vault_path().exists()

    def show_help(self):
        f = self._help_page(t("help_title"))
        for icon, color, title, need, command in (("authenticator", "#3F8F3A", "lost_auth", "auth_need", self.show_lost_auth),
                                                  ("password", COLOR_PRIMARY, "forgot_pw", "forgot_need", self.show_forgot),
                                                  ("backup", "#73BC47", "restore_title", "restore_need", self.show_restore))[:2 if self._first_run() else 3]:
            self._help_row(f, icon, color, t(title), t("need", x=t(need)), command)
        ctk.CTkButton(f, text=t("gh_guide"), image=settings_icon("github", 18, "#FFFFFF"), width=420, height=44, corner_radius=22, font=(UI, 14, "bold"),
                      fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY,
                      command=lambda: webbrowser.open(guide_url())).pack(pady=(8, 0))
        self.link_button(f, t("close"), self.close_help).pack(pady=(10, 0))
        self._help_fit()

    def _help_row(self, parent, icon, color, title, need, command):
        """One choice of the Help window: a colored circle with the icon, the title, what is needed, an arrow."""
        k = 4
        circle = Image.new("RGBA", (38 * k, 38 * k), look.rgb(color) + (0,))
        ImageDraw.Draw(circle).ellipse((0, 0, 38 * k - 1, 38 * k - 1), fill=color)
        sign = Image.open(asset(f"icons/{icon}.png")).getchannel("A").resize((20 * k, 20 * k), Image.LANCZOS)
        circle.paste((255, 255, 255, 255), (9 * k, 9 * k), sign)
        b = ctk.CTkButton(parent, text="", width=420, height=62, corner_radius=31, fg_color=COLOR_INPUT, hover_color=COLOR_INPUT, command=command)
        b.title = title                                           # for tests
        b.pack(pady=4)
        parts = [ctk.CTkLabel(b, text="", image=ctk.CTkImage(circle, size=(38, 38)), width=38, height=38),
                 ctk.CTkLabel(b, text=title, font=(UI, 14, "bold"), text_color=COLOR_TEXT, height=20),
                 ctk.CTkLabel(b, text=need, font=(UI, 12), text_color=COLOR_TEXT_SECONDARY, height=16, wraplength=310, justify="left", anchor="w"),
                 ctk.CTkLabel(b, text="\u203a", font=(UI, 22), text_color=COLOR_TEXT_SECONDARY, width=12, height=24)]
        for part, place in zip(parts, (dict(x=12, rely=.5, anchor="w"), dict(x=62, y=13), dict(x=62, y=33), dict(relx=1.0, x=-20, rely=.5, anchor="e"))):
            part.place(**place)
        b.update_idletasks()                                      # a long "you need" goes on two lines: the row grows with it
        b.configure(height=max(62, parts[2].winfo_reqheight() / b._get_widget_scaling() + 46))
        for w in (b, *parts):
            w.configure(cursor="hand2")
        for part in parts:
            part.bind("<Button-1>", lambda e: command())

    def _help_back(self, f):
        """Back: from a page about the backup to the restore page, otherwise to the list."""
        self.link_button(f, t("back"), self.show_restore if self.source and not self._first_run() else self.show_help).pack(pady=(4, 0))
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
        if not self.source:
            ctk.CTkButton(f, text=t("restore_drive"), image=settings_icon("cloud"), fg_color=COLOR_CARD, text_color=COLOR_TEXT, border_width=1,
                          border_color=COLOR_BORDER, width=320, height=42, command=self.restore_from_drive).pack(pady=(0, 8))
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

    def pick_backup(self, first=False):
        path = filedialog.askopenfilename(parent=self._help_win or self, title=t("restore_pick"), filetypes=[("NSS backup", "*.json"), ("*", "*.*")])
        if not path:
            return
        try:
            self.source = vt.stage_backup(Path(path).read_text("utf-8"))
        except vt.VaultError as e:
            return messagebox.showerror(t("error"), t("err_" + str(e)))
        except (OSError, UnicodeDecodeError):
            return messagebox.showerror(t("error"), t("file_read_err"))
        self.source_name, self._new_drive = Path(path).name, None
        self.setup_unlock() if first else self.show_restore()

    def _put_in_place(self, v):
        """The backup was opened: now it becomes the vault. True if there is nothing to do or it worked."""
        if not self.source:
            return True
        first = self._first_run()
        try:
            v.put_in_place()
        except OSError as e:
            self.close_help()
            messagebox.showerror(t("error"), t("save_failed", e=e))
            return False
        self.source = None
        self.close_menu()
        if self._new_drive:                                       # it came from Google Drive: it stays connected
            v.data["drive"], self._new_drive = self._new_drive, None
            try:
                v.save()
            except OSError:                                       # the vault is in its place; the account can be connected again
                v.data.pop("drive", None)
        if not first:
            messagebox.showinfo(t("restore_title"), t("restore_done"))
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
            first = self._first_run()
            if not self._put_in_place(v):
                return self.show_login() if vt.vault_path().exists() else self.show_setup()
            self.vault, self.last_activity, self._sizes, self.selected = v, time.time(), None, None
            codes, v.new_codes = v.new_codes, None
            if not codes:
                messagebox.showinfo(t("newpw_title"), t("newpw_done2" if two else "newpw_done", n=left))
            if first and not codes:
                return self.setup_news(t("first_done"))
            self.main_ui()
            if codes:                                    # a vault of NSS 1.1: every old code was replaced
                self.show_codes(codes, t("codes_new_title"), t("migr_text"))
        ctk.CTkButton(f, text=t("save"), fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER, text_color=COLOR_ON_PRIMARY, width=320, height=42,
                      command=save).pack(pady=(16, 8))

    # ------------------------------------------------------ codes, password, reset
    def show_codes(self, codes, title, text):
        """Shows recovery codes once, with Copy, Print and an "I've saved them" check."""
        win = Window(self, title, "520x690")
        win.protocol("WM_DELETE_WINDOW", lambda: None)            # they cannot be skipped
        ctk.CTkLabel(win, text=title, font=TITLE, text_color=COLOR_TEXT).pack(pady=(20, 6))
        ctk.CTkLabel(win, text=text, text_color=COLOR_TEXT_SECONDARY, wraplength=420, justify="center").pack(padx=20)
        self.codes_box(win, codes)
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
        win = Window(self, title, f"440x{300 + 56 * len(extra)}")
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

    RESET_KEYS = ("lang", "autolock", "leave_lock", "browser", "grow", "hide_pasta", "hide_color", "drive_auto", "news", "news_at", "news_tag")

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
        self.autolock, self.leave_lock, self._sizes = "5", "never", None
        self.close_menu()
        self.main_ui()
        self.toast(t("reset_set_done"))

    def wipe_all(self):
        """Deletes the vault, its safety copies and the settings from this computer, after two confirmations."""
        if not messagebox.askyesno(t("st_wipe"), t("wipe_confirm"), icon="warning"):
            return
        word = t("wipe_word")
        win = Window(self, t("st_wipe"), "420x240")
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
            self.autolock, self.leave_lock = "5", "never"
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
        win = Window(self, t("new_auth_title"), "460x780")
        box = ctk.CTkFrame(win, fg_color="transparent")
        box.pack(expand=True)

        def done(secret, codes):
            try:
                self.vault.reset_mfa(secret, codes)
            except OSError as e:
                return messagebox.showerror(t("error"), t("save_failed", e=e), parent=win)
            win.destroy()
            self.toast(t("new_auth_active"))
        self.build_enroll(lambda _n, _back: (self.clear(box), box)[1], done)


if __name__ == "__main__":
    App().mainloop()
