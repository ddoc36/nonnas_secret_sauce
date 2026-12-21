"""GUI test of the small surprises (needs a display; on a headless Linux box run it with xvfb-run)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path.insert(0, str(ROOT))
import tkinter as tk
import customtkinter as ctk, pyotp
from PIL import ImageGrab
import main, vault as vt, settings, eggs_tk

SHOTS = Path(os.environ.get("NSS_SHOTS", Path(tempfile.gettempdir()) / "nss_shots")); SHOTS.mkdir(exist_ok=True)
main.COOK_MIN_SECONDS = 0.3
msgs = []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda t, m, _n=name, **k: msgs.append((_n, t, m)))

def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def pump(app, n=15):
    for _ in range(n): app.update(); time.sleep(0.02)
def wait(app, secs): 
    end = time.time() + secs
    while time.time() < end: app.update(); time.sleep(0.02)
def shot(app, name):
    pump(app); ImageGrab.grab(xdisplay=os.environ.get("DISPLAY")).save(SHOTS / f"{name}.png")
def entry(app, ph): return next(w for w in walk(app) if isinstance(w, ctk.CTkEntry) and w.cget("placeholder_text") == ph)
def btn(app, text): return next(w for w in walk(app) if isinstance(w, ctk.CTkButton) and w.cget("text") == text)
def event(x_root=10, y_root=10): 
    class E: pass
    e = E(); e.x_root, e.y_root = x_root, y_root; return e

PWD = "password-di-prova-123"
secret, codes = vt.new_secret(), vt.new_recovery_codes()
v = vt.Vault.create(vt.vault_path(), PWD, secret, codes)
v.entries.extend([{"site": "Mail", "user": "a@b.it", "pass": "x1", "logo": None, "dish": "pesto"}, {"site": "Bank", "user": "c", "pass": "y2", "logo": None}]); v.save()
settings.save(eggs={"n": 99, "done": False})

app = main.App(); app.geometry("1100x700+0+0"); pump(app, 25)
E = app.eggs
E.timing.update(hold=0.4, idle_boil=1.0, leaf_first=(0, 0), leaf_next=(1000, 1000), leaf_stay=15)

# 1. grandma: seven taps on the logo
for _ in range(6): E.logo_tap()
assert E._nonna is None, "not after six taps"
E.logo_tap(); pump(app)
assert E._nonna is not None and E._nonna.winfo_exists(); shot(app, "s1_nonna")
assert any(w.cget("text") in eggs_tk.NONNA_SAYS["en"] for w in walk(E._nonna) if isinstance(w, ctk.CTkLabel))
wait(app, 3.6); assert not E._nonna.winfo_exists(), "grandma goes away"

# 3. the pot boils when nothing happens, and stops at a touch
app.last_activity = time.time(); E.last_touch = time.time() - 2
E.tick(); pump(app, 5)
assert E.boiling and app._logo_lbl.winfo_exists(); shot(app, "s3_boil")
a0 = app._logo_lbl.frames[0]; wait(app, 0.3)
app.event_generate("<Motion>", x=5, y=5, warp=False); E.touched(); pump(app, 5)
assert not E.boiling, "a touch stops the boiling"

# login (this is the 100th unlock)
def attempt(pwd, code):
    app.p_ent.delete(0, "end"); app.p_ent.insert(0, pwd); app.c_ent.insert(0, code)
    app.locked_until = 0; btn(app, "LOG IN").invoke()
    end = time.time() + 20
    while app._busy and time.time() < end: app.update(); time.sleep(0.02)
    pump(app)
attempt(PWD, pyotp.TOTP(secret).now())
assert app.vault is not None and settings.get("eggs") == {"n": 100, "done": True}, settings.get("eggs")
wait(app, 1.3)
assert ("showinfo", "Bon appétit!", eggs_tk.THANKS["en"][1]) in msgs, msgs
assert E.hundred_check() is None, "the message comes once"
E.unlocked(); assert settings.get("eggs")["n"] == 100, "the counter stops at 100"

# 2. tasting: hold a jar, the release must not open its window
jar = next(w for w in app.scroll.winfo_children() if isinstance(w, ctk.CTkButton) and w.cget("text") == "Mail")
before = len([w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)])
E._hold_start(event(), jar); wait(app, 0.7)
assert jar.cget("text") == "mmm…", "tasting"; shot(app, "s2_taste")
assert E.swallowed(), "the press that tasted is swallowed"
wait(app, 2.4)
assert jar.cget("text") == "Mail", "the taste ends"
E._hold_start(event(), jar); wait(app, 0.1); E._hold_end(); wait(app, 0.6)
assert jar.cget("text") == "Mail", "a short press does nothing"
E._hold_start(event(), jar); E._hold_move(event(80, 80), jar); wait(app, 0.7)
assert jar.cget("text") == "Mail", "moving away cancels it"
jar.invoke(); pump(app)
assert len([w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)]) == before + 1, "a normal click still opens the jar"
[w.destroy() for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)]; pump(app)

# 7. lucky basil
E.next_leaf = 0.0; E.tick(); E.tick(); pump(app, 5)
assert E.leaf is not None and E.leaf.winfo_exists(); shot(app, "s7_leaf")
leaf = E.leaf; leaf._label.event_generate("<Button-1>", x=3, y=3); pump(app, 5)
assert not leaf.winfo_exists(); shot(app, "s7_gold")
gold = [w for w in app.scroll.winfo_children() if getattr(w, "nss_base", None) is not None]
assert gold and eggs_tk.gold_image(gold[0].nss_base).tobytes() != gold[0].nss_base.tobytes()
wait(app, 2.4)

# 4. secret recipe
app.search.insert(0, "nonna"); app.refresh(); pump(app)
card = next(w for w in walk(app.scroll) if isinstance(w, ctk.CTkLabel) and w.cget("text").startswith("“"))
dish = E.recipe[0]; shot(app, "s4_recipe")
app.refresh(); assert E.recipe[0] == dish, "same dish while the text stays"
app.search.insert("end", "x"); app.refresh(); pump(app)
assert E.recipe is None and not any(isinstance(w, ctk.CTkLabel) and w.cget("text").startswith("“") for w in walk(app.scroll))
app.search.delete(0, "end"); app.search.insert(0, "NONNA"); app.refresh(); assert E.recipe is not None
app.search.delete(0, "end"); app.refresh()

# 5. parmesan: settings three times in a row
for _ in range(3):
    app.toggle_menu(); wait(app, 0.4)
    if _ < 2: app.close_menu(); wait(app, 0.4)
wait(app, 0.6)
flakes = [w for w in app.winfo_children() if type(w) is tk.Frame and w.cget("bg") == "#F6E3A1"]
assert len(flakes) == 46; shot(app, "s5_rain")
wait(app, 2.2)
assert not [w for w in app.winfo_children() if type(w) is tk.Frame and w.winfo_exists() and w.cget("bg") == "#F6E3A1"]
app.close_menu(); wait(app, 6)                                   # the window of five seconds has passed
for _ in range(2):
    app.toggle_menu(); wait(app, 0.4); app.close_menu(); wait(app, 0.4)
assert not [w for w in app.winfo_children() if type(w) is tk.Frame and w.cget("bg") == "#F6E3A1"], "two openings: nothing"
print("SURPRISES DESKTOP: ALL OK")
app.destroy()
