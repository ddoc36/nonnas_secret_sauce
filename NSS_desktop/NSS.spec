# PyInstaller recipe (used by build_app.py): two programs in one folder, dist/NSS.
#   NSS          the app, without a console window
#   NSS-browser  the small program the browser starts to talk to NSS (it needs stdin / stdout, so it is a console program)
import os

from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = collect_all("customtkinter")
if os.path.exists(os.path.join(SPECPATH, "google_client.json")):                          # Google Drive (README): without it, that part of Settings says so
    datas.append(("google_client.json", "."))
app = Analysis(["main.py"], datas=datas + [("assets", "assets"), ("browser_extension", "browser_extension")], binaries=binaries, hiddenimports=hidden + ["PIL._tkinter_finder"])
host = Analysis(["nss_host.py"], excludes=["tkinter"])
exe_app = EXE(PYZ(app.pure), app.scripts, exclude_binaries=True, name="NSS", console=False, icon="assets/icon.ico")
exe_host = EXE(PYZ(host.pure), host.scripts, exclude_binaries=True, name="NSS-browser", console=True, icon="assets/icon.ico")
COLLECT(exe_app, app.binaries, app.datas, exe_host, host.binaries, host.datas, name="NSS")
