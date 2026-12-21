"""GUI test of "Lock when I minimize NSS" (needs a display; on Linux without one, run it with xvfb-run)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "vault.json"); os.environ["NSS_LANG"] = "en"
sys.path.insert(0, str(ROOT))
import customtkinter as ctk, pyotp
import main, vault as vt
main.COOK_MIN_SECONDS = 0.3
for name in ("showinfo", "showwarning", "showerror"):
    setattr(main.messagebox, name, lambda *a, **k: None)
def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def wait(app, secs):
    end = time.time() + secs
    while time.time() < end: app.update(); time.sleep(0.02)
PWD = "password-di-prova-123"
secret = vt.new_secret()
vt.Vault.create(vt.vault_path(), PWD, secret, vt.new_recovery_codes())
app = main.App(); app.geometry("900x650+0+0"); wait(app, 0.5)
used = [0]
def login():
    app.p_ent.delete(0, "end"); app.p_ent.insert(0, PWD)
    app.c_ent.insert(0, pyotp.TOTP(secret).at(time.time() + 30 * used[0])); used[0] += 1
    app.locked_until = 0
    next(w for w in walk(app) if isinstance(w, ctk.CTkButton) and w.cget("text") == "LOG IN").invoke()
    end = time.time() + 20
    while app._busy and time.time() < end: app.update(); time.sleep(0.02)
    wait(app, 0.3); assert app.vault is not None
opened = []
def relogin():                       # the TOTP replay protection refuses a third code in the same minute: reopen directly
    app.vault = opened[0]; app.main_ui(); wait(app, 0.3)
# A desktop's window manager sends <Unmap> with the window "iconic" when it is minimized, and <Map> when it comes back.
# The test display has no window manager, so the test sends those events itself.
real_state = app.state
def minimize():
    app.state = lambda *a: "iconic" if not a else real_state(*a)
    app.event_generate("<Unmap>", when="now")
def restore():
    app.state = real_state
    app.event_generate("<Map>", when="now")
def away_and_back(pause=0.3):
    minimize(); wait(app, pause); restore(); wait(app, 0.5)
login(); opened.append(app.vault)
assert app.leave_lock == "never"
away_and_back(); assert app.vault is not None, "default: minimizing does not lock"
app.change_leave_lock("now"); away_and_back(); assert app.vault is None, "Right away: minimizing locks"
relogin(); app.change_leave_lock("30"); away_and_back(); assert app.vault is not None, "30 s: a short trip keeps it open"
minimize(); wait(app, 0.3); app._away_at -= 31; restore(); wait(app, 0.5)
assert app.vault is None, "30 s: back after 30 s locks"
import settings; assert settings.get("leave_lock") == "30"
relogin(); app.change_leave_lock("now")
inner = next(w for w in walk(app) if isinstance(w, ctk.CTkFrame))
inner.event_generate("<Unmap>", when="now"); wait(app, 0.2)
assert app.vault is not None, "a child widget hiding is not a minimize"
print("LEAVE LOCK DESKTOP: ALL OK"); app.destroy()
