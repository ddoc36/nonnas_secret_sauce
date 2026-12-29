"""GUI test: drives the real window (needs a display; on a headless Linux box run it with xvfb-run).

It uses a throw-away vault in a temp folder, so your own passwords are never touched.
"""
import os, sys, tempfile, time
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
def entry(app, ph): return next(w for w in walk(app) if isinstance(w, ctk.CTkEntry) and w.cget("placeholder_text") == ph)
def codebox(app): return next(w for w in walk(app) if isinstance(w, main.CodeBoxes))
def btn(app, text): return next(w for w in walk(app) if isinstance(w, ctk.CTkButton) and w.cget("text").lower() == text.lower())
def shot(app, name):
    pump(app); app.update_idletasks()
    ImageGrab.grab(xdisplay=os.environ.get("DISPLAY")).save(SHOTS / f"{name}.png")

PWD = "password-di-prova-123"

# ---------- primo avvio ----------
app = main.App(); app.geometry("1100x700+0+0"); pump(app); shot(app, "1_setup")
pw_box = entry(app, "Master Password"); assert pw_box.state["hidden"] and pw_box.eye.cget("text") == "Show"
pw_box.eye.invoke(); assert not pw_box.state["hidden"] and pw_box.eye.cget("text") == "Hide"        # show / hide switch
pw_box.eye.invoke(); assert pw_box.state["hidden"]
assert app.theme == "nero" and any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "Nonna's Secret Sauce" for w in walk(app))
entry(app, "Master Password").insert(0, PWD)
entry(app, "Repeat Master Password").insert(0, "diversa-diversa")
btn(app, "CONTINUE").invoke(); assert msgs.pop()[0] == "showwarning"          # don't match
entry(app, "Repeat Master Password").delete(0, "end"); entry(app, "Repeat Master Password").insert(0, PWD)
btn(app, "CONTINUE").invoke(); pump(app); shot(app, "2_qr")
key = next(w for w in walk(app) if isinstance(w, ctk.CTkEntry) and w.cget("state") == "readonly")
secret = key.get().replace(" ", ""); assert len(secret) == 32
code_e = codebox(app)
code_e.insert(0, "000000" if pyotp.TOTP(secret).now() != "000000" else "111111")
btn(app, "CONFIRM").invoke(); assert msgs.pop()[0] == "showerror"            # codice errato
code_e.delete(0, "end"); code_e.insert(0, pyotp.TOTP(secret).now()); assert len(code_e.get()) == 6
btn(app, "CONFIRM").invoke(); pump(app); shot(app, "3_codici")
tb = next(w for w in walk(app) if isinstance(w, ctk.CTkTextbox)); codes = tb.get("1.0", "end").split()
assert len(codes) == 8
assert btn(app, "DONE").cget("state") == "disabled"
chk = next(w for w in walk(app) if isinstance(w, ctk.CTkCheckBox)); chk.toggle()
assert btn(app, "DONE").cget("state") == "normal"
btn(app, "COPY").invoke(); assert app.clipboard_get().split() == codes
btn(app, "DONE").invoke(); pump(app); time.sleep(0.3); pump(app)
assert (tmp / "vault.json").exists() and app.vault is not None
bw = app._backup_win; assert bw.winfo_exists() and bw.title() == "Automatic backup"   # 1.1: the automatic backup step
btn(bw, "Later, from Settings").invoke(); pump(app)
print("setup OK, voci:", len(app.vault.entries))
# lista vuota: messaggio di benvenuto e pulsante
assert btn(app, "+ ADD YOUR FIRST ACCOUNT") and any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "Your vault is empty" for w in walk(app))
assert app.count.cget("text") == "0 accounts"; shot(app, "4a_vuota")

