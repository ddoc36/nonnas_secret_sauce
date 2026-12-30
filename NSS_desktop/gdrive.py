"""Google Drive for the desktop app: signing in with Google and one file in the hidden folder that Drive keeps for NSS.

- The only permission asked for is "drive.appdata": NSS sees its own hidden folder and nothing else of your Drive.
- The file is the encrypted vault: Google never gets the Master Password, nor a readable account.
- Signing in happens in your normal browser. The answer comes back to a tiny web server that exists only on this computer
  (127.0.0.1) and only while you sign in, protected with PKCE and a random "state".
- Every call here waits for the network: the window runs them in a thread.

Google wants every program to be registered: the file google_client.json, downloaded from the Google Cloud console, goes next to
main.py (README, "Google Drive"). Without it the feature says that it is not set up. It holds no password of yours.
"""
import base64
import hashlib
import json
import secrets
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com"
SCOPE = "https://www.googleapis.com/auth/drive.appdata"
NAME = "nss-vault.json"
MAX_FILE = 64 * 1024 * 1024
SIGN_IN_SECONDS = 300


class DriveError(Exception):
    """kind: offline (no network), auth (sign in again), gone (the file is not there any more), setup, cancelled, server."""

    def __init__(self, kind, detail=""):
        super().__init__(detail or kind)
        self.kind = kind


def client_file() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "google_client.json"


def client() -> dict | None:
    """{"id", "secret"} of the registered program, or None. (Google itself says that this "secret" is not a secret in a desktop program.)"""
    try:
        c = json.loads(client_file().read_text("utf-8"))["installed"]
        return {"id": str(c["client_id"]), "secret": str(c.get("client_secret", ""))}
    except (OSError, ValueError, KeyError, TypeError):
        return None


class _Stay(urllib.request.HTTPRedirectHandler):
    """Never follows a redirect: urllib would hand Google's key to the other address too."""

    def redirect_request(self, *a):
        return None


def _open(req, timeout):
    tls = ssl.create_default_context()
    if sys.platform == "darwin":                             # Python from python.org has no certificates of its own on macOS
        try:
            import certifi
            tls.load_verify_locations(certifi.where())
        except ImportError:
            pass
    return urllib.request.build_opener(_Stay, urllib.request.HTTPSHandler(context=tls)).open(req, timeout=timeout)


def _call(method, url, body=None, headers=None, timeout=20):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with _open(req, timeout) as r:
            data = r.read(MAX_FILE + 1)
            if len(data) > MAX_FILE:
                raise DriveError("server", "file too large")
            return data
    except urllib.error.HTTPError as e:
        text = e.read(2000).decode("utf-8", "replace")
        if e.code == 401 or "invalid_grant" in text or "insufficientPermissions" in text or "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in text:
            raise DriveError("auth", text) from None
        raise DriveError("gone" if e.code == 404 else "server", f"{e.code} {text}") from None
    except (OSError, ValueError) as e:                       # URLError, timeouts, TLS and cut connections
        raise DriveError("offline", str(e)) from None


def _form(url, **fields):
    try:
        return json.loads(_call("POST", url, urllib.parse.urlencode(fields).encode(), {"Content-Type": "application/x-www-form-urlencoded"}))
    except ValueError:
        raise DriveError("server", "unexpected answer") from None


