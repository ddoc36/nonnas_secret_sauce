"""A pretend Google for the tests: sign-in and Drive's hidden folder, on this computer only."""
import hashlib, json, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import gdrive


class Google(BaseHTTPRequestHandler):
    files, log, down, dead = {}, [], False, False
    def log_message(self, *a): pass
    def reply(self, code, data):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def go(self):
        G, u = Google, urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query)); body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        G.log.append((self.command, u.path)); info = lambda i: {"id": i, "md5Checksum": hashlib.md5(G.files[i]).hexdigest(), "createdTime": i}
        if G.down: return self.reply(503, {})
        if u.path == "/token":
            f = dict(urllib.parse.parse_qsl(body.decode())); G.last = f
            if G.dead or (f["grant_type"] == "authorization_code" and f["code"] != "good"): return self.reply(400, {"error": "invalid_grant"})
            return self.reply(200, {"access_token": "at", "expires_in": 3600, "refresh_token": "rt", "scope": gdrive.SCOPE})
        if u.path == "/revoke": return self.reply(200, {})
        if self.headers.get("Authorization") != "Bearer at": return self.reply(401, {})
        if u.path == "/drive/v3/about": return self.reply(200, {"user": {"emailAddress": "nonna@example.com"}})
        i = u.path.rsplit("/", 1)[-1]
        if u.path == "/drive/v3/files": assert q["spaces"] == "appDataFolder"; return self.reply(200, {"files": [info(i) for i in G.files]})
        if u.path == "/upload/drive/v3/files":
            meta, content = [p.split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n") for p in body.split(b"--" + self.headers["Content-Type"].split("boundary=")[1].encode())[1:3]]
            assert json.loads(meta)["parents"] == ["appDataFolder"]; i = f"f{len(G.log):06d}"; G.files[i] = content; return self.reply(200, info(i))
        if i not in G.files: return self.reply(404, {})
        if self.command == "PATCH": G.files[i] = body; return self.reply(200, info(i))
        if self.command == "DELETE": del G.files[i]; return self.reply(204, b"")
        self.reply(200, G.files[i] if q.get("alt") == "media" else info(i))
    do_GET = do_POST = do_PATCH = do_DELETE = go
srv = ThreadingHTTPServer(("127.0.0.1", 0), Google); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"; gdrive.API, gdrive.TOKEN, gdrive.REVOKE = base, base + "/token", base + "/revoke"
