"""NSS side of the browser extension (Chrome, Edge, Brave, Chromium). Off until you turn it on in Settings.

What a browser can do: ask which accounts match the website it is on, and get the login of one of them. It can do that
only while NSS is unlocked and only after being connected with a code shown in the NSS window. Every connected browser has
its own random token; NSS keeps only its SHA-256, inside the encrypted vault, so nobody can add a browser from outside.
"""
import hashlib
import hmac
import json
import os
import queue
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import threading
import time
from multiprocessing import AuthenticationError
from multiprocessing.connection import Listener
from pathlib import Path

import nss_host
import i18n
import settings
import sync
import vault as vt
from sitematch import registrable, site_matches

HOST_NAME = "app.nss.vault"
CHROMIUM_ID = "olookjnhepiofdedncchapegfhhgfdni"          # comes from "key" in the extension's manifest
CODE_SECONDS, CODE_TRIES, MAX_BROWSERS = 180, 5, 10

# where each browser looks for the description of the host program
LINUX = [".config/" + k for k in ("google-chrome", "chromium", "BraveSoftware/Brave-Browser", "microsoft-edge")]
WINDOWS = [r"Software\Google\Chrome", r"Software\Chromium", r"Software\BraveSoftware\Brave-Browser", r"Software\Microsoft\Edge"]


