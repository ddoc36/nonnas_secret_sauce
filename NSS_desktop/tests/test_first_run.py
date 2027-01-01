"""GUI test of the first run: a new vault, or the one of another device (from a file or from the pretend Google of fake_google.py)."""
import gc, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "a" / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import customtkinter as ctk, pyotp
from PIL import ImageGrab
import drive_sync, gdrive, i18n, main, news, printer, settings, support, vault as vt
from fake_google import Google

gc.disable()          # without mainloop(), a font that is cleaned up in the thread of Google Drive makes it wait 1 s each time
main.COOK_MIN_SECONDS = 0.2; drive_sync.FAST = drive_sync.SLOW = 0.3
SHOTS = os.environ.get("NSS_SHOTS")
msgs, picked, printed = [], [], []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda t, m="", _n=name, **k: msgs.append(m))
main.messagebox.askyesno = lambda *a, **k: True
main.filedialog.askopenfilename = lambda **k: str(picked[-1]) if picked else ""
printer.default_name = lambda: "Test"
printer.print_lines = lambda title, lines, owner=0: printed.append((title, list(lines))) or True
gdrive.client = lambda: {"id": "cid", "secret": "cs"}
gdrive.sign_in = lambda *a: "rt"
asked, opened = [], []
news.latest = lambda: asked.append(1) or "v2.10.0"
main.webbrowser.open = opened.append


def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def pump(secs=.3):
    end = time.time() + secs
    while time.time() < end: app.update(); time.sleep(0.02)
def until(what, why):
    end = time.time() + 15
    while not what():
        assert time.time() < end, why
        pump(.05)
    print("  ok", why)
def ok(c, m):
    assert c, m
    print("  ok", m)
def texts(w): return [x.cget("text") for x in walk(w) if isinstance(x, (ctk.CTkLabel, ctk.CTkButton))]
def btn(w, text): return next(x for x in walk(w) if isinstance(x, ctk.CTkButton) and x.cget("text").replace("‹", "").strip() == text)
def tile(text): return next(x for x in walk(app) if getattr(x, "title", None) == text and hasattr(x, "invoke"))
def entry(ph): return next(x for x in walk(app) if isinstance(x, ctk.CTkEntry) and x.cget("placeholder_text") == ph)
def codebox(): return next(x for x in walk(app) if isinstance(x, main.CodeBoxes))
def inside():
    """Nothing is cut off, also in the smallest window."""
    app.update_idletasks()
    return all(0 <= x.winfo_rooty() - app.winfo_rooty() and x.winfo_rooty() + x.winfo_height() <= app.winfo_rooty() + app.winfo_height()
               for x in walk(app) if isinstance(x, (ctk.CTkButton, ctk.CTkLabel)) and x.winfo_ismapped() and x.winfo_toplevel() is app)
def shot(name, whole=True):
    pump(.3); ok(not whole or inside(), f"{name}: all inside the window")
    if SHOTS:
        x, y = app.winfo_rootx(), app.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()), xdisplay=os.environ.get("DISPLAY")).save(Path(SHOTS) / f"first_{name}.png")
def start(folder, lang="en", size="1100x700"):
    global app
    os.environ["NSS_VAULT_FILE"] = str(tmp / folder / "vault.json"); os.environ["NSS_LANG"] = lang
    app = main.App(); app.geometry(size + "+0+0"); app.attributes("-topmost", True); pump()