# ---------- uso: aggiungi, modifica, copia, elimina ----------
btn(app, "+ ADD YOUR FIRST ACCOUNT").invoke(); pump(app)
dlg = next(w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel))
btn(dlg, "SAVE").invoke(); assert msgs.pop()[0] == "showwarning"             # sito mancante
entry(dlg, "Site Name").insert(0, "GitHub"); entry(dlg, "Username / Email").insert(0, "mario@example.com")
btn(dlg, "GENERATE PASSWORD").invoke(); pw = entry(dlg, "Password").get(); assert len(pw) == 20
shot(app, "4_dialog"); btn(dlg, "SAVE").invoke(); pump(app)
app.vault.entries.append({"site": "Netflix", "user": "famiglia@example.com", "pass": "x", "logo": None}); app.persist(); app.refresh()
shot(app, "5_main")
jars = [w for w in walk(app.scroll) if isinstance(w, ctk.CTkButton) and w.cget("text") in ("GitHub", "Netflix")]
assert sorted(w.cget("text") for w in jars) == ["GitHub", "Netflix"]                      # one jar per account
import base64, io
from PIL import Image as _I
blue = io.BytesIO(); _I.new("RGBA", (50, 50), (0, 0, 255, 255)).save(blue, "PNG"); b64 = base64.b64encode(blue.getvalue()).decode()
plain, with_icon = main.jar_image("GitHub"), main.jar_image("GitHub", b64)
assert plain.getpixel((30, 67))[0] > 180 and plain.getpixel((30, 67))[2] < 90                      # no icon: red band on the label
assert with_icon.getpixel((60, 80))[2] > 200 and with_icon.getpixel((60, 80))[0] < 60               # icon: it is the jar's content, no band
assert main.initial("  !x") == "X" and main.initial("!!") == "?"
img = main.jar_image("GitHub"); assert img.size == (120, 150) and img.getpixel((60, 40))[3] > 0      # the lid is drawn
assert app.count.cget("text") == "2 accounts"
app.search.insert(0, "NET"); app.refresh(); pump(app)
assert app.count.cget("text") == "1 account" and not any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "GitHub" for w in walk(app.scroll)); shot(app, "5b_ricerca")
app.search.delete(0, "end"); app.search.insert(0, "zzz"); app.refresh(); pump(app)
assert any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "No accounts match your search." for w in walk(app.scroll))
app.search.delete(0, "end"); app.refresh(); pump(app); assert app.count.cget("text") == "2 accounts"
app.search.insert(0, "famiglia"); app.refresh(); assert app.count.cget("text") == "1 account"       # cerca anche per username
app.search.delete(0, "end"); app.refresh()
btn(app, "GitHub").invoke(); pump(app); sheet = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]; shot(app, "5c_sheet")
btn(sheet, "COPY PASSWORD").invoke(); pump(app); assert app.clipboard_get() == pw and not msgs and app._toast is not None   # toast, not a popup
assert any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "Password copied" for w in walk(app._toast)); pump(app); shot(app, "5a_toast")
assert any(isinstance(w, ctk.CTkLabel) and w.cget("text").startswith("Clipboard clears in") for w in walk(app._toast))
btn(app, "GitHub").invoke(); pump(app); sheet = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
btn(sheet, "EDIT").invoke(); pump(app)
dlg = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
assert entry(dlg, "Site Name").get() == "GitHub" and entry(dlg, "Password").get() == pw
dlg.destroy(); pump(app)
# Website field: saved as a bare host, shown again on edit, and an edit never drops fields it does not know (e.g. from the phone app)
app.vault.entries[0]["extra"] = "keep-me"
btn(app, "GitHub").invoke(); pump(app); sheet = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
btn(sheet, "EDIT").invoke(); pump(app)
dlg = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
entry(dlg, "Website (optional), e.g. github.com").insert(0, "https://www.GitHub.com/login"); btn(dlg, "SAVE").invoke(); pump(app)
assert app.vault.entries[0]["url"] == "github.com" and app.vault.entries[0]["extra"] == "keep-me" and app.vault.entries[0]["pass"] == pw
btn(app, "GitHub").invoke(); pump(app); sheet = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
btn(sheet, "EDIT").invoke(); pump(app)
dlg = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
assert entry(dlg, "Website (optional), e.g. github.com").get() == "github.com"; shot(app, "4b_website")
dlg.destroy(); pump(app)
# dish in the jar: same 8 dishes as the phone app, saved in the entry, drawn inside the jar
btn(app, "GitHub").invoke(); pump(app); sheet = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]
btn(sheet, "EDIT").invoke(); pump(app)
assert list(app._dish_buttons) == main.DISHES and len(main.DISHES) == 10 and "panzerotto" in main.DISHES and "focaccia" in main.DISHES
app._dish_buttons["carbonara"].invoke(); pump(app)
dlg = [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel)][-1]; shot(app, "4c_dish_picker")
btn(dlg, "SAVE").invoke(); pump(app)
assert app.vault.entries[0]["dish"] == "carbonara" and app.vault.entries[0]["extra"] == "keep-me"
plain, dished = main.jar_image("GitHub"), main.jar_image("GitHub", None, "carbonara")
assert plain.getpixel((60, 40)) != dished.getpixel((60, 40))                                       # the dish fills the jar
assert main.jar_image("X", None, "not-a-dish").tobytes() == main.jar_image("X", None, "sugo").tobytes()   # no dish: tomato pasta
shot(app, "5d_dish_jar")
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
# last 10 seconds: the sauce rises; a movement makes it drain and the vault stays open
app.last_activity = time.time() - 295; app._check_idle(); pump(app, 40); assert app._rise is not None and app.vault is not None
shot(app, "8b_sauce_rising")
app._touch(); pump(app, 60); assert app._rise is None and app.vault is not None
# it reaches the top: the app locks under the sauce, then the sauce drains and shows the unlock screen
app.last_activity = time.time() - 299.3; app._check_idle(); pump(app, 50); assert app.vault is None
pump(app, 80); assert app._rise is None and codebox(app)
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
used = {k for k in used if not k.endswith("_")}      # prefixes such as "theme_" are completed in code
used |= {f"tip_{i}" for i in range(1, main.TIP_COUNT + 1)}
used |= {"theme_" + m for m in main.THEMES} | {"al_" + k for k in main.AUTOLOCK} | {"err_incompatible", "err_unreadable"}
assert used <= set(i18n.STRINGS["en"]), used - set(i18n.STRINGS["en"])
for lang in ("en", "it"):                                     # every placeholder formats in both languages
    for k, v in i18n.STRINGS[lang].items():
        v.format(n=1, s=1, e="x", f="x", w="x", b="x", d="x", x="x")
