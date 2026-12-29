"""GUI test of the Help window: lost password, lost Authenticator and "Reinstall NSS from a backup".

The rule it guards: the vault in use is replaced only by a backup that was really opened, and a copy of it is always kept.
Needs a display (xvfb-run on Linux). It uses throw-away vaults in a temp folder.
"""
import base64, json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "app" / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path.insert(0, str(ROOT))
import customtkinter as ctk, pyotp
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import ImageGrab
import i18n, main, settings, vault as vt

main.COOK_MIN_SECONDS = 0.2
SHOTS = os.environ.get("NSS_SHOTS")
msgs, picked = [], []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda t, m="", _n=name, **k: msgs.append((_n, t, m)))
main.filedialog.askopenfilename = lambda **k: str(picked[-1]) if picked else ""


def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def pump(app, n=12):
    for _ in range(n): app.update(); time.sleep(0.02)
def btn(w, text): return next(x for x in walk(w) if isinstance(x, ctk.CTkButton) and x.cget("text").lower() == text.lower())
def has(w, text): return any(isinstance(x, (ctk.CTkButton, ctk.CTkLabel)) and x.cget("text").startswith(text) for x in walk(w))
def option(app, title): return next(x for x in walk(app._help_win) if getattr(x, "title", None) == title)
def ok(c, m):
    assert c, m
    print("  ok", m)
def shot(app, name):
    if SHOTS:
        pump(app, 20); w = app
        box = (w.winfo_rootx(), w.winfo_rooty(), w.winfo_rootx() + w.winfo_width(), w.winfo_rooty() + w.winfo_height())
        ImageGrab.grab(bbox=box).save(Path(SHOTS) / f"{name}.png")
def wait_login(app):
    end = time.time() + 20
    while app._busy and time.time() < end: app.update(); time.sleep(0.02)
    pump(app)
def submit(app, password, code, button):
    app.locked_until = 0
    app.hp_ent.delete(0, "end"); app.hp_ent.insert(0, password); app.hc_ent.delete(0, "end"); app.hc_ent.insert(0, code)
    btn(app._help_win, button).invoke(); wait_login(app)
def pick(app, path):
    picked.append(path); app.pick_backup(); pump(app)
def aside(): return sorted(vt.copies_put_aside())
def sites(app): return [e["site"] for e in app.vault.entries]

b64 = lambda x: base64.b64encode(x).decode()
def old_v2(path, password, secret, site):
    """A backup exactly as NSS 1.0 wrote it."""
    salt, nonce = os.urandom(16), os.urandom(12)
    data = {"totp": secret, "last_step": 0, "recovery": [vt._hash_code("ABCDE-FGHJK")], "entries": [{"site": site, "user": "a", "pass": "b", "logo": None}]}
    path.write_text(json.dumps({"v": 2, "kdf": vt.KDF, "salt": b64(salt), "nonce": b64(nonce),
                                "data": b64(AESGCM(vt._derive(password, salt, vt.KDF)).encrypt(nonce, json.dumps(data).encode(), vt.AAD))}))
def new_v4(path, password, site):
    secret, codes = vt.new_secret(), vt.new_recovery_codes()
    v = vt.Vault.create(path, password, secret, codes)
    v.entries.append({"site": site, "user": "u", "pass": "p", "logo": None}); v.save()
    return secret, codes

HERE, BACK = "password-of-here-123", "password-of-backup-456"
P = vt.vault_path(); P.parent.mkdir()
sec1, codes1 = new_v4(P, HERE, "Here")
good = tmp / "NSS-backup.json"; sec2, codes2 = new_v4(good, BACK, "Backup")
totp1, totp2 = pyotp.TOTP(sec1), pyotp.TOTP(sec2)
backup_bytes = good.read_bytes()