PW = "tomato lantern bicycle orbit"
# ---------- 1. a new vault: four steps, and nothing about Drive before the end
start("a", size="560x660"); shot("welcome")
ok(not any(isinstance(x, main.CodeBoxes) for x in walk(app)), "the first page asks for nothing")
tile("This is my first device").invoke(); pump(); shot("password"); ok("1 of 4" in texts(app), "step 1")
btn(app, "Next").invoke(); ok("At least" in msgs.pop(), "too short")
entry("Master Password").insert(0, PW); entry("Repeat Master Password").insert(0, PW + "x"); btn(app, "Next").invoke(); ok("match" in msgs.pop(), "different")
btn(app, "Back").invoke(); pump(); tile("This is my first device").invoke(); pump()
entry("Master Password").insert(0, PW); entry("Repeat Master Password").insert(0, PW); btn(app, "Next").invoke(); pump(); shot("authenticator")
key = lambda: next(x for x in walk(app) if isinstance(x, ctk.CTkEntry) and x.cget("state") == "readonly").get().replace(" ", "")
btn(app, "Back").invoke(); pump(); ok(entry("Master Password").get() == PW, "back: the password is still there"); btn(app, "Next").invoke(); pump()
secret = key(); codebox().insert(0, pyotp.TOTP(secret).now()); btn(app, "Next").invoke(); pump(); shot("codes")
codes = next(x for x in walk(app) if isinstance(x, ctk.CTkTextbox)).get("1.0", "end").split()
ok(len(codes) == 8 and btn(app, "Next").cget("state") == "disabled", "8 codes, Next waits for the check")
btn(app, "Copy").invoke(); ok(app.clipboard_get().split() == codes and any("not in a chat" in x for x in texts(app)), "copy, with advice")
btn(app, "Print").invoke(); until(lambda: "Printed" in texts(app), "print"); ok(printed == [("NSS - Recovery codes", codes)] and any("Use paper" in x for x in texts(app)), "printed the codes, with advice"); shot("codes_printed")
def broken(*a): raise OSError("off")
printer.print_lines = broken; btn(app, "Printed").invoke(); until(lambda: msgs, "printer off: said"); ok("not printed" in msgs.pop() and not app._printing, "and it can be tried again")
btn(app, "Back").invoke(); pump(); ok(key() == secret, "back: the same Authenticator key"); codebox().insert(0, pyotp.TOTP(secret).now()); btn(app, "Next").invoke(); pump()
ok(next(x for x in walk(app) if isinstance(x, ctk.CTkTextbox)).get("1.0", "end").split() == codes, "and the same codes")
ok(not vt.vault_path().exists(), "no vault until the codes are saved")
next(x for x in walk(app) if isinstance(x, ctk.CTkCheckBox)).toggle(); btn(app, "Next").invoke(); pump(); shot("devices")
ok(vt.vault_path().exists() and "4 of 4" in texts(app), "the vault exists, last step")
btn(app, "Connect Google Drive").invoke(); until(lambda: app.drive.status == "ok", "Drive connected from the first run")
shot("news"); ok("Shall I tell you when a new version is out?" in texts(app) and not asked, "the last question; nobody was asked anything yet")
btn(app, "Yes, tell me").invoke(); pump(); btn(app, "Open the pantry").invoke(); until(lambda: "NSS 2.10.0 is out" in texts(app), "the notice"); shot("notice")
btn(app, "See what's new").invoke(); ok(opened == [news.PAGE], "its page")
btn(app, "Later").invoke(); pump(); app.main_ui(); pump(); ok("NSS 2.10.0 is out" not in texts(app), "Later: gone for now")
def enter():
    app.locked_until = 0; vt_code = pyotp.TOTP(secret).at(time.time() + 30); app.p_ent.insert(0, PW); app.c_ent.insert(0, vt_code); btn(app, "Log in").invoke(); until(lambda: app.vault, "unlocked"); pump()
app.lock(); pump(); enter(); ok("NSS 2.10.0 is out" in texts(app) and len(asked) == 1, "opened again: the notice is back, without asking GitHub twice in a day")
app.change_news(); pump(); ok("NSS 2.10.0 is out" not in texts(app) and settings.get("news") is False, "turned off"); app.news_check(); ok(not app._news_busy, "off: it never looks by itself")
news.latest = lambda: "v2.1.0"; app.news_check(by_hand=True); until(lambda: "You have the latest version" in texts(app), "check now")
def dead(): raise OSError
news.latest = dead; app.news_check(by_hand=True); until(lambda: msgs, "no network: said"); ok("GitHub did not answer" in msgs.pop(), "in words")
app.change_news(); ok(news.newer("v2.1.0", "2.1.0") == news.newer("2.0.9", "2.1.0") == news.newer("<b>9.9", "2.1.0") == news.newer(None, "2.1.0") == "" and news.newer("v2.2", "2.1.0") == "2.2.0", "only real, newer versions")
ok(app.rerender == app.main_ui and len(Google.files) == 1, "in the pantry"); app.vault.data["last_step"] = 0; app.vault.entries.append({"site": "Mail", "user": "u", "pass": "p", "logo": None}); app.persist(); app.refresh()
before = dict(Google.files); until(lambda: Google.files != before, "an account goes up"); backup = tmp / "backup.json"; backup.write_text(vt.vault_path().read_text()); app.destroy()

# ---------- 2. the second device, from Google Drive: no new Authenticator entry
start("b", "it", "560x660"); shot("it_welcome"); tile("Uso già NSS altrove").invoke(); pump(); shot("it_find")
files, Google.files = Google.files, {}; tile("Google Drive").invoke(); until(lambda: "Su questo account non c'è un vault" in texts(app), "no vault on that account"); shot("it_none")
Google.files = files; btn(app, "Provo un altro account").invoke(); until(lambda: app.source, "found"); pump(); shot("it_unlock")
ok(not any(isinstance(x, ctk.CTkEntry) and x.cget("state") == "readonly" for x in walk(app)), "no new key to add")
def unlock(p, c, button="Apri il vault"):
    app.locked_until = 0; app.p_ent.delete(0, "end"); app.p_ent.insert(0, p); app.c_ent.delete(); app.c_ent.insert(0, c); btn(app, button).invoke()
    until(lambda: not app._busy, "answered"); pump()
