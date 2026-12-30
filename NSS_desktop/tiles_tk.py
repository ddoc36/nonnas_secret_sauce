"""The pantry: one canvas with a tile for every account, big for the ones you use most. Click a tile, or use the arrow keys."""
import tkinter as tk
from tkinter import font as tkfont

import customtkinter as ctk
from PIL import Image, ImageTk

import look
import motion

GAP, RADIUS, PAD = 14, 26, 18
PICTURE = {2: 190, 1: 124, 0: 92}               # the pasta in the large, medium and small tile
NAME = {2: 32, 1: 25, 0: 20}
ROW = 96                                        # the smallest height of one unit of the grid (4 columns)


class Tiles(ctk.CTkFrame):
    def __init__(self, parent, on_pick, font):
        super().__init__(parent, fg_color="transparent")
        self.on_pick, self.font = on_pick, font
        self.canvas = tk.Canvas(self, bg=look.BG, highlightthickness=0, bd=0, takefocus=1)
        self.bar = ctk.CTkScrollbar(self, command=self.canvas.yview, fg_color="transparent")
        self.canvas.configure(yscrollcommand=self._scrolled)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.entries, self.sizes, self.selected, self.boxes, self._keep, self._job, self._size = [], [], None, {}, [], None, None
        self._off, self._art, self._stop = {}, {}, None         # tiles on their way: {id: (dx, dy)}; their pictures; how to stop them
        self.canvas.bind("<Configure>", lambda ev: self._size != (ev.width, ev.height) and self._later())
        for ev, step in (("<Left>", -1), ("<Right>", 1), ("<Up>", -1), ("<Down>", 1)):
            self.canvas.bind(ev, lambda _e, s=step: self._move(s))
        for ev, d in (("<Button-4>", -1), ("<Button-5>", 1)):
            self.canvas.bind(ev, lambda _e, d=d: self._wheel(d))
        self.canvas.bind("<MouseWheel>", lambda ev: self._wheel(-1 if ev.delta > 0 else 1))

    def _scrolled(self, a, b):
        self.bar.set(a, b)
        if float(a) <= 0 and float(b) >= 1:
            self.bar.pack_forget()
        elif not self.bar.winfo_ismapped():
            self.bar.pack(side="right", fill="y", padx=(6, 0))

    def _wheel(self, d):
        if self.bar.winfo_ismapped():
            self.canvas.yview_scroll(d * 2, "units")

    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(30, self.draw)

    def show(self, items, selected, was=None, ms=0, arrive=False):
        """items: [(entry, size)] from the most used down; selected: the id of an entry.
        was, ms: the tiles glide from those places (see places). arrive: they come in one after the other (just unlocked)."""
        self.entries, self.sizes, self.selected = [e for e, _ in items], [s for _, s in items], selected
        self.draw()
        if arrive:
            self.arrive()
        elif was:
            self.glide(was, ms)

    # -- movement: every tile is drawn at its final place, then moved back and brought there
    def places(self):
        """Where the tiles are now, also in the middle of a movement."""
        return {i: (b[0] + self._off.get(i, (0, 0))[0], b[1] + self._off.get(i, (0, 0))[1]) for i, b in self.boxes.items()}

    def _put(self, i, dx, dy):
        x, y = self._off.get(i, (0, 0))
        dx, dy = round(dx), round(dy)
        if (dx, dy) != (x, y):
            self.canvas.move("t" + i, dx - x, dy - y)
            self._off[i] = (dx, dy)

    def glide(self, was, ms):
        far = {i: (was[i][0] - b[0], was[i][1] - b[1]) for i, b in self.boxes.items() if i in was}
        far = {i: d for i, d in far.items() if d != (0, 0)}
        if not far or not motion.allowed():
            return

        def step(now):
            left = 1 - motion.ease(now / ms)
            for i, (dx, dy) in far.items():
                self._put(i, dx * left, dy * left)
        self._stop = motion.run(self.canvas, ms, step)

    def slide(self, dx, ms=180):
        self.glide({i: (x + dx, y) for i, (x, y, _w, _h) in self.boxes.items()}, ms)

    def arrive(self):
        ids, k = list(self.boxes)[:12], self._get_widget_scaling()
        if not motion.allowed():
            return
        for i in ids:
            self.canvas.itemconfigure("t" + i, state="hidden")

        def step(now):
            for n, i in enumerate(ids):
                p = (now - min(n, 7) * 35) / 240
                if p >= 0:
                    self.canvas.itemconfigure("t" + i, state="normal")
                    self._put(i, 0, 18 * k * (1 - motion.ease(p)))
        self._stop = motion.run(self.canvas, 7 * 35 + 240, step)

    def leave(self, i, done):
        """The tile gets smaller and goes away, then done()."""
        tag, box, im = "t" + i, self.boxes.get(i), self._art.get(i)
        if not box or not im or not motion.allowed() or not self.canvas.winfo_ismapped():
            return done()
        c, (x, y, w, h) = self.canvas, box
        c.delete(tag)
        shown = c.create_image(x + w / 2, y + h / 2, tags="leaving")

        def step(now):
            s = 1 - .4 * now / 120
            small = im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.BILINEAR)
            small.putalpha(small.getchannel("A").point(lambda a: round(a * (1 - now / 120))))
            self._leaving = ImageTk.PhotoImage(small)
            c.itemconfigure(shown, image=self._leaving)
        self._stop = motion.run(c, 120, step, done)

    def draw(self):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        if self._stop:
            self._stop()
        c, k = self.canvas, self._get_widget_scaling()
        c.delete("all")
        self._keep, self.boxes, self._off, self._art = [], {}, {}, {}
        W, H = c.winfo_width(), c.winfo_height()
        self._size = (W, H)
        if W < 80 or not self.entries:
            c.configure(scrollregion=(0, 0, W, H))
            return
        cols = 4 if W / k >= 620 else 2
        places, gap = look.slots(self.sizes, cols), GAP * k
        cw = (W + gap) / cols
        grown = any(self.sizes)
        need = 6 if cols == 4 else 12
        uh = max((H + gap) / need, (ROW if cols == 4 else ROW / 2) * k) if len(self.entries) > 3 or grown else ROW * k * (1 if cols == 4 else .6)
        bottom = 0
        for e, size, (x, y, w, h) in zip(self.entries, self.sizes, places):
            x0, y0, x1, y1 = round(x * cw), round(y * uh), round((x + w) * cw - gap), round((y + h) * uh - gap)
            self._tile(e, size if cols == 4 or size < 2 else 1, x0, y0, x1 - x0, y1 - y0, k, grown)
            bottom = max(bottom, y1)
        c.configure(scrollregion=(0, 0, W, max(bottom, H)), yscrollincrement=round(20 * k))

    def _tile(self, e, size, x, y, w, h, k, grown):
        c, on, tag = self.canvas, e["id"] == self.selected, "t" + e["id"]
        color = look.color_of(e)
        pic = round(min(PICTURE[size if grown else 1] * k, w * .56, h * .6))
        im = look.rounded(w, h, round(RADIUS * k), look.tint(color, on), look.TEXT if on else None).copy()
        art = look.picture(e, pic)
        im.alpha_composite(art, (max(0, w - pic - round(16 * k)), max(0, h - pic - round(12 * k))))
        photo = ImageTk.PhotoImage(im)
        self._art[e["id"]] = im
        self._keep.append(photo)
        c.create_image(x, y, image=photo, anchor="nw", tags=tag)
        room, px = w - 2 * PAD * k, round(NAME[size if grown else 0] * k)
        f = tkfont.Font(self, family=self.font, size=-px, weight="bold")
        name = self._fit(e["site"], f, room, 2 if h > 120 * k else 1)
        t = c.create_text(x + PAD * k, y + (PAD - 4) * k, text=name, anchor="nw", fill=look.TEXT, font=f, tags=tag)
        small = tkfont.Font(self, family=self.font, size=-round(14 * k))
        under = c.bbox(t)[3] + 4 * k
        if e["user"] and under + 20 * k < y + h - pic * .8:
            c.create_text(x + PAD * k, under, text=self._fit(e["user"], small, room, 1), anchor="nw", fill=look.TEXT2, font=small, tags=tag)
        c.tag_bind(tag, "<Button-1>", lambda _ev, i=e["id"]: (c.focus_set(), self.on_pick(i)))
        c.tag_bind(tag, "<Enter>", lambda _ev: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda _ev: c.configure(cursor=""))
        self.boxes[e["id"]] = (x, y, w, h)

    @staticmethod
    def _fit(text, f, room, lines):
        """The text on at most so many lines, broken between words, with "…" if it is too long."""
        out, words = [], text.split() or [""]
        while words and len(out) < lines:
            line = words.pop(0)
            while words and f.measure(line + " " + words[0]) <= room:
                line += " " + words.pop(0)
            if words and len(out) == lines - 1:
                line += "…"
            if f.measure(line) > room:
                while len(line) > 1 and f.measure(line.rstrip("…") + "…") > room:
                    line = line.rstrip("…")[:-1]
                line = line.rstrip("…") + "…"
            out.append(line)
        return "\n".join(out)

    def _move(self, step):
        ids = [e["id"] for e in self.entries]
        if ids:
            i = ids.index(self.selected) + step if self.selected in ids else 0
            self.on_pick(ids[max(0, min(i, len(ids) - 1))])
            x = self.boxes.get(self.selected)
            region = str(self.canvas.cget("scrollregion")).split()
            if x and len(region) == 4 and float(region[3]) > self.canvas.winfo_height():
                self.canvas.yview_moveto(max(0, x[1] - 40) / float(region[3]))
        return "break"
