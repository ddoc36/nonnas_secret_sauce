"""GUI test: drives the real window (needs a display; on a headless Linux box run it with xvfb-run).

It uses a throw-away vault in a temp folder, so your own passwords are never touched.
"""
import os, re, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path.insert(0, str(ROOT))
import customtkinter as ctk, pyotp
from PIL import ImageGrab
import main, vault as vt, i18n, settings

SHOTS = Path(os.environ.get("NSS_SHOTS", Path(tempfile.gettempdir()) / "nss_shots")); SHOTS.mkdir(exist_ok=True)
main.COOK_MIN_SECONDS = 0.3        # keep the test fast; the cooking screen itself is still checked below
msgs = []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda t, m, _n=name, **k: msgs.append((_n, t, m)))
answers = {"askyesno": True}
main.messagebox.askyesno = lambda *a, **k: answers["askyesno"]

def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def pump(app, n=15):
    for _ in range(n): app.update(); time.sleep(0.02)
def entry(app, ph): return next(w for w in walk(app) if isinstance(w, ctk.CTkEntry) and getattr(w, "label", None) == ph)
def codebox(app): return next(w for w in walk(app) if isinstance(w, main.CodeBoxes))
def btn(app, text): return next(w for w in walk(app) if isinstance(w, ctk.CTkButton) and w.cget("text").lower() == text.lower())
def shot(app, name):
    pump(app); app.update_idletasks()
    ImageGrab.grab(xdisplay=os.environ.get("DISPLAY")).save(SHOTS / f"{name}.png")

PWD = "password-di-prova-123"

# ---------- primo avvio ----------
app = main.App(); app.geometry("1100x700+0+0"); pump(app); shot(app, "1_setup")
next(w for w in walk(app) if getattr(w, "title", None) == "This is my first device" and hasattr(w, "invoke")).invoke(); pump(app)
pw_box = entry(app, "Master Password"); assert pw_box.state["hidden"] and pw_box.eye.tip == "Show"
pw_box.eye.invoke(); assert not pw_box.state["hidden"] and pw_box.eye.tip == "Hide"        # show / hide switch
pw_box.eye.invoke(); assert pw_box.state["hidden"]
entry(app, "Master Password").insert(0, PWD)
entry(app, "Repeat Master Password").insert(0, "diversa-diversa")
btn(app, "NEXT").invoke(); assert msgs.pop()[0] == "showwarning"          # don't match
entry(app, "Repeat Master Password").delete(0, "end"); entry(app, "Repeat Master Password").insert(0, PWD)
btn(app, "NEXT").invoke(); pump(app); shot(app, "2_qr")
key = next(w for w in walk(app) if isinstance(w, ctk.CTkEntry) and w.cget("state") == "readonly")
secret = key.get().replace(" ", ""); assert len(secret) == 32
code_e = codebox(app)
code_e.insert(0, "000000" if pyotp.TOTP(secret).now() != "000000" else "111111")
btn(app, "NEXT").invoke(); assert msgs.pop()[0] == "showerror"            # codice errato
code_e.delete(0, "end"); code_e.insert(0, pyotp.TOTP(secret).now()); assert len(code_e.get()) == 6
btn(app, "NEXT").invoke(); pump(app); shot(app, "3_codici")
tb = next(w for w in walk(app) if isinstance(w, ctk.CTkTextbox)); codes = tb.get("1.0", "end").split()
assert len(codes) == 8
assert btn(app, "NEXT").cget("state") == "disabled"
chk = next(w for w in walk(app) if isinstance(w, ctk.CTkCheckBox)); chk.toggle()
assert btn(app, "NEXT").cget("state") == "normal"
btn(app, "COPY").invoke(); assert app.clipboard_get().split() == codes
btn(app, "NEXT").invoke(); pump(app); btn(app, "LATER").invoke(); pump(app); btn(app, "NO, THANKS").invoke(); pump(app); btn(app, "OPEN THE PANTRY").invoke(); pump(app); time.sleep(0.3); pump(app)
assert (tmp / "vault.json").exists() and app.vault is not None
print("setup OK, voci:", len(app.vault.entries))
# lista vuota: messaggio di benvenuto e pulsante
assert btn(app, "+ ADD YOUR FIRST ACCOUNT") and any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "Your vault is empty" for w in walk(app))
assert app.count.cget("text") == "0 accounts"; shot(app, "4a_vuota")