assert i18n.get_lang() == "en"
app.change_language("Italiano"); pump(app)
assert i18n.get_lang() == "it" and btn(app, "ACCEDI") and btn(app, "Aiuto") and settings.get("lang") == "it"; shot(app, "10_login_it")
app.destroy()
app = main.App(); app.geometry("1100x700+0+0"); pump(app)                                      # NSS_LANG=en ma la scelta salvata vince
assert i18n.get_lang() == "it" and btn(app, "ACCEDI")
attempt(PWD, pyotp.TOTP(new_secret).at(time.time() + 30)); assert app.vault is not None
assert btn(app, "+ AGGIUNGI ACCOUNT") and not any(isinstance(w, ctk.CTkButton) and w.cget("text") == "BLOCCA" for w in walk(app))
pump(app); shot(app, "11_main_it")
app.copy("x", "toast_pw"); assert any(isinstance(w, ctk.CTkLabel) and w.cget("text") == "Password copiata" for w in walk(app._toast))
assert len(main.THEMES) == 11 and [main.themes.normalize(x) for x in ("dark", "system", None, 5, "light", "amalfi")] == ["nero"] * 4 + ["pomodoro", "amalfi"]
for name in main.THEMES[::-1]:                                # every theme redraws the screen in its own colors; black, the base one, last
    app.change_theme(name); pump(app, 2); c = main.themes.THEMES[name]
    assert app.theme == settings.get("theme") == name and app.cget("fg_color")[0] == c["bg"] and app.search.cget("fg_color")[0] == c["card"]
    assert all(abs(a - int(c["lid"][i:i + 2], 16)) < 12 for a, i in zip(main.jar_image("GitHub").getpixel((60, 7)), (1, 3, 5)))      # the lid
    assert ctk.get_appearance_mode() == ("Dark" if c["dark"] else "Light")
app.change_autolock("15"); assert settings.get("autolock") == "15"
app.change_language("English"); pump(app); assert i18n.get_lang() == "en" and btn(app, "+ ADD ACCOUNT")
app.toggle_menu(); pump(app, 40); shot(app, "11b_settings")
labels = [w.cget("text") for w in walk(app._menu) if isinstance(w, ctk.CTkLabel)]
assert "Settings" in labels and all(x in labels for x in ("Security", "Appearance", "Your data"))     # Android-style sections
assert "Black" in labels and "After 15 minutes" in labels                                               # current values
rows = {getattr(w, "title", None): w for w in walk(app._menu) if hasattr(w, "command") and hasattr(w, "title")}
assert set(rows) >= {"Auto-lock", "Authenticator", "Language", "Theme", "Export vault", "Import vault"}
assert all(main.settings_icon(n) is not None for n in ("autolock", "authenticator", "language", "theme", "export", "import"))
app._no_wait = True
rows["Auto-lock"].command(); pump(app)
radios = [w for w in walk(app._chooser) if isinstance(w, ctk.CTkRadioButton)]
assert [r.cget("text") for r in radios] == ["After 1 minute", "After 5 minutes", "After 10 minutes", "After 15 minutes", "After 30 minutes", "Off: NSS stays open"]
shot(app._chooser, "11c_autolock_choices") if False else None
radios[1].invoke(); pump(app); assert app.autolock == "5" and settings.get("autolock") == "5"
app.close_menu(); app.toggle_menu(); pump(app, 30)
class Ev: widget = app.search
app._menu_click(Ev); assert app._menu is None                                                          # un clic fuori chiude il menu
app.toggle_menu(); assert app._menu is not None; app.toggle_menu(); assert app._menu is None           # il pulsante apre e chiude
app.destroy()
os.environ["NSS_LANG"] = "it"; (tmp / "settings.json").unlink(); i18n.init(); assert i18n.get_lang() == "it"   # senza scelta salvata vale NSS_LANG
os.environ["NSS_LANG"] = "xx"; i18n.init(); assert i18n.get_lang() in ("en", "it")
print("lingua OK")
print("GUI: TUTTI I TEST OK")