app = main.App(); app.geometry("1100x760+0+0"); pump(app, 20); shot(app, "h1_login")
# ---------- 1. the login screen and the menu
ok(btn(app, "Help").winfo_x() < 60 and not has(app, "I lost my") and not has(app, "I forgot"), "Help is top left, the login screen has no other links")
btn(app, "Help").invoke(); pump(app); shot(app, "h2_help")
ok([option(app, x) is not None for x in ("I forgot my password", "I lost my Authenticator", "Reinstall NSS from a backup")] == [True] * 3, "three ways to get in")
w = app._help_win
ok(abs((w.winfo_rootx() + w.winfo_width() / 2) - (app.winfo_rootx() + app.winfo_width() / 2)) < 30, "the window is in the middle")
btn(w, "Close").invoke(); pump(app); ok(app._help_win is None, "Close")

# ---------- 2. files that are not a backup: refused, nothing touched
before = P.read_bytes()
app.show_help(); option(app, "Reinstall NSS from a backup").invoke(); pump(app); shot(app, "h3_restore")
ok(has(app._help_win, "It is like a new installation") and not has(app._help_win, "Check and restore"), "explained, and first the file")
app.pick_backup(); ok(app.source is None and not msgs, "no file chosen: nothing happens")
for name, content, says in (("photo.json", b"\xff\xd8\xff\xe0", "Could not read"), ("list.json", b"[1, 2]", "incompatible"), ("text.json", b"hello", "not a vault"),
                            ("future.json", json.dumps({**json.loads(backup_bytes), "v": 9}).encode(), "incompatible"),
                            ("bomb.json", json.dumps({**json.loads(backup_bytes), "kdf": {"t": 3, "m": 99999999, "p": 4}}).encode(), "damaged")):
    f = tmp / name; f.write_bytes(content); pick(app, f)
    ok(says in msgs.pop()[2] and app.source is None and P.read_bytes() == before, f"{name} refused")

# ---------- 3. a real backup with wrong answers: the vault does not change
pick(app, good); shot(app, "h4_restore_file")
submit(app, HERE, totp2.now(), "Check and restore")
ok(msgs.pop()[2] == "Invalid credentials" and app.vault is None and P.read_bytes() == before and not aside(), "wrong password: nothing replaced")
ok(app._help_win.state() == "normal" and app.fails == 1 and app.locked_until > time.time(), "the window is back, and the wait starts")
btn(app._help_win, "Check and restore").invoke(); ok(msgs.pop()[0] == "showwarning", "too soon: wait")
submit(app, BACK, "", "Check and restore"); ok(msgs.pop()[2] == "Invalid credentials" and P.read_bytes() == before, "password without a code: refused")
submit(app, BACK, totp1.now(), "Check and restore"); ok(msgs.pop()[2] == "Invalid credentials" and P.read_bytes() == before, "code of the other vault: refused")
btn(app._help_win, "I lost the backup's Authenticator").invoke(); pump(app)
submit(app, BACK, codes1[0], "Continue"); ok(msgs.pop()[2] == "Invalid credentials" and P.read_bytes() == before, "recovery code of the other vault: refused")
app.close_help(); pump(app); ok(app.source is None and not vt._stage_dir().exists() and P.read_bytes() == before, "closing leaves nothing behind")

# ---------- 4. restore with password + Authenticator
settings.save(backup_path=str(good))
app.show_restore(); pump(app); pick(app, good); submit(app, BACK, totp2.now(), "Check and restore")
ok(sites(app) == ["Backup"] and app._help_win is None and app.vault.path == P, "backup restored and open")
kind, title, text = msgs.pop(); ok("back in place" in text and "Automatic backup is now off" in text and app.backup_path() is None, "said so; automatic backup off")
ok(good.read_bytes() == backup_bytes, "the backup file itself is untouched")
ok(len(aside()) == 1 and aside()[0].read_bytes() == before and not vt._stage_dir().exists(), "the old vault is put aside, whole")
app.vault.entries[0]["user"] = "changed"; app.persist(); ok(vt.Vault.open(P, BACK).entries[0]["user"] == "changed", "later changes go to the vault")
vt.Vault.open(aside()[0], HERE)

