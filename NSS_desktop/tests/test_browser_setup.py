"""GUI test of the guide that adds the extension to a browser (needs a display; on Linux without one, run it with xvfb-run).

Throw-away vault; no real browser is opened and nothing is registered on this computer.
"""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp()); LANG = os.environ.setdefault("NSS_LANG", "en")
os.environ.update(NSS_VAULT_FILE=str(tmp / "vault.json"), NSS_BRIDGE_DIR=str(tmp / "b"))
sys.path.insert(0, str(ROOT))
import customtkinter as ctk
import browser_link as bl, i18n, main, vault as vt
errors, opened, copied = [], [], []
main.messagebox.showerror = lambda *a, **k: errors.append(a)
main.register = main.unregister = lambda: None
main.open_browser = lambda c: opened.append(c) or True
main.browsers_here = lambda: [("Brave", "brave://extensions", ["brave.exe"]), ("Chrome", "chrome://extensions", None), ("Edge", "edge://extensions", None)]
SHOTS = os.environ.get("NSS_SHOTS")
t = lambda k, **a: i18n.t(k, **a)
def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def wait(secs=0.3):
    end = time.time() + secs
    while time.time() < end: app.update(); time.sleep(0.02)
def texts(): return " | ".join(str(w.cget("text")) for w in walk(win) if isinstance(w, (ctk.CTkLabel, ctk.CTkButton)))
def press(text, n=0): [w for w in walk(win) if isinstance(w, ctk.CTkButton) and str(w.cget("text")).startswith(text)][n].invoke(); wait()
def shot(name):
    if SHOTS:
        from PIL import ImageGrab
        wait(0.5); x, y = win.winfo_rootx(), win.winfo_rooty()
        ImageGrab.grab((x, y, x + win.winfo_width(), y + win.winfo_height())).save(Path(SHOTS) / f"{name}.png")

app = main.App(); app.geometry("900x650+0+0"); wait()
app.to_clipboard = lambda text, wipe=True: copied.append((text, wipe))
app.vault = vt.Vault.create(vt.vault_path(), "tomato lantern bicycle orbit", vt.new_secret(), vt.new_recovery_codes())
app.main_ui(); wait()
win = app.browser_setup(); wait(0.5)
assert not app.link.listener and t("br_which") not in texts()                                    # off: only the switch
win.switch.toggle(); wait()
assert app.link.listener and t("br_which") in texts() and not errors, errors
shot("guida_1")
press("Brave"); assert opened == [["brave.exe"]] and copied == [("brave://extensions", False)] and win.attributes("-topmost")
assert "brave://extensions" in texts() and t("br_add_text", b="Brave") in texts()
shot("guida_2")
press(t("copy"), 1); assert copied[-1] == (str(main.EXTENSION_DIR), False) and (main.EXTENSION_DIR / "manifest.json").is_file()
assert not app.link.code                                                                          # no code before it is needed
press(t("br_next")); code = app.link.code; assert len(code) == 6 and f"{code[:3]} {code[3:]}" in texts()
shot("guida_3")
press(t("br_back_btn")); assert len(opened) == 1 and t("br_s1") in texts()                        # back does not open the browser again
press(t("br_back_btn")); assert t("br_which") in texts() and not win.attributes("-topmost")
press("Chrome"); assert len(opened) == 1 and copied[-1][0] == "chrome://extensions" and t("br_add_text_closed", b="Chrome") in texts()
press(t("br_next"))
r = app.link.handle({"op": "pair", "code": app.link.code, "name": "Chrome"}); assert r["ok"], r
wait(0.5); assert t("br_connected", b="Chrome") in texts() and t("br_disconnect") in texts() and not win.attributes("-topmost")
shot("guida_4")
press(t("br_connect")); assert t("br_which") in texts(); press(t("br_back_btn")); assert t("br_disconnect") in texts()
win.switch.toggle(); wait(); assert not app.link.listener and t("br_disconnect") not in texts()
win.destroy(); wait(); assert not app.link.code
app.destroy()

here = bl.browsers_here(); assert [b[0] for b in here if b[2]] == [b[0] for b in here][:sum(1 for b in here if b[2])] and len(here) == 3      # found ones first
assert not bl.open_browser([str(tmp / "nothing-here")])
print("BROWSER GUIDE: ALL OK")