# ---------- uso: aggiungi, modifica, copia, elimina ----------
btn(app, "+ ADD YOUR FIRST ACCOUNT").invoke(); pump(app)
dlg = next(w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel))
btn(dlg, "SAVE").invoke(); assert msgs.pop()[0] == "showwarning"             # sito mancante
entry(dlg, "Website name").insert(0, "GitHub"); entry(dlg, "Username or email").insert(0, "mario@example.com")
btn(dlg, "GENERATE PASSWORD").invoke(); pw = entry(dlg, "Password").get(); assert len(pw) == 20
assert not entry(dlg, "Password").state["hidden"]                               # a new password is shown while it is chosen
shot(app, "4_dialog"); btn(dlg, "SAVE").invoke(); pump(app)
app.vault.entries.append({"site": "Netflix", "user": "famiglia@example.com", "pass": "x", "logo": None}); app.persist(); app.refresh()
shot(app, "5_main")
gh, nf = app.vault.entries[0]["id"], app.vault.entries[1]["id"]
assert set(app.tiles.boxes) == {gh, nf} and app.selected == gh                                   # one tile per account; the new one is open
import base64, io
from PIL import Image as _I
import look, sync
blue = io.BytesIO(); _I.new("RGBA", (50, 50), (0, 0, 255, 255)).save(blue, "PNG"); b64 = base64.b64encode(blue.getvalue()).decode()
assert look.picture({"logo": b64}, 100).getpixel((50, 50))[:3] == (0, 0, 255)                      # its own icon instead of the pasta
near = lambda im, c: sum(1 for x, n in ((p, n) for n, p in im.getcolors(99999)) if x[3] > 200 and max(abs(a - b) for a, b in zip(x, look.rgb(c))) < 40)
for c in sync.COLORS:
    assert near(look.pasta_image("rigatoni", c, 96), c) > 5, c                                      # the pasta has the color of the account
assert len(sync.PASTA) == 16 and "ruota" not in sync.PASTA and look.pasta_image("ruota", "#FF0000", 40).tobytes() == look.pasta_image("penne", "#FF0000", 40).tobytes()
def labels(w): return [x.cget("text") for x in walk(w) if isinstance(x, ctk.CTkLabel)]
assert app.count.cget("text") == "2 accounts"
app.search.insert(0, "NET"); app.refresh(); pump(app)
assert list(app.tiles.boxes) == [nf] and not app.panel.winfo_ismapped(); shot(app, "5b_ricerca")
app.search.delete(0, "end"); app.search.insert(0, "zzz"); app.refresh(); pump(app); assert "No accounts match your search." in labels(app.pantry)
app.search.delete(0, "end"); app.search.insert(0, "famiglia"); app.refresh(); assert list(app.tiles.boxes) == [nf]      # cerca anche per username
app.search.delete(0, "end"); app.refresh(); pump(app); assert len(app.tiles.boxes) == 2 and app.panel.winfo_ismapped()
# a real click on a tile opens its details; a second one closes them
def click(i):
    x, y, w, h = app.tiles.boxes[i]; c = app.tiles.canvas
    c.event_generate("<Motion>", x=x + 20, y=y + h - 10); c.event_generate("<Button-1>", x=x + 20, y=y + h - 10); pump(app)
