"""GUI test of Google Drive in Settings and on the restore page, with the pretend Google of fake_google.py (needs a display)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "a" / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import customtkinter as ctk, pyotp
import drive_sync, gdrive, main, settings, vault as vt
from fake_google import Google

main.COOK_MIN_SECONDS = 0.2; drive_sync.FAST = drive_sync.SLOW = 0.3
msgs = []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda t, m="", _n=name, **k: msgs.append(m))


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
def texts(w): return [x.cget("text") for x in walk(w) if isinstance(x, (ctk.CTkLabel, ctk.CTkButton))]
def btn(w, text): return next(x for x in walk(w) if isinstance(x, ctk.CTkButton) and x.cget("text") == text)
def start(folder, password=None, sites=()):
    os.environ["NSS_VAULT_FILE"] = str(tmp / folder / "vault.json")
    a = main.App(); a.geometry("1100x700+0+0")
    if password:
        a.vault = vt.Vault.create(vt.vault_path(), password, vt.new_secret(), vt.new_recovery_codes())
        a.vault.entries.extend([{"site": s, "user": "u", "pass": "p-" + s, "logo": None} for s in sites]); a.vault.save(); a.main_ui()
    return a

A, B = "password-of-the-first-1", "password-of-the-second-2"
app = start("a", A, ["Mail", "Shop"]); pump(); app.open_menu()
gdrive.client = lambda: None; btn(app._gd_card, "Connect Google account").invoke(); assert "google_client.json" in msgs.pop(); print("  ok not registered: explained")
gdrive.client = lambda: {"id": "cid", "secret": "cs"}
def refuse(*a): raise gdrive.DriveError("auth")
gdrive.sign_in = refuse; app.drive_connect(); until(lambda: msgs, "permission refused: explained"); assert "ticked" in msgs.pop() and "drive" not in app.vault.data
def slow(_page, cancelled):
    while not cancelled(): time.sleep(.02)
    raise gdrive.DriveError("cancelled")
gdrive.sign_in = slow; app.drive_connect(); pump(); btn(app._gd_win, "Cancel").invoke(); pump(); assert not msgs and not app._gd_win.winfo_exists(); print("  ok cancel")
gdrive.sign_in = lambda *a: "rt"
btn(app._gd_card, "Connect Google account").invoke(); until(lambda: app.drive.status == "ok", "connected and uploaded")
assert "nonna@example.com" in texts(app._gd_card) and "Synced just now" in texts(app._gd_card) and app.count.cget("text") == "2 accounts, synced with Google Drive"
raw = next(iter(Google.files.values())); assert b"Mail" not in raw and b"rt" not in raw.split(b'"') and b"nonna@" not in raw
assert vt.Vault.open(vt.vault_path(), A).data["drive"]["token"] == "rt" and "nonna@" not in vt.vault_path().read_text(); secret_a = app.vault.data["totp"]
app.vault.entries[0]["user"] = "changed"; app.persist(); before = raw; until(lambda: next(iter(Google.files.values())) != before, "a change goes up by itself")
sw = next(x for x in walk(app._gd_card) if isinstance(x, ctk.CTkSwitch)); sw.toggle(); pump(); assert settings.get("drive_auto") is False
before = next(iter(Google.files.values())); app.vault.entries[0]["user"] = "again"; app.persist(); pump(1.2); assert next(iter(Google.files.values())) == before
btn(app._gd_card, "Sync now").invoke(); until(lambda: next(iter(Google.files.values())) != before, "automatic sync off: only with the button")
app.destroy()

# another computer with its own vault: it joins with the password and the Authenticator of the first
app = start("b", B, ["Bank", "Mail"]); pump(); app.open_menu(); app.drive_connect(); until(lambda: app.drive.status == "other_vault", "another vault on Drive is noticed")
until(lambda: "Open it" in texts(app._gd_card), "and said"); before = dict(Google.files)
btn(app._gd_card, "Open it").invoke(); win, pw, code, go = app._join_win
pw.insert(0, B); code.insert(0, pyotp.TOTP(secret_a).now()); go(); assert "Invalid credentials" in texts(win)
go(); assert any("Too many attempts" in x for x in texts(win)); app.locked_until = 0
pw.delete(0, "end"); pw.insert(0, A); code.delete(); code.insert(0, "000000" if pyotp.TOTP(secret_a).now() != "000000" else "111111"); go(); assert win.winfo_exists() and Google.files == before
app.locked_until = 0; code.delete(); code.insert(0, pyotp.TOTP(secret_a).now()); go(); pump()
assert not win.winfo_exists() and sorted(e["site"] for e in app.vault.entries) == ["Bank", "Mail", "Mail", "Shop"]; until(lambda: app.drive.status == "ok", "joined")
assert len(app.tiles.boxes) == 4 and vt.Vault.open(vt.vault_path(), A); app.destroy()

# a new computer: restored from Drive, and connected at once
app = start("c"); pump(); app.setup_find(); pump(); next(x for x in walk(app) if getattr(x, "title", None) == "Google Drive" and hasattr(x, "invoke")).invoke(); until(lambda: app.source, "the file comes from Drive"); pump()
app.p_ent.insert(0, A); app.c_ent.insert(0, pyotp.TOTP(secret_a).at(time.time() + 30)); btn(app, "Open the vault").invoke()
until(lambda: app.vault, "opened"); pump(); btn(app, "No, thanks").invoke(); pump(); btn(app, "Open the pantry").invoke(); until(lambda: app.drive.status == "ok", "and still connected"); assert len(app.vault.entries) == 4 and app.drive.info["account"] == "nonna@example.com"; msgs.clear()
app.open_menu(); pump(); app.drive_disconnect(); pump(); win, go = app._bye_win; go(False); pump(1); assert "drive" not in app.vault.data and Google.files and ("POST", "/revoke") not in Google.log; print("  ok disconnect keeps the copy")
app.drive_connect(); until(lambda: app.drive.status == "ok", "connected again"); app.drive_disconnect(); pump(); app._bye_win[1](True); until(lambda: not Google.files, "disconnect and delete"); pump(.5)
assert ("POST", "/revoke") in Google.log and not msgs and len(app.vault.entries) == 4
app.destroy(); print("DRIVE WINDOWS: ALL OK")
