"""GUI test of NSS 1.1 on the desktop: "I forgot my password", change password, new recovery codes, the move from a
1.0 vault, automatic backup, reset settings, delete everything, the recipe card. Needs a display (xvfb-run on Linux)."""
import json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path.insert(0, str(ROOT))
import customtkinter as ctk, pyotp
import main, settings, vault as vt, eggs_tk

main.COOK_MIN_SECONDS = 0.2
msgs, answers = [], []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda t, m="", _n=name, **k: msgs.append((_n, t, m)))
main.messagebox.askyesno = lambda t, m="", **k: answers.pop(0) if answers else True


def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def pump(app, n=12):
    for _ in range(n): app.update(); time.sleep(0.02)
def btn(w, text): return next(x for x in walk(w) if isinstance(x, ctk.CTkButton) and x.cget("text") == text)
def tops(app): return [w for w in app.winfo_children() if isinstance(w, ctk.CTkToplevel) and w.winfo_exists()]
def ok(c, m):
    assert c, m
    print("  ok", m)

PWD = "first-password-123"
secret, codes = vt.new_secret(), vt.new_recovery_codes()
vt.Vault.create(vt.vault_path(), PWD, secret, codes)
app = main.App(); app.geometry("1100x760+0+0"); pump(app, 20)
totp = pyotp.TOTP(secret)

# ---------- 1. forgot: recovery code + Authenticator
btn(app, "I forgot my password").invoke(); pump(app)
app.r1_ent.insert(0, "AAAA-BBBB-CCCC-DDDD"); app.f_code.insert(0, totp.now()); app.forgot_go(); pump(app)
ok(msgs.pop()[2] == "Invalid credentials", "a wrong code is refused")
app.locked_until = 0
app.r1_ent.delete(0, "end"); app.r1_ent.insert(0, codes[2].lower()); app.f_code.delete(0, "end"); app.f_code.insert(0, totp.at(time.time() + 30))
app.forgot_go(); pump(app)
p1, p2 = app.np_ents
p1.insert(0, "short"); p2.insert(0, "short"); btn(app, "SAVE").invoke(); ok(msgs.pop()[0] == "showwarning", "short password refused")
p1.delete(0, "end"); p2.delete(0, "end"); p1.insert(0, "second-password-456"); p2.insert(0, "second-password-456")
btn(app, "SAVE").invoke(); pump(app)
ok(msgs.pop()[2].endswith("Codes left: 7."), "new password set, one code used")
ok(app.vault is not None and app.scroll.winfo_exists(), "logged in after the recovery")
vt.Vault.open(vt.vault_path(), "second-password-456")
try: vt.Vault.open(vt.vault_path(), PWD); raise SystemExit("old password still opens")
except vt.BadCredentials: print("  ok old password refused")

# ---------- 2. change password and new recovery codes
app.change_password(); pump(app)
win, cur, fields, go = app._pw_win
cur.insert(0, "wrong-wrong-wrong"); fields[0].insert(0, "third-password-789"); fields[1].insert(0, "third-password-789"); go(); pump(app)
ok(win.winfo_exists(), "wrong current password keeps the window open")
cur.delete(0, "end"); cur.insert(0, "second-password-456"); go(); pump(app)
ok(not win.winfo_exists(), "password changed")
vt.Vault.open(vt.vault_path(), "third-password-789")
ok(vt.Vault.open_with_code(vt.vault_path(), codes[0]) is not None, "the codes keep working after a change")
app.renew_codes(); pump(app)
win, cur, fields, go = app._pw_win; cur.insert(0, "third-password-789"); go(); time.sleep(0.3); pump(app)
cw = app._codes_win; new = next(x for x in walk(cw) if isinstance(x, ctk.CTkTextbox)).get("1.0", "end").split()
ok(len(new) == 8 and btn(cw, "DONE").cget("state") == "disabled", "8 new codes, DONE waits for the check")
next(x for x in walk(cw) if isinstance(x, ctk.CTkCheckBox)).toggle(); btn(cw, "DONE").invoke(); pump(app)
try: vt.Vault.open_with_code(vt.vault_path(), codes[0]); raise SystemExit("old code still works")
except vt.BadCredentials: print("  ok old codes dead")
ok(vt.Vault.open_with_code(vt.vault_path(), new[4]) is not None, "new codes work")

# ---------- 3. automatic backup: chosen file, written at every change of the accounts
bk = tmp / "backups" / "NSS-backup.json"
main.filedialog.asksaveasfilename = lambda **k: str(bk)
app.backup_setup(); pump(app); btn(app._backup_win, "CHOOSE WHERE TO SAVE IT").invoke(); pump(app)
ok(bk.exists() and settings.get("backup_path") == str(bk), "backup file chosen and written at once")
ok(any(isinstance(x, ctk.CTkLabel) and "NSS-backup.json" in x.cget("text") for x in walk(app)), "toast says where")
before = bk.stat().st_mtime_ns
app.entry_dialog(); pump(app); dlg = tops(app)[-1]
next(x for x in walk(dlg) if isinstance(x, ctk.CTkEntry) and x.cget("placeholder_text") == "Site Name").insert(0, "Bank")
ok(list(app._dish_buttons) == main.DISHES and len(main.DISHES) == 10, "10 dishes, no classic")
app._dish_buttons["focaccia"].invoke(); btn(dlg, "SAVE").invoke(); pump(app)
ok(bk.stat().st_mtime_ns != before, "adding an account writes the backup")
ok(vt.Vault.open(bk, "third-password-789").entries[0]["dish"] == "focaccia", "the backup holds the new account")
ok(any(isinstance(x, ctk.CTkLabel) and x.cget("text") == "Backup updated" for x in walk(app)), "toast: Backup updated")
bad = tmp / "a-file"; bad.write_text("x"); settings.save(backup_path=str(bad / "b.json"))   # its folder is a file: cannot write
app.vault.entries[0]["user"] = "u2"; app.persist(accounts=True)
ok(msgs.pop()[1] == "Automatic backup", "a backup that cannot be written is reported")
settings.save(backup_path=str(bk))