# ---------- 5. from Settings, back to the first vault with password + recovery code; a second copy, the first is kept
first_copy, src = aside()[0], tmp / "again.json"; src.write_bytes(before); time.sleep(1.1)
app.toggle_menu(); pump(app); app.show_restore(); pump(app); pick(app, src)
ok(has(app._help_win, "Close") and has(app._help_win, "Check and restore"), "from Settings")
btn(app._help_win, "I lost the backup's Authenticator").invoke(); pump(app); submit(app, HERE, codes1[0], "Continue")
ok(sites(app) == ["Here"] and "left: 7" in msgs.pop()[2] and app._menu is None, "restored with a recovery code"); msgs.clear()
ok(len(aside()) == 2 and first_copy in aside(), "every replaced vault has its own copy")

# ---------- 6. forgotten password of the backup: two recovery codes, then a new password
app.lock(); pump(app); app.locked_until = 0; time.sleep(1.1); now = P.read_bytes()
app.show_restore(); pump(app); pick(app, good); btn(app._help_win, "I forgot the backup's password").invoke(); pump(app)
next(x for x in walk(app._help_win) if isinstance(x, ctk.CTkCheckBox)).toggle(); pump(app); shot(app, "h5_forgot")
app.r1_ent.insert(0, codes2[0]); app.r2_ent.insert(0, codes2[0]); app.forgot_go(); pump(app)
ok(msgs.pop()[2] == "Invalid credentials" and P.read_bytes() == now, "the same code twice: refused"); app.locked_until = 0
app.r2_ent.delete(0, "end"); app.r2_ent.insert(0, codes2[1]); app.forgot_go(); pump(app)
ok(P.read_bytes() == now, "until the new password is saved the vault stays"); p1, p2 = app.np_ents
p1.insert(0, "brand-new-password-1"); p2.insert(0, "brand-new-password-1"); btn(app, "SAVE").invoke(); pump(app)
ok(sites(app) == ["Backup"] and vt.Vault.open(P, "brand-new-password-1") and len(aside()) == 3, "restored with a new password"); msgs.clear()

# ---------- 7. backup of NSS 1.0, on a computer without a vault
app.destroy(); sec0 = vt.new_secret(); v2 = tmp / "v2.json"; old_v2(v2, "old-password-1234", sec0, "Old")
for f in P.parent.iterdir(): f.unlink()
i18n.init(); app = main.App(); app.geometry("1100x760+0+0"); pump(app, 20); shot(app, "h6_setup")
ok(has(app, "I already have a vault.json (import)"), "first start: the link is there too")
btn(app, "Help").invoke(); pump(app); ok(has(app._help_win, "Reinstall NSS from a backup"), "first start: Help goes to the backup"); pick(app, v2)
submit(app, "old-password-1234", pyotp.TOTP(sec0).now(), "Check and restore"); time.sleep(0.2); pump(app)
new = next(x for x in walk(app._codes_win) if isinstance(x, ctk.CTkTextbox)).get("1.0", "end").split()
ok(len(new) == 8 and sites(app) == ["Old"] and json.loads(P.read_text())["v"] == 4 and not aside(), "1.0 backup: converted, 8 new codes shown")
ok(json.loads(v2.read_text())["v"] == 2 and vt.Vault.open_with_code(P, new[0]), "its file is untouched, the new codes work")
app._codes_win.destroy(); app.lock(); pump(app)

# ---------- 8. in Italian
app.change_language("Italiano"); pump(app); btn(app, "Aiuto").invoke(); pump(app); shot(app, "h7_help_it")
ok(all(option(app, x) for x in ("Ho dimenticato la password", "Ho perso l'Authenticator", "Reinstalla NSS da un backup")), "Italian")
option(app, "Reinstalla NSS da un backup").invoke(); pump(app); pick(app, good); shot(app, "h8_restore_it")
app.destroy()
print("HELP: ALL OK")
