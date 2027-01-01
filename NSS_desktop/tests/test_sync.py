"""Google Drive without Google: merging, and two computers that share one pretend Drive. Run: python tests/test_sync.py"""
import copy, hashlib, json, os, pathlib, random, sys, tempfile, threading, time, urllib.parse, urllib.request
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
tmp = pathlib.Path(tempfile.mkdtemp()); os.environ["NSS_VAULT_FILE"] = str(tmp / "vault.json")
import pyotp
import drive_sync, gdrive, sync, vault as vt

# 1. the cases shared with the phone app
C = json.loads((HERE / "sync_cases.json").read_text("utf-8"))
# the two formats that have to be found survive a device with NSS 2.1.0, unless another one is chosen there
for _p, _old in sync.STAND_IN.items():
    _e = {"id": "id000001", "mod": 1, "site": "A", "user": "", "pass": "", "pasta": _p, "color": 0}
    _f = sync.pack(_e)
    assert _f["pasta"] == _old and _f["found"] == _p and _e["pasta"] == _p, _f
    _back = dict(_f); sync.clean(_back); assert _back == _e, _back
    _changed = {**_f, "pasta": "penne"}; sync.clean(_changed); assert _changed["pasta"] == "penne" and "found" not in _changed
    assert sync.pack(_changed) == _changed
for c in C["merges"]:
    m, t = copy.deepcopy(c["mine"]), copy.deepcopy(c["theirs"])
    a, b = sync.merge(m, t), sync.merge(t, m); key = lambda e: e["id"]
    assert a == c["out"], c["why"]; assert sorted(b["entries"], key=key) == sorted(a["entries"], key=key) and b["gone"] == a["gone"], c["why"]
for c in C["ranks"]:
    assert [list(x) for x in sync.ranking([{"use": {"d": [n, 0]}} if n else {} for n in c["uses"]])] == c["out"]
    assert all(s == 0 for _, s in sync.ranking([{"use": {"d": [n, 0]}} for n in c["uses"]], grow=False))
one, two = copy.deepcopy(C["old"]), copy.deepcopy(C["old"]); sync.fill(one, True); sync.fill(two, True)
assert one == two and len({e["id"] for e in one}) == 3 and [e["color"] for e in one] == [0, 1, 2]        # two copies of an old vault: same ids
print("ids", [e["id"] for e in one])
bad = {"id": 5, "mod": -1, "pasta": "ruota", "color": 16, "use": {"a": [1], "b": [1, 2], "c": [True, 1]}}; sync.clean(bad); assert bad == {"use": {"b": [1, 2]}}
print("merge: OK")

# 2. a pretend Google
from fake_google import Google

# 3. signing in: PKCE, state, and only the right answer counts
real_client = gdrive.client; assert gdrive.client() is None or gdrive.client()["id"]
gdrive.client = lambda: None
try: gdrive.sign_in(); raise SystemExit("must say that it is not set up")
except gdrive.DriveError as e: assert e.kind == "setup"
gdrive.client = lambda: {"id": "cid", "secret": "cs"}
def browser(code="good", **more):
    def open_page(url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)); browser.q = q
        assert q["scope"] == gdrive.SCOPE and q["code_challenge_method"] == "S256" and q["redirect_uri"].startswith("http://127.0.0.1:")
        def visit():
            for a in ({"code": "evil", "state": "wrong"}, {"code": "evil"}, {**({"code": code} if code else {"error": "access_denied"}), "state": q["state"]}):
                try: urllib.request.urlopen(q["redirect_uri"] + "/?" + urllib.parse.urlencode(a)).read()
                except urllib.error.HTTPError as e: assert e.code == 404 and a.get("state") != q["state"]
        threading.Thread(target=visit, daemon=True).start()
    return open_page
assert gdrive.sign_in(open_page=browser()) == "rt" and Google.last["code"] == "good"
import base64
assert base64.urlsafe_b64encode(hashlib.sha256(Google.last["code_verifier"].encode()).digest()).rstrip(b"=").decode() == browser.q["code_challenge"]
for page, kind in ((browser(code=None), "cancelled"), (browser(code="stolen"), "auth")):
    try: gdrive.sign_in(open_page=page); raise SystemExit("must fail")
    except gdrive.DriveError as e: assert e.kind == kind
try: gdrive.sign_in(open_page=lambda u: None, cancelled=lambda: True); raise SystemExit("must fail")
except gdrive.DriveError as e: assert e.kind == "cancelled"
assert gdrive.Drive("rt").account() == "nonna@example.com"
print("signing in: OK")

# 4. two computers, one Drive
PW = "tomato lantern bicycle orbit"; drive_sync.FAST = drive_sync.SLOW = 0.02; drive_sync.RETRY = 0.05
class PC:
    def __init__(self, name, vault=None):
        self.v = vault or vt.Vault.create(tmp / f"{name}.json", PW, vt.new_secret(), vt.new_recovery_codes()); self.name, self.changes = name, []
        self.v.data["drive"] = {"token": "rt"}; self.v.save(); self.s = drive_sync.DriveSync(lambda: self.v, self.changes.append, lambda: 0)
    def add(self, site, pw="p"): self.v.entries.append({"site": site, "user": "u", "pass": pw, "logo": None}); self.v.save(); self.s.soon()
    def sites(self): return sorted(e["site"] for e in self.v.entries)
def run(*pcs, until, secs=8):
    end = time.time() + secs
    while time.time() < end:
        for p in pcs: p.s.tick()
        if until(): return
        time.sleep(0.005)
    raise SystemExit(f"never happened: {[(p.name, p.s.status, p.sites()) for p in pcs]}")