# name, page of the extensions, program on Windows, programs on Linux
BROWSERS = [("Chrome", "chrome://extensions", "chrome.exe", ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")),
            ("Edge", "edge://extensions", "msedge.exe", ("microsoft-edge", "microsoft-edge-stable")),
            ("Brave", "brave://extensions", "brave.exe", ("brave-browser", "brave"))]


def _program(windows, linux):
    """The command that opens a browser, or None if it is not on this computer."""
    if os.name != "nt":
        return next(([p] for p in map(shutil.which, linux) if p), None)
    import winreg
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = winreg.QueryValue(root, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{windows}").strip('" ')
        except OSError:
            continue
        if Path(path).is_file():
            return [path]
    return None


def browsers_here():
    """The browsers the extension is made for, as (name, page of the extensions, command or None): the ones found first."""
    found = [(name, page, _program(*where)) for name, page, *where in BROWSERS]
    return sorted(found, key=lambda b: b[2] is None)


def open_browser(command) -> bool:
    """Opens the browser. Not on its extensions page: browsers refuse to open that one for another program."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False) and os.name != "nt":                # the libraries inside the built NSS are not for the browser
        old = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if old:
            env["LD_LIBRARY_PATH"] = old
    try:
        subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


# --- telling the browsers where the host program is ---------------------------
def _private_dir() -> Path:
    d = nss_host.bridge_dir()
    d.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(d.parent, 0o700) if d.parent.name == ".nss" else None
        os.chmod(d, 0o700)
    return d


def _launcher() -> Path:
    """The program the browser starts: NSS-browser next to the built NSS program, or a tiny script when run with Python."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).with_name("NSS-browser.exe" if os.name == "nt" else "NSS-browser")
    script, d = Path(nss_host.__file__).resolve(), _private_dir()
    if os.name == "nt":
        python = Path(sys.executable).with_name("python.exe")          # not pythonw: it has no stdin
        path = d / "nss-browser.bat"
        path.write_bytes(f'@echo off\r\n"{python}" -I "{script}" %*\r\n'.replace("%", "%%").replace("%%*", "%*").encode("oem"))
    else:
        path = d / "nss-browser"
        path.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -I {shlex.quote(str(script))} "$@"\n', "utf-8")
        os.chmod(path, 0o700)
    return path


def _description(program: Path) -> str:
    return json.dumps({"name": HOST_NAME, "description": "NSS - Nonna's Secret Sauce", "path": str(program), "type": "stdio",
                       "allowed_origins": [f"chrome-extension://{CHROMIUM_ID}/"]})


def _places():
    for base in LINUX:
        yield Path.home() / base


def register():
    """Lets the installed browsers start the host program (this user only, no administrator rights)."""
    program = _launcher()
    if os.name == "nt":
        import winreg
        info = _private_dir() / "host.json"
        info.write_text(_description(program), "utf-8")
        for key in WINDOWS:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{key}\NativeMessagingHosts\{HOST_NAME}") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, str(info))
        return
    for base in _places():
        if base.is_dir():                                   # only browsers that are there; repeated at every start of NSS
            (base / "NativeMessagingHosts").mkdir(exist_ok=True)
            (base / "NativeMessagingHosts" / f"{HOST_NAME}.json").write_text(_description(program), "utf-8")


def unregister():
    if os.name == "nt":
        import winreg
        for key in WINDOWS:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"{key}\NativeMessagingHosts\{HOST_NAME}")
            except OSError:
                pass
    else:
        for base in _places():
            (base / "NativeMessagingHosts" / f"{HOST_NAME}.json").unlink(missing_ok=True)
    for name in ("link.json", "host.json", "nss-browser", "nss-browser.bat"):
        try:
            (nss_host.bridge_dir() / name).unlink(missing_ok=True)
        except OSError:
            pass


# --- the link ------------------------------------------------------------------
def clean_user(user: str) -> str:
    """The name typed on a website, as NSS keeps it: no spaces around it, and an email has no spaces or capitals at all."""
    mail = "".join(user.split()).lower()
    return mail if re.fullmatch(r"[^@]+@[^@]+", mail) else user.strip()


class BrowserLink:
    """Listens on a private pipe. Requests are answered on the window's thread (poll), where the vault lives."""

    def __init__(self, get_vault, save, show, on_event):
        self.get_vault, self.save, self.show, self.on_event = get_vault, save, show, on_event
        self.requests, self.listener, self.key = queue.Queue(), None, b""
        self.code, self.code_until, self.tries = "", 0.0, 0

    # -- pipe
    def start(self):
        if self.listener:
            return
        d, name = _private_dir(), secrets.token_hex(16)     # a new address and a new key at every start
        if os.name == "nt":
            address = rf"\\.\pipe\nss-{name}"
        else:
            for old in d.glob("*.sock"):                    # left behind by a crash
                old.unlink(missing_ok=True)
            address = str(d / f"{name[:8]}.sock")
        self.key = secrets.token_bytes(32)
        self.listener = Listener(address, backlog=8, authkey=self.key)
        tmp = d / "link.tmp"
        tmp.unlink(missing_ok=True)
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            json.dump({"address": address, "key": self.key.hex()}, f)
        os.replace(tmp, d / "link.json")
        threading.Thread(target=self._accept, args=(self.listener,), daemon=True).start()

    def stop(self):
        listener, self.listener, self.code = self.listener, None, ""
        if not listener:
            return
        info = nss_host.bridge_dir() / "link.json"
        try:
            if json.loads(info.read_text("utf-8")).get("key") == self.key.hex():       # not the file of another NSS window
                info.unlink()
        except (OSError, ValueError):
            pass
        try:
            listener.close()
        except OSError:
            pass

    def _accept(self, listener):
        while self.listener is listener:
            try:
                conn = listener.accept()
            except (AuthenticationError, EOFError, ConnectionError):
                continue                                    # someone without the key
            except OSError:
                if self.listener is listener:
                    time.sleep(0.2)
                continue
            threading.Thread(target=self._serve, args=(listener, conn), daemon=True).start()

    def _serve(self, listener, conn):
        with conn:
            while self.listener is listener:
                try:
                    raw = conn.recv_bytes(nss_host.MAX_IN)
                    if self.listener is not listener:       # turned off while this browser was connected: no more answers
                        return
                    box = {"until": time.time() + 5, "done": threading.Event()}
                    self.requests.put((raw, box))
                    box["done"].wait(6)
                    conn.send_bytes(json.dumps(box.get("out") or {"ok": False, "error": "busy"}).encode())
                except (OSError, EOFError):
                    return

    def poll(self):
        """Called often by the window: answers the waiting requests."""
        for _ in range(20):
            try:
                raw, box = self.requests.get_nowait()
            except queue.Empty:
                return
            if self.listener and time.time() < box["until"]:                  # too late: the browser has already been told "busy"
                try:
                    msg = json.loads(raw)
                    box["out"] = self.handle(msg) if isinstance(msg, dict) else {"ok": False, "error": "bad_request"}
                except (ValueError, RecursionError):
                    box["out"] = {"ok": False, "error": "bad_request"}
                except OSError:
                    box["out"] = {"ok": False, "error": "save_failed"}
            box["done"].set()

    # -- connected browsers
    def browsers(self) -> list:
        v = self.get_vault()
        found = v.data.get("browsers") if v else None
        return [b for b in found if isinstance(b, dict) and all(isinstance(b.get(k), str) for k in ("id", "name", "hash"))] \
            if isinstance(found, list) else []

    def disconnect(self, browser_id):
        self.get_vault().data["browsers"] = [b for b in self.browsers() if b["id"] != browser_id]
        self.save()

    def new_code(self) -> str:
        self.code, self.code_until, self.tries = f"{secrets.randbelow(10**6):06d}", time.time() + CODE_SECONDS, 0
        return self.code

    def cancel_code(self):
        self.code = ""

    def _who(self, token):
        if not isinstance(token, str) or not token:
            return None
        h = hashlib.sha256(token.encode()).hexdigest()
        return next((b for b in self.browsers() if hmac.compare_digest(b["hash"].encode(), h.encode())), None)

    # -- requests
    def handle(self, msg: dict) -> dict:
        op, vault = msg.get("op"), self.get_vault()
        if op == "theme":                                      # light or dark, so the extension looks like NSS (also while locked)
            return {"ok": True, "theme": "light" if settings.get("theme") == "light" else "dark", "lang": i18n.get_lang()}
        if op == "show":
            self.show()
            return {"ok": True}
        if not vault:
            return {"ok": False, "error": "locked"}
        if op == "pair":
            return self._pair(msg)
        who = self._who(msg.get("token"))
        if not who:
            return {"ok": False, "error": "not_connected"}
        host = vt.normalize_host(msg.get("host")) if isinstance(msg.get("host"), str) else ""
        if not host:
            return {"ok": False, "error": "bad_request"}
        if op == "add":
            self.on_event("add", host)
            return {"ok": True}
        found = {self._ref(host, i, e): e for i, e in enumerate(vault.entries) if site_matches(e.get("url", ""), host)}
        found = dict(sorted(found.items(), key=lambda x: -sync.uses(x[1])))              # the most used first
        if op == "list":
            return {"ok": True, "accounts": [{"ref": r, "site": e["site"][:100], "user": e["user"][:200],
                                          "pasta": e.get("pasta", ""), "color": e.get("color", 0),
                                          "exact": vt.normalize_host(e["url"]) == host} for r, e in list(found.items())[:50]]}
        if op in ("check", "save"):
            user, pw = msg.get("user"), msg.get("pass")
            if not isinstance(user, str) or not isinstance(pw, str) or not pw or len(user) > 300 or len(pw) > 1000:
                return {"ok": False, "error": "bad_request"}
            user = clean_user(user)
            same_user = [e for e in found.values() if clean_user(e["user"]) == user]
            if any(e["pass"] == pw for e in same_user or (found.values() if not user else ())):
                return {"ok": True, "state": "same"}
            if op == "save":
                self._store(vault, host, user, pw, same_user, who["name"])
            return {"ok": True, "state": "changed" if same_user else "new"}
        if op == "get":
            e = found.get(msg.get("ref")) if isinstance(msg.get("ref"), str) else None
            if not e:
                return {"ok": False, "error": "not_found"}
            self.on_event("filled", who["name"], e["site"], e)
            return {"ok": True, "user": e["user"], "pass": e["pass"]}
        return {"ok": False, "error": "bad_request"}

    def _store(self, vault, host, user, pw, same_user, browser):
        """You pressed "Save" in the browser: a new account, or the new password of one that is already here."""
        before = [dict(e) for e in vault.entries]
        if same_user:
            exact = [e for e in same_user if vt.normalize_host(e["url"]) == host]
            (exact or same_user)[0]["pass"] = pw
        else:
            vault.entries.append({"site": registrable(host).split(".")[0].capitalize() or host, "user": user, "pass": pw, "logo": None, "url": host})
        try:
            self.save()
        except OSError:
            vault.entries[:] = before
            raise
        self.on_event("saved", browser, host)

    def _ref(self, host, i, e):
        """Names an account for this website only; it changes if the account is edited and at every start of NSS."""
        return hmac.new(self.key, json.dumps([host, e.get("id", i), e["site"], e["user"]]).encode(), "sha256").hexdigest()[:32]

    def _pair(self, msg):
        if not self.code or time.time() > self.code_until:
            self.code = ""
            return {"ok": False, "error": "no_code"}
        if not hmac.compare_digest(str(msg.get("code", "")).encode(), self.code.encode()):
            self.tries += 1
            if self.tries >= CODE_TRIES:
                self.code = ""
                self.on_event("code_blocked")
                return {"ok": False, "error": "no_code"}
            return {"ok": False, "error": "wrong_code"}
        self.code = ""
        token = secrets.token_urlsafe(32)
        name = "".join(c for c in str(msg.get("name", "")) if c.isprintable())[:30] or "Browser"
        data, old = self.get_vault().data, self.browsers()
        data["browsers"] = (old + [{"id": secrets.token_hex(8), "name": name, "hash": hashlib.sha256(token.encode()).hexdigest()}])[-MAX_BROWSERS:]
        try:
            self.save()
        except OSError:
            data["browsers"] = old
            raise
        self.on_event("connected", name)
        return {"ok": True, "token": token}
