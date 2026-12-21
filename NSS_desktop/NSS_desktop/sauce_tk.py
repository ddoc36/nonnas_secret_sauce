"""The sauce that rises before the auto-lock (desktop version of docs/sauce.js in the phone app).

During the last 10 seconds of inactivity, tomato sauce fills the window from the bottom up: layered waves that sway,
bubbles that rise and pop on the surface, little pieces of tomato and basil. Any mouse movement, click or key makes it
drain away. When it reaches the top, the app locks underneath and the sauce drains to show the unlock screen.
"""
import math
import os
import sys
import random
import time
import tkinter as tk

FPS_MS = 33
# (offset below the surface in px, colour): a fine stepped gradient, lighter near the top, darker deep down
LAYERS = [(0, "#DE3A22"), (14, "#D6331D"), (32, "#CD2D19"), (56, "#C32815"), (86, "#B82312"), (122, "#AC1F10"),
          (166, "#9F1B0D"), (218, "#92170B"), (280, "#851409"), (352, "#781107"), (436, "#6B0E06")]


def _ease(x):
    x = min(1.0, max(0.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def _ease_in(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class SauceRise:
    """progress() -> 0..1 (how far it should be), or < 0 when the person is back. on_full() locks the app."""

    def __init__(self, root, progress, on_full, on_gone=None, bg="#0A0A0A"):
        self.root, self.progress, self.on_full, self.on_gone = root, progress, on_full, on_gone
        self.snapshot = self._snapshot()          # the window as it is now, drawn under the sauce (a canvas cannot be see-through)
        self.canvas = tk.Canvas(root, highlightthickness=0, bd=0, bg=bg)
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(self.canvas)
        self.mode, self.level, self.start, self.t0 = "rise", 0.0, 0.0, time.time()
        self.bubbles, self.pops, self.bumps, self.spawn = [], [], [], 0.0
        self.flecks = [dict(x=random.random(), d=0.04 + random.random() * 0.96, r=1 + random.random() * 2,
                            v=(random.random() - .5) * .012, ph=random.random() * 6.28,
                            c="#4E9A3C" if i % 9 == 0 else ("#F07A5C" if i % 3 == 0 else "#5A0D05")) for i in range(46)]
        self.last = time.time()
        self.done = False
        self.job = root.after(FPS_MS, self._frame)

    def _snapshot(self):
        try:
            from PIL import ImageGrab, ImageTk
            self.root.update_idletasks()
            x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
            w, h = self.root.winfo_width(), self.root.winfo_height()
            extra = {"xdisplay": os.environ.get("DISPLAY")} if sys.platform.startswith("linux") else {}
            img = ImageGrab.grab(bbox=(x, y, x + w, y + h), **extra).convert("RGB").resize((w, h))
            if all(lo == hi for lo, hi in img.getextrema()):      # a blank picture means the capture did not work
                return None
            return ImageTk.PhotoImage(img)
        except Exception:                          # no screen capture here: the canvas only covers the sauce itself
            return None

    # the surface height (px, positive = up) at x
    def _surface(self, x, t, w, phase=0.0):
        a = 7 + 5 * min(1.0, self.level * 1.5)
        y = a * (0.55 * math.sin(x * 0.011 + t * 1.6 + phase) + 0.3 * math.sin(x * 0.027 - t * 2.3 + 1.3 + phase)
                 + 0.15 * math.sin(x * 0.061 + t * 3.1 + phase * 2))
        y += 6 * math.sin(t * 0.7 + phase) * (x / max(w, 1) - 0.5) * 2
        for b in self.bumps:
            dx = (x - b["x"]) / b["w"]
            y += b["h"] * math.exp(-dx * dx)
        return y

    def _frame(self):
        try:
            self._step()
        except tk.TclError:                         # the window was closed while the sauce was on screen
            self.stop()

    def _step(self):
        now = time.time()
        dt, self.last = min(0.05, now - self.last), now
        t = now - self.t0
        p = self.progress()
        if self.mode == "rise":
            if p < 0:
                self.mode, self.from_level, self.start = "drain", self.level, now
            else:
                self.level = _ease(p)
                if p >= 1:
                    self.mode, self.level, self.start = "full", 1.0, now
        elif self.mode == "full":
            if now - self.start > 0.26 and not self.done:
                self.done = True
                self.on_full()
                self.mode, self.from_level, self.start = "reveal", 1.0, now + 0.12
        else:
            dur = 1.15 if self.mode == "reveal" else 0.65
            k = max(0.0, (now - self.start) / dur)
            self.level = self.from_level * (1 - _ease_in(k))
            if k >= 1:
                return self.stop(gone=True)
        self._draw(t, dt)
        self.job = self.root.after(FPS_MS, self._frame)

    def _draw(self, t, dt):
        c = self.canvas
        W, H = max(self.root.winfo_width(), 2), max(self.root.winfo_height(), 2)
        top = H + 14 - self.level * (H + 40)                        # y of the surface (waves included)
        c.delete("all")
        tk.Misc.lift(c)                            # stays above a screen drawn underneath (the unlock screen after the lock)
        xs = list(range(0, W + 9, 8))
        if self.snapshot is not None and self.mode in ("rise", "drain"):
            cut = 0                                # the app, frozen as it was, behind the sauce
            c.place_configure(y=0, relheight=1, height=0)
            c.create_image(0, 0, image=self.snapshot, anchor="nw")
        else:                                      # the canvas covers only the sauce: the live screen shows above it
            crest = min(top - 7 - self._surface(x, t, W, 2.1) for x in xs)
            cut = max(0, min(H - 1, int(crest)))
            c.place_configure(y=cut, relheight=0, height=max(1, H - cut))
        if top >= H + 12:
            return
        oy = -cut

        def poly(dy, phase, colour, flat=1.0):
            pts = []
            for x in xs:
                pts += [x, top + dy - self._surface(x, t, W, phase) * flat + oy]
            pts += [W, H + oy + 2, 0, H + oy + 2]
            c.create_polygon(pts, fill=colour, outline="")

        poly(-7, 2.1, "#7A1209")                                   # back layer, darker and out of phase
        for k, (dy, colour) in enumerate(LAYERS):                  # body: lighter near the skin, darker deep down
            if top + dy < H:
                poly(dy, 0.0, colour, flat=max(0.1, 1 - k * 0.11))
        # little pieces in the sauce
        for f in self.flecks:
            f["x"] = (f["x"] + f["v"] * dt) % 1
            fx = f["x"] * W
            fy = top + 10 + f["d"] * (H - top) + 3 * math.sin(t * 1.3 + f["ph"])
            if top - self._surface(fx, t, W) + 3 < fy < H + 4:
                r = f["r"]
                c.create_oval(fx - r, fy - r + oy, fx + r, fy + r + oy, fill=f["c"], outline="")
        # bubbles
        self.spawn += dt * (9 if self.mode in ("rise", "full") else 3) * max(0.3, self.level)
        while self.spawn > 1:
            self.spawn -= 1
            depth = H - top
            if depth > 30:
                self.bubbles.append(dict(x=10 + random.random() * (W - 20), y=top + 20 + random.random() * depth,
                                         r=1.5 + random.random() * 5.5, v=30 + random.random() * 70, ph=random.random() * 6.28))
        for b in list(self.bubbles):
            b["y"] -= b["v"] * dt * (1 + b["r"] / 8)
            b["x"] += math.sin(t * 3 + b["ph"]) * 0.35
            sy = top - self._surface(b["x"], t, W)
            if b["y"] - b["r"] <= sy:                               # reached the skin: blub
                self.bubbles.remove(b)
                if b["r"] > 2.5:
                    self.bumps.append(dict(x=b["x"], w=b["r"] * 2.6, h=0.0, life=0.0, max=b["r"] * 0.9))
                    self.pops.append(dict(x=b["x"], r=b["r"], life=0.0))
                continue
            x, y, r = b["x"], b["y"] + oy, b["r"]
            c.create_oval(x - r, y - r, x + r, y + r, outline="#F7A58C", width=1, fill="")
            c.create_oval(x - r * .6, y - r * .6, x - r * .1, y - r * .1, fill="#FFD9CC", outline="")
        # glossy line of the surface
        line = []
        for x in xs:
            line += [x, top - self._surface(x, t, W) + oy]
        c.create_line(line, fill="#F59A80", width=2, smooth=True)
        for b in list(self.bumps):
            b["life"] += dt
            k = b["life"] / 0.45
            b["h"] = b["max"] * math.sin(math.pi * min(1.0, k))
            if k >= 1:
                self.bumps.remove(b)
        for o in list(self.pops):
            o["life"] += dt
            k = o["life"] / 0.35
            if k >= 1:
                self.pops.remove(o)
                continue
            y = top - self._surface(o["x"], t, W) + oy
            rx, ry = o["r"] * (1 + 2.2 * k), o["r"] * 0.45 * (1 + k)
            shade = int(0xF0 - 0x40 * k)
            c.create_oval(o["x"] - rx, y - ry, o["x"] + rx, y + ry, outline=f"#{shade:02X}{int(shade * .8):02X}{int(shade * .7):02X}", width=1)

    def stop(self, gone=False):
        try:
            self.root.after_cancel(self.job)
        except Exception:
            pass
        try:
            self.canvas.destroy()
        except Exception:
            pass
        if gone and self.on_gone:
            self.on_gone()
