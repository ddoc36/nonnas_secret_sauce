"""How NSS looks: the black palette, the typeface, the pasta drawings and the size of the tiles. The phone app has the same in style.css."""
import base64
import io
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from sync import ALL_PASTA, COLORS, PASTA

BG, BAR, CARD, INPUT, BORDER = "#000000", "#161616", "#1C1C1B", "#262626", "#3A3A38"
TEXT, TEXT2 = "#F4F4F2", "#C4C4C0"
RED, RED_HOVER, RED_TEXT, GREEN, GREEN_TEXT = "#C83722", "#AC2F1D", "#FF8D78", "#2F6B45", "#8FCF5F"
HOVER, OFF = "#4A4A48", "#5A5A57"                 # a grey button under the mouse, a switch that is off

PALETTES = {
    "dark": dict(BG=BG, BAR=BAR, CARD=CARD, INPUT=INPUT, BORDER=BORDER, TEXT=TEXT, TEXT2=TEXT2, RED_TEXT=RED_TEXT, GREEN_TEXT=GREEN_TEXT, HOVER=HOVER, OFF=OFF),
    "light": dict(BG="#FAF5EF", BAR="#FFFFFF", CARD="#FFFFFF", INPUT="#F0E9E1", BORDER="#DDD2C5", TEXT="#1D1A18", TEXT2="#5F5751",
                  RED_TEXT="#B02E1B", GREEN_TEXT="#2F7D2A", HOVER="#CFC2B3", OFF="#B8ADA1")}


def set_theme(name):
    """Light or dark, for everything drawn from now on."""
    globals().update(PALETTES["light" if name == "light" else "dark"])


def asset(name):
    """Path of a file in assets/, also inside the PyInstaller executable."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "assets" / name


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    """The color between a (t=0) and b (t=1)."""
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def color_of(e):
    return COLORS[e.get("color", 0) % len(COLORS)]


def tint(color, selected=False):
    """The background of a tile: a little of the account's color on black."""
    return mix(BAR, color, .32 if selected else .16)


@lru_cache(maxsize=256)
def pasta_image(pasta, color, size):
    """One piece of pasta in this color. The PNG holds, in two channels, how it looks in black and in white: every other color
    lies between the two."""
    pasta = pasta if pasta in ALL_PASTA else PASTA[0]
    im = Image.open(asset(f"pasta/{pasta}.png")).convert("RGBA").resize((size, size), Image.LANCZOS)
    dark, light, _, alpha = im.split()
    span = ImageChops.subtract(light, dark)
    parts = [ImageChops.add(dark, span.point(lambda v, c=c: v * c // 255)) for c in rgb(color)]
    out = Image.merge("RGBA", (*parts, alpha))
    if pasta == "panzerotto":                                 # the filling keeps its own colors, whatever the account's is
        out.alpha_composite(Image.open(asset("pasta/panzerotto_top.png")).convert("RGBA").resize((size, size), Image.LANCZOS))
    return out


def icon_image(b64):
    """The icon that the person chose for an account, or None (also for anything that is not a small, valid picture)."""
    if not b64 or not isinstance(b64, str) or len(b64) > 400_000:
        return None
    try:
        src = Image.open(io.BytesIO(base64.b64decode(b64, validate=True)), formats=("PNG",))
        if src.width * src.height > 1_000_000:                 # a crafted "image bomb" from an imported vault: ignored
            return None
        return src.convert("RGBA")
    except Exception:
        return None


def picture(e, size):
    """What stands for an account: its own icon if it has one, otherwise its piece of pasta."""
    icon = icon_image(e.get("logo"))
    if icon is None:
        return pasta_image(e.get("pasta"), color_of(e), size)
    k = size * .86 / max(icon.size)
    icon = icon.resize((max(1, round(icon.width * k)), max(1, round(icon.height * k))), Image.LANCZOS)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    im.paste(icon, ((size - icon.width) // 2, (size - icon.height) // 2))
    return im


@lru_cache(maxsize=256)
def rounded(w, h, r, fill, line=None):
    """A smooth rounded rectangle (tkinter's own have jagged corners)."""
    S = 3
    im = Image.new("RGBA", (w * S, h * S), rgb(fill) + (0,))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * S - 1, h * S - 1), r * S, fill=fill, outline=line, width=3 * S if line else 0)
    return im.resize((w, h), Image.LANCZOS)


def slots(sizes, cols):
    """[(column, row, width, height)] for tiles that come from the most used down (sync.ranking). Rows are small units.
    4 columns: the large tile is 2x4 units, a medium one 1x3, a small one 1x2, all equal 1x3. 2 columns (narrow windows and phones):
    1x8, 1x6, 1x4 and 1x5."""
    n = len(sizes)
    if not any(sizes):
        h = 3 if cols == 4 else 5
        return [(i % cols, i // cols * h, 1, h) for i in range(n)]
    if cols == 4:
        first = [(0, 0, 2, 4), (2, 0, 1, 3), (2, 3, 1, 3), (3, 0, 1, 2), (3, 2, 1, 2), (3, 4, 1, 2), (0, 4, 1, 2), (1, 4, 1, 2)]
        return [first[i] if i < 8 else (i % 4, 6 + (i - 8) // 4 * 2, 1, 2) for i in range(n)]
    first = [(0, 0, 1, 8), (1, 0, 1, 6), (1, 6, 1, 6), (0, 8, 1, 4)]
    return [first[i] if i < 4 else (i % 2, 12 + (i - 4) // 2 * 4, 1, 4) for i in range(n)]