def even(*pcs): return all(p.s.status == "ok" and p.s._box is None and p.v.sync_state() == pcs[0].v.sync_state() for p in pcs) and vt.sync_state_of(Google.files[min(Google.files)].decode(), pcs[0].v.key) == pcs[0].v.sync_state()
a = PC("a"); a.add("Mail"); run(a, until=lambda: even(a))
file = Google.files[min(Google.files)].decode(); assert "Mail" not in file and json.loads(file)["v"] == 4 and len(Google.files) == 1
assert "drive" not in vt.Vault.open_text(file, PW).data and "browsers" not in vt.Vault.open_text(file, PW).data                # the Google key never goes to Drive
sent = [x for x in Google.log if x[0] == "PATCH"]; time.sleep(0.1); [a.s.tick() or time.sleep(0.02) for _ in range(20)]
assert [x for x in Google.log if x[0] == "PATCH"] == sent, "nothing changed: nothing is uploaded"
# the second computer starts from another vault: it must give that vault's password and code
b = PC("b"); b.add("Bank"); b.add("Mail"); run(b, until=lambda: b.s.status == "other_vault")
assert len(Google.files) == 1 and Google.files[min(Google.files)].decode() == file                                              # untouched
try: b.s.join("wrong password 123", "000000"); raise SystemExit("wrong password accepted")
except vt.BadCredentials: pass
code = pyotp.TOTP(a.v.data["totp"]).now(); assert not b.s.join(PW, "000000" if code != "000000" else "111111") and b.sites() == ["Bank", "Mail"]
assert b.s.join(PW, code); run(a, b, until=lambda: even(a, b)); assert a.sites() == b.sites() == ["Bank", "Mail"], "the same account is not doubled"
assert b.v.key == a.v.key and vt.Vault.open(tmp / "b.json", PW).data["totp"] == a.v.data["totp"] and b.v.data["drive"]
# changes, use counts, deletions
next(e for e in a.v.entries if e["site"] == "Mail")["pass"] = "new"; a.v.save(); sync.count_use(b.v.entries[0], "pc-b", True); b.v.save()
for p in (a, b): p.s.soon()
run(a, b, until=lambda: even(a, b)); assert next(e for e in b.v.entries if e["site"] == "Mail")["pass"] == "new" and sum(map(sync.fills, a.v.entries)) == 1
a.v.entries[:] = [e for e in a.v.entries if e["site"] != "Bank"]; a.v.save(); a.s.soon(); run(a, b, until=lambda: b.sites() == ["Mail"] and even(a, b))
# the new Master Password and codes reach the other device; an old password part put back by someone is refused
old = json.loads(Google.files[min(Google.files)]); a.v.change_password("another long sentence 9"); codes = a.v.renew_recovery_codes(); a.s.soon(); run(a, b, until=lambda: even(a, b))
vt.Vault.open(tmp / "b.json", "another long sentence 9"); vt.Vault.open_with_code(tmp / "b.json", codes[0])
now = json.loads(Google.files[min(Google.files)]); d = vt.Vault._decrypt(tmp / "x", now, a.v.key); d.data["head"] += 5
forged = {**json.loads(d.to_text()), "salt": old["salt"], "wrap": old["wrap"]}
try: ok = b.v.merge_text(json.dumps(forged))
finally: vt.Vault.open_text(b.v.to_text(), "another long sentence 9")
# no network, then it comes back; the file deleted from Drive is created again; a damaged one is never written over
Google.down = True; a.add("Offline"); run(a, until=lambda: a.s.status == "server"); Google.down = False; run(a, b, until=lambda: even(a, b) and "Offline" in b.sites())
Google.files.clear(); run(a, b, until=lambda: Google.files and even(a, b))
i = min(Google.files); keep, Google.files[i] = Google.files[i], b"garbage"; a.add("X"); run(a, until=lambda: a.s.status == "server"); assert Google.files[i] == b"garbage"
Google.files[i] = keep; run(a, b, until=lambda: "X" in b.sites() and even(a, b))
# both write as fast as they can: at the end they are equal and nothing is missing
random.seed(4); real = gdrive.Drive.write
gdrive.Drive.write = lambda self, *x: (time.sleep(random.random() * 0.02), real(self, *x))[1]
for n in range(12): (a if n % 2 else b).add(f"r{n}"); [p.s.tick() or time.sleep(0.004) for _ in range(6) for p in (a, b)]
run(a, b, until=lambda: even(a, b)); assert all(f"r{n}" in a.sites() for n in range(12)); gdrive.Drive.write = real
# access taken away at Google
Google.dead = True; b.s.drive.until = 0; b.s.drive.access = "x"; run(b, until=lambda: b.s.status == "auth"); Google.dead = False
th, r = a.s.disconnect(delete=True); th.join(5); assert r["ok"] and not Google.files and "drive" not in a.v.data and a.s.status == "off"
a.s.tick(); assert a.s._box is None and ("POST", "/revoke") in Google.log
# a redirect is refused: Google's key must not follow it to another address
import http.server
import threading
seen = []


class Elsewhere(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        seen.append(self.path)
        self.send_response(302)
        self.send_header("Location", "/stolen")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *x):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), Elsewhere)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    gdrive._call("GET", f"http://127.0.0.1:{srv.server_port}/first", headers={"Authorization": "Bearer x"})
    raise SystemExit("redirect followed")
except gdrive.DriveError:
    pass
srv.shutdown()
assert seen == ["/first"], seen
print("two computers: OK\nSYNC: ALL OK")