def sign_in(page_text="NSS", cancelled=lambda: False, open_page=webbrowser.open) -> str:
    """Opens the browser on Google's page and waits. Returns the refresh token (kept inside the encrypted vault by the caller)."""
    c = client()
    if not c:
        raise DriveError("setup")
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    answer = {}

    class Page(BaseHTTPRequestHandler):
        timeout = 5                                          # a browser that opens a connection and says nothing must not block us

        def do_GET(self):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
            good = secrets.compare_digest(q.get("state", "").encode(), state.encode()) and ("code" in q or "error" in q)
            if good:
                answer.update(q)
            body = f"<!doctype html><meta charset=utf-8><title>NSS</title><body style='background:#000;color:#F4F4F2;font:20px system-ui;padding:15vh 10vw'>{page_text}".encode()
            self.send_response(200 if good else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body) if good else 0))
            self.end_headers()
            self.wfile.write(body if good else b"")

        def log_message(self, *a):                           # the address holds the code: never print it
            pass

    server = HTTPServer(("127.0.0.1", 0), Page)
    server.timeout = 0.4
    redirect = f"http://127.0.0.1:{server.server_port}"
    try:
        open_page(AUTH + "?" + urllib.parse.urlencode({
            "client_id": c["id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPE, "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "select_account consent"}))
        end = time.time() + SIGN_IN_SECONDS
        while not answer:
            if cancelled() or time.time() > end:
                raise DriveError("cancelled")
            try:
                server.handle_request()
            except (OSError, socket.timeout):
                continue
    finally:
        server.server_close()
    if "code" not in answer:
        raise DriveError("cancelled", answer.get("error", ""))
    r = _form(TOKEN, client_id=c["id"], client_secret=c["secret"], code=answer["code"], code_verifier=verifier,
              grant_type="authorization_code", redirect_uri=redirect)
    if SCOPE not in str(r.get("scope", "")).split() or not isinstance(r.get("refresh_token"), str):
        raise DriveError("auth", "permission not given")     # the box for Drive was left empty on Google's page
    return r["refresh_token"]


class Drive:
    """The file of one Google account. Not for two threads at once."""

    def __init__(self, refresh_token: str):
        self.refresh_token, self.access, self.until = refresh_token, "", 0.0

    def _token(self) -> str:
        if time.time() > self.until:
            c = client()
            if not c:
                raise DriveError("setup")
            r = _form(TOKEN, client_id=c["id"], client_secret=c["secret"], refresh_token=self.refresh_token, grant_type="refresh_token")
            self.access, self.until = str(r.get("access_token", "")), time.time() + int(r.get("expires_in", 0)) - 60
        return self.access

    def _api(self, method, path, body=None, kind="application/json", **query):
        for again in (True, False):
            url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
            try:
                return _call(method, url, body, {"Authorization": "Bearer " + self._token(), "Content-Type": kind}, 60 if body or query.get("alt") else 20)
            except DriveError as e:
                if e.kind != "auth" or not again or not self.until:
                    raise
                self.until = 0.0                             # an access token that was withdrawn early: ask for another one, once

    def _json(self, *a, **k) -> dict:
        try:
            r = json.loads(self._api(*a, **k))
            return r if isinstance(r, dict) else {}
        except (ValueError, RecursionError):
            raise DriveError("server", "unexpected answer") from None

    def account(self) -> str:
        """The address of the connected account, to show it; "" if Google does not tell."""
        try:
            return str(self._json("GET", "/drive/v3/about", fields="user(emailAddress)")["user"]["emailAddress"])
        except (DriveError, KeyError, TypeError):
            return ""

    def find(self) -> dict | None:
        """{"id", "md5"} of the vault on Drive, or None. If two devices created one at the same moment, everyone uses the oldest."""
        r = self._json("GET", "/drive/v3/files", spaces="appDataFolder", q=f"name = '{NAME}' and trashed = false",
                       orderBy="createdTime", pageSize=10, fields="files(id,md5Checksum,createdTime)")
        files = sorted((f for f in r.get("files", []) if isinstance(f, dict) and "id" in f), key=lambda f: (f.get("createdTime", ""), f["id"]))
        return {"id": files[0]["id"], "md5": files[0].get("md5Checksum", "")} if files else None

    def stamp(self, file_id) -> str:
        r = self._json("GET", "/drive/v3/files/" + urllib.parse.quote(file_id), fields="md5Checksum,trashed")
        if r.get("trashed"):
            raise DriveError("gone")
        return r.get("md5Checksum", "")

    def read(self, file_id) -> str:
        return self._api("GET", "/drive/v3/files/" + urllib.parse.quote(file_id), alt="media").decode("utf-8", "replace")

    def create(self, text) -> dict:
        edge = secrets.token_hex(16)
        meta = json.dumps({"name": NAME, "parents": ["appDataFolder"], "mimeType": "application/json"})
        body = (f"--{edge}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{edge}\r\nContent-Type: application/json\r\n\r\n"
                f"{text}\r\n--{edge}--").encode()
        r = self._json("POST", "/upload/drive/v3/files", body, f"multipart/related; boundary={edge}", uploadType="multipart", fields="id,md5Checksum")
        return {"id": r["id"], "md5": r.get("md5Checksum", "")}

    def write(self, file_id, text) -> str:
        """Replaces the content. Returns its new md5, to recognise our own change later."""
        r = self._json("PATCH", "/upload/drive/v3/files/" + urllib.parse.quote(file_id), text.encode(), uploadType="media", fields="md5Checksum")
        return r.get("md5Checksum", "")

    def delete(self, file_id) -> None:
        self._api("DELETE", "/drive/v3/files/" + urllib.parse.quote(file_id))

    def revoke(self) -> None:
        """Tells Google to forget this sign-in."""
        _call("POST", REVOKE, urllib.parse.urlencode({"token": self.refresh_token}).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