click(nf); assert app.selected == nf and "Netflix" in labels(app.panel)
click(nf); assert app.selected is None and not app.panel.winfo_ismapped()
click(gh); assert "Not used yet" in labels(app.panel)
pw_line = app._panel_pw; assert pw_line.winfo_y() + pw_line.winfo_height() <= pw_line.master.winfo_height(), "the password line is not cut"
app._panel_eye.invoke(); assert app._panel_pw.cget("text") == pw; app._panel_eye.invoke(); assert pw not in app._panel_pw.cget("text")
btn(app.panel, "COPY PASSWORD").invoke(); pump(app); assert app.clipboard_get() == pw and not msgs   # the button answers, not a popup
assert app._copy_btn.cget("text").startswith("✓ Copied, clears in ") and app._copy_btn.cget("fg_color") == main.OK; shot(app, "5a_copiata")
app.to_clipboard("altro", wipe=False); app._copy_tick(); assert app._copy_btn.cget("text") == "Copy password"                    # something else is in the clipboard
assert "Used 1 time" in labels(app.panel) and list(app.vault.entries[0]["use"].values()) == [[1, 0]]
# tiles grow with use, up to a maximum, and only at the next unlock
for _ in range(6): app.used(nf, True)
pump(app); size = lambda i: app.tiles.boxes[i][2] * app.tiles.boxes[i][3]
app.tiles.draw(); assert size(gh) == size(nf)
app._sizes = None; app.refresh(); pump(app); assert size(nf) > size(gh); one = size(nf)
for _ in range(300): sync.count_use(app.vault.entries[1], "elsewhere")
app._sizes = None; app.refresh(); pump(app); assert size(nf) == one, "the largest tile does not get larger"
app.change_grow(); pump(app); assert size(nf) == size(gh); app.change_grow()
# edit: the website is saved as a bare host, shape and color are saved, unknown fields stay
app.vault.entries[0]["extra"] = "keep-me"
app.selected = gh; app.refresh(); btn(app.panel, "EDIT").invoke(); pump(app)
dlg = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
assert entry(dlg, "Website name").get() == "GitHub" and entry(dlg, "Password").get() == pw
p_e = entry(dlg, "Password"); assert p_e.state["hidden"] and p_e._entry.cget("show") == "•"      # a saved password does not show by itself
btn(dlg, "GENERATE PASSWORD").invoke(); assert p_e._entry.cget("show") == "•" and p_e.get() != pw; p_e.delete(0, "end"); p_e.insert(0, pw)
p_e.eye.invoke(); assert p_e._entry.cget("show") == ""; p_e.eye.invoke()
entry(dlg, "Website address (optional)").insert(0, "https://www.GitHub.com/login")
assert list(app._shape_buttons) == sync.PASTA; app._shape_buttons["farfalle"].invoke(); app._color_buttons[6].invoke(); shot(app, "4c_picker")
btn(dlg, "SAVE").invoke(); pump(app); e = app.entry(gh)
assert e["url"] == "github.com" and e["extra"] == "keep-me" and e["pass"] == pw and (e["pasta"], e["color"]) == ("farfalle", 6)
btn(app.panel, "EDIT").invoke(); pump(app)
dlg = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
assert entry(dlg, "Website address (optional)").get() == "github.com"; btn(dlg, "CANCEL").invoke(); pump(app); assert not dlg.winfo_exists() and app.entry(gh) == e
assert app._panel_copy.tip == "Copy"; app._panel_copy._canvas.event_generate("<Enter>"); time.sleep(.6); pump(app)
tips = lambda: [w for w in app._panel_copy.winfo_children() if w.winfo_class() == "Toplevel"]; assert tips() and tips()[0].winfo_children()[0].cget("text") == "Copy"      # the name of the icon
app._panel_copy._canvas.event_generate("<Leave>"); pump(app); assert not tips(); app._panel_copy.invoke(); pump(app); assert app.clipboard_get() == "mario@example.com"     # the user name has its own button
btn(app.panel, "DELETE").invoke(); pump(app); assert "Delete GitHub? You cannot undo this." in labels(app._del_win) and len(app.vault.entries) == 2; shot(app, "5d_elimina")
btn(app._del_win, "CANCEL").invoke(); pump(app); assert len(app.vault.entries) == 2 and not app._del_win.winfo_exists()          # nothing goes without a yes
app.vault.entries.append({"site": "Prova", "user": "p", "pass": "x", "logo": None}); app.persist(); app.refresh(); pr = app.vault.entries[-1]["id"]
app.select(pr); pump(app); btn(app.panel, "DELETE").invoke(); pump(app); btn(app._del_win, "DELETE").invoke(); pump(app, 40)
assert set(app.tiles.boxes) == {gh, nf} and app.entry(pr) is None and not app.panel.winfo_ismapped(); app.select(gh); pump(app)
# movements end with every tile in its place, also when they are interrupted
app.tiles.arrive(); pump(app, 3); app.tiles.slide(-22); pump(app, 2); app.refresh(200); pump(app, 40)
for i, (x, y, w, h) in app.tiles.boxes.items():
    assert app.tiles.canvas.bbox("t" + i)[:2] == (x, y) and app.tiles.canvas.itemcget("t" + i, "state") != "hidden"