unlock("wrong password", pyotp.TOTP(secret).now()); ok(msgs.pop() == "Credenziali non valide" and app.source and not vt.vault_path().exists(), "wrong password")
unlock(PW, "000000"); ok(msgs.pop() == "Credenziali non valide" and app.source, "wrong code: the same words")
btn(app, "Non ho più la password o il codice").invoke(); pump()
ok(not any("Reinstalla" in x for x in texts(app._help_win)), "help: only the two ways in"); btn(app._help_win, "Chiudi").invoke(); pump(); ok(app.source and app.source.exists(), "closed: the vault found is still there")
unlock(PW, pyotp.TOTP(secret).at(time.time() + 30)); ok("Ti avviso quando esce una nuova versione?" in texts(app), "same last question"); ok(not any("browser" in x for x in texts(app)), "NSS stays in front"); shot("it_news"); btn(app, "No, grazie").invoke(); pump(); shot("it_end"); btn(app, "Apri la dispensa").invoke(); until(lambda: app.drive.status == "ok", "open and connected")
ok([e["site"] for e in app.vault.entries] == ["Mail"] and app.vault.data["totp"] == secret and not msgs and vt.vault_path().exists(), "same accounts, same Authenticator"); shot("it_pantry"); app.destroy()

# ---------- 3. from a file, without the Authenticator, without the password
start("c"); picked.append(backup); btn(app, "I have a backup file").invoke(); pump(); ok("It was in the backup file. Use the credentials you already have." in texts(app), "the file")
btn(app, "Back").invoke(); pump(); ok(app.source is None and not vt._stage_dir().exists(), "back: nothing left behind")
tile("Backup file").invoke(); pump(); btn(app, "I no longer have the password or the code").invoke(); pump()
next(x for x in walk(app._help_win) if getattr(x, "title", None) == "I lost my Authenticator").invoke(); pump()
btn(app._help_win, "Back").invoke(); pump(); next(x for x in walk(app._help_win) if getattr(x, "title", None) == "I lost my Authenticator").invoke(); pump()
app.hp_ent.insert(0, PW); app.hc_ent.insert(0, codes[0]); btn(app._help_win, "Continue").invoke(); until(lambda: app.vault, "in with a recovery code"); pump()
ok(app._help_win is None and "left: 7" in msgs.pop(), "7 codes left"); app.destroy()
start("d"); btn(app, "I have a backup file").invoke(); pump(); btn(app, "I no longer have the password or the code").invoke(); pump()
next(x for x in walk(app._help_win) if getattr(x, "title", None) == "I forgot my password").invoke(); pump()
app.r1_ent.insert(0, codes[1]); app.f_code.insert(0, pyotp.TOTP(secret).at(time.time() - 30)); btn(app._help_win, "Continue").invoke(); pump()
for e in app.np_ents: e.insert(0, "brand new sentence 77 kite")
btn(app, "Save").invoke(); until(lambda: app.vault, "a new password"); ok(vt.Vault.open(vt.vault_path(), "brand new sentence 77 kite") and [e["site"] for e in app.vault.entries] == ["Mail"], "and the accounts")
app.destroy()

# ---------- 4. "Offer a pack of pasta": nowhere without an address, otherwise at the end, in Settings and once a week
ok(not support.on() or support.PAYPAL.startswith("https://"), "the address is PayPal's or there is no button")
support.PAYPAL = "https://paypal.me/example"; asked.clear(); opened.clear(); news.latest = lambda: "v2.1.0"
start("e", size="560x660"); app.vault = vt.Vault.create(vt.vault_path(), PW, vt.new_secret(), vt.new_recovery_codes()); app.setup_news(); pump(); btn(app, "No, thanks").invoke(); pump()
shot("end"); btn(app, "Offer a pack of pasta").invoke(); ok(opened == [support.PAYPAL], "at the end"); btn(app, "Open the pantry").invoke(); pump()
useful = lambda: "Is NSS useful to you?" in texts(app)
ok(not useful(), "not in the first week"); settings.save(pay_at=time.time() - 8 * 86400); app.main_ui(); pump(); ok(useful(), "after a week"); shot("weekly")
app.main_ui(); ok(useful(), "it stays while NSS is open"); btn(app, "Not now").invoke(); pump(); app.main_ui(); ok(not useful(), "closed: not again this week")
settings.save(pay_at=time.time() - 8 * 86400, news=True, news_tag="v2.10.0", news_at=time.time()); app.main_ui(); pump(); ok("NSS 2.10.0 is out" in texts(app) and not useful(), "one notice at a time")
btn(app, "Later").invoke(); pump(); ok(useful(), "then the other")
app.open_menu(); pump(); app._menu_body._parent_canvas.yview_moveto(1); btn(app._menu, "Offer a pack of pasta").invoke(); ok(len(opened) == 2, "in Settings"); shot("support", whole=False)
app.destroy(); print("FIRST RUN: ALL OK")