# ---------- 4. recipe card
app.search.insert(0, "nonna"); app.refresh(); pump(app)
card = next(x for x in walk(app.scroll) if hasattr(x, "nss_recipe"))
texts = [x.cget("text") for x in walk(card) if isinstance(x, ctk.CTkLabel)]
ok(any(x.startswith("1.  ") for x in texts) and any(x.startswith("•  ") for x in texts) and texts[-1].startswith("“"), "recipe: ingredients, steps, proverb")
ok(set(eggs_tk.RECIPES) == set(main.DISHES), "a recipe for every dish")
app.search.delete(0, "end"); app.refresh(); pump(app)

# ---------- 5. reset settings keeps the vault
settings.save(theme="light", autolock="30", leave_lock="now"); app.theme = "light"
answers.append(True); app.reset_settings(); pump(app)
s = settings.load()
ok(not any(k in s for k in ("theme", "autolock", "leave_lock", "backup_path")) and app.vault is not None and vt.vault_path().exists(), "reset settings: vault kept")

# ---------- 6. delete everything
answers.append(False); app.wipe_all(); pump(app); ok(vt.vault_path().exists(), "first No: nothing deleted")
answers.append(True); app.wipe_all(); pump(app)
win, box, b, go = app._wipe_win
box.insert(0, "nope"); pump(app); ok(b.cget("state") == "disabled", "wrong word: button off")
box.delete(0, "end"); box.insert(0, "delete"); pump(app); ok(b.cget("state") == "normal", "DELETE typed: button on")
b.invoke(); pump(app)
ok(not vt.vault_path().exists() and not vt.vault_path().with_suffix(".bak").exists() and not (tmp / "settings.json").exists(), "vault, copies and settings deleted")
ok(app.vault is None and any(isinstance(x, ctk.CTkEntry) and x.cget("placeholder_text") == "Repeat Master Password" for x in walk(app)), "back to the first setup")
ok(bk.exists(), "the backup file elsewhere is kept")

# ---------- 7. a 1.0 vault: new codes shown, then two-code recovery
def write_v10(path, password, secret, codes, entries):
    """A vault exactly as NSS 1.0 wrote it (format v2: data key from the password, codes as SHA-256 hashes inside)."""
    import base64
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, nonce = os.urandom(16), os.urandom(12)
    data = {"totp": secret, "last_step": 0, "recovery": [vt._hash_code(c) for c in codes], "entries": entries}
    ct = AESGCM(vt._derive(password, salt, vt.KDF)).encrypt(nonce, json.dumps(data).encode(), vt.AAD)
    b64 = lambda x: base64.b64encode(x).decode()
    Path(path).write_text(json.dumps({"v": 2, "kdf": vt.KDF, "salt": b64(salt), "nonce": b64(nonce), "data": b64(ct)}))
sec2 = vt.new_secret()
oc = ["ABCDE-FGHJK", "MNPQR-STUVW"]                        # NSS 1.0 codes had 10 characters
write_v10(vt.vault_path(), "old-password-1234", sec2, oc, [{"site": "Mail", "user": "a", "pass": "b", "logo": None}])
ok(json.loads(vt.vault_path().read_text())["v"] == 2, "1.0 vault on disk")
app.show_forgot(); pump(app); app.r1_ent.insert(0, oc[0]); app.f_code.insert(0, pyotp.TOTP(sec2).now()); app.forgot_go(); pump(app)
ok("NSS 1.0" in msgs.pop()[2], "recovery explains it needs one login first")
app.show_login(); pump(app)
app.p_ent.insert(0, "old-password-1234"); app.c_ent.insert(0, pyotp.TOTP(sec2).now()); app.locked_until = 0
btn(app, "LOG IN").invoke()
end = time.time() + 20
while app._busy and time.time() < end: app.update(); time.sleep(0.02)
pump(app); time.sleep(0.2); pump(app)
cw = app._codes_win; mig = next(x for x in walk(cw) if isinstance(x, ctk.CTkTextbox)).get("1.0", "end").split()
ok(len(mig) == 8 and cw.title() == "NEW RECOVERY CODES", "migration shows 8 new codes")
ok(json.loads(vt.vault_path().read_text())["v"] == 3 and app.vault.entries[0]["site"] == "Mail", "converted, accounts kept")
next(x for x in walk(cw) if isinstance(x, ctk.CTkCheckBox)).toggle(); btn(cw, "DONE").invoke(); pump(app)
app.lock(); pump(app)
app.show_forgot(); pump(app)
next(x for x in walk(app) if isinstance(x, ctk.CTkCheckBox)).toggle(); pump(app); assert app.f_both.get() and app.r2_ent.winfo_ismapped()
app.r1_ent.insert(0, mig[1]); app.r2_ent.insert(0, mig[6]); app.forgot_go(); pump(app)
p1, p2 = app.np_ents; p1.insert(0, "brand-new-password-1"); p2.insert(0, "brand-new-password-1"); btn(app, "SAVE").invoke(); pump(app)
ok(msgs.pop()[2].endswith("Codes left: 6."), "two codes: new password, two codes used")
vt.Vault.open(vt.vault_path(), "brand-new-password-1")
print("NSS 1.1 DESKTOP: ALL OK")
app.destroy()