# many accounts scroll, a narrow window shows the details in place of the pantry, and every window has the NSS icon
for places in (look.slots([2, 1, 1] + [0] * 40, c) for c in (2, 4)):
    cells = [(x + a, y + b) for x, y, w, h in places for a in range(w) for b in range(h)]; assert len(cells) == len(set(cells)), "no tile covers another"
app.geometry("640x700+0+0"); pump(app, 25); assert not app.pantry.winfo_ismapped() and app.panel.winfo_ismapped()
app.select(gh); pump(app); assert app.pantry.winfo_ismapped(); app.geometry("1100x700+0+0"); pump(app, 25)
assert not re.search(r"CTkToplevel\(", open(ROOT / "main.py").read().split("class CookingScreen")[1])     # only Window, which sets the icon
raw = (tmp / "vault.json").read_text(); assert "GitHub" not in raw and "mario@" not in raw and pw not in raw
print("uso OK")

# ---------- riavvio: login ----------
app.destroy()
app = main.App(); app.geometry("1100x700+0+0"); pump(app); shot(app, "6_login")
assert codebox(app)
def attempt(pwd, code, recovery=False):
    pe, ce = (app.hp_ent, app.hc_ent) if recovery else (entry(app, "Master Password"), codebox(app))
    pe.delete(0, "end"); pe.insert(0, pwd); ce.delete(0, "end"); ce.insert(0, code)
    app.locked_until = 0; btn(app, "CONTINUE" if recovery else "ACCEDI" if i18n.get_lang() == "it" else "LOG IN").invoke()
    assert app._busy and any(isinstance(w, main.CookingScreen) for w in app.winfo_children())   # the pot is on screen
    end = time.time() + 20
    while app._busy and time.time() < end: app.update(); time.sleep(0.02)
    assert not app._busy and not any(isinstance(w, main.CookingScreen) for w in app.winfo_children()); pump(app)
attempt("sbagliata-sbagliata", pyotp.TOTP(secret).now()); assert msgs.pop() == ("showerror", "Error", "Invalid credentials") and app.vault is None
attempt(PWD, "123456" if pyotp.TOTP(secret).now() != "123456" else "654321"); assert msgs.pop()[2] == "Invalid credentials" and app.vault is None
assert app.fails == 2
app.locked_until = time.time() + 30; btn(app, "LOG IN").invoke(); assert msgs.pop()[0] == "showwarning"   # blocco temporaneo
good = pyotp.TOTP(secret).now()
attempt(PWD, good); assert app.vault is not None and len(app.vault.entries) == 2 and app.fails == 0; shot(app, "7_dopo_login")
app.destroy()
app = main.App(); app.geometry("1100x700+0+0"); pump(app)
attempt(PWD, good); assert msgs.pop()[2] == "Invalid credentials" and app.vault is None      # replay dello stesso codice
btn(app, "Help").invoke(); app.show_lost_auth(); pump(app); shot(app, "8_recupero")
attempt(PWD, codes[0].lower(), recovery=True); assert app.vault is not None and "left: 7" in msgs.pop()[2]
print("login/replay/recupero OK")

# ---------- sicurezza: nuovo authenticator ----------
# ---------- blocco ----------
def clip():
    try: return app.clipboard_get()
    except Exception: return ""
app.to_clipboard("segreto-nel-clipboard"); pump(app); assert clip() == "segreto-nel-clipboard"
app.lock(); pump(app); assert app.vault is None and codebox(app) and clip() == ""   # chiude il vault e svuota gli appunti
attempt(PWD, pyotp.TOTP(secret).at(time.time() + 30)); assert app.vault is not None                 # si rientra con un nuovo codice
assert list(main.AUTOLOCK) == ["1", "5", "10", "15", "30", "off"]
asked = []; real_ask = main.messagebox.askyesno                                                       # "off" only after a warning
main.messagebox.askyesno = lambda *a, **k: asked.append(a) or False
app.change_autolock("off"); assert app.autolock != "off" and "less safe" in asked[0][1]
main.messagebox.askyesno = lambda *a, **k: True
app.change_autolock("off"); app.last_activity = 0; app._check_idle(); assert app.vault and app._rise is None and main.settings.get("autolock") == "off"
app.change_autolock("5"); app.last_activity = time.time(); main.messagebox.askyesno = real_ask
app.autolock = "5"; app.last_activity = time.time() - 280; app._check_idle(); assert app.vault is not None and app._rise is None
def drained():                                                                                        # however slow the computer is
    start = time.time()
    while app._rise is not None:
        assert time.time() - start < 10, "the sauce is still there"
        pump(app, 1)
    print(f"sauce gone in {time.time() - start:.1f}s")
# last 10 seconds: the sauce rises; a movement makes it drain and the vault stays open
app.last_activity = time.time() - 291; app._check_idle(); pump(app, 40); assert app._rise is not None and app.vault is not None
shot(app, "8b_sauce_rising")
app._touch(); drained(); assert app.vault is not None
# it reaches the top: the app locks under the sauce, then the sauce drains and shows the unlock screen
app.last_activity = time.time() - 299.3; app._check_idle(); pump(app, 50); assert app.vault is None
drained(); assert codebox(app)
attempt(PWD, pyotp.TOTP(secret).at(time.time() + 60)) if False else None
app.last_activity = time.time() - 301; app._check_idle(); pump(app); assert app.vault is None and codebox(app)
app.autolock = "30"; app.last_activity = time.time(); app._check_idle()
print("blocco OK")
app.show_lost_auth(); attempt(PWD, codes[1].lower(), recovery=True); assert app.vault is not None and "left: 6" in msgs.pop()[2]
app.toggle_menu(); pump(app); assert app._menu is not None
rows = {getattr(w, "title", None): w for w in walk(app._menu) if hasattr(w, "command") and hasattr(w, "title")}
rows["Authenticator"].command(); pump(app); assert app._menu is None      # choosing Authenticator closes the panel
win = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]; win.geometry("460x780+0+0"); pump(app)
shot(app, "9_sicurezza")
key = next(w for w in walk(win) if isinstance(w, ctk.CTkEntry) and w.cget("state") == "readonly")
new_secret = key.get().replace(" ", ""); assert new_secret != secret
codebox(win).insert(0, pyotp.TOTP(new_secret).now()); btn(win, "CONFIRM").invoke(); pump(app)
next(w for w in walk(win) if isinstance(w, ctk.CTkCheckBox)).toggle(); btn(win, "DONE").invoke(); pump(app)
assert not msgs and app._toast is not None
v = vt.Vault.open(tmp / "vault.json", PWD); assert v.data["totp"] == new_secret and v.recovery_left == 8
print("sicurezza OK")

# ---------- caselle del codice ----------
cb = codebox(app) if any(isinstance(w, main.CodeBoxes) for w in walk(app)) else None
app.lock(); pump(app); cb = codebox(app)
cb.fill("12 34 56"); assert cb.get() == "123456"
cb.delete(); cb.fill("9", 2); assert cb.get() == "9" and cb.boxes[2].get() == "9"
class Ev: keysym = "5"
cb.delete(); cb.boxes[0].insert(0, "7x5"); cb._typed(Ev, 0); assert cb.boxes[0].get() == "5"        # una sola cifra per casella
class Back: keysym = "BackSpace"
cb.boxes[1].insert(0, "8"); cb.boxes[1].delete(0, "end"); cb._typed(Back, 1)
print("caselle OK")

# ---------- lingua ----------
assert i18n.STRINGS["en"].keys() == i18n.STRINGS["it"].keys(), set(i18n.STRINGS["en"]) ^ set(i18n.STRINGS["it"])
import re
used = set(re.findall(r'\bt\(\s*"([a-z0-9_]+)"', open(str(ROOT / "main.py")).read()))
for f in ("eggs_tk.py", "tiles_tk.py"): used |= set(re.findall(r'\bt\(\s*"([a-z0-9_]+)"', open(ROOT / f).read()))
used = {k for k in used if not k.endswith("_")}      # prefixes such as "theme_" are completed in code
used |= {f"tip_{i}" for i in range(1, main.TIP_COUNT + 1)}
used |= {"al_" + k for k in main.AUTOLOCK} | {"err_incompatible", "err_unreadable"}
assert used <= set(i18n.STRINGS["en"]), used - set(i18n.STRINGS["en"])
for lang in ("en", "it"):                                     # every placeholder formats in both languages
    for k, v in i18n.STRINGS[lang].items():
        v.format(n=1, a="x", s=1, e="x", f="x", w="x", b="x", d="x", x="x", v="x", p="x", m=1)
assert i18n.get_lang() == "en"
app.change_language("Italiano"); pump(app)
assert i18n.get_lang() == "it" and btn(app, "ACCEDI") and btn(app, "Aiuto") and settings.get("lang") == "it"; shot(app, "10_login_it")
app.destroy()
app = main.App(); app.geometry("1100x700+0+0"); pump(app)                                      # NSS_LANG=en ma la scelta salvata vince
assert i18n.get_lang() == "it" and btn(app, "ACCEDI")
attempt(PWD, pyotp.TOTP(new_secret).at(time.time() + 30)); assert app.vault is not None
assert [b.title for b in app._nav.values()] == ["Dispensa", "Aggiungi", "Impostazioni"]
pump(app); shot(app, "11_main_it")
app.copy("x", "toast_pw"); assert any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "Password copiata" for w in walk(app._toast))
app.change_autolock("15"); assert settings.get("autolock") == "15"
app.change_language("English"); pump(app); assert i18n.get_lang() == "en" and app._nav["add"].title == "Add"
app.toggle_menu(); pump(app, 40); shot(app, "11b_settings")
labs = [w.cget("text") for w in walk(app._menu) if isinstance(w, ctk.CTkLabel)]
assert "Settings" in labs and all(x in labs for x in ("Security", "Appearance", "Your data"))     # Android-style sections
assert "After 15 minutes" in labs                                               # current values
rows = {getattr(w, "title", None): w for w in walk(app._menu) if hasattr(w, "command") and hasattr(w, "title")}
assert set(rows) >= {"Auto-lock", "Authenticator", "Language", "Bigger when used more", "Your data", "Reset"} and "Export vault" not in rows and "Theme" not in rows and "Connect Google account" in [w.cget("text") for w in walk(app._gd_card) if isinstance(w, ctk.CTkButton)]
assert all(main.settings_icon(n) is not None for n in ("autolock", "authenticator", "language", "grow", "export", "cloud", "settings", "import"))
app._no_wait = True
rows["Auto-lock"].command(); pump(app)
radios = [w for w in walk(app._chooser) if isinstance(w, ctk.CTkRadioButton)]
assert [r.cget("text") for r in radios] == ["After 1 minute", "After 5 minutes", "After 10 minutes", "After 15 minutes", "After 30 minutes", "Off: NSS stays open"]
shot(app._chooser, "11c_autolock_choices") if False else None
radios[1].invoke(); pump(app); assert app.autolock == "5" and settings.get("autolock") == "5"
rows = {getattr(w, "title", None): w for w in walk(app._menu) if hasattr(w, "command") and hasattr(w, "title")}
rows["Your data"].command(); pump(app)                                          # one step inside Settings
assert {w.title for w in walk(app._menu_body) if hasattr(w, "command") and hasattr(w, "title")} >= {"Export vault", "Import vault"}
app._nav["home"].invoke(); assert app._menu is None
app.toggle_menu(); assert app._menu is not None; app.toggle_menu(); assert app._menu is None           # il pulsante apre e chiude
app.destroy()
os.environ["NSS_LANG"] = "it"; (tmp / "settings.json").unlink(); i18n.init(); assert i18n.get_lang() == "it"   # senza scelta salvata vale NSS_LANG
os.environ["NSS_LANG"] = "xx"; i18n.init(); assert i18n.get_lang() in ("en", "it")
print("lingua OK")
print("GUI: TUTTI I TEST OK")
